<script setup>
// Compact inline empty-state placeholder. Replaces dokos-ui BEmptyList (whose
// 128px triple icon + 2rem title dwarfed our section headings) with a small,
// contained figure that reads cleanly inside a section card. Same props as before
// so every caller across the app keeps working.
import { BIcon } from "dokos-ui";

defineProps({
	title: { type: String, default: "" },
	description: { type: String, default: "" },
	icon: { type: [String, Function], default: undefined },
});
</script>

<template>
	<div class="flex flex-col items-center justify-center gap-2 py-8 text-center">
		<BIcon v-if="icon" :name="icon" class="h-8 w-8 text-ink-gray-4" />
		<p v-if="title" class="text-sm font-medium text-ink-gray-9">{{ title }}</p>
		<p v-if="description" class="text-xs text-ink-gray-5">{{ description }}</p>
		<slot />
	</div>
</template>
