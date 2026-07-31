<script setup>
// A single stat card for an area header (number card). Shows a label and a large
// value; renders an em-dash placeholder while the figure is loading. Picks up the
// enclosing area's pastel hue via the --area-* custom properties (see index.css),
// falling back to the plain white card outside an area.
defineProps({
	label: { type: String, required: true },
	value: { type: [Number, String], default: null },
	loading: { type: Boolean, default: false },
});
</script>

<template>
	<div
		class="rounded-lg border border-[var(--area-line,theme(colors.outline.gray.2))] bg-[var(--area-tint,theme(colors.surface.white))] p-4"
	>
		<p
			class="text-xs font-medium uppercase tracking-wide text-[var(--area-ink,theme(colors.ink.gray.5))]"
		>
			{{ label }}
		</p>
		<p class="mt-1 text-2xl font-semibold tabular-nums text-ink-gray-9">
			{{ loading || value === null || value === undefined ? "—" : value }}
		</p>
	</div>
</template>
