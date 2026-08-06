<template>
	<BaseLayout>
		<template #body>
			<div class="flex flex-col gap-5 p-4">

				<div>
					<h1 class="text-xl font-semibold">
						{{ __("Employee Onboarding") }}
					</h1>

					<p class="text-gray-600">
						{{ __("Track new employee onboarding processes") }}
					</p>
				</div>


				<div
					v-if="onboardings.data?.length"
					class="grid gap-4"
				>
					<OnboardingCard
						v-for="item in onboardings.data"
						:key="item.name"
						:onboarding="item"
					/>
				</div>


				<EmptyState
					v-else
					:title="__('No onboarding found')"
					:description="__('Create an onboarding from HRMS')"
				/>

			</div>
		</template>
	</BaseLayout>
</template>


<script setup>
import { inject } from "vue"
import { createListResource } from "frappe-ui"

import BaseLayout from "@/components/BaseLayout.vue"
import EmptyState from "@/components/EmptyState.vue"

import OnboardingCard from "@/components/onboarding/OnboardingCard.vue"


const __ = inject("$translate")


const onboardings = createListResource({
	doctype: "Employee Onboarding",

	fields: [
		"name",
		"employee_name",
		"employee",
		"boarding_status",
		"date_of_joining",
		"department",
		"designation",
	],

	orderBy: "creation desc",

	auto: true,
})
</script>