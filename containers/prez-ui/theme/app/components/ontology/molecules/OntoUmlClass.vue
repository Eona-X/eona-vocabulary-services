<!--
  MOLECULE · OntoUmlClass
  One UML class box inside the diagram SVG: a name compartment and an attribute
  compartment ("name: type" per line, clipped to the box). The box is filled with
  the pastel assigned to the class's prefix; because that fill is always light,
  the box uses dark text so it reads on both the light and dark canvas.

  Clicking the box toggles a highlight of the class and its links (parent-handled);
  the small "open" icon jumps to the class's term card instead. `state` drives the
  active / related / dimmed styling. Rendered inside an <svg>, so it is a <g>.
-->
<script setup lang="ts">
import { type UmlClassNode, boxAttributes } from "~/utils/uml";

const props = withDefaults(
    defineProps<{
        node: UmlClassNode;
        state?: "normal" | "active" | "related" | "dimmed";
    }>(),
    { state: "normal" },
);

const emit = defineEmits<{ toggle: [] }>();

// Attributes the box draws; extras are summarised by a trailing "+N more" line.
const shownAttrs = computed(() => boxAttributes(props.node));
</script>

<template>
    <g
        class="onto-uml-class"
        :class="`is-${state}`"
        role="button"
        tabindex="0"
        :aria-pressed="state === 'active'"
        :aria-label="`Highlight ${node.label} and its links`"
        @click="emit('toggle')"
        @keydown.enter.prevent="emit('toggle')"
        @keydown.space.prevent="emit('toggle')"
    >
        <title>{{ node.label }}</title>
        <rect
            :x="node.x"
            :y="node.y"
            :width="node.w"
            :height="node.h"
            rx="6"
            class="uml-box"
            :style="{ fill: node.color }"
        />
        <!-- name compartment -->
        <text
            :x="node.x + node.w / 2"
            :y="node.y + 18"
            text-anchor="middle"
            class="uml-name"
            font-size="13"
            font-weight="600"
        >{{ node.label }}</text>
        <line
            :x1="node.x"
            :y1="node.y + 28"
            :x2="node.x + node.w"
            :y2="node.y + 28"
            class="uml-divider"
            stroke-width="1"
        />
        <!-- attributes -->
        <text
            v-for="(attr, i) in shownAttrs"
            :key="i"
            :x="node.x + 10"
            :y="node.y + 28 + 14 + i * 18"
            class="uml-attr"
            font-size="12"
        ><title>{{ attr.type ? `${attr.name}: ${attr.type}` : attr.name }}</title>{{ attr.display }}</text>
        <text
            v-if="node.hiddenCount"
            :x="node.x + 10"
            :y="node.y + 28 + 14 + shownAttrs.length * 18"
            class="uml-attr uml-more"
            font-size="12"
        >+{{ node.hiddenCount }} more…</text>

        <!-- open the class's term card (does not toggle the highlight) -->
        <a
            v-if="node.anchor"
            :href="`#${node.anchor}`"
            class="uml-open"
            :aria-label="`Open ${node.label} details`"
            @click.stop
            @keydown.enter.stop
        >
            <title>Open {{ node.label }} details</title>
            <rect
                :x="node.x + node.w - 22" :y="node.y + 4" width="18" height="18" rx="3"
                fill="transparent" pointer-events="all"
            />
            <g
                :transform="`translate(${node.x + node.w - 20}, ${node.y + 6}) scale(0.5)`"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
            >
                <path d="M15 3h6v6" />
                <path d="M10 14 21 3" />
                <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h6" />
            </g>
        </a>
    </g>
</template>

<style scoped>
.onto-uml-class {
    cursor: pointer;
}
.onto-uml-class .uml-box {
    stroke: rgba(15, 23, 42, 0.35);
    transition: stroke 0.1s ease, stroke-width 0.1s ease;
}
.onto-uml-class .uml-name,
.onto-uml-class .uml-attr {
    fill: #1e293b;
}
.onto-uml-class .uml-divider {
    stroke: rgba(15, 23, 42, 0.2);
}
.onto-uml-class .uml-more {
    fill: rgba(30, 41, 59, 0.7);
    font-style: italic;
}
.onto-uml-class:hover .uml-box,
.onto-uml-class.is-related .uml-box {
    stroke: var(--color-accent);
}
.onto-uml-class.is-active .uml-box {
    stroke: var(--color-accent);
    stroke-width: 2;
}
.onto-uml-class:focus-visible {
    outline: none;
}
.onto-uml-class:focus-visible .uml-box {
    stroke: var(--color-ring);
    stroke-width: 2;
}
.onto-uml-class.is-dimmed {
    opacity: 0.4;
}
.onto-uml-class .uml-open {
    color: rgba(15, 23, 42, 0.5);
    cursor: pointer;
}
.onto-uml-class .uml-open:hover {
    color: #1e293b;
}
</style>
