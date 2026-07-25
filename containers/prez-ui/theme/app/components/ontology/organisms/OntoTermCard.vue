<!--
  ORGANISM · OntoTermCard
  A complete, anchorable entry for a single ontology term: header, descriptions,
  typed relationships (as reference chips), notes and remaining annotations.
  Composes: OntoTermHeader, OntoAnnotation, OntoTermRef.
-->
<script setup lang="ts">
import type { Term } from "~/utils/ontology";
import OntoTermHeader from "~/components/ontology/molecules/OntoTermHeader.vue";
import OntoAnnotation from "~/components/ontology/molecules/OntoAnnotation.vue";
import OntoTermRef from "~/components/ontology/molecules/OntoTermRef.vue";

defineProps<{
    term: Term;
}>();
</script>

<template>
    <article
        :id="term.anchor"
        class="scroll-mt-24 rounded-lg border border-border bg-card p-4 shadow-sm sm:p-5"
    >
        <OntoTermHeader :term="term" />

        <div
            v-if="term.descriptions.length"
            class="mt-3 space-y-2 text-sm leading-relaxed text-foreground/90"
        >
            <p v-for="(d, i) in term.descriptions" :key="i" class="whitespace-pre-line">{{ d.value }}</p>
        </div>

        <dl v-if="term.relations.length" class="mt-3 space-y-2">
            <div
                v-for="rel in term.relations"
                :key="rel.predicate"
                class="grid grid-cols-1 gap-1 sm:grid-cols-[10rem_1fr] sm:gap-4"
            >
                <dt class="text-sm font-semibold text-muted-foreground">{{ rel.label }}</dt>
                <dd class="flex flex-wrap items-center gap-1.5">
                    <OntoTermRef v-for="ref in rel.refs" :key="ref.iri" :reference="ref" />
                </dd>
            </div>
        </dl>

        <dl v-if="term.properties.length" class="mt-3 space-y-2">
            <div class="grid grid-cols-1 gap-1 sm:grid-cols-[10rem_1fr] sm:gap-4">
                <dt class="text-sm font-semibold text-muted-foreground">Properties</dt>
                <dd>
                    <ul class="space-y-1.5">
                        <li
                            v-for="p in term.properties"
                            :key="p.ref.iri"
                            class="flex flex-col gap-x-2 gap-y-0.5 sm:flex-row sm:items-baseline"
                        >
                            <OntoTermRef :reference="p.ref" class="shrink-0" />
                            <span v-if="p.description" class="text-sm leading-relaxed text-muted-foreground">
                                {{ p.description }}
                            </span>
                        </li>
                    </ul>
                </dd>
            </div>
        </dl>

        <dl v-if="term.notes.length" class="mt-3 space-y-2">
            <OntoAnnotation
                v-for="note in term.notes"
                :key="note.predicate"
                :label="note.label"
                :values="note.values"
            />
        </dl>

        <dl v-if="term.annotations.length" class="mt-3 space-y-2">
            <OntoAnnotation
                v-for="anno in term.annotations"
                :key="anno.predicate"
                :label="anno.label"
                :values="anno.values"
            />
        </dl>
    </article>
</template>
