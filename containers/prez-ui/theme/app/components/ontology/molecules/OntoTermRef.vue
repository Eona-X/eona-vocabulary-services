<!--
  MOLECULE · OntoTermRef
  A single reference to another resource. When it points at a term defined on
  this page it becomes an in-page anchor link carrying a kind badge; otherwise it
  renders the external IRI (linking out). Composes: OntoBadge, OntoIri.
-->
<script setup lang="ts">
import type { TermRef } from "~/utils/ontology";
import OntoBadge from "~/components/ontology/atoms/OntoBadge.vue";
import OntoIri from "~/components/ontology/atoms/OntoIri.vue";

defineProps<{
    reference: TermRef;
}>();
</script>

<template>
    <span class="inline-flex items-center gap-1">
        <a
            v-if="reference.internal"
            :href="`#${reference.anchor}`"
            class="inline-flex items-center gap-1 rounded-md border border-border bg-muted px-1.5 py-0.5 text-xs font-medium text-foreground no-underline hover:border-accent hover:text-accent"
        >
            <span>{{ reference.label }}</span>
            <OntoBadge v-if="reference.kind" :label="reference.kind" :variant="reference.kind" />
        </a>
        <OntoIri
            v-else
            :iri="reference.iri"
            :curie="reference.label"
            :href="reference.iri"
            :copyable="false"
        />
    </span>
</template>
