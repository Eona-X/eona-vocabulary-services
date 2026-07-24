/**
 * Parse WIDOCO-generated **expanded** JSON-LD (a flat array of node objects,
 * each keyed by full-IRI predicates) into the view model the ontology-browser
 * components render.
 *
 * Pure and dependency-free, so it behaves identically during static generation
 * (`nuxt generate`) and in the browser at runtime — the page fetches the
 * `.jsonld` client-side (it is produced by the WIDOCO pipeline and mounted under
 * /docs only at deploy time, not baked into the SPA), then hands the parsed doc
 * to this module.
 */

// ---- entity kinds ---------------------------------------------------------
export type TermKind =
    | "Ontology"
    | "Class"
    | "ObjectProperty"
    | "DatatypeProperty"
    | "AnnotationProperty"
    | "Property"
    | "NamedIndividual"
    | "Other";

export interface LiteralValue {
    value: string;
    language?: string;
    datatype?: string;
}

/** A reference to another resource (internal term or external IRI). */
export interface TermRef {
    iri: string;
    label: string;
    curie: string;
    kind?: TermKind;
    /** true when the IRI resolves to a term rendered on this page */
    internal: boolean;
    /** in-page anchor id, present when `internal` */
    anchor?: string;
}

export interface NamedValues {
    predicate: string;
    label: string;
    values: LiteralValue[];
}

export interface NamedRefs {
    predicate: string;
    label: string;
    refs: TermRef[];
}

/** A property applying to a class, paired with a brief description for listing. */
export interface PropertyRef {
    ref: TermRef;
    description?: string;
}

export interface Term {
    iri: string;
    anchor: string;
    curie: string;
    kind: TermKind;
    types: string[];
    label: string;
    deprecated: boolean;
    /** searchable haystack (lowercased label + curie + descriptions) */
    haystack: string;
    descriptions: LiteralValue[];
    notes: NamedValues[];
    annotations: NamedValues[];
    relations: NamedRefs[];
    /** properties that declare this term as their `rdfs:domain` (classes only) */
    properties: PropertyRef[];
}

export interface OntologyHeader {
    iri: string;
    curie: string;
    title: string;
    descriptions: LiteralValue[];
    metadata: NamedValues[];
    links: NamedRefs[];
}

export interface OntologySection {
    kind: TermKind;
    title: string;
    terms: Term[];
}

export interface OntologyModel {
    header?: OntologyHeader;
    sections: OntologySection[];
    termCount: number;
}

/** One entry of the static `/docs/ontologies.json` manifest (emitted by the
 *  publish-widoco-docs pipeline) that drives the ontology selector. */
export interface OntologyEntry {
    slug: string;
    title: string;
    description?: string;
    jsonld: string;
    html?: string;
}

// ---- namespaces -----------------------------------------------------------
const RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#";
const RDFS = "http://www.w3.org/2000/01/rdf-schema#";
const OWL = "http://www.w3.org/2002/07/owl#";
const SKOS = "http://www.w3.org/2004/02/skos/core#";
const DCT = "http://purl.org/dc/terms/";
const DC = "http://purl.org/dc/elements/1.1/";
const ODRL = "http://www.w3.org/ns/odrl/2/";
const XSD = "http://www.w3.org/2001/XMLSchema#";

const PREFIXES: Record<string, string> = {
    rdf: RDF,
    rdfs: RDFS,
    owl: OWL,
    skos: SKOS,
    dcterms: DCT,
    dc: DC,
    odrl: ODRL,
    xsd: XSD,
    foaf: "http://xmlns.com/foaf/0.1/",
    vann: "http://purl.org/vocab/vann/",
    prov: "http://www.w3.org/ns/prov#",
    schema: "http://schema.org/",
};

const PRED_LABELS: Record<string, string> = {
    [RDFS + "subClassOf"]: "Subclass of",
    [RDFS + "subPropertyOf"]: "Subproperty of",
    [RDFS + "domain"]: "Domain",
    [RDFS + "range"]: "Range",
    [RDFS + "seeAlso"]: "See also",
    [RDF + "type"]: "Type",
    [OWL + "equivalentClass"]: "Equivalent class",
    [OWL + "equivalentProperty"]: "Equivalent property",
    [OWL + "inverseOf"]: "Inverse of",
    [OWL + "disjointWith"]: "Disjoint with",
    [OWL + "unionOf"]: "Union of",
    [OWL + "sameAs"]: "Same as",
    [OWL + "versionInfo"]: "Version",
    [SKOS + "broader"]: "Broader",
    [SKOS + "narrower"]: "Narrower",
    [SKOS + "related"]: "Related",
    [SKOS + "member"]: "Members",
    [SKOS + "exactMatch"]: "Exact match",
    [SKOS + "closeMatch"]: "Close match",
    [SKOS + "definition"]: "Definition",
    [SKOS + "scopeNote"]: "Scope note",
    [SKOS + "note"]: "Note",
    [SKOS + "example"]: "Example",
    [SKOS + "editorialNote"]: "Editorial note",
    [SKOS + "historyNote"]: "History note",
    [SKOS + "changeNote"]: "Change note",
    [SKOS + "altLabel"]: "Alternative label",
    [ODRL + "includedIn"]: "Included in",
    [DCT + "source"]: "Source",
    [DCT + "conformsTo"]: "Conforms to",
    [DCT + "title"]: "Title",
    [DCT + "description"]: "Description",
    [DCT + "creator"]: "Creator",
    [DCT + "contributor"]: "Contributor",
    [DCT + "publisher"]: "Publisher",
    [DCT + "license"]: "License",
    [DCT + "rights"]: "Rights",
    [DCT + "created"]: "Created",
    [DCT + "modified"]: "Modified",
    [DCT + "issued"]: "Issued",
    [RDFS + "comment"]: "Comment",
    [RDFS + "label"]: "Label",
    [SKOS + "prefLabel"]: "Preferred label",
};

// Predicates used to pick a display label (in priority order).
const LABEL_PREDS = [RDFS + "label", SKOS + "prefLabel"];
// Predicates rendered as the term's main descriptive body.
const DESC_PREDS = [SKOS + "definition", RDFS + "comment", DCT + "description"];
// Predicates rendered as secondary "notes".
const NOTE_PREDS = [
    SKOS + "scopeNote",
    SKOS + "note",
    SKOS + "example",
    SKOS + "editorialNote",
    SKOS + "historyNote",
    SKOS + "changeNote",
    SKOS + "altLabel",
];
// Resource-valued relations, in the order they should be displayed.
const RELATION_ORDER = [
    RDFS + "subClassOf",
    RDFS + "subPropertyOf",
    RDFS + "domain",
    RDFS + "range",
    OWL + "equivalentClass",
    OWL + "equivalentProperty",
    OWL + "inverseOf",
    OWL + "unionOf",
    OWL + "disjointWith",
    RDF + "type",
    SKOS + "broader",
    SKOS + "narrower",
    SKOS + "related",
    SKOS + "member",
    OWL + "sameAs",
    SKOS + "exactMatch",
    SKOS + "closeMatch",
    ODRL + "includedIn",
    RDFS + "seeAlso",
];
// Predicates never shown on a term (redundant / structural).
const SKIP_PREDS = new Set([RDFS + "isDefinedBy", OWL + "deprecated"]);

const KIND_TITLES: Record<TermKind, string> = {
    Ontology: "Ontology",
    Class: "Classes",
    ObjectProperty: "Object Properties",
    DatatypeProperty: "Datatype Properties",
    AnnotationProperty: "Annotation Properties",
    Property: "Properties",
    NamedIndividual: "Individuals",
    Other: "Other Terms",
};

const SECTION_ORDER: TermKind[] = [
    "Class",
    "ObjectProperty",
    "DatatypeProperty",
    "Property",
    "AnnotationProperty",
    "NamedIndividual",
    "Other",
];

// ---- small helpers --------------------------------------------------------
type JsonLdValue = { "@id"?: string; "@value"?: unknown; "@language"?: string; "@type"?: string; "@list"?: JsonLdValue[] };
type JsonLdNode = Record<string, unknown> & { "@id"?: string; "@type"?: string[] };

function splitIri(iri: string): { ns: string; local: string } {
    const hash = iri.lastIndexOf("#");
    const slash = iri.lastIndexOf("/");
    const i = hash >= 0 ? hash : slash;
    if (i < 0) return { ns: "", local: iri };
    return { ns: iri.slice(0, i + 1), local: iri.slice(i + 1) };
}

/** Compact an IRI to a `prefix:local` CURIE for known namespaces, else its local name. */
function toCurie(iri: string): string {
    for (const [p, ns] of Object.entries(PREFIXES)) {
        if (iri.startsWith(ns) && iri.length > ns.length) return `${p}:${iri.slice(ns.length)}`;
    }
    const { local } = splitIri(iri);
    return local || iri;
}

function predLabel(pred: string): string {
    return PRED_LABELS[pred] ?? toCurie(pred);
}

/** Normalise a JSON-LD predicate value — always an array in expanded form, but
 *  be defensive — to a list of value objects. Non-generic on purpose: a generic
 *  `T | T[]` helper infers ambiguously when handed an already-array type. */
function arr(v: unknown): JsonLdValue[] {
    if (Array.isArray(v)) return v as JsonLdValue[];
    if (v === undefined || v === null) return [];
    return [v as JsonLdValue];
}

function parseLiteral(v: JsonLdValue): LiteralValue | null {
    if (v && typeof v === "object" && "@value" in v) {
        return { value: String(v["@value"]), language: v["@language"], datatype: v["@type"] };
    }
    return null;
}

function isRef(v: JsonLdValue): boolean {
    return !!v && typeof v === "object" && "@id" in v;
}

/** Prefer English literals when any are present; otherwise keep them all. */
function preferEn(vals: LiteralValue[]): LiteralValue[] {
    const en = vals.filter((v) => v.language?.toLowerCase().startsWith("en"));
    const chosen = en.length ? en : vals;
    // de-duplicate identical strings
    const seen = new Set<string>();
    return chosen.filter((v) => (seen.has(v.value) ? false : (seen.add(v.value), true)));
}

function slugify(s: string): string {
    const base = s
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-+|-+$/g, "");
    return base ? `t-${base}` : "";
}

/**
 * Resolve resource-valued predicate values to a flat list of IRIs, transparently
 * unwrapping RDF lists (`@list`) and blank-node `owl:unionOf` structures one or
 * more levels deep so `domain`/`range`/`subClassOf` unions render as their members.
 */
function collectIris(values: JsonLdValue[], nodeMap: Record<string, JsonLdNode>, depth = 0): string[] {
    if (depth > 6) return [];
    const out: string[] = [];
    for (const v of values) {
        if (!v || typeof v !== "object") continue;
        if (Array.isArray(v["@list"])) {
            out.push(...collectIris(v["@list"], nodeMap, depth + 1));
            continue;
        }
        const id = v["@id"];
        if (!id) continue;
        if (id.startsWith("_:")) {
            const bn = nodeMap[id];
            if (bn) {
                const union = arr(bn[OWL + "unionOf"]);
                if (union.length) out.push(...collectIris(union, nodeMap, depth + 1));
                else if (Array.isArray((bn as JsonLdValue)["@list"])) {
                    out.push(...collectIris((bn as JsonLdValue)["@list"]!, nodeMap, depth + 1));
                }
            }
            continue; // drop otherwise-anonymous nodes
        }
        out.push(id);
    }
    return out;
}

function primaryKind(types: string[]): TermKind {
    if (types.includes(OWL + "Ontology")) return "Ontology";
    if (types.includes(OWL + "Class") || types.includes(RDFS + "Class")) return "Class";
    if (types.includes(OWL + "ObjectProperty")) return "ObjectProperty";
    if (types.includes(OWL + "DatatypeProperty")) return "DatatypeProperty";
    if (types.includes(OWL + "AnnotationProperty")) return "AnnotationProperty";
    if (types.some((t) => t.startsWith(OWL) && t.endsWith("Property"))) return "ObjectProperty";
    if (types.includes(RDF + "Property")) return "Property";
    if (types.includes(OWL + "NamedIndividual")) return "NamedIndividual";
    if (types.length) return "Other";
    return "Other";
}

function bestLabel(node: JsonLdNode): string | undefined {
    for (const pred of LABEL_PREDS) {
        const lits = arr(node[pred])
            .map(parseLiteral)
            .filter((x): x is LiteralValue => x !== null);
        if (!lits.length) continue;
        const en = lits.find((l) => l.language?.toLowerCase().startsWith("en"));
        return (en ?? lits[0]).value;
    }
    return undefined;
}

/** The term's primary human description (first of skos:definition / rdfs:comment
 *  / dct:description, preferring English), if any. */
function bestDescription(node: JsonLdNode): string | undefined {
    const lits = DESC_PREDS.flatMap((p) => arr(node[p]).map(parseLiteral)).filter(
        (x): x is LiteralValue => x !== null,
    );
    const chosen = preferEn(lits);
    return chosen.length ? chosen[0]!.value : undefined;
}

/** Flatten whitespace and clip to a short, single-line blurb for compact lists. */
function briefText(s: string, max = 160): string {
    const flat = s.replace(/\s+/g, " ").trim();
    if (flat.length <= max) return flat;
    return flat.slice(0, max - 1).replace(/\s+\S*$/, "").trimEnd() + "…";
}

// ---- main entry -----------------------------------------------------------
export function parseOntology(doc: unknown): OntologyModel {
    const raw = doc as { "@graph"?: JsonLdNode[] } | JsonLdNode[];
    const nodes: JsonLdNode[] = Array.isArray(raw) ? raw : raw["@graph"] ?? [];

    const nodeMap: Record<string, JsonLdNode> = {};
    const kindMap: Record<string, TermKind> = {};
    const labelMap: Record<string, string> = {};
    const anchorMap: Record<string, string> = {};
    const usedAnchors = new Set<string>();

    for (const n of nodes) {
        const id = n["@id"];
        if (!id) continue;
        nodeMap[id] = n;
        const kind = primaryKind(n["@type"] ?? []);
        kindMap[id] = kind;
        labelMap[id] = bestLabel(n) ?? toCurie(id);
        if (id.startsWith("_:") || kind === "Ontology") continue;
        let base = slugify(toCurie(id)) || "term";
        let anchor = base;
        let i = 2;
        while (usedAnchors.has(anchor)) anchor = `${base}-${i++}`;
        usedAnchors.add(anchor);
        anchorMap[id] = anchor;
    }

    // Reverse index: class IRI -> IRIs of properties declaring it as their
    // `rdfs:domain`, so a class card can list the attributes that apply to it.
    const domainOf: Record<string, string[]> = {};
    for (const n of nodes) {
        const id = n["@id"];
        if (!id || id.startsWith("_:")) continue;
        const domains = collectIris(arr(n[RDFS + "domain"]), nodeMap);
        for (const cls of domains) (domainOf[cls] ??= []).push(id);
    }

    const toRef = (iri: string): TermRef => {
        const kind = kindMap[iri];
        const internal = !iri.startsWith("_:") && !!anchorMap[iri];
        return {
            iri,
            label: labelMap[iri] || toCurie(iri),
            curie: toCurie(iri),
            kind,
            internal,
            anchor: internal ? anchorMap[iri] : undefined,
        };
    };

    let header: OntologyHeader | undefined;
    const byKind = new Map<TermKind, Term[]>();
    const collator = new Intl.Collator("en", { sensitivity: "base" });

    // Resolve the properties applying to a class (its `rdfs:domain` back-links),
    // each with a brief description, de-duplicated and ordered like the term lists.
    const domainProps = (classIri: string): PropertyRef[] => {
        const seen = new Set<string>();
        return (domainOf[classIri] ?? [])
            .filter((p) => (seen.has(p) ? false : (seen.add(p), true)))
            .map((p): PropertyRef => {
                const desc = nodeMap[p] ? bestDescription(nodeMap[p]!) : undefined;
                return { ref: toRef(p), description: desc ? briefText(desc) : undefined };
            })
            .sort(
                (a, b) =>
                    collator.compare(a.ref.label, b.ref.label) || collator.compare(a.ref.curie, b.ref.curie),
            );
    };

    for (const n of nodes) {
        const id = n["@id"];
        if (!id || id.startsWith("_:")) continue;
        const kind = kindMap[id];

        if (kind === "Ontology") {
            header = buildHeader(n, id, toRef);
            continue;
        }

        const properties = kind === "Class" ? domainProps(id) : [];
        const term = buildTerm(n, id, kind, anchorMap[id], nodeMap, toRef, properties);
        const bucket = byKind.get(kind) ?? [];
        bucket.push(term);
        byKind.set(kind, bucket);
    }

    const sections: OntologySection[] = [];
    let termCount = 0;
    for (const kind of SECTION_ORDER) {
        const terms = byKind.get(kind);
        if (!terms || !terms.length) continue;
        terms.sort((a, b) => collator.compare(a.label, b.label) || collator.compare(a.curie, b.curie));
        sections.push({ kind, title: KIND_TITLES[kind], terms });
        termCount += terms.length;
    }

    return { header, sections, termCount };
}

function buildHeader(node: JsonLdNode, iri: string, toRef: (iri: string) => TermRef): OntologyHeader {
    const titleLit =
        arr(node[DCT + "title"])
            .map(parseLiteral)
            .find((x): x is LiteralValue => x !== null) ?? undefined;
    const title = titleLit?.value ?? bestLabel(node) ?? toCurie(iri);

    const descriptions = preferEn(
        [...DESC_PREDS.flatMap((p) => arr(node[p]).map(parseLiteral))].filter(
            (x): x is LiteralValue => x !== null,
        ),
    );

    const metadata: NamedValues[] = [];
    const links: NamedRefs[] = [];
    const shown = new Set([...LABEL_PREDS, ...DESC_PREDS, RDFS + "isDefinedBy"]);
    for (const [pred, rawVal] of Object.entries(node)) {
        if (pred.startsWith("@") || shown.has(pred)) continue;
        const vals = arr(rawVal);
        const lits = vals.map(parseLiteral).filter((x): x is LiteralValue => x !== null);
        const refs = vals.filter(isRef).map((v) => toRef(v["@id"]!));
        if (refs.length) links.push({ predicate: pred, label: predLabel(pred), refs });
        else if (lits.length) metadata.push({ predicate: pred, label: predLabel(pred), values: preferEn(lits) });
    }

    return { iri, curie: toCurie(iri), title, descriptions, metadata, links };
}

function buildTerm(
    node: JsonLdNode,
    iri: string,
    kind: TermKind,
    anchor: string,
    nodeMap: Record<string, JsonLdNode>,
    toRef: (iri: string) => TermRef,
    properties: PropertyRef[],
): Term {
    const label = bestLabel(node) ?? toCurie(iri);
    const descriptions: LiteralValue[] = [];
    const notes: NamedValues[] = [];
    const annotations: NamedValues[] = [];
    const relations: NamedRefs[] = [];
    let deprecated = false;

    for (const [pred, rawVal] of Object.entries(node)) {
        if (pred.startsWith("@") || LABEL_PREDS.includes(pred)) continue;
        if (pred === OWL + "deprecated") {
            const lit = arr(rawVal).map(parseLiteral)[0];
            deprecated = String(lit?.value).toLowerCase() === "true";
            continue;
        }
        if (SKIP_PREDS.has(pred)) continue;

        const vals = arr(rawVal);
        const lits = vals.map(parseLiteral).filter((x): x is LiteralValue => x !== null);

        if (DESC_PREDS.includes(pred)) {
            descriptions.push(...lits);
            continue;
        }
        if (NOTE_PREDS.includes(pred)) {
            if (lits.length) notes.push({ predicate: pred, label: predLabel(pred), values: preferEn(lits) });
            continue;
        }
        const iris = collectIris(vals, nodeMap);
        if (iris.length) {
            const seen = new Set<string>();
            const refs = iris.filter((x) => (seen.has(x) ? false : (seen.add(x), true))).map(toRef);
            relations.push({ predicate: pred, label: predLabel(pred), refs });
        } else if (lits.length) {
            annotations.push({ predicate: pred, label: predLabel(pred), values: preferEn(lits) });
        }
    }

    relations.sort((a, b) => relOrder(a.predicate) - relOrder(b.predicate));
    const cleanDesc = preferEn(descriptions);
    const haystack = [
        label,
        toCurie(iri),
        iri,
        ...cleanDesc.map((d) => d.value),
    ]
        .join(" ")
        .toLowerCase();

    return {
        iri,
        anchor,
        curie: toCurie(iri),
        kind,
        types: node["@type"] ?? [],
        label,
        deprecated,
        haystack,
        descriptions: cleanDesc,
        notes,
        annotations,
        relations,
        properties,
    };
}

function relOrder(pred: string): number {
    const i = RELATION_ORDER.indexOf(pred);
    return i < 0 ? RELATION_ORDER.length : i;
}
