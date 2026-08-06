<template>
	<div class="rounded-xl border border-outline-gray-2 bg-white p-4">

		<div class="flex justify-between gap-3">

			<div>
				<h2 class="font-semibold text-ink-gray-9">
					{{ onboarding.employee_name }}
				</h2>

				<div class="text-sm text-ink-gray-5">
					{{ onboarding.designation }}
				</div>

				<div class="text-sm text-ink-gray-5">
					{{ onboarding.department }}
				</div>
			</div>

			<Badge>
				{{ onboarding.boarding_status }}
			</Badge>

		</div>


		<div class="mt-4">

			<div class="mb-1 flex justify-between text-sm">

				<span>
					{{ __("Progress") }}
				</span>

				<span>
					{{ onboarding.completed_tasks || 0 }}
					/
					{{ onboarding.total_tasks || 0 }}
				</span>

			</div>


			<div class="h-2 rounded bg-gray-200">

				<div
					class="h-2 rounded bg-green-500"
					:style="{ width: `${progress}%` }"
				/>

			</div>

		</div>


		<div class="mt-4 text-sm text-ink-gray-5">

			{{ __("Joining date") }}
			:
			{{ onboarding.date_of_joining }}

		</div>


		<div class="mt-4 flex justify-end">

			<Button
				variant="solid"
				@click="open"
			>
				{{ __("Open") }}
			</Button>

		</div>

	</div>
</template>


<script setup>
import { computed, inject } from "vue";
import { useRouter } from "vue-router";

const __ = inject("$translate");

const props = defineProps({
	onboarding: {
		type: Object,
		required: true,
	},
});


const router = useRouter();


const progress = computed(() => {

	if (!props.onboarding.total_tasks)
		return 0;


	return Math.round(
		(props.onboarding.completed_tasks /
			props.onboarding.total_tasks) *
			100
	);

});


function open() {

	router.push({
		name: "Record",
		params: {
			slug: "employee-onboarding",
			name: props.onboarding.name,
		},
	});

}

</script>