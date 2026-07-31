<script setup>
// Collapsible sidebar section for an HR functional area. dokos-ui's BSidebarLink
// is flat (no nesting), so this wraps a toggle header over a slot of child
// BSidebarLinks. Open/closed state is persisted per group in localStorage and the
// group auto-expands when the route enters one of its pages (routePrefix).
// Desktop-only: the mobile bottom tab bar keeps the flat self-service links.
//
// storageKey doubles as the area key, so setting data-area from it gives each
// group its area's hue on the icon and the child rail (see index.css). The label
// itself stays neutral ink — the hue is an accent, never the thing that tells you
// which group is open (aria-expanded and the chevron do that).
import { ref, watch } from "vue";
import { useRoute } from "vue-router";
import { BIcon } from "dokos-ui";
import { ChevronRight } from "lucide-vue-next";

const props = defineProps({
	label: { type: String, required: true },
	icon: { type: [String, Function], default: undefined },
	storageKey: { type: String, required: true },
	// When the current path starts with this, the group is considered active.
	routePrefix: { type: String, default: "" },
});

const STORAGE = `dokosrh-sidebar-group:${props.storageKey}`;
const route = useRoute();
const isActive = () => !!props.routePrefix && route.path.startsWith(props.routePrefix);

// Default open if we land inside the group; otherwise honour the saved choice.
const saved = localStorage.getItem(STORAGE);
const open = ref(saved === null ? isActive() : saved === "1");

watch(open, (v) => localStorage.setItem(STORAGE, v ? "1" : "0"));
// Expand automatically when navigating into one of the group's routes.
watch(
	() => route.path,
	() => {
		if (isActive()) open.value = true;
	},
);

const contentId = `sidebar-group-${props.storageKey}`;
</script>

<template>
	<div :data-area="storageKey">
		<button
			type="button"
			class="flex w-full items-center gap-2 rounded px-2 py-2 text-base text-ink-gray-7 transition-colors hover:bg-surface-gray-2"
			:aria-expanded="open"
			:aria-controls="contentId"
			@click="open = !open"
		>
			<BIcon
				v-if="icon"
				:name="icon"
				class="size-4 shrink-0 text-[var(--area-ink,currentColor)]"
				aria-hidden="true"
			/>
			<span class="flex-1 text-left">{{ label }}</span>
			<ChevronRight
				aria-hidden="true"
				class="size-4 shrink-0 text-ink-gray-5 transition-transform motion-reduce:transition-none"
				:class="{ 'rotate-90': open }"
			/>
		</button>
		<div
			v-show="open"
			:id="contentId"
			class="ml-3 flex flex-col gap-0.5 border-l border-[var(--area-line,theme(colors.outline.gray.2))] py-0.5 pl-1.5"
		>
			<slot />
		</div>
	</div>
</template>
