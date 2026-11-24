<script setup>
// A quiet section surface shared by dashboards and directory pages.
defineProps({
	title: { type: String, default: "" },
});
</script>

<template>
	<section class="rounded-5 border border-outline-gray-1 bg-[var(--surface-white)] p-4 sm:p-5">
		<div v-if="title || $slots.actions" class="flex items-center justify-between gap-3">
			<h3 class="text-lg font-semibold text-ink-gray-9">
				{{ title }}
			</h3>
			<slot name="actions" />
		</div>
		<div :class="title || $slots.actions ? 'mt-3' : ''">
			<slot />
		</div>
	</section>
</template>
