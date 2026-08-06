<template>

	<div class="rounded-xl border p-4 bg-white">


		<div class="flex justify-between gap-3">


			<div>

				<h2 class="font-semibold">
					{{ onboarding.employee_name }}
				</h2>


				<div class="text-sm text-gray-600">
					{{ onboarding.designation }}
				</div>


				<div class="text-sm text-gray-600">
					{{ onboarding.department }}
				</div>


			</div>



			<Badge>
				{{ onboarding.boarding_status }}
			</Badge>


		</div>



		<div class="mt-4">


			<div class="flex justify-between text-sm mb-1">

				<span>
					{{ __("Progress") }}
				</span>


				<span>

					{{ onboarding.completed_tasks || 0 }}

					/

					{{ onboarding.total_tasks || 0 }}

				</span>


			</div>



			<div class="h-2 bg-gray-200 rounded">

				<div
					class="h-2 bg-green-500 rounded"
					:style="{
						width: `${progress}%`
					}"
				/>

			</div>


		</div>




		<div class="mt-4 text-sm text-gray-600">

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

import {
	inject,
	computed
} from "vue"

import {
	useRouter
} from "vue-router"



const __ = inject("$translate")



const props = defineProps({

	onboarding: Object,

})



const router = useRouter()



const progress = computed(() => {


	if (!props.onboarding.total_tasks)
		return 0



	return Math.round(

		(props.onboarding.completed_tasks /
		props.onboarding.total_tasks)
		*
		100

	)

})



function open() {

	router.push({

		name: "OnboardingDetails",

		params: {

			name: props.onboarding.name,

		},

	})

}


</script>