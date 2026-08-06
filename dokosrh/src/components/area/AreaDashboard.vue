<script setup>
import { computed } from "vue";

import LifecycleDashboard from "@/components/lifecycle/LifecycleDashboard.vue";
import OnboardingDashboardWidget from "@/components/onboarding/OnboardingDashboardWidget.vue";


const props = defineProps({
	dashboard: {
		type: Object,
		required: true,
	},
});


const dashboardType = computed(() => {

	if (
		props.dashboard.widgets?.some(
			(w) => w.type === "onboarding"
		)
	) {
		return "onboarding";
	}


	if (
		props.dashboard.widgets?.some(
			(w) => w.type === "pipeline"
		)
	) {
		return "recruitment";
	}


	return null;

});

</script>


<template>

	<OnboardingDashboardWidget
		v-if="dashboardType === 'onboarding'"
		:dashboard="dashboard"
	/>


	<LifecycleDashboard
		v-else-if="dashboardType === 'lifecycle'"
		:dashboard="dashboard"
	/>


	<div
		v-else-if="dashboardType === 'recruitment'"
		class="rounded-xl border border-dashed border-outline-gray-3 p-8 text-center text-ink-gray-5"
	>
		{{ __("Recruitment dashboard unavailable") }}
	</div>


	<div
		v-else
		class="rounded-xl border border-dashed border-outline-gray-3 p-8 text-center text-ink-gray-5"
	>
		{{ __("No dashboard available") }}
	</div>

</template>