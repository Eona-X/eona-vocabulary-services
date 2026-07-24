<!--
  ORGANISM · OntologySelector
  The ontology picker, driven entirely by the static manifest JSON
  (/docs/ontologies.json). A styled native <select> (no runtime UI deps, works in
  the statically generated SPA), plus the selected entry's description and a link
  to its full WIDOCO HTML documentation.
-->
<script setup lang="ts">
import type { OntologyEntry } from "~/utils/ontology";

const props = defineProps<{
    ontologies: OntologyEntry[];
    modelValue: string;
    docsBase: string;
}>();

const emit = defineEmits<{ "update:modelValue": [value: string] }>();

const selected = computed(() => props.ontologies.find((o) => o.slug === props.modelValue));

function onChange(e: Event) {
    emit("update:modelValue", (e.target as HTMLSelectElement).value);
}
</script>

<template>
    <div class="rounded-xl border border-border bg-card p-4 shadow-sm sm:p-5">
        <label for="ontology-select" class="mb-1.5 block text-sm font-semibold text-muted-foreground">
            Ontology
        </label>
        <div class="flex flex-col gap-3 sm:flex-row sm:items-center">
            <div class="relative sm:max-w-md sm:flex-1">
                <select
                    id="ontology-select"
                    :value="modelValue"
                    class="w-full appearance-none rounded-lg border border-input bg-background px-3 py-2 pr-9 text-sm text-foreground focus:border-ring focus:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    @change="onChange"
                >
                    <option v-for="o in ontologies" :key="o.slug" :value="o.slug">
                        {{ o.title }}
                    </option>
                </select>
                <svg
                    class="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground"
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    aria-hidden="true"
                >
                    <path d="m6 9 6 6 6-6" />
                </svg>
            </div>
            <a
                v-if="selected?.html"
                :href="`${docsBase}/${selected?.html}`"
                class="inline-flex items-center gap-1.5 self-start rounded-lg border border-border px-3 py-2 text-sm font-medium text-link hover:border-accent hover:text-accent sm:self-auto"
            >
                Full WIDOCO documentation
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                    <path d="M7 17 17 7" /><path d="M7 7h10v10" />
                </svg>
            </a>
        </div>
        <p v-if="selected?.description" class="mt-3 text-sm leading-relaxed text-muted-foreground">
            {{ selected?.description }}
        </p>
    </div>
</template>
