<script setup>
import { computed, inject, watch } from "vue";
import { useRoute } from "vue-router";
import { createResource, call } from "frappe-ui";

const __ = inject("$translate");

const route = useRoute();

const onboarding = createResource({
	url: "frappe.client.get",
	params: {
		doctype: "Employee Onboarding",
		name: route.params.name,
	},
	auto: true,
});


const tasks = computed(() => {
	return (
		onboarding.data?.activities
			?.map((activity) => activity.task)
			.filter(Boolean)
		|| []
	);
});


const taskList = createResource({
	url: "frappe.client.get_list",
	auto: false,
});


watch(tasks, async (value) => {
	if (!value.length) return;

	await taskList.update({
		params: {
			doctype: "Task",
			fields: [
				"name",
				"subject",
				"status",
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
	});

	taskList.reload();
});


const progress = computed(() => {
	if (!taskList.data?.length)
		return 0;

	const completed = taskList.data.filter(
		(task) => task.status === "Completed"
	).length;

	return Math.round(
		(completed / taskList.data.length) * 100
	);
});


async function completeTask(name) {
	await call(
		"frappe.client.set_value",
		{
			doctype: "Task",
			name,
			fieldname: {
				status: "Completed",
			},
		}
	);

	taskList.reload();
}


function statusClass(status) {
	switch(status) {
		case "Completed":
			return "text-green-600";
		case "Cancelled":
			return "text-red-600";
		case "In Progress":
			return "text-blue-600";
		default:
			return "text-gray-600";
	}
}

</script>


<template>

<BPage>

	<BHeader :title="__('Onboarding')" />

	<div class="space-y-6 p-4">


		<div>

			<h1 class="text-xl font-semibold">
				{{ onboarding.data?.employee_name }}
			</h1>

			<Badge class="mt-2">
				{{ onboarding.data?.boarding_status }}
			</Badge>

		</div>



		<div>

			<div class="flex justify-between mb-2">

				<span>
					{{ __("Progress") }}
				</span>

				<span>
					{{ progress }}%
				</span>

			</div>


			<div class="h-2 rounded bg-gray-200">

				<div
					class="h-2 rounded bg-green-500"
					:style="{ width: `${progress}%` }"
				/>

			</div>

		</div>



		<div>

			<h2 class="font-semibold mb-3">
				{{ __("Activities") }}
			</h2>


			<div
				v-for="task in taskList.data"
				:key="task.name"
				class="border rounded-lg p-4 mb-3"
			>

				<div class="flex justify-between">

					<div class="font-medium">
						{{ task.subject }}
					</div>

					<div
						class="text-sm"
						:class="statusClass(task.status)"
					>
						{{ task.status }}
					</div>

				</div>


				<div
					v-if="task.description"
					class="mt-3 text-sm"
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

</BPage>

</template>