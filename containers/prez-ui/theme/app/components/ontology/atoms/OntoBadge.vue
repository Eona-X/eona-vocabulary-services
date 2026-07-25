<!--
  ATOM · OntoBadge
  A small outline pill used to tag an entity kind (Class, Object Property, …),
  a language, a datatype, or a deprecated flag. Colour comes from the theme's
  chart tokens so it stays consistent in light and dark. Purely presentational —
  no dependencies on other components.
-->
<script setup lang="ts">
import type { TermKind } from "~/utils/ontology";

type Variant = TermKind | "lang" | "datatype" | "deprecated" | "default";

const props = withDefaults(
    defineProps<{
        label: string;
        variant?: Variant;
        title?: string;
    }>(),
    { variant: "default" },
);

// Static (non-interpolated) class strings so Tailwind can detect them.
const VARIANT_CLASS: Record<Variant, string> = {
    Class: "text-chart-1 border-chart-1",
    ObjectProperty: "text-chart-4 border-chart-4",
    DatatypeProperty: "text-chart-5 border-chart-5",
    AnnotationProperty: "text-chart-3 border-chart-3",
    Property: "text-chart-4 border-chart-4",
    NamedIndividual: "text-chart-2 border-chart-2",
    Ontology: "text-accent border-accent",
    Other: "text-muted-foreground border-border",
    lang: "text-muted-foreground border-border",
    datatype: "text-muted-foreground border-border",
    deprecated: "text-destructive border-destructive",
    default: "text-muted-foreground border-border",
};

const cls = computed(() => VARIANT_CLASS[props.variant] ?? VARIANT_CLASS.default);
</script>

<template>
    <span
        class="inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-xs font-medium leading-none whitespace-nowrap"
        :class="cls"
        :title="title"
    >
        <slot>{{ label }}</slot>
    </span>
</template>
