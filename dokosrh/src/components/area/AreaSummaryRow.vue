<script setup>
// Responsive row of SummaryWidget number cards for an area header.
// `items` is [{ key, label, value }]; `loading` greys the figures while fetching.
import SummaryWidget from "@/components/area/SummaryWidget.vue";

defineProps({
	items: { type: Array, default: () => [] },
	loading: { type: Boolean, default: false },
});
</script>

<template>
	<div v-if="items.length" class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
		<SummaryWidget v-for="item in items" :key="item.key" :label="item.label" :value="item.value" :icon="item.icon"
			:description="item.description" :trend="item.trend" :variant="item.variant" :loading="loading" />
	</div>
</template>
