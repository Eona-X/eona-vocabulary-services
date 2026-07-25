<!--
  ORGANISM · OntologyBrowser
  Renders a parsed OntologyModel: the ontology header (title, descriptions,
  metadata + links), a live text filter, a table of contents with per-section
  counts, and one collapsible OntoSection per entity kind.

  Owns each section's open/closed state so that (a) a text filter force-expands
  every section with matches, and (b) navigating to a term anchor (an in-page
  cross-reference) auto-expands the section that contains it before scrolling.
  Composes: OntoSection, OntoAnnotation, OntoTermRef, OntoBadge.
-->
<script setup lang="ts">
import type { OntologyModel, OntologySection } from "~/utils/ontology";
import OntoSection from "~/components/ontology/organisms/OntoSection.vue";
import OntoUmlDiagram from "~/components/ontology/organisms/OntoUmlDiagram.vue";
import OntoAnnotation from "~/components/ontology/molecules/OntoAnnotation.vue";
import OntoTermRef from "~/components/ontology/molecules/OntoTermRef.vue";
import OntoBadge from "~/components/ontology/atoms/OntoBadge.vue";

const props = defineProps<{
    model: OntologyModel;
}>();

// Expand modestly-sized sections by default; keep very large ones collapsed.
const DEFAULT_OPEN_MAX = 40;

const query = ref("");
const normalized = computed(() => query.value.trim().toLowerCase());
const filtering = computed(() => normalized.value.length > 0);

// Per-kind open state, re-seeded whenever a different ontology is loaded.
const openMap = reactive<Record<string, boolean>>({});

// anchor id -> section kind, so a hash target can open the right section.
const anchorKind = computed<Record<string, string>>(() => {
    const map: Record<string, string> = {};
    for (const s of props.model.sections) for (const t of s.terms) map[t.anchor] = s.kind;
    return map;
});

function openHashTarget() {
    if (!import.meta.client) return;
    const hash = decodeURIComponent(window.location.hash.replace(/^#/, ""));
    if (!hash) return;
    const kind = anchorKind.value[hash];
    if (!kind) return; // section anchors / unknown ids: let the browser handle it
    openMap[kind] = true;
    nextTick(() => document.getElementById(hash)?.scrollIntoView({ behavior: "smooth", block: "start" }));
}

watch(
    () => props.model,
    (m) => {
        for (const k of Object.keys(openMap)) delete openMap[k];
        for (const s of m.sections) openMap[s.kind] = s.terms.length <= DEFAULT_OPEN_MAX;
        query.value = "";
        nextTick(openHashTarget);
    },
    { immediate: true },
);

onMounted(() => window.addEventListener("hashchange", openHashTarget));
onBeforeUnmount(() => window.removeEventListener("hashchange", openHashTarget));

// Sections narrowed to the terms matching the current filter (empty sections dropped).
const visibleSections = computed<OntologySection[]>(() => {
    if (!filtering.value) return props.model.sections;
    const q = normalized.value;
    return props.model.sections
        .map((s) => ({ ...s, terms: s.terms.filter((t) => t.haystack.includes(q)) }))
        .filter((s) => s.terms.length > 0);
});

const matchCount = computed(() => visibleSections.value.reduce((n, s) => n + s.terms.length, 0));

// While filtering, force every visible section open; otherwise use openMap.
const isOpen = (kind: string) => filtering.value || openMap[kind] === true;
</script>

<template>
    <div class="space-y-6">
        <!-- Ontology header -->
        <header v-if="model.header" class="rounded-xl border border-border bg-card p-5 shadow-sm sm:p-6">
            <div class="flex flex-wrap items-center gap-2">
                <h1 class="text-2xl font-bold tracking-tight text-foreground">{{ model.header.title }}</h1>
                <OntoBadge label="Ontology" variant="Ontology" />
            </div>
            <a
                :href="model.header.iri"
                target="_blank"
                rel="noopener noreferrer"
                class="mt-1 inline-block break-all font-mono text-xs text-link hover:text-link-foreground"
            >{{ model.header.iri }}</a>

            <div v-if="model.header.descriptions.length" class="mt-4 space-y-2 text-sm leading-relaxed text-foreground/90">
                <p v-for="(d, i) in model.header.descriptions" :key="i" class="whitespace-pre-line">{{ d.value }}</p>
            </div>

            <dl
                v-if="model.header.metadata.length || model.header.links.length"
                class="mt-4 space-y-2 border-t border-border pt-4"
            >
                <OntoAnnotation
                    v-for="m in model.header.metadata"
                    :key="m.predicate"
                    :label="m.label"
                    :values="m.values"
                />
                <div
                    v-for="l in model.header.links"
                    :key="l.predicate"
                    class="grid grid-cols-1 gap-1 sm:grid-cols-[10rem_1fr] sm:gap-4"
                >
                    <dt class="text-sm font-semibold text-muted-foreground">{{ l.label }}</dt>
                    <dd class="flex flex-wrap items-center gap-1.5">
                        <OntoTermRef v-for="ref in l.refs" :key="ref.iri" :reference="ref" />
                    </dd>
                </div>
            </dl>
        </header>

        <!-- UML class diagram (between the ontology description and the filter) -->
        <OntoUmlDiagram :model="model" />

        <!-- Filter + table of contents -->
        <div class="rounded-xl border border-border bg-card p-4 shadow-sm sm:p-5">
            <div class="relative">
                <svg
                    class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
                    width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                    stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"
                >
                    <circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" />
                </svg>
                <input
                    v-model="query"
                    type="search"
                    placeholder="Filter terms by name, IRI or description…"
                    class="w-full rounded-lg border border-input bg-background py-2 pl-9 pr-3 text-sm text-foreground placeholder:text-muted-foreground/70 focus:border-ring focus:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    aria-label="Filter terms"
                >
            </div>

            <nav class="mt-3 flex flex-wrap gap-2">
                <a
                    v-for="s in visibleSections"
                    :key="s.kind"
                    :href="`#section-${s.kind}`"
                    class="inline-flex items-center gap-1.5 rounded-full border border-border px-3 py-1 text-xs font-medium text-muted-foreground hover:border-accent hover:text-accent"
                >
                    {{ s.title }}
                    <span class="rounded-full bg-muted px-1.5 text-[0.7rem]">{{ s.terms.length }}</span>
                </a>
            </nav>

            <p class="mt-3 text-xs text-muted-foreground">
                <template v-if="filtering">{{ matchCount }} of {{ model.termCount }} terms match “{{ query.trim() }}”</template>
                <template v-else>{{ model.termCount }} terms across {{ model.sections.length }} categories</template>
            </p>
        </div>

        <!-- Sections -->
        <div v-if="visibleSections.length" class="space-y-6">
            <OntoSection
                v-for="s in visibleSections"
                :key="s.kind"
                :id="`section-${s.kind}`"
                :title="s.title"
                :terms="s.terms"
                :open="isOpen(s.kind)"
                @update:open="openMap[s.kind] = $event"
            />
        </div>
        <p v-else class="rounded-xl border border-dashed border-border bg-card/50 p-8 text-center text-sm text-muted-foreground">
            No terms match “{{ query.trim() }}”.
        </p>
    </div>
</template>
