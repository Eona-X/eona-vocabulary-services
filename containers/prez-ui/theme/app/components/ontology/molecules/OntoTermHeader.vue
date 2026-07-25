<!--
  MOLECULE · OntoTermHeader
  The heading block of a term card: display label, a kind badge, an optional
  deprecated badge, and the full IRI (copyable). Composes: OntoBadge, OntoIri.
-->
<script setup lang="ts">
import type { Term } from "~/utils/ontology";
import OntoBadge from "~/components/ontology/atoms/OntoBadge.vue";
import OntoIri from "~/components/ontology/atoms/OntoIri.vue";

defineProps<{
    term: Term;
}>();
</script>

<template>
    <div class="space-y-1">
        <div class="flex flex-wrap items-center gap-2">
            <h3 class="text-base font-semibold text-foreground" :class="{ 'line-through opacity-70': term.deprecated }">
                {{ term.label }}
            </h3>
            <OntoBadge :label="term.kind" :variant="term.kind" />
            <OntoBadge v-if="term.deprecated" label="deprecated" variant="deprecated" />
        </div>
        <OntoIri :iri="term.iri" :curie="term.curie" :href="term.iri" />
    </div>
</template>
