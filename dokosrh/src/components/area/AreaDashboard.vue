<script setup>
import { computed } from "vue";
import RecruitmentDashboard from "@/components/recruitment/RecruitmentDashboard.vue";
import LifecycleDashboard from "@/components/lifecycle/LifecycleDashboard.vue";

const props = defineProps({
	dashboard: {
		type: Object,
		required: true,
	},
});

const dashboardType = computed(() => {
	if (props.dashboard.widgets?.some((w) => w.type === "pipeline")) {
		return "recruitment";
	}

	if (props.dashboard.widgets?.some((w) => w.type === "onboarding")) {
		return "lifecycle";
	}

	return null;
});
</script>

<template>
	<RecruitmentDashboard
		v-if="dashboardType === 'recruitment'"
		:dashboard="dashboard"
	/>

	<LifecycleDashboard
		v-else-if="dashboardType === 'lifecycle'"
		:dashboard="dashboard"
	/>

	<div
		v-else
		class="rounded-xl border border-dashed border-outline-gray-3 p-8 text-center text-ink-gray-5"
	>
		{{ __("No dashboard available") }}
	</div>
</template>