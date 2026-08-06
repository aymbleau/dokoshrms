<template>

	<div class="bg-white rounded-xl border p-4">


		<h2 class="text-lg font-semibold mb-4">
			{{ __("My Employee Space") }}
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


import LeaveIcon from "@/components/icons/LeaveIcon.vue"
import AttendanceIcon from "@/components/icons/AttendanceIcon.vue"
import ExpenseIcon from "@/components/icons/ExpenseIcon.vue"



const __ = inject("$translate")

const router = useRouter()



const links = [

	{

		icon: markRaw(AttendanceIcon),

		title: __("My Profile"),

		route: "Profile",

	},


	{

		icon: markRaw(LeaveIcon),

		title: __("My Leaves"),

		route: "LeaveDashboard",

	},


	{

		icon: markRaw(AttendanceIcon),

		title: __("My Attendance"),

		route: "AttendanceDashboard",

	},


	{

		icon: markRaw(ExpenseIcon),

		title: __("My Expenses"),

		route: "ExpenseDashboard",

	},

]



function navigate(route) {

	router.push({

		name: route,

	})

}


</script>