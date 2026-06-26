<script setup>
// A single stat card for an area header (number card). Shows a label and a large
// value; renders an em-dash placeholder while the figure is loading.
defineProps({
	label: { type: String, required: true },
	value: { type: [Number, String], default: null },
	loading: { type: Boolean, default: false },
});
</script>

<template>
	<div class="rounded-lg border border-gray-200 bg-white p-4">
		<p class="text-xs font-medium uppercase tracking-wide text-gray-500">{{ label }}</p>
		<p class="mt-1 text-2xl font-semibold tabular-nums text-gray-900">
			{{ loading || value === null || value === undefined ? "—" : value }}
		</p>
	</div>
</template>
