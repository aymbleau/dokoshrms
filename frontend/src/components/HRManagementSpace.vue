<template>

	<div class="bg-white rounded-xl border p-4">


		<h2 class="text-lg font-semibold mb-4">
			{{ __("HR Management") }}
		</h2>



		<div class="grid grid-cols-2 md:grid-cols-4 gap-3">



			<button

				v-for="item in links"

				:key="item.title"

				class="border rounded-lg p-3 text-left hover:bg-gray-50"

				@click="navigate(item.route)"

			>


				<component
					:is="item.icon"
					class="h-6 w-6 mb-2"
				/>


				<div class="text-sm font-medium">

					{{ item.title }}

				</div>


			</button>



		</div>



	</div>

</template>



<script setup>

import {
	inject,
	markRaw
} from "vue"


import {
	useRouter
} from "vue-router"



import OnboardingIcon from "@/components/icons/OnboardingIcon.vue"
import AttendanceIcon from "@/components/icons/AttendanceIcon.vue"



const __ = inject("$translate")


const router = useRouter()



const links = [


	{

		icon: markRaw(AttendanceIcon),

		title: __("Employees"),

		route: "EmployeeDashboard",

	},


	{

		icon: markRaw(OnboardingIcon),

		title: __("Employee Onboarding"),

		route: "OnboardingDashboard",

	},


	{

		icon: markRaw(OnboardingIcon),

		title: __("Employee Offboarding"),

		route: "SeparationDashboard",

	},


	{

		icon: markRaw(OnboardingIcon),

		title: __("Training"),

		route: "TrainingDashboard",

	},


	{

		icon: markRaw(OnboardingIcon),

		title: __("Evaluations"),

		route: "AppraisalDashboard",

	},


	{

		icon: markRaw(OnboardingIcon),

		title: __("HR Tickets"),

		route: "Tickets",

	},


]





function navigate(route) {

	router.push({

		name: route,

	})

}



</script>