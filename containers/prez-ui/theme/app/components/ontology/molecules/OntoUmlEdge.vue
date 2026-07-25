<!--
  MOLECULE · OntoUmlEdge
  One relationship in the diagram SVG: a generalization (hollow-triangle head,
  pointing at the superclass) or a directed association (open arrow head with the
  property name as its label). Marker ids are defined once by OntoUmlDiagram.

  Interaction: an invisible wide "hit" path makes the thin line easy to hover;
  `state` drives highlight ("active") / de-emphasis ("dimmed").
-->
<script setup lang="ts">
import type { UmlEdge } from "~/utils/uml";

const props = withDefaults(
    defineProps<{
        edge: UmlEdge;
        state?: "normal" | "active" | "dimmed";
    }>(),
    { state: "normal" },
);

const emit = defineEmits<{ enter: []; leave: [] }>();

// Rough label box so the association name stays legible over crossing lines.
const labelW = computed(() => (props.edge.label ? props.edge.label.length * 6.3 + 8 : 0));

const markerEnd = computed(() => {
    const base = props.edge.kind === "generalization" ? "onto-uml-inherit" : "onto-uml-arrow";
    return `url(#${base}${props.state === "active" ? "-active" : ""})`;
});
</script>

<template>
    <g
        v-if="edge.d"
        class="onto-uml-edge"
        :class="`is-${state}`"
        @mouseenter="emit('enter')"
        @mouseleave="emit('leave')"
    >
        <!-- transparent hit area widens the hover target -->
        <path :d="edge.d" fill="none" stroke="transparent" stroke-width="14" pointer-events="stroke" />
        <path
            :d="edge.d"
            fill="none"
            class="edge-line"
            stroke-width="1.25"
            :marker-end="markerEnd"
        />
        <template v-if="edge.label">
            <rect
                :x="edge.labelX - labelW / 2"
                :y="edge.labelY - 8"
                :width="labelW"
                height="16"
                rx="3"
                class="fill-background"
                opacity="0.9"
                pointer-events="none"
            />
            <text
                :x="edge.labelX"
                :y="edge.labelY + 4"
                text-anchor="middle"
                class="edge-label"
                font-size="11"
                pointer-events="none"
            >{{ edge.label }}</text>
        </template>
    </g>
</template>

<style scoped>
.onto-uml-edge .edge-line {
    stroke: var(--color-muted-foreground);
    transition: stroke 0.1s ease, stroke-width 0.1s ease;
}
.onto-uml-edge .edge-label {
    fill: var(--color-muted-foreground);
}
.onto-uml-edge:hover .edge-line,
.onto-uml-edge.is-active .edge-line {
    stroke: var(--color-accent);
    stroke-width: 2;
}
.onto-uml-edge:hover .edge-label,
.onto-uml-edge.is-active .edge-label {
    fill: var(--color-accent);
}
.onto-uml-edge.is-dimmed {
    opacity: 0.22;
}
</style>
