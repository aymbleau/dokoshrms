<template>
	<BaseLayout>
		<template #body>

			<div class="flex flex-col gap-5 p-4 max-w-6xl mx-auto w-full">

				<div>
					<h1 class="text-xl font-semibold">
						{{ __("Employee Onboarding") }}
					</h1>

					<p class="text-gray-600">
						{{ __("Track new employee onboarding processes") }}
					</p>
				</div>


				<div class="flex flex-col sm:flex-row gap-3">

					<input
						v-model="search"
						class="border rounded-lg px-3 py-2 w-full"
						:placeholder="__('Search employee')"
					>


					<select
						v-model="statusFilter"
						class="border rounded-lg px-3 py-2"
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
					class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4"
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

import {
	inject,
	computed,
	ref,
	watch
} from "vue"

import {
	onIonViewWillEnter
} from "@ionic/vue"

import {
	createListResource
} from "frappe-ui"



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
		"boarding_status",
		"date_of_joining",
		"department",
		"designation",
		"project",
	],

	orderBy: "creation desc",

	auto: true,

})



const tasks = createListResource({

	doctype: "Task",

	fields: [
		"name",
		"project",
		"status",
	],

	auto: false,

})




const taskProgress = ref({})




async function loadTasks() {


	const projects = (onboardings.data || [])
		.map(item => item.project)
		.filter(Boolean)



	if (!projects.length)
		return



	await tasks.reload({

		filters: {

			project: [
				"in",
				projects,
			],

		},

	})



	const result = {}



	for (const task of tasks.data || []) {


		if (!result[task.project]) {

			result[task.project] = {

				total: 0,

				completed: 0,

			}

		}



		result[task.project].total++



		if (task.status === "Completed") {

			result[task.project].completed++

		}

	}



	taskProgress.value = result

}




watch(

	() => onboardings.data,

	() => {

		loadTasks()

	}

)



watch(

	() => tasks.data,

	() => {

		loadTasks()

	}

)



onIonViewWillEnter(() => {

	onboardings.reload()

})




const enrichedOnboardings = computed(() => {


	return (onboardings.data || []).map(item => {


		const progress =
			taskProgress.value[item.project]
			||
			{
				total: 0,
				completed: 0,
			}



		return {

			...item,

			total_tasks: progress.total,

			completed_tasks: progress.completed,

		}

	})

})





const filteredOnboardings = computed(() => {


	return enrichedOnboardings.value.filter(item => {


		const searchMatch =
			!search.value
			||
			item.employee_name
				?.toLowerCase()
				.includes(
					search.value.toLowerCase()
				)



		const statusMatch =
			!statusFilter.value
			||
			item.boarding_status === statusFilter.value



		return searchMatch && statusMatch

	})

})



</script>