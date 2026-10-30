<template>
	<BaseLayout>
		<template #body>
			<div class="flex flex-col items-center my-7 p-4 gap-7">
				<CheckInPanel />
				<QuickLinks :items="quickLinks" :title="__('Quick Links')" />
				<RequestPanel />
			</div>
		</template>
	</BaseLayout>
</template>

<script setup>
import { inject, markRaw } from "vue"

import CheckInPanel from "@/components/CheckInPanel.vue"
import QuickLinks from "@/components/QuickLinks.vue"
import BaseLayout from "@/components/BaseLayout.vue"
import RequestPanel from "@/components/RequestPanel.vue"
import AttendanceIcon from "@/components/icons/AttendanceIcon.vue"
import ShiftIcon from "@/components/icons/ShiftIcon.vue"
import LeaveIcon from "@/components/icons/LeaveIcon.vue"
import ExpenseIcon from "@/components/icons/ExpenseIcon.vue"
import EmployeeAdvanceIcon from "@/components/icons/EmployeeAdvanceIcon.vue"
import TimesheetIcon from "../components/icons/TimesheetIcon.vue"
import SalaryIcon from "@/components/icons/SalaryIcon.vue"

const __ = inject("$translate")

const quickLinks = [
	{
		icon: markRaw(TimesheetIcon),
		title: __("New Timesheet", null, "HRMS Scan"),
		route: "ScanDashboard",
	},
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
	// {
	// 	icon: markRaw(ExpenseIcon), // @dokos
	// 	title: __("Claim an Expense"),
	// 	route: "ExpenseClaimFormView",
	// },
	// {
	// 	icon: markRaw(EmployeeAdvanceIcon), // @dokos
	// 	title: __("Request an Advance"),
	// 	route: "EmployeeAdvanceFormView",
	// },
	{
		icon: markRaw(LeaveIcon),
		title: __("Request Compensatory Leave"),
		route: "CompensatoryLeaveRequestFormView",
	},
	{
		icon: markRaw(ExpenseIcon),
		title: __("Claim an Expense"),
		route: "ExpenseClaimFormView",
	},
	{
		icon: markRaw(EmployeeAdvanceIcon),
		title: __("Request an Advance"),
		route: "EmployeeAdvanceFormView",
	},
	{
		icon: markRaw(ExpenseIcon),
		title: __("New Expense"),
		route: "NewExpense",
	},
	// {
	// 	icon: markRaw(SalaryIcon), // @dokos
	// 	title: __("View Salary Slips"),
	// 	route: "SalarySlipsDashboard",
	// },
]
</script>
