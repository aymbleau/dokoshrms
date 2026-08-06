<script setup>
import { computed } from "vue";
import { createResource } from "frappe-ui";

import OnboardingCard from "@/components/onboarding/OnboardingCard.vue";


const props = defineProps({
	dashboard: {
		type: Object,
		required: true,
	},
});


const widget = computed(() =>
	props.dashboard.widgets?.find(
		(w) => w.type === "onboarding"
	)
);


const resource = createResource({
	url: widget.value?.resource,
	auto: true,
});


const onboardings = computed(() => {

	const data = resource.data;

	if (!data)
		return [];

	if (Array.isArray(data))
		return data;

	return data.onboardings || [];

});

</script>


<template>

	<div class="space-y-4">

		<div class="flex items-center justify-between">

			<h2 class="text-lg font-semibold text-ink-gray-9">
				{{ __("Employee onboarding") }}
			</h2>

		</div>


		<div
			v-if="onboardings.length"
			class="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3"
		>

			<OnboardingCard
				v-for="item in onboardings"
				:key="item.name"
				:onboarding="item"
			/>

		</div>


		<div
			v-else
			class="rounded-xl border border-dashed border-outline-gray-3 p-8 text-center text-ink-gray-5"
		>
			{{ __("No onboarding found") }}
		</div>

	</div>

</template>