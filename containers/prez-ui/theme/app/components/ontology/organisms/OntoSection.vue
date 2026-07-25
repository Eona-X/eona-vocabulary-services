<!--
  ORGANISM · OntoSection
  A titled, collapsible group of term cards (one per entity kind). Open state is
  *controlled* by the parent browser so it can auto-expand the section that owns
  a linked term anchor. The card list is only mounted while open, keeping large
  sections (e.g. the ~150 ODRL individuals) cheap until expanded.
  Composes: OntoTermCard.
-->
<script setup lang="ts">
import type { Term } from "~/utils/ontology";
import OntoTermCard from "~/components/ontology/organisms/OntoTermCard.vue";

defineProps<{
    id: string;
    title: string;
    terms: Term[];
    open: boolean;
}>();

const emit = defineEmits<{ "update:open": [value: boolean] }>();
</script>

<template>
    <section :id="id" class="scroll-mt-20">
        <button
            type="button"
            class="flex w-full items-center justify-between gap-3 rounded-lg border border-border bg-secondary/40 px-4 py-3 text-left hover:border-accent focus:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            :aria-expanded="open"
            @click="emit('update:open', !open)"
        >
            <span class="flex items-center gap-2">
                <svg
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    class="text-muted-foreground transition-transform"
                    :class="open ? 'rotate-90' : ''"
                    aria-hidden="true"
                >
                    <path d="m9 18 6-6-6-6" />
                </svg>
                <h2 class="text-lg font-semibold text-foreground">{{ title }}</h2>
            </span>
            <span class="rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground">
                {{ terms.length }}
            </span>
        </button>

        <div v-if="open" class="mt-3 grid grid-cols-1 gap-3">
            <OntoTermCard v-for="term in terms" :key="term.iri" :term="term" />
        </div>
    </section>
</template>
