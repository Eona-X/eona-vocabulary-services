<!--
  ORGANISM · OntoUmlDiagram
  A UML class diagram of the ontology, rendered as inline SVG. Classes become
  boxes (name + attributes), rdfs:subClassOf becomes generalizations and object
  properties become directed associations (see ~/utils/uml). Collapsible, and
  horizontally scrollable so large ontologies stay usable. Renders nothing when
  the ontology has no classes.
  Composes: OntoUmlClass, OntoUmlEdge.
-->
<script setup lang="ts">
import type { OntologyModel } from "~/utils/ontology";
import { buildUmlDiagram } from "~/utils/uml";
import OntoUmlClass from "~/components/ontology/molecules/OntoUmlClass.vue";
import OntoUmlEdge from "~/components/ontology/molecules/OntoUmlEdge.vue";
import OntoUmlCard from "~/components/ontology/molecules/OntoUmlCard.vue";

const props = defineProps<{
    model: OntologyModel;
}>();

const diagram = computed(() => buildUmlDiagram(props.model));
const hasDiagram = computed(() => diagram.value.nodes.length > 0);
const open = ref(true);

// Distinct prefix -> pastel, for the colour legend (only useful with >1 prefix).
const prefixLegend = computed(() => {
    const seen = new Map<string, string>();
    for (const n of diagram.value.nodes) if (!seen.has(n.prefix)) seen.set(n.prefix, n.color);
    return [...seen.entries()]
        .map(([prefix, color]) => ({ prefix, color }))
        .sort((a, b) => a.prefix.localeCompare(b.prefix));
});

// ---- interaction ----------------------------------------------------------
// `selected` is the class whose highlight is toggled on click; `hoverEdge` is the
// index of the link currently hovered. Both reset when a new ontology loads.
const selected = ref<string | null>(null);
const hoverEdge = ref<number | null>(null);
watch(diagram, () => {
    selected.value = null;
    hoverEdge.value = null;
});

// Undirected neighbours, for "class + its links" highlighting.
const neighbours = computed(() => {
    const map = new Map<string, Set<string>>();
    const link = (a: string, b: string) => {
        let s = map.get(a);
        if (!s) map.set(a, (s = new Set()));
        s.add(b);
    };
    for (const e of diagram.value.edges) {
        if (e.source === e.target) continue;
        link(e.source, e.target);
        link(e.target, e.source);
    }
    return map;
});

type NodeState = "normal" | "active" | "related" | "dimmed";
function nodeState(iri: string): NodeState {
    const sel = selected.value;
    if (!sel) return "normal";
    if (sel === iri) return "active";
    return neighbours.value.get(sel)?.has(iri) ? "related" : "dimmed";
}

type EdgeState = "normal" | "active" | "dimmed";
function edgeState(edge: { source: string; target: string }, index: number): EdgeState {
    if (hoverEdge.value === index) return "active";
    const sel = selected.value;
    if (!sel) return "normal";
    return edge.source === sel || edge.target === sel ? "active" : "dimmed";
}

function toggle(iri: string) {
    selected.value = selected.value === iri ? null : iri;
}

// The highlighted class and where to float its info card (beside the box, flipped
// to the other side / clamped so it stays within the canvas).
const CARD_W = 256; // matches OntoUmlCard's w-64
const CARD_MAXH = 304; // matches its max-h
const selectedNode = computed(() => diagram.value.nodes.find((n) => n.iri === selected.value) ?? null);
const tooltipPos = computed(() => {
    const n = selectedNode.value;
    if (!n) return null;
    const flipLeft = n.x + n.w + 12 + CARD_W > diagram.value.width;
    const left = flipLeft ? Math.max(4, n.x - CARD_W - 12) : n.x + n.w + 12;
    const top = Math.max(4, Math.min(n.y, diagram.value.height - CARD_MAXH));
    return { left: `${left}px`, top: `${top}px` };
});
</script>

<template>
    <section
        v-if="hasDiagram"
        class="rounded-xl border border-border bg-card p-4 shadow-sm sm:p-5"
        aria-label="Class diagram"
    >
        <button
            type="button"
            class="flex w-full items-center justify-between gap-3 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            :aria-expanded="open"
            @click="open = !open"
        >
            <span class="flex items-center gap-2">
                <svg
                    width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                    stroke-width="2" stroke-linecap="round" stroke-linejoin="round"
                    class="text-muted-foreground transition-transform" :class="open ? 'rotate-90' : ''"
                    aria-hidden="true"
                >
                    <path d="m9 18 6-6-6-6" />
                </svg>
                <h2 class="text-lg font-semibold text-foreground">Class diagram</h2>
            </span>
            <span class="rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground">
                {{ diagram.nodes.length }} classes
            </span>
        </button>

        <div v-if="open" class="mt-3">
            <!-- Legend -->
            <div class="mb-3 flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-muted-foreground">
                <span class="inline-flex items-center gap-1.5">
                    <svg width="34" height="10" aria-hidden="true">
                        <line x1="0" y1="5" x2="26" y2="5" class="stroke-muted-foreground" stroke-width="1.25" />
                        <path d="M26,1 L33,5 L26,9 Z" class="fill-card stroke-muted-foreground" stroke-width="1.25" />
                    </svg>
                    subclass of
                </span>
                <span class="inline-flex items-center gap-1.5">
                    <svg width="34" height="10" aria-hidden="true">
                        <line x1="0" y1="5" x2="28" y2="5" class="stroke-muted-foreground" stroke-width="1.25" />
                        <path d="M27,1 L33,5 L27,9" fill="none" class="stroke-muted-foreground" stroke-width="1.25" />
                    </svg>
                    association (object property)
                </span>
                <span>attributes listed inside each class</span>
                <span class="text-muted-foreground/70">·  hover a link to highlight it, click a class to highlight its links</span>
            </div>

            <!-- Prefix colour legend -->
            <div
                v-if="prefixLegend.length > 1"
                class="mb-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground"
            >
                <span class="font-medium">Prefixes:</span>
                <span v-for="p in prefixLegend" :key="p.prefix" class="inline-flex items-center gap-1.5">
                    <span
                        class="inline-block h-3 w-3 rounded-sm ring-1 ring-black/20"
                        :style="{ backgroundColor: p.color }"
                        aria-hidden="true"
                    />
                    {{ p.prefix || "(no prefix)" }}
                </span>
            </div>

            <div class="overflow-x-auto rounded-lg border border-border bg-background p-2">
              <div class="relative" :style="{ width: `${diagram.width}px`, height: `${diagram.height}px` }">
                <svg
                    :viewBox="`0 0 ${diagram.width} ${diagram.height}`"
                    :width="diagram.width"
                    :height="diagram.height"
                    class="max-w-none"
                    role="img"
                    aria-label="UML class diagram of the ontology"
                >
                    <defs>
                        <!-- generalization: hollow triangle pointing at the superclass -->
                        <marker
                            id="onto-uml-inherit" markerWidth="16" markerHeight="16"
                            refX="14" refY="8" orient="auto" markerUnits="userSpaceOnUse"
                        >
                            <path d="M1,1 L15,8 L1,15 Z" class="fill-background stroke-muted-foreground" stroke-width="1.25" />
                        </marker>
                        <marker
                            id="onto-uml-inherit-active" markerWidth="16" markerHeight="16"
                            refX="14" refY="8" orient="auto" markerUnits="userSpaceOnUse"
                        >
                            <path d="M1,1 L15,8 L1,15 Z" class="fill-background stroke-accent" stroke-width="1.5" />
                        </marker>
                        <!-- association: open arrow head at the range class -->
                        <marker
                            id="onto-uml-arrow" markerWidth="13" markerHeight="13"
                            refX="10" refY="6" orient="auto" markerUnits="userSpaceOnUse"
                        >
                            <path d="M1,1 L11,6 L1,11" fill="none" class="stroke-muted-foreground" stroke-width="1.5" />
                        </marker>
                        <marker
                            id="onto-uml-arrow-active" markerWidth="13" markerHeight="13"
                            refX="10" refY="6" orient="auto" markerUnits="userSpaceOnUse"
                        >
                            <path d="M1,1 L11,6 L1,11" fill="none" class="stroke-accent" stroke-width="2" />
                        </marker>
                    </defs>

                    <!-- click empty space to clear the selection -->
                    <rect
                        x="0" y="0" :width="diagram.width" :height="diagram.height"
                        fill="transparent" pointer-events="all" @click="selected = null"
                    />

                    <!-- edges under the boxes -->
                    <OntoUmlEdge
                        v-for="(edge, i) in diagram.edges"
                        :key="`e${i}`"
                        :edge="edge"
                        :state="edgeState(edge, i)"
                        @enter="hoverEdge = i"
                        @leave="hoverEdge = hoverEdge === i ? null : hoverEdge"
                    />
                    <OntoUmlClass
                        v-for="node in diagram.nodes"
                        :key="node.iri"
                        :node="node"
                        :state="nodeState(node.iri)"
                        @toggle="toggle(node.iri)"
                    />
                </svg>

                <!-- info card shown while a class is highlighted -->
                <div
                    v-if="selectedNode && tooltipPos"
                    class="pointer-events-none absolute z-10"
                    :style="tooltipPos"
                >
                    <OntoUmlCard :node="selectedNode!" class="pointer-events-auto" />
                </div>
              </div>
            </div>
        </div>
    </section>
</template>
