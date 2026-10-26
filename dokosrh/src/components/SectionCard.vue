<script setup>
// A delimited section: a bordered white card with a heading row (title + optional
// actions slot) and a body. Used to separate the stacked sections on Home and the
// Directory so titles and content read as distinct blocks.
defineProps({
	title: { type: String, default: "" },
});
</script>

<template>
	<section class="rounded-lg border border-outline-gray-2 bg-[var(--surface-white)] p-4">
		<div v-if="title || $slots.actions" class="flex items-center justify-between gap-3">
			<h3 class="text-sm font-semibold uppercase tracking-wide text-ink-gray-7">
				{{ title }}
			</h3>
			<slot name="actions" />
		</div>
		<div :class="title || $slots.actions ? 'mt-3' : ''">
			<slot />
		</div>
	</section>
</template>
