<!--
  MOLECULE · OntoAnnotation
  A labelled row of literal values (definition, note, metadata, …). Each value
  keeps its language / datatype tag rendered with the OntoBadge atom and
  preserves multi-line whitespace. Composes: OntoBadge.
-->
<script setup lang="ts">
import type { LiteralValue } from "~/utils/ontology";
import OntoBadge from "~/components/ontology/atoms/OntoBadge.vue";

const props = defineProps<{
    label: string;
    values: LiteralValue[];
}>();

interface Row {
    value: string;
    tag?: { text: string; variant: "lang" | "datatype" };
}

function shortDatatype(dt: string): string {
    const i = Math.max(dt.lastIndexOf("#"), dt.lastIndexOf("/"));
    return i >= 0 ? dt.slice(i + 1) : dt;
}

// Precompute chip text in script so the template never needs a non-null
// assertion (which vue-tsc rejects inside template expressions).
const rows = computed<Row[]>(() =>
    props.values.map((v) => {
        if (v.language) return { value: v.value, tag: { text: v.language, variant: "lang" } };
        if (v.datatype) return { value: v.value, tag: { text: shortDatatype(v.datatype), variant: "datatype" } };
        return { value: v.value };
    }),
);
</script>

<template>
    <div class="grid grid-cols-1 gap-1 sm:grid-cols-[10rem_1fr] sm:gap-4">
        <dt class="text-sm font-semibold text-muted-foreground">{{ label }}</dt>
        <dd class="space-y-1.5">
            <div v-for="(row, i) in rows" :key="i" class="text-sm leading-relaxed text-foreground">
                <span class="whitespace-pre-line">{{ row.value }}</span>
                <OntoBadge
                    v-if="row.tag"
                    :label="row.tag.text"
                    :variant="row.tag.variant"
                    class="ml-1.5 align-middle"
                />
            </div>
        </dd>
    </div>
</template>
