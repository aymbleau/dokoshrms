<script setup>
import { ref, computed } from "vue";

import { Tabs } from "frappe-ui";

import EmployeeDashboard from "@/components/dashboard/EmployeeDashboard.vue";
import HRDashboard from "@/components/dashboard/HRDashboard.vue";
import ManagerDashboard from "@/components/dashboard/ManagerDashboard.vue";
import DepartmentDashboard from "@/components/dashboard/DepartmentDashboard.vue";
import DashboardSwitcher from "@/components/dashboard/DashboardSwitcher.vue";

import {
	User,
	Users,
	BriefcaseBusiness,
	Building2
} from "lucide-vue-next";

const activeDashboard = ref("hr");


const dashboards = [
	{
		key: "employee",
		label: "Vue employé",
		title: "Mon espace collaborateur",
		description: "Vos informations et demandes",
		icon: User,
		component: EmployeeDashboard,
	},

	{
		key: "hr",
		label: "Vue RH",
		title: "Pilotage RH",
		description: "Gestion du cycle de vie collaborateur",
		icon: Users,
		component: HRDashboard,
	},

	{
		key: "manager",
		label: "Vue manager",
		title: "Pilotage équipe",
		description: "Suivi des collaborateurs",
		icon: BriefcaseBusiness,
		component: ManagerDashboard,
	},

	{
		key: "department",
		label: "Vue responsable",
		title: "Pilotage département",
		description: "Organisation et performance",
		icon: Building2,
		component: DepartmentDashboard,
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

const currentDashboardConfig = computed(() => {

	return dashboards.find(
		d => d.key === activeDashboard.value
	);

});

console.log(
	"dashboard config",
	currentDashboardConfig.value
);

</script>


<template>
	<BPage>

		<div class="space-y-6">

			<!-- Header dashboard -->
			<div>
				<h1 class="text-2xl font-semibold text-ink-gray-9">
					{{ currentDashboardConfig?.title || "Tableau de bord" }}
				</h1>

				<p class="text-sm text-ink-gray-5 mt-1">
					{{ currentDashboardConfig?.description }}
				</p>
			</div>


			<!-- Switcher -->
			<DashboardSwitcher :dashboards="dashboards" v-model:activeDashboard="activeDashboard" />


			<!-- Dashboard -->
			<component :is="currentDashboardConfig.component" />

		</div>

	</BPage>

</template>