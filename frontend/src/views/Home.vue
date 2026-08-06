<template>
	<BaseLayout>
		<template #body>

			<div class="flex flex-col gap-6 p-4 max-w-6xl mx-auto w-full">


				<EmployeeSpace />


				<HRManagementSpace
					v-if="hasHRAccess"
				/>


				<div class="flex flex-col items-center gap-7">

					<CheckInPanel />

					<QuickLinks
						:items="quickLinks"
						:title="__('Quick Links')"
					/>

					<RequestPanel />

				</div>


			</div>

		</template>
	</BaseLayout>
</template>


<script setup>

import {
	inject,
	computed,
	markRaw
} from "vue"


import BaseLayout from "@/components/BaseLayout.vue"
import CheckInPanel from "@/components/CheckInPanel.vue"
import QuickLinks from "@/components/QuickLinks.vue"
import RequestPanel from "@/components/RequestPanel.vue"

import EmployeeSpace from "@/components/EmployeeSpace.vue"
import HRManagementSpace from "@/components/HRManagementSpace.vue"


import AttendanceIcon from "@/components/icons/AttendanceIcon.vue"
import ShiftIcon from "@/components/icons/ShiftIcon.vue"
import LeaveIcon from "@/components/icons/LeaveIcon.vue"
import ExpenseIcon from "@/components/icons/ExpenseIcon.vue"
import OnboardingIcon from "@/components/icons/OnboardingIcon.vue"



const __ = inject("$translate")

const user = inject("$user")



const hasHRAccess = computed(() => {


	return user.data?.roles?.some(

		role =>

			[
				"Administrator",
				"HR Manager",
				"HR User",

			].includes(role)

	)

})





const quickLinks = [

	{

		icon: markRaw(AttendanceIcon),

		title: __("Request Attendance"),

		route: "AttendanceRequestFormView",

	},


	{

		icon: markRaw(ShiftIcon),

		title: __("Request a Shift"),

		route: "ShiftRequestFormView",

	},


	{

		icon: markRaw(LeaveIcon),

		title: __("Request Leave"),

		route: "LeaveApplicationFormView",

	},


	{

		icon: markRaw(ExpenseIcon),

		title: __("New Expense"),

		route: "NewExpense",

	},


	{

		icon: markRaw(OnboardingIcon),

		title: __("Employee Onboarding"),

		route: "OnboardingDashboard",

	},

]


</script>