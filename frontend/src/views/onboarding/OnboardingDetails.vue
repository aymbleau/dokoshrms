<template>
	<BaseLayout>
		<template #body>

			<div class="flex flex-col gap-5 p-4">


				<div>

					<h1 class="text-xl font-semibold">
						{{ onboarding.data?.employee_name }}
					</h1>


					<Badge class="mt-2">
						{{ getTaskStatusLabel(onboarding.data?.boarding_status) }}
					</Badge>

				</div>




				<div class="mt-5">

					<div class="flex justify-between mb-2">

						<span>
							{{ __("Progress") }}
						</span>


						<span>
							{{ progress }}%
						</span>

					</div>



					<div class="h-2 bg-gray-200 rounded">

						<div
							class="h-2 bg-green-500 rounded transition-all"
							:style="{ width: `${progress}%` }"
						/>

					</div>


				</div>





				<div>


					<h2 class="font-semibold mb-3">
						{{ __("Activities") }}
					</h2>




					<div
						v-for="task in completedTasks.data"
						:key="task.name"
						class="border rounded-lg p-3 mb-3"
					>



						<div class="flex justify-between items-start gap-3">


							<div class="font-medium">

								{{ task.subject }}

							</div>



							<div
								class="text-sm font-medium"
								:class="getStatusClass(task.status)"
							>

								{{ getTaskStatusLabel(task.status) }}

							</div>


						</div>




						<div
							v-if="task.description"
							class="text-sm text-gray-700 mt-3"
							v-html="task.description"
						/>





						<div class="mt-3 flex justify-end">


							<Button
								v-if="task.status !== 'Completed'"
								variant="solid"
								@click="completeTask(task.name)"
							>

								{{ __("Complete") }}

							</Button>


						</div>




					</div>



				</div>



			</div>


		</template>
	</BaseLayout>
</template>



<script setup>

import {
	inject,
	computed,
	watch
} from "vue"

import {
	useRoute
} from "vue-router"

import {
	createResource,
	call,
	Badge,
	Button
} from "frappe-ui"


import BaseLayout from "@/components/BaseLayout.vue"



const __ = inject("$translate")


const route = useRoute()





const onboarding = createResource({

	url: "frappe.client.get",

	params: {

		doctype: "Employee Onboarding",

		name: route.params.name,

	},

	auto: true,

})





const tasks = computed(() => {


	return (

		onboarding.data?.activities

			?.map(activity => activity.task)

			.filter(Boolean)

		||

		[]

	)

})





const completedTasks = createResource({

	url: "frappe.client.get_list",

	auto: false,

})





watch(tasks, (value) => {


	if (!value.length)

		return




	completedTasks.update({

		params: {


			doctype: "Task",



			fields: [

				"name",

				"subject",

				"status",

				"progress",

				"description",

			],



			filters: {


				name: [

					"in",

					value,

				],

			},



			order_by: "creation asc",

		},

	})



	completedTasks.reload()



})





async function completeTask(taskName) {


	await call(

		"frappe.client.set_value",

		{


			doctype: "Task",


			name: taskName,


			fieldname: {


				status: "Completed",

			},

		}

	)



	completedTasks.reload()


}







const progress = computed(() => {


	if (!completedTasks.data?.length)

		return 0




	const total = completedTasks.data.length



	const done = completedTasks.data.filter(

		task => task.status === "Completed"

	).length




	return Math.round(

		(done / total) * 100

	)

})






function getTaskStatusLabel(status) {


	const labels = {


		Completed: __("Completed"),


		"In Progress": __("In Progress"),


		Open: __("Open"),


		Pending: __("Pending"),


		Cancelled: __("Cancelled"),


	}



	return labels[status] || status || ""

}







function getStatusClass(status) {


	switch (status) {


		case "Completed":

			return "text-green-600"



		case "In Progress":

			return "text-blue-600"



		case "Cancelled":

			return "text-red-600"



		default:

			return "text-gray-600"


	}


}



</script>