<!--
  ATOM · OntoIri
  Renders an IRI as a compact, monospaced CURIE with the full IRI on hover and a
  click-to-copy affordance. Optionally links out to the IRI itself. Leaf atom —
  no dependencies on other components.
-->
<script setup lang="ts">
const props = withDefaults(
    defineProps<{
        iri: string;
        curie?: string;
        /** when set, the CURIE becomes an external link to this href */
        href?: string;
        copyable?: boolean;
    }>(),
    { copyable: true },
);

const copied = ref(false);
const display = computed(() => props.curie || props.iri);

async function copy() {
    try {
        await navigator.clipboard.writeText(props.iri);
        copied.value = true;
        setTimeout(() => (copied.value = false), 1200);
    } catch {
        /* clipboard unavailable — no-op */
    }
}
</script>

<template>
    <span class="inline-flex items-center gap-1 align-middle">
        <a
            v-if="href"
            :href="href"
            target="_blank"
            rel="noopener noreferrer"
            :title="iri"
            class="font-mono text-xs break-all text-link hover:text-link-foreground"
        >{{ display }}</a>
        <code v-else :title="iri" class="font-mono text-xs break-all text-muted-foreground">{{ display }}</code>

        <button
            v-if="copyable"
            type="button"
            class="shrink-0 rounded p-0.5 text-muted-foreground/70 hover:text-foreground focus:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            :aria-label="copied ? 'Copied' : 'Copy IRI'"
            :title="copied ? 'Copied' : 'Copy IRI'"
            @click.prevent="copy"
        >
            <svg v-if="!copied" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <rect x="9" y="9" width="13" height="13" rx="2" />
                <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
            </svg>
            <svg v-else width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M20 6 9 17l-5-5" />
            </svg>
        </button>
    </span>
</template>
