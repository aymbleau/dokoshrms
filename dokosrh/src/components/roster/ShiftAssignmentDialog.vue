<template>
	<Dialog v-model="isOpen" :title="dialog.title" size="4xl">
		<template #default>
			<div class="grid grid-cols-2 gap-6">
				<BFrappeLink
					doctype="Employee"
					label="Employee"
					v-model="form.employee"
					:disabled="!!props.shiftAssignmentName"
				/>
				<FormControl type="text" label="Company" v-model="form.company" :disabled="true" />
				<FormControl
					type="text"
					label="Employee Name"
					v-model="form.employee_name"
					:disabled="true"
				/>
				<FormControl
					type="text"
					label="Department"
					v-model="form.department"
					:disabled="true"
				/>
				<BFrappeLink
					doctype="Shift Type"
					label="Shift Type"
					v-model="form.shift_type"
					:disabled="!!props.shiftAssignmentName"
				/>
				<FormControl
					type="date"
					label="Start Date"
					v-model="form.start_date"
					:disabled="!!props.shiftAssignmentName"
				/>
				<BFrappeLink
					doctype="Shift Location"
					label="Shift Location"
					v-model="form.shift_location"
					:disabled="!!props.shiftAssignmentName"
				/>
				<FormControl
					type="date"
					label="End Date"
					v-model="form.end_date"
					:disabled="!!props.shiftAssignmentName"
				/>
				<FormControl
					type="select"
					:options="['Active', 'Inactive']"
					label="Status"
					v-model="form.status"
				/>
			</div>

			<!-- Schedule Settings -->
			<div
				v-if="
					(!props.shiftAssignmentName && showShiftScheduleSettings) ||
					form.shift_schedule_assignment
				"
				class="mt-6 space-y-6"
			>
				<hr />
				<h4 class="font-semibold">{{ __("Schedule Settings") }}</h4>
				<div class="grid grid-cols-2 gap-6">
					<div class="space-y-1.5">
						<div class="text-xs text-ink-gray-6">{{ __("Repeat On Days") }}</div>
						<div
							class="border rounded grid grid-flow-col h-7 justify-stretch overflow-clip"
						>
							<div
								v-for="(isSelected, day) of repeatOnDays"
								class="cursor-pointer flex flex-col"
								:class="{
									'border-r': day !== 'Sunday',
									'bg-surface-gray-3 text-ink-gray-5': !isSelected,
									'pointer-events-none': !!props.shiftAssignmentName,
								}"
								@click="repeatOnDays[day] = !repeatOnDays[day]"
							>
								<div class="text-center text-sm my-auto">
									{{ __(day.substring(0, 3)) }}
								</div>
							</div>
						</div>
					</div>
					<FormControl
						type="select"
						:options="[
							{ label: __('Every Week'), value: 'Every Week' },
							{ label: __('Every 2 Weeks'), value: 'Every 2 Weeks' },
							{ label: __('Every 3 Weeks'), value: 'Every 3 Weeks' },
							{ label: __('Every 4 Weeks'), value: 'Every 4 Weeks' },
						]"
						:label="__('Frequency')"
						v-model="frequency"
						:disabled="!!props.shiftAssignmentName"
					/>
				</div>
			</div>

		</template>
		<template #actions>
			<div class="flex space-x-3 justify-end">
				<Dropdown v-if="props.shiftAssignmentName" :options="actions">
					<Button size="md" label="Delete" class="w-28 text-ink-red-7" />
				</Dropdown>
				<Button
					size="md"
					variant="solid"
					:disabled="dialog.actionDisabled"
					class="w-28"
					@click="dialog.action"
				>
					{{ dialog.button }}
				</Button>
			</div>
		</template>
	</Dialog>
	<Dialog v-model="showDeleteDialog" :title="deleteDialogOptions.title">
		<template #default>
			<div v-html="deleteDialogOptions.message" />
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button @click="showDeleteDialog = false">{{ __("Cancel") }}</Button>
				<Button variant="solid" :loading="deleting" @click="confirmDelete">
					{{ __("Confirm") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { reactive, ref, computed, watch } from "vue";
import {
	Button,
	Dialog,
	FormControl,
	Dropdown,
	createDocumentResource,
	createResource,
	createListResource,
} from "frappe-ui";
import { BFrappeLink } from "dokos-ui";
import { dayjs, raiseToast } from "./utils";

const __ = window.__;

// Escape dynamic values before they are concatenated into the delete-confirmation
// HTML (rendered via v-html). The surrounding markup (desk links, <b>) is static;
// only interpolated doc names / dates pass through here.
function esc(value: unknown): string {
	return String(value ?? "").replace(
		/[&<>"']/g,
		(c) =>
			({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c] as string,
	);
}

type Status = "Active" | "Inactive";

type Form = {
	[K in
		| "company"
		| "employee_name"
		| "department"
		| "employee"
		| "shift_type"
		| "shift_location"]: string | { value: string; label?: string };
} & {
	start_date: string;
	end_date: string;
	status: Status | { value: Status; label?: Status };
	schedule?: string;
};

interface Props {
	shiftAssignmentName?: string;
	selectedCell?: {
		employee: string;
		date: string;
	};
	employees?: {
		name: string;
		employee_name: string;
	}[];
}

const props = withDefaults(defineProps<Props>(), {
	employees: () => [],
});
const isOpen = defineModel<boolean>({ default: false });

const emit = defineEmits<{
	(e: "fetchEvents"): void;
}>();

const formObject: Form = {
	employee: "",
	company: "",
	employee_name: "",
	department: "",
	shift_type: "",
	start_date: "",
	shift_location: "",
	end_date: "",
	status: "Active",
	shift_schedule_assignment: "",
};

const repeatOnDaysObject = {
	Monday: false,
	Tuesday: false,
	Wednesday: false,
	Thursday: false,
	Friday: false,
	Saturday: false,
	Sunday: false,
};

const form = reactive({ ...formObject });
const repeatOnDays = reactive({ ...repeatOnDaysObject });

const shiftAssignment = ref();
const selectedDate = ref();
const frequency = ref("Every Week");
const showDeleteDialog = ref(false);
const deleting = ref(false);
const deleteDialogOptions = ref({ title: "", message: "", action: () => {} });

function finish() {
	isOpen.value = false;
	showDeleteDialog.value = false;
	emit("fetchEvents");
}

async function confirmDelete() {
	deleting.value = true;
	try {
		await deleteDialogOptions.value.action();
		showDeleteDialog.value = false;
	} catch {
		// Resource onError callbacks display a toast and leave the confirmation open.
	} finally {
		deleting.value = false;
	}
}

const dialog = computed(() => {
	if (props.shiftAssignmentName)
		return {
			title: `[${selectedDate.value}] Shift Assignment ${props.shiftAssignmentName}`,
			button: "Update",
			action: updateShiftAssigment,
			actionDisabled:
				form.status === shiftAssignment.value?.doc?.status &&
				form.end_date === shiftAssignment.value?.doc?.end_date,
		};
	return {
		title: __("New Shift Assignment"),
		button: __("Submit"),
		action: createShiftAssigment,
		actionDisabled: false,
	};
});

const actions = computed(() => {
	const options = [
		{
			label: __("Shift for {0}", [selectedDate.value]),
			onClick: () => {
				deleteDialogOptions.value = {
					title: __("Delete Shift?"),
					message: `This will remove Shift Assignment: <a href='/app/shift-assignment/${esc(
						props.shiftAssignmentName,
					)}' target='_blank'><u>${esc(
						props.shiftAssignmentName,
					)}</u></a> scheduled for <b>${esc(selectedDate.value)}</b>.`,
					action: () => deleteCurrentShift.submit(),
				};
				showDeleteDialog.value = true;
			},
		},
		{
			label: __("All Consecutive Shifts"),
			onClick: () => {
				const message_end = form.end_date
					? " " + __("to <b>{0}</b>", [esc(form.end_date)])
					: "";
				deleteDialogOptions.value = {
					title: __("Delete Shift Assignment?"),
					message: __(
						"This will delete Shift Assignment: <a href='/app/shift-assignment/{0}' target='_blank'><u>{0}</u></a> (scheduled from <b>{1}</b>{2}).",
						[esc(props.shiftAssignmentName), esc(form.start_date), message_end],
					),
					action: async () => {
						await shiftAssignment.value.setValue.submit({ docstatus: 2 });
						shiftAssignments.delete.submit(props.shiftAssignmentName);
					},
				};
				showDeleteDialog.value = true;
			},
		},
	];
	if (form.shift_schedule_assignment)
		options.push({
			label: __("Shift Schedule Assignment"),
			onClick: () => {
				deleteDialogOptions.value = {
					title: __("Delete Shift Schedule Assignment?"),
					message: __(
						"This will delete Shift Schedule Assignment: <a href='/app/shift-schedule-assignment/{0}' target='_blank'><u>{0}</u></a> and all the shifts associated with it.",
						[esc(form.shift_schedule_assignment)],
					),
					action: () => deleteShiftScheduleAssignment.submit(),
				};
				showDeleteDialog.value = true;
			},
		});
	return options;
});

const showShiftScheduleSettings = computed(() => {
	if (!form.start_date || dayjs(form.end_date).diff(dayjs(form.start_date), "d") < 7) {
		frequency.value = "Every Week";
		return false;
	}
	return true;
});

watch(
	isOpen,
	(val) => {
		if (!val) {
			Object.assign(form, formObject);
			Object.assign(repeatOnDays, repeatOnDaysObject);
			frequency.value = "Every Week";
			selectedDate.value = undefined;
			shiftAssignment.value = undefined;
			showDeleteDialog.value = false;
			return;
		}

		Object.assign(form, formObject);
		Object.assign(repeatOnDays, repeatOnDaysObject);
		frequency.value = "Every Week";
		showDeleteDialog.value = false;
		selectedDate.value = props.selectedCell?.date;

		if (props.shiftAssignmentName) {
			shiftAssignment.value = getShiftAssignment(props.shiftAssignmentName);
		} else {
			if (props.selectedCell) {
				form.employee = props.selectedCell.employee;
				form.start_date = props.selectedCell.date;
				form.end_date = props.selectedCell.date;
			}
		}
	},
);

watch(
	() => form.employee,
	(val) => {
		if (props.shiftAssignmentName) return;
		if (val) {
			employee.fetch();
		} else {
			form.employee_name = "";
			form.company = "";
			form.department = "";
		}
	},
);

watch(
	() => form.start_date,
	() => {
		Object.assign(repeatOnDays, repeatOnDaysObject);
		if (!form.start_date) return;
		const day = dayjs(form.start_date).format("dddd");
		repeatOnDays[day as keyof typeof repeatOnDays] = true;
	},
	{ immediate: true },
);

watch(
	() => form.shift_schedule_assignment,
	(val) => {
		if (val) shiftSchedule.fetch();
	},
);

const updateShiftAssigment = () => {
	updateShiftStatus.submit();
};

const createShiftAssigment = () => {
	if (!form.start_date || !form.end_date) {
		raiseToast("error", __("Start date and end date are required"));
		return;
	}
	if (!form.employee) {
		raiseToast("error", __("Employee is required"));
		return;
	}
	if (!form.shift_type) {
		raiseToast("error", __("Shift Type is required"));
		return;
	}

	if (
		showShiftScheduleSettings.value &&
		(Object.values(repeatOnDays).some((day) => !day) || frequency.value !== "Every Week")
	)
		createShiftAssignmentSchedule.submit();
	else insertShift.submit();
};

// RESOURCES

// Change only the day selected in the month grid, even when the assignment spans several days.
const updateShiftStatus = createResource({
	url: "hrms.api.roster.update_shift_status_for_date",
	makeParams: () => ({
		assignment: props.shiftAssignmentName,
		date: selectedDate.value,
		status: form.status,
	}),
	onSuccess() {
		raiseToast("success", __("Shift Assignment updated successfully!"));
		finish();
	},
	onError(error: { messages: string[] }) {
		raiseToast("error", error.messages?.[0] || __("Unable to update shift"));
	},
});

const getShiftAssignment = (name: string) =>
	createDocumentResource({
		doctype: "Shift Assignment",
		name: name,
		onSuccess: (data: Record<string, any>) => {
			Object.keys(form).forEach((key) => {
				form[key as keyof Form] = data[key];
			});
			if (form.shift_schedule_assignment) shiftSchedule.fetch();
		},
		onError(error: { messages: string[] }) {
			raiseToast("error", error.messages[0]);
		},
		setValue: {
			onSuccess() {
				raiseToast("success", __("Shift Assignment updated successfully!"));
				finish();
			},
			onError(error: { messages: string[] }) {
				raiseToast("error", error.messages[0]);
			},
		},
	});

const employee = createResource({
	url: "frappe.client.get_value",
	makeParams() {
		return {
			doctype: "Employee",
			fieldname: ["employee_name", "company", "department"],
			filters: { name: form.employee },
		};
	},
	onSuccess: (data: { [K in "employee_name" | "company" | "department"]: string }) => {
		form.employee_name = data.employee_name;
		form.company = data.company;
		form.department = data.department;
	},
	onError(error: { messages: string[] }) {
		raiseToast("error", error.messages[0]);
	},
});

const shiftSchedule = createResource({
	url: "hrms.api.roster.get_schedule_from_assignment",
	makeParams() {
		return { shift_schedule_assignment: form.shift_schedule_assignment };
	},
	auto: false,
	onSuccess: (data: { frequency: string; repeat_on_days: string[] }) => {
		frequency.value = data.frequency;
		for (const day in repeatOnDays) {
			repeatOnDays[day as keyof typeof repeatOnDays] = data.repeat_on_days.includes(day);
		}
	},
	onError(error: { messages: string[] }) {
		raiseToast("error", error.messages[0]);
	},
});

const shiftAssignments = createListResource({
	doctype: "Shift Assignment",
	insert: {
		onSuccess() {
			raiseToast("success", "Shift Assignment created successfully!");
			finish();
		},
		onError(error: { messages: string[] }) {
			raiseToast("error", error.messages[0]);
		},
	},
	delete: {
		onSuccess() {
			raiseToast("success", "Shift Assignment deleted successfully!");
			finish();
		},
		onError(error: { messages: string[] }) {
			raiseToast("error", error.messages[0]);
		},
	},
});

const insertShift = createResource({
	url: "hrms.api.roster.insert_shift",
	makeParams() {
		return {
			employee: form.employee,
			shift_type: form.shift_type,
			shift_location: form.shift_location,
			company: form.company,
			status: form.status,
			start_date: form.start_date,
			end_date: form.end_date,
		};
	},
	onSuccess: () => {
		raiseToast("success", "Shift Assignment created successfully!");
		finish();
	},
	onError(error: { messages: string[] }) {
		raiseToast("error", error.messages[0]);
	},
});

const deleteCurrentShift = createResource({
	url: "hrms.api.roster.break_shift",
	makeParams() {
		return {
			assignment: props.shiftAssignmentName,
			date: selectedDate.value,
		};
	},
	onSuccess: () => {
		raiseToast("success", "Shift deleted successfully!");
		finish();
	},
	onError(error: { messages: string[] }) {
		raiseToast("error", error.messages[0]);
	},
});

const createShiftAssignmentSchedule = createResource({
	url: "hrms.api.roster.create_shift_schedule_assignment",
	makeParams() {
		return {
			employee: form.employee,
			shift_type: form.shift_type,
			company: form.company,
			status: form.status,
			start_date: form.start_date,
			end_date: form.end_date,
			shift_location: form.shift_location,
			repeat_on_days: Object.keys(repeatOnDays).filter(
				(day) => repeatOnDays[day as keyof typeof repeatOnDays],
			),
			frequency: frequency.value,
		};
	},
	onSuccess: () => {
		raiseToast("success", "Shift Schedule Assignment created successfully!");
		finish();
	},
	onError(error: { messages: string[] }) {
		raiseToast("error", error.messages[0]);
	},
});

const deleteShiftScheduleAssignment = createResource({
	url: "hrms.api.roster.delete_shift_schedule_assignment",
	makeParams() {
		return { shift_schedule_assignment: form.shift_schedule_assignment };
	},
	onSuccess: () => {
		raiseToast("success", "Shift Schedule Assignment deleted successfully!");
		finish();
	},
	onError(error: { messages: string[] }) {
		raiseToast("error", error.messages[0]);
	},
});
</script>
