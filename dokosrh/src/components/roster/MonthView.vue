<template>
	<div class="space-y-4 sm:space-y-6 lg:space-y-8">
		<div class="flex flex-col gap-3 sm:flex-row sm:items-center">
			<div class="flex min-w-0 items-center">
				<AppIcon name="calendar" class="mr-2 h-6 w-6 shrink-0 text-ink-gray-5 sm:mr-2.5 sm:h-7 sm:w-7" />
				<span v-if="props.showContextTitle" class="mr-2 text-lg font-semibold text-ink-gray-5 sm:text-2xl">{{ __("Roster:") }}</span>
				<span class="truncate text-lg font-semibold sm:text-2xl">{{ viewMode === "week" ? __("Week View") : __("Month View") }}</span>
			</div>
			<div class="flex w-full flex-wrap items-center gap-2 sm:ml-auto sm:w-auto sm:justify-end">
				<BButtonGroup v-if="props.managerPlanning" class="w-full sm:w-auto">
					<BButton
						theme="gray"
						size="sm"
						:variant="viewMode === 'month' ? 'soft' : 'outline'"
						:aria-pressed="viewMode === 'month'"
						class="flex-1 sm:flex-none"
						@click="viewMode = 'month'"
					>
						{{ __("Month") }}
					</BButton>
					<BButton
						theme="gray"
						size="sm"
						:variant="viewMode === 'week' ? 'soft' : 'outline'"
						:aria-pressed="viewMode === 'week'"
						class="flex-1 sm:flex-none"
						@click="viewMode = 'week'"
					>
						{{ __("Week") }}
					</BButton>
				</BButtonGroup>
				<Dropdown
					v-if="!props.managerPlanning"
					class="ml-auto sm:ml-0"
					:options="VIEW_OPTIONS"
					:button="{
						label: __('View'),
						iconRight: 'chevron-down',
						size: 'md',
					}"
				>
				</Dropdown>
				<Dropdown
					v-if="!readOnlyPlanning"
					class="ml-auto sm:ml-0"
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
			:firstOfMonth="periodStart"
			:viewMode="viewMode"
			@updateFilters="updateFilters"
			@addToPeriod="addToPeriod"
		/>
		<MonthViewTable
			v-if="isCompanySelected"
			ref="monthViewTable"
			:firstOfMonth="periodStart"
			:viewMode="viewMode"
			:employees="employees.data || []"
			:employeeFilters="employeeFilters"
			:shiftFilters="shiftFilters"
			:eventsUrl="eventsUrl"
			:readOnly="readOnlyPlanning"
		/>
		<div v-else class="py-40 text-center">{{ __("Please select a company.") }}</div>
	</div>
	<ShiftAssignmentDialog
		v-if="!readOnlyPlanning"
		v-model="showShiftAssignmentDialog"
		:employees="employees.data"
		@fetchEvents="
			monthViewTable?.events.fetch()
		"
	/>
</template>

<script setup lang="ts">
import { computed, ref, reactive } from "vue";
import { Dropdown, createResource } from "frappe-ui";
import { BButton, BButtonGroup } from "dokos-ui";

import AppIcon from "@/components/AppIcon.vue";
import { dayjs, goTo, raiseToast } from "./utils";
import { session } from "@/data/session";
import type { EmployeeFilters, ShiftFilters } from "./types";
import MonthViewTable from "./MonthViewTable.vue";
import MonthViewHeader from "./MonthViewHeader.vue";
import ShiftAssignmentDialog from "./ShiftAssignmentDialog.vue";

const __ = window.__;
const props = defineProps<{ managerPlanning?: boolean; showContextTitle?: boolean }>();
const restrictedPlanning = props.managerPlanning && !session.isHR;
const readOnlyPlanning = props.managerPlanning && !session.isHR && !session.isManager;

const monthViewTable = ref<InstanceType<typeof MonthViewTable>>();
const isCompanySelected = ref(false);
const showShiftAssignmentDialog = ref(false);
const viewMode = ref<"month" | "week">("month");
const selectedDate = ref(dayjs().startOf("day"));
const periodStart = computed(() => {
	if (viewMode.value === "month") return selectedDate.value.startOf("month");
	const mondayOffset = (selectedDate.value.day() + 6) % 7;
	return selectedDate.value.subtract(mondayOffset, "day").startOf("day");
});
const employeeFilters = reactive<EmployeeFilters>({
	status: "Active",
});
const shiftFilters = reactive<ShiftFilters>({});
const eventsUrl = restrictedPlanning
	? "hrms.api.roster.get_planning_events"
	: "hrms.api.roster.get_events";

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

const addToPeriod = (change: number) => {
	selectedDate.value =
		viewMode.value === "week"
			? selectedDate.value.add(change * 7, "day")
			: selectedDate.value.startOf("month").add(change, "month");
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
	if (employeeUpdated) employees.fetch();
};

// RESOURCES

const employees = createResource({
	url: restrictedPlanning
		? "hrms.api.dokosrh.get_planning_employees"
		: "hrms.api.dokosrh.get_employees",
	makeParams: () => ({ filters: { ...employeeFilters }, include_contract_hours: true }),
	auto: true,
	onSuccess(data: Array<{ company?: string }>) {
		isCompanySelected.value = true;
	},
	onError(error: { messages: string[] }) {
		raiseToast("error", error.messages[0]);
	},
});
</script>
