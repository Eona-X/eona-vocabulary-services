<!--
  MOLECULE · OntoUmlCard
  The floating info card shown while a class is highlighted in the diagram: its
  name, IRI, description and full attribute list — the same information the term
  card shows, condensed. Plain HTML overlay (not SVG), positioned by the parent.
-->
<script setup lang="ts">
import type { UmlClassNode } from "~/utils/uml";

defineProps<{
    node: UmlClassNode;
}>();
</script>

<template>
    <div
        class="w-64 max-h-[19rem] overflow-y-auto rounded-lg border border-border bg-popover p-3 text-left shadow-xl"
        role="tooltip"
    >
        <div class="flex items-center gap-2">
            <span
                class="inline-block h-3 w-3 shrink-0 rounded-sm ring-1 ring-black/20"
                :style="{ backgroundColor: node.color }"
                aria-hidden="true"
            />
            <h4 class="text-sm font-semibold text-foreground">{{ node.label }}</h4>
        </div>
        <p class="mt-0.5 break-all font-mono text-[11px] text-muted-foreground">{{ node.iri }}</p>

        <p
            v-if="node.description"
            class="mt-2 whitespace-pre-line text-xs leading-relaxed text-foreground/90"
        >{{ node.description }}</p>

        <div v-if="node.attributes.length" class="mt-2 border-t border-border pt-2">
            <p class="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                Attributes ({{ node.attributes.length }})
            </p>
            <ul class="mt-1 space-y-0.5">
                <li v-for="(attr, i) in node.attributes" :key="i" class="text-xs text-foreground/90">
                    <span class="font-medium">{{ attr.name }}</span
                    ><span v-if="attr.type" class="text-muted-foreground">: {{ attr.type }}</span>
                </li>
            </ul>
        </div>

        <div v-if="node.associations.length" class="mt-2 border-t border-border pt-2">
            <p class="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                Associations ({{ node.associations.length }})
            </p>
            <ul class="mt-1 space-y-0.5">
                <li v-for="(rel, i) in node.associations" :key="i" class="text-xs text-foreground/90">
                    <span class="font-medium">{{ rel.name }}</span>
                    <span class="text-muted-foreground">→ {{ rel.target }}</span>
                </li>
            </ul>
        </div>

        <p
            v-if="!node.attributes.length && !node.associations.length"
            class="mt-2 border-t border-border pt-2 text-xs italic text-muted-foreground"
        >
            No attributes or associations
        </p>
    </div>
</template>
