<script setup>
import { ref, computed } from "vue";

import { Tabs } from "frappe-ui";

import EmployeeDashboard from "@/components/dashboard/EmployeeDashboard.vue";
import HRDashboard from "@/components/dashboard/HRDashboard.vue";
import ManagerDashboard from "@/components/dashboard/ManagerDashboard.vue";
import DepartmentDashboard from "@/components/dashboard/DepartmentDashboard.vue";


const activeDashboard = ref("hr");


const dashboards = [
	{
		key: "employee",
		label: __("Vue employé"),
		icon: "👤",
	},
	{
		key: "hr",
		label: __("Vue RH"),
		icon: "👥",
	},
	{
		key: "manager",
		label: __("Vue manager"),
		icon: "👔",
	},
	{
		key: "department",
		label: __("Vue responsable"),
		icon: "🏢",
	},
];


const currentDashboard = computed(() => {

	switch (activeDashboard.value) {

		case "employee":
			return EmployeeDashboard;

		case "manager":
			return ManagerDashboard;

		case "department":
			return DepartmentDashboard;

		case "hr":
		default:
			return HRDashboard;

	}

});


</script>


<template>

	<BPage>

		<BHeader title="Tableau de bord RH" />


		<div class="p-4">

			<div class="flex gap-2 overflow-x-auto p-4">

	<Button
		v-for="dashboard in dashboards"
		:key="dashboard.key"
		:variant="
			activeDashboard === dashboard.key
				? 'solid'
				: 'subtle'
		"
		size="sm"
		@click="activeDashboard = dashboard.key"
	>

		<span class="mr-2">
			{{ dashboard.icon }}
		</span>

		{{ dashboard.label }}

	</Button>

</div>


			<div class="mt-6">

				<component
					:is="currentDashboard"
				/>

			</div>


		</div>


	</BPage>

</template>