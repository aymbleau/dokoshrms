<script setup>
import AreaSummaryRow from "@/components/area/AreaSummaryRow.vue";

defineProps({
	area: {
		type: Object,
		required: true,
	},

	summaryItems: {
		type: Array,
		default: () => [],
	},

	loading: {
		type: Boolean,
		default: false,
	},
});
</script>

<template>
	<div class="relative overflow-hidden rounded-2xl border border-outline-gray-2 bg-[var(--surface-white)]">
		<!-- Decorative shapes -->
		<div class="absolute -right-20 -top-24 h-64 w-64 rounded-full bg-blue-50"></div>

		<div class="absolute -bottom-28 right-24 h-48 w-48 rounded-full bg-purple-50"></div>

		<!-- KPI -->
		<div class="relative px-5 py-6 sm:px-7 sm:py-7">
			<AreaSummaryRow :items="summaryItems" :loading="loading" />
		</div>
	</div>
</template>