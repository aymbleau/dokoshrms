<template>
	<BaseLayout>
		<template #body>
			<div class="flex flex-col gap-5 p-4 max-w-5xl mx-auto w-full">

				<div>
					<h1 class="text-xl font-semibold">
						{{ __("Employee Onboarding") }}
					</h1>

					<p class="text-gray-600">
						{{ __("Track new employee onboarding processes") }}
					</p>
				</div>


				<!-- Filters -->
				<div class="flex flex-col sm:flex-row gap-3">

					<input
						v-model="search"
						type="text"
						:placeholder="__('Search employee...')"
						class="border rounded-lg px-3 py-2 w-full"
					/>


					<select
						v-model="statusFilter"
						class="border rounded-lg px-3 py-2 sm:w-48"
					>
						<option value="">
							{{ __("All statuses") }}
						</option>

						<option value="Pending">
							{{ __("Pending") }}
						</option>

						<option value="In Process">
							{{ __("In Process") }}
						</option>

						<option value="Completed">
							{{ __("Completed") }}
						</option>
					</select>

				</div>



				<div
					v-if="filteredOnboardings.length"
					class="grid gap-4 md:grid-cols-2"
				>

					<OnboardingCard
						v-for="item in filteredOnboardings"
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

import { inject, ref, computed } from "vue"
import { createListResource } from "frappe-ui"


import BaseLayout from "@/components/BaseLayout.vue"
import EmptyState from "@/components/EmptyState.vue"

import OnboardingCard from "@/components/onboarding/OnboardingCard.vue"



const __ = inject("$translate")



const search = ref("")

const statusFilter = ref("")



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



const filteredOnboardings = computed(() => {

	if (!onboardings.data)
		return []


	return onboardings.data.filter((item) => {


		const matchesSearch =
			!search.value ||
			item.employee_name
				?.toLowerCase()
				.includes(search.value.toLowerCase())


		const matchesStatus =
			!statusFilter.value ||
			item.boarding_status === statusFilter.value



		return matchesSearch && matchesStatus

	})

})


</script>