<template>
	<div class="flex flex-col gap-0 p-1 rounded-sm border-b-2 border-white bg-red-200" :style="{ height }">
		<div class="text-md font-bold truncate">{{ formatDuration(3.6e6 * detail.sum_hours, "short") }}</div>
		<div class="text-sm truncate">{{ detail.project }}</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { formatDuration } from "../composables/formatDuration";

const props = defineProps({
	detail: Object,
	hourHeight: Number,
});

const height = computed(() => {
	const hrs = props.detail.sum_hours || 0
	const hourHeight = props.hourHeight || 60
	const clamped = Math.max(0, Math.min(hrs, 9))
	return `${hourHeight * clamped}px`;
})
</script>
