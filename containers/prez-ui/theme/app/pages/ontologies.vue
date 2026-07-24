<!--
  PAGE · /ontologies  (statically generated)

  A browseable view of the WIDOCO-published ontologies. The page shell is baked
  by `nuxt generate`; the data is fetched in the browser because the ontology
  serialisations are produced by a separate pipeline and mounted under /docs only
  at deploy time (they are not present during the SPA build):

    1. GET /docs/ontologies.json      — the static manifest that drives the selector
    2. GET /docs/<slug>/ontology.jsonld — the expanded JSON-LD for the chosen ontology

  The JSON-LD is turned into a view model by ~/utils/ontology and rendered by the
  atoms → molecules → organisms in ~/components/ontology.
-->
<script setup lang="ts">
import { parseOntology, type OntologyModel, type OntologyEntry } from "~/utils/ontology";
import OntologySelector from "~/components/ontology/organisms/OntologySelector.vue";
import OntologyBrowser from "~/components/ontology/organisms/OntologyBrowser.vue";

// Fetch a static file as text and JSON.parse it — robust regardless of the
// content-type nginx serves it with (.jsonld has no default MIME mapping).
async function fetchJson<T>(url: string): Promise<T> {
    const text = await $fetch<string>(url, { responseType: "text" });
    return JSON.parse(text) as T;
}

interface Manifest {
    generatedAt?: string;
    ontologies: OntologyEntry[];
}

// Site-absolute path where the WIDOCO pipeline output is served (see the
// docker-compose `widoco` + `prez-ui` volume mounts). Independent of the SPA's
// own base path.
const DOCS_BASE = "/docs";

const route = useRoute();
const router = useRouter();

const ontologies = ref<OntologyEntry[]>([]);
const selectedSlug = ref<string>("");
const model = ref<OntologyModel | null>(null);

const loadingManifest = ref(true);
const loadingModel = ref(false);
const error = ref<string | null>(null);

useHead({
    title: "Ontology Browser — EONA-X Vocabularies",
});

async function loadOntology(slug: string) {
    const entry = ontologies.value.find((o) => o.slug === slug);
    if (!entry) return;
    loadingModel.value = true;
    error.value = null;
    model.value = null;
    try {
        const doc = await fetchJson<unknown>(`${DOCS_BASE}/${entry.jsonld}`);
        model.value = parseOntology(doc);
    } catch (e) {
        error.value = `Could not load “${entry.title}”. The ontology document may not have been published yet.`;
        console.error(e);
    } finally {
        loadingModel.value = false;
    }
}

// Keep the selection reflected in the URL so a view can be deep-linked / shared.
watch(selectedSlug, (slug) => {
    if (!slug) return;
    if (route.query.ontology !== slug) router.replace({ query: { ...route.query, ontology: slug } });
    loadOntology(slug);
});

onMounted(async () => {
    try {
        const manifest = await fetchJson<Manifest>(`${DOCS_BASE}/ontologies.json`);
        ontologies.value = manifest.ontologies ?? [];
        if (!ontologies.value.length) {
            error.value = "No ontologies have been published yet.";
            return;
        }
        const requested = String(route.query.ontology ?? "");
        const initial = ontologies.value.find((o) => o.slug === requested)?.slug ?? ontologies.value[0]!.slug;
        // Assigning triggers the watcher, which loads the document.
        selectedSlug.value = initial;
    } catch (e) {
        error.value =
            "Could not load the ontology manifest (/docs/ontologies.json). Has the WIDOCO documentation been built?";
        console.error(e);
    } finally {
        loadingManifest.value = false;
    }
});
</script>

<template>
    <main class="container mx-auto max-w-5xl px-4 py-8">
        <div class="mb-6">
            <h1 class="text-3xl font-bold tracking-tight text-foreground">Ontology Browser</h1>
            <p class="mt-2 max-w-2xl text-sm leading-relaxed text-muted-foreground">
                Browse the classes, properties and individuals of the EONA-X vocabularies, read directly from the
                WIDOCO-generated JSON-LD. Pick an ontology to explore, or open its full reference documentation.
            </p>
        </div>

        <!-- Manifest loading -->
        <div v-if="loadingManifest" class="rounded-xl border border-border bg-card p-8 text-center text-sm text-muted-foreground">
            Loading ontologies…
        </div>

        <!-- Fatal error (no manifest / empty) with no data to show -->
        <div
            v-else-if="error && !ontologies.length"
            class="rounded-xl border border-destructive/40 bg-card p-6 text-sm text-foreground"
        >
            <p class="font-semibold text-destructive">Unable to load the ontologies</p>
            <p class="mt-1 text-muted-foreground">{{ error }}</p>
        </div>

        <template v-else>
            <OntologySelector
                v-model="selectedSlug"
                :ontologies="ontologies"
                :docs-base="DOCS_BASE"
                class="mb-6"
            />

            <div v-if="loadingModel" class="rounded-xl border border-border bg-card p-8 text-center text-sm text-muted-foreground">
                Loading ontology…
            </div>
            <div
                v-else-if="error"
                class="rounded-xl border border-destructive/40 bg-card p-6 text-sm text-foreground"
            >
                <p class="font-semibold text-destructive">Could not load this ontology</p>
                <p class="mt-1 text-muted-foreground">{{ error }}</p>
            </div>
            <OntologyBrowser v-else-if="model" :model="model" />
        </template>
    </main>
</template>
