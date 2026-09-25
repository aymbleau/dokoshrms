<template>
	<div class="space-y-8">
		<div class="flex items-center">
			<FeatherIcon name="calendar" class="h-7 w-7 text-ink-gray-5 mr-2.5" />
			<span class="font-semibold text-2xl text-ink-gray-5 mr-2">{{ __("Roster:") }}</span>
			<span class="font-semibold text-2xl">{{ __("Month View") }}</span>
			<div class="ml-auto space-x-2.5">
				<Dropdown
					:options="VIEW_OPTIONS"
					:button="{
						label: __('View'),
						iconRight: 'chevron-down',
						size: 'md',
					}"
				>
				</Dropdown>
				<Dropdown
					:options="[
						{
							label: __('Shift Assignment'),
							onClick: () => {
								showShiftAssignmentDialog = true;
							},
						},
					]"
					:button="{
						label: __('Create'),
						variant: 'solid',
						iconRight: 'chevron-down',
						size: 'md',
					}"
				/>
			</div>
		</div>
		<MonthViewHeader
			:firstOfMonth="firstOfMonth"
			@updateFilters="updateFilters"
			@addToMonth="addToMonth"
		/>
		<MonthViewTable
			v-if="isCompanySelected"
			ref="monthViewTable"
			:firstOfMonth="firstOfMonth"
			:employees="employees.data || []"
			:employeeFilters="employeeFilters"
			:shiftFilters="shiftFilters"
		/>
		<div v-else class="py-40 text-center">{{ __("Please select a company.") }}</div>
	</div>
	<ShiftAssignmentDialog
		v-model="showShiftAssignmentDialog"
		:isDialogOpen="showShiftAssignmentDialog"
		:employees="employees.data"
		@fetchEvents="
			monthViewTable?.events.fetch();
			showShiftAssignmentDialog = false;
		"
	/>
</template>

<script setup lang="ts">
import { ref, reactive } from "vue";
import { Dropdown, FeatherIcon, createResource } from "frappe-ui";

import { dayjs, goTo, raiseToast } from "./utils";
import type { EmployeeFilters, ShiftFilters } from "./types";
import MonthViewTable from "./MonthViewTable.vue";
import MonthViewHeader from "./MonthViewHeader.vue";
import ShiftAssignmentDialog from "./ShiftAssignmentDialog.vue";

const __ = window.__;

const monthViewTable = ref<InstanceType<typeof MonthViewTable>>();
const isCompanySelected = ref(false);
const showShiftAssignmentDialog = ref(false);
const firstOfMonth = ref(dayjs().date(1).startOf("D"));
const employeeFilters = reactive<EmployeeFilters>({
	status: "Active",
});
const shiftFilters = reactive<ShiftFilters>({});

const VIEW_OPTIONS = [
	"Shift Type",
	"Shift Location",
	"Shift Assignment",
	"Shift Schedule",
	"Shift Schedule Assignment",
].map((label) => ({
	label: __(label),
	onClick: () => goTo(`/app/${label.toLowerCase().split(" ").join("-")}`),
}));

const addToMonth = (change: number) => {
	firstOfMonth.value = firstOfMonth.value.add(change, "M");
};

const updateFilters = (newFilters: EmployeeFilters & ShiftFilters) => {
	isCompanySelected.value = !!newFilters.company;
	if (!isCompanySelected.value) return;
	let employeeUpdated = false;
	(Object.entries(newFilters) as [keyof EmployeeFilters | keyof ShiftFilters, string][]).forEach(
		([key, value]) => {
			if (["shift_type", "shift_location"].includes(key)) {
				if (value) shiftFilters[key] = value;
				else delete shiftFilters[key];
				return;
			}

			if (value) employeeFilters[key] = value;
			else delete employeeFilters[key];
			employeeUpdated = true;
		},
	);
	if (employeeUpdated) {
		employees.fetch();
		// Apply department filter on top of backend scope:
		// - Backend scope is imposed by hrms.api.dokosrh.get_employees()
		// - Department filter is an additional business filter
		if (employeeFilters.department) {
			employees.data = (employees.data || []).filter(
				(emp: { department: string | undefined }) =>
					emp.department === employeeFilters.department
			);
		} else {
			// No department filter: keep whatever the API returned (full scope)
		}
	}
};

// RESOURCES

const employees = createResource({
	url: "hrms.api.dokosrh.get_employees",
	onError(error: { messages: string[] }) {
		raiseToast("error", error.messages[0]);
	},
});
</script>
