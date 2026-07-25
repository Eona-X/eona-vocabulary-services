/**
 * Derive a laid-out UML class diagram from a parsed {@link OntologyModel}.
 *
 * Pure and dependency-free (same constraint as ~/utils/ontology): it runs during
 * static generation and in the browser alike, and does its own light-weight
 * layout so the diagram needs no client-side graph library.
 *
 * Mapping ontology -> UML:
 *   - each owl:Class / rdfs:Class becomes a class box,
 *   - a datatype property (or a property whose range is not a diagrammed class)
 *     whose rdfs:domain is a class becomes an attribute of that class,
 *   - an object property whose domain and range are both diagrammed classes
 *     becomes a directed association labelled with the property name,
 *   - rdfs:subClassOf between two diagrammed classes becomes a generalization.
 */
import type { OntologyModel, Term, TermRef } from "~/utils/ontology";

// Well-known predicate IRIs (kept local; these are stable standards).
const RDFS = "http://www.w3.org/2000/01/rdf-schema#";
const SUBCLASS_OF = RDFS + "subClassOf";
const DOMAIN = RDFS + "domain";
const RANGE = RDFS + "range";

export interface UmlAttribute {
    /** property display label */
    name: string;
    /** range label (curie), when known */
    type?: string;
    /** text drawn in the box (full string, clipped to the box width) */
    display: string;
}

export interface UmlClassNode {
    iri: string;
    label: string;
    /** in-page anchor of the term card, when the class is rendered on the page */
    anchor?: string;
    /** CURIE prefix (e.g. "odrl"), or "" when the IRI has no known prefix */
    prefix: string;
    /** pastel fill assigned per prefix (one colour per prefix) */
    color: string;
    /** the class's description(s), for the highlight tooltip card */
    description?: string;
    /** full attribute list (the box shows at most MAX_ATTRS; the card shows all) */
    attributes: UmlAttribute[];
    /** attributes beyond what the box renders, surfaced as a "+N more" line */
    hiddenCount: number;
    /** object properties leaving this class (the diagram's arrows), for the card */
    associations: { name: string; target: string }[];
    // Layout box (filled by layout()).
    x: number;
    y: number;
    w: number;
    h: number;
}

export type UmlEdgeKind = "generalization" | "association";

export interface UmlEdge {
    kind: UmlEdgeKind;
    source: string; // class IRI
    target: string; // class IRI
    label?: string; // association: property name
    // Geometry (filled by layout()).
    d: string;
    labelX: number;
    labelY: number;
}

export interface UmlDiagram {
    nodes: UmlClassNode[];
    edges: UmlEdge[];
    width: number;
    height: number;
}

// ---- geometry constants ---------------------------------------------------
const PAD_X = 12;
const ATTR_FS = 12; // attribute font size
const CHAR_W = ATTR_FS * 0.6; // ~px per attribute char
const HEADER_H = 28;
const ATTR_H = 18;
const MIN_W = 128;
const MAX_W = 260;
const MAX_ATTRS = 12; // beyond this a "+N more" line keeps boxes proportioned
const H_GAP = 44;
const V_GAP = 72;
const MARGIN = 28;
const ORDER_SWEEPS = 8; // barycentre ordering passes that pull linked classes together

// Light pastels (Tailwind ~200 level). Boxes always use dark text, so these read
// well on both the light and the dark diagram canvas. One is assigned per prefix.
const PASTELS = [
    "#bfdbfe", // blue
    "#bbf7d0", // green
    "#fde68a", // amber
    "#fbcfe8", // pink
    "#ddd6fe", // violet
    "#99f6e4", // teal
    "#fed7aa", // orange
    "#c7d2fe", // indigo
    "#f5d0fe", // fuchsia
    "#d9f99d", // lime
    "#fecaca", // red
    "#a5f3fc", // cyan
];

/** CURIE prefix, i.e. the text before the first colon ("" when unprefixed). */
function prefixOf(curie: string): string {
    const i = curie.indexOf(":");
    return i > 0 ? curie.slice(0, i) : "";
}

/** Rough text width in px; good enough to size boxes without a DOM. */
function textWidth(s: string, fontSize: number, bold = false): number {
    return s.length * fontSize * (bold ? 0.64 : 0.6);
}

/** Clip a label to fit `width` px of box (minus padding), with an ellipsis. */
function clip(s: string, width: number): string {
    const max = Math.max(4, Math.floor((width - 2 * 10) / CHAR_W));
    return s.length <= max ? s : s.slice(0, max - 1).trimEnd() + "…";
}

function clamp(n: number, lo: number, hi: number): number {
    return Math.max(lo, Math.min(hi, n));
}

/** refs of a term's relation for a given predicate IRI. */
function relRefs(term: Term, predicate: string): TermRef[] {
    return term.relations.find((r) => r.predicate === predicate)?.refs ?? [];
}

const isPropertyKind = (t: Term): boolean =>
    t.kind === "ObjectProperty" || t.kind === "DatatypeProperty" || t.kind === "Property";

export function buildUmlDiagram(model: OntologyModel): UmlDiagram {
    // Diagrammed classes, keyed by IRI.
    const classes = new Map<string, UmlClassNode>();
    for (const section of model.sections) {
        if (section.kind !== "Class") continue;
        for (const t of section.terms) {
            classes.set(t.iri, {
                iri: t.iri,
                label: t.label,
                anchor: t.anchor,
                prefix: prefixOf(t.curie),
                color: "",
                description: t.descriptions.length
                    ? t.descriptions.map((d) => d.value).join("\n\n")
                    : undefined,
                attributes: [],
                hiddenCount: 0,
                associations: [],
                x: 0,
                y: 0,
                w: 0,
                h: 0,
            });
        }
    }

    const edgeSet = new Set<string>();
    const edges: UmlEdge[] = [];
    const addEdge = (e: Omit<UmlEdge, "d" | "labelX" | "labelY">) => {
        const key = `${e.kind}|${e.source}|${e.target}|${e.label ?? ""}`;
        if (edgeSet.has(key)) return;
        edgeSet.add(key);
        edges.push({ ...e, d: "", labelX: 0, labelY: 0 });
    };

    // Generalizations from each class's own subClassOf relations.
    for (const section of model.sections) {
        if (section.kind !== "Class") continue;
        for (const t of section.terms) {
            for (const ref of relRefs(t, SUBCLASS_OF)) {
                if (ref.iri !== t.iri && classes.has(ref.iri)) {
                    addEdge({ kind: "generalization", source: t.iri, target: ref.iri });
                }
            }
        }
    }

    // Properties -> attributes / associations.
    for (const section of model.sections) {
        for (const t of section.terms) {
            if (!isPropertyKind(t)) continue;
            const domains = relRefs(t, DOMAIN).filter((r) => classes.has(r.iri));
            if (!domains.length) continue;
            const ranges = relRefs(t, RANGE);
            const classRanges = ranges.filter((r) => classes.has(r.iri));
            const typeLabel = ranges[0]?.label;

            for (const d of domains) {
                if (t.kind !== "DatatypeProperty" && classRanges.length) {
                    // Directed association to each diagrammed range class.
                    for (const r of classRanges) {
                        addEdge({ kind: "association", source: d.iri, target: r.iri, label: t.label });
                        classes.get(d.iri)!.associations.push({ name: t.label, target: r.label });
                    }
                } else {
                    classes.get(d.iri)!.attributes.push({ name: t.label, type: typeLabel, display: "" });
                }
            }
        }
    }

    for (const node of classes.values()) {
        node.attributes.sort((a, b) => a.name.localeCompare(b.name));
        // Keep the full list (the tooltip card shows it); the box caps its own.
        node.hiddenCount = Math.max(0, node.attributes.length - MAX_ATTRS);
        const seen = new Set<string>();
        node.associations = node.associations
            .filter((a) => (seen.has(a.name + "|" + a.target) ? false : (seen.add(a.name + "|" + a.target), true)))
            .sort((a, b) => a.name.localeCompare(b.name));
    }

    const nodes = [...classes.values()];
    // One pastel per distinct prefix, assigned in stable (sorted) order.
    const prefixes = [...new Set(nodes.map((n) => n.prefix))].sort();
    const colorByPrefix = new Map<string, string>();
    prefixes.forEach((p, i) => colorByPrefix.set(p, PASTELS[i % PASTELS.length]!));
    for (const n of nodes) n.color = colorByPrefix.get(n.prefix)!;

    sizeNodes(nodes);
    const { width, height } = layout(nodes, edges);
    routeEdges(nodes, edges);
    return { nodes, edges, width, height };
}

export const attrText = (a: UmlAttribute): string => (a.type ? `${a.name}: ${a.type}` : a.name);

/** Attributes the box renders (the rest are summarised as a "+N more" line). */
export function boxAttributes(n: UmlClassNode): UmlAttribute[] {
    return n.hiddenCount ? n.attributes.slice(0, MAX_ATTRS) : n.attributes;
}

function sizeNodes(nodes: UmlClassNode[]): void {
    for (const n of nodes) {
        const shown = boxAttributes(n);
        let w = textWidth(n.label, 13, true);
        for (const a of shown) w = Math.max(w, textWidth(attrText(a), ATTR_FS));
        n.w = clamp(Math.ceil(w) + 2 * PAD_X, MIN_W, MAX_W);
        for (const a of n.attributes) a.display = clip(attrText(a), n.w);
        const rows = shown.length + (n.hiddenCount ? 1 : 0);
        n.h = HEADER_H + (rows ? rows * ATTR_H + 8 : 8);
    }
}

/**
 * Layered layout with wrapping and x-relaxation.
 *
 *  - Generalization depth sets the vertical layer (superclasses above subclasses).
 *  - Wide layers wrap into several rows, keeping the drawing near a 4:3 box
 *    instead of one very wide strip.
 *  - Each node's x is then relaxed towards the mean x of the classes it links to
 *    (generalizations and associations alike), with per-row overlap resolution,
 *    which pulls connected boxes together and shortens the edges.
 */
function layout(nodes: UmlClassNode[], edges: UmlEdge[]): { width: number; height: number } {
    if (!nodes.length) return { width: 0, height: 0 };

    const byIri = new Map(nodes.map((n) => [n.iri, n]));

    // Generalization layers (longest path from a root), cycle-guarded.
    const supersOf = new Map<string, string[]>();
    for (const e of edges) {
        if (e.kind !== "generalization") continue;
        let list = supersOf.get(e.source);
        if (!list) supersOf.set(e.source, (list = []));
        list.push(e.target);
    }
    const layerCache = new Map<string, number>();
    const inProgress = new Set<string>();
    const layerOf = (iri: string): number => {
        const cached = layerCache.get(iri);
        if (cached !== undefined) return cached;
        if (inProgress.has(iri)) return 0;
        inProgress.add(iri);
        let level = 0;
        for (const s of supersOf.get(iri) ?? []) {
            if (byIri.has(s)) level = Math.max(level, layerOf(s) + 1);
        }
        inProgress.delete(iri);
        layerCache.set(iri, level);
        return level;
    };

    // Undirected adjacency across all edges, for ordering + relaxation.
    const adj = new Map<string, string[]>();
    const link = (a: string, b: string) => {
        let l = adj.get(a);
        if (!l) adj.set(a, (l = []));
        l.push(b);
    };
    for (const e of edges) {
        if (e.source === e.target) continue;
        link(e.source, e.target);
        link(e.target, e.source);
    }

    // Group by layer, then wrap each layer into rows of at most `perRow` boxes.
    const collator = new Intl.Collator("en", { sensitivity: "base" });
    const layerMap = new Map<number, UmlClassNode[]>();
    for (const n of nodes) {
        const l = layerOf(n.iri);
        let g = layerMap.get(l);
        if (!g) layerMap.set(l, (g = []));
        g.push(n);
    }
    const perRow = Math.max(3, Math.round(Math.sqrt(nodes.length)));
    const rows: UmlClassNode[][] = [];
    for (const l of [...layerMap.keys()].sort((a, b) => a - b)) {
        const group = layerMap.get(l)!.sort((a, b) => collator.compare(a.label, b.label));
        const numRows = Math.ceil(group.length / perRow);
        const size = Math.ceil(group.length / numRows);
        for (let i = 0; i < group.length; i += size) rows.push(group.slice(i, i + size));
    }

    // Vertical placement: one band per row.
    const rowY: number[] = [];
    let y = MARGIN;
    for (const row of rows) {
        rowY.push(y);
        y += Math.max(...row.map((n) => n.h)) + V_GAP;
    }

    const centerX = (n: UmlClassNode) => n.x + n.w / 2;
    const rowWidth = (row: UmlClassNode[]) =>
        row.reduce((s, n) => s + n.w, 0) + Math.max(0, row.length - 1) * H_GAP;
    // Row width depends only on membership, so the widest row fixes the canvas
    // width and a single vertical centre line that every row is packed around.
    const maxRowWidth = Math.max(...rows.map(rowWidth));
    const axis = MARGIN + maxRowWidth / 2;
    const packRow = (row: UmlClassNode[], r: number) => {
        let x = axis - rowWidth(row) / 2;
        for (const n of row) {
            n.x = x;
            n.y = rowY[r]!;
            x += n.w + H_GAP;
        }
    };
    rows.forEach(packRow);

    // Barycentre ordering: repeatedly order each row by the mean x of the classes
    // it links to, then re-pack it centred. Bounded width (stays compact) and
    // stable, while pulling connected classes towards a shared column — which is
    // what shortens the links.
    for (let sweep = 0; sweep < ORDER_SWEEPS; sweep++) {
        rows.forEach((row, r) => {
            if (row.length > 1) {
                const key = new Map<string, number>();
                for (const n of row) {
                    let sum = 0;
                    let c = 0;
                    for (const m of adj.get(n.iri) ?? []) {
                        const mn = byIri.get(m);
                        if (mn) (sum += centerX(mn)), c++;
                    }
                    key.set(n.iri, c ? sum / c : centerX(n));
                }
                row.sort((a, b) => key.get(a.iri)! - key.get(b.iri)!);
            }
            packRow(row, r);
        });
    }

    let minX = Infinity;
    let maxX = -Infinity;
    for (const n of nodes) {
        minX = Math.min(minX, n.x);
        maxX = Math.max(maxX, n.x + n.w);
    }
    for (const n of nodes) n.x += MARGIN - minX;

    const lastRow = rows[rows.length - 1]!;
    return {
        width: Math.ceil(maxX - minX + 2 * MARGIN),
        height: Math.ceil(rowY[rows.length - 1]! + Math.max(...lastRow.map((n) => n.h)) + MARGIN),
    };
}

const cx = (n: UmlClassNode) => n.x + n.w / 2;
const cy = (n: UmlClassNode) => n.y + n.h / 2;

/** Intersection of the segment (centre of n -> external point) with n's border. */
function borderPoint(n: UmlClassNode, tx: number, ty: number): { x: number; y: number } {
    const dx = tx - cx(n);
    const dy = ty - cy(n);
    if (dx === 0 && dy === 0) return { x: cx(n), y: cy(n) };
    const scale = Math.min((n.w / 2) / (Math.abs(dx) || 1e-9), (n.h / 2) / (Math.abs(dy) || 1e-9));
    return { x: cx(n) + dx * scale, y: cy(n) + dy * scale };
}

function routeEdges(nodes: UmlClassNode[], edges: UmlEdge[]): void {
    const byIri = new Map(nodes.map((n) => [n.iri, n]));
    for (const e of edges) {
        const s = byIri.get(e.source);
        const t = byIri.get(e.target);
        if (!s || !t) {
            e.d = "";
            continue;
        }
        if (s === t) {
            // Self-association: a small loop off the top-right corner.
            const x = s.x + s.w;
            const y = s.y + 12;
            e.d = `M ${x} ${y} C ${x + 34} ${y - 26}, ${x + 34} ${s.y - 14}, ${s.x + s.w * 0.72} ${s.y}`;
            e.labelX = x + 30;
            e.labelY = y - 20;
            continue;
        }
        const a = borderPoint(s, cx(t), cy(t));
        const b = borderPoint(t, cx(s), cy(s));
        e.d = `M ${a.x.toFixed(1)} ${a.y.toFixed(1)} L ${b.x.toFixed(1)} ${b.y.toFixed(1)}`;
        e.labelX = (a.x + b.x) / 2;
        e.labelY = (a.y + b.y) / 2;
    }
}
