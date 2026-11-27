<template>
	<div class="space-y-3 xl:hidden" :class="loading && 'animate-pulse pointer-events-none'">
		<MultiSelect
			:options="employeeSearchOptions"
			v-model="employeeSearch"
			:placeholder="__('Search Employee')"
		/>
		<div class="overflow-hidden rounded-lg border border-outline-gray-2 bg-surface-white">
			<section v-for="day in daysOfMonth" :key="day.date" class="border-b border-outline-gray-1 last:border-b-0">
				<header class="sticky top-0 z-[5] bg-surface-gray-2">
					<button
						type="button"
						class="flex w-full items-center justify-between gap-2 px-3 py-3 text-left"
						:aria-expanded="expandedDay === day.date"
						:aria-controls="`planning-day-${day.date}`"
						@click="toggleDay(day.date)"
					>
						<span class="min-w-0">
							<span class="block text-sm font-semibold text-ink-gray-8">
								{{ __(day.dayName) }} {{ dayjs(day.date).format("D MMMM") }}
							</span>
							<span class="block text-xs text-ink-gray-5">
								{{ employeesWithEvents(day.date).length }} {{ __("employees") }}
							</span>
						</span>
						<ChevronDown
							class="h-4 w-4 shrink-0 text-ink-gray-5 transition-transform"
							:class="expandedDay === day.date && 'rotate-180'"
						/>
					</button>
				</header>
				<div v-if="expandedDay === day.date" :id="`planning-day-${day.date}`">
					<div v-if="employeesWithEvents(day.date).length" class="divide-y divide-outline-gray-1">
						<article v-for="employee in employeesWithEvents(day.date)" :key="employee.name" class="space-y-2.5 p-3">
						<div class="flex min-w-0 items-center gap-2.5">
							<Avatar :label="employee.employee_name" :image="employee.image" size="sm" />
							<div class="min-w-0 flex-1">
								<p class="truncate text-sm font-semibold text-ink-gray-9">{{ employee.employee_name }}</p>
								<p v-if="employee.designation" class="truncate text-xs text-ink-gray-5">{{ employee.designation }}</p>
								<p v-if="employee.contract_hours_by_weekday" class="text-xs text-ink-gray-5" :title="__('Scheduled hours / contract hours')">{{ formatHours(scheduledHours(employee)) }} h / {{ formatHours(contractHours(employee)) }} h</p>
							</div>
						</div>
						<div class="space-y-2 pl-10">
							<div v-if="events.data?.[employee.name]?.[day.date]?.holiday" class="rounded-md border border-outline-blue-2 bg-surface-blue-1 px-3 py-2 text-sm text-ink-blue-7">
								{{ events.data[employee.name][day.date].holiday.weekly_off ? __("Weekly Off") : events.data[employee.name][day.date].holiday.description }}
							</div>
							<button
								v-for="leave in events.data?.[employee.name]?.[day.date]?.leave || []"
								:key="leave.leave"
								type="button"
								class="flex min-h-11 w-full items-center justify-between gap-2 rounded-md border border-outline-gray-2 bg-surface-white px-3 py-2 text-left"
								:class="leave.status === 'Open' && 'border-dashed border-orange-300'"
								@click="openLeaveDialog(leave)"
							>
								<span class="min-w-0 truncate text-sm font-medium text-ink-gray-8">{{ leave.leave_type }}</span>
								<span class="shrink-0 text-xs text-ink-gray-5">{{ leave.status === "Open" ? __("Pending Request") : __("Approved") }}</span>
							</button>
							<template v-for="shift in events.data?.[employee.name]?.[day.date]?.shift || []" :key="shift.name">
							<button
								type="button"
								class="min-h-11 w-full rounded-md border-2 px-3 py-2 text-left"
								:class="shift.status === 'Inactive' && 'border-dashed'"
								:style="{
									borderColor: colors[shift.color as Color][200],
									backgroundColor: shift.status === 'Active' ? (currentTheme === 'dark' ? colors[shift.color as Color][800] : colors[shift.color as Color][50]) : 'var(--surface-white)',
								}"
								@click="openShiftAssignment(shift.name, employee.name, day.date)"
							>
								<span class="block truncate text-sm font-semibold text-ink-gray-9">{{ shift.shift_type }}</span>
								<span class="mt-1 block text-xs text-ink-gray-6">{{ shift.start_time }}–{{ shift.end_time }}<span v-if="shift.shift_location"> · {{ shift.shift_location }}</span></span>
							</button>
							<Button v-if="!props.readOnly" variant="ghost" class="w-full justify-start" :aria-label="__('Move shift {0} for {1} on {2}', [shift.shift_type, employee.employee_name, dayjs(day.date).format('LL')])" @click="openMoveDialog(shift.name, employee.name, day.date)">{{ __('Move shift') }}</Button>
							</template>
						</div>
						</article>
					</div>
					<p v-else class="px-3 py-4 text-center text-sm text-ink-gray-5">{{ __("No scheduled events") }}</p>
				</div>
			</section>
		</div>
	</div>

	<div class="hidden overflow-auto rounded-lg border max-h-[45rem] xl:block" :class="loading && 'animate-pulse pointer-events-none'">
		<table
			class="border-separate border-spacing-0"
			:class="viewMode === 'week' && 'w-full table-fixed'"
		>
			<thead>
				<tr class="sticky top-0 bg-[var(--surface-white)] z-10">
					<!-- Employee Search -->
					<th class="w-64 p-2 border-b">
						<MultiSelect
							:options="employeeSearchOptions"
							v-model="employeeSearch"
							:placeholder="__('Search Employee')"
						/>
					</th>

					<!-- Day/Date Row -->
					<th
						v-for="(day, idx) in daysOfMonth"
						:key="idx"
						class="font-medium border-b"
						:class="{ 'border-l': idx }"
					>
						{{ __(day.dayName) }} {{ dayjs(day.date).format("DD") }}
					</th>
				</tr>
			</thead>

			<tbody>
				<tr v-for="(employee, rowIdx) in employees" :key="employee.name">
					<!-- Employee Column -->
					<td
						v-if="
						!employeeSearch?.length || employeeSearch.includes(employee?.name)
						"
						class="w-64 px-2 py-2 z-[5]"
						:class="{ 'border-t': rowIdx }"
					>
						<div class="flex" :class="!employee.designation && 'items-center'">
							<Avatar
								:label="employee.employee_name"
								:image="employee.image"
								size="lg"
							/>
							<div class="flex flex-col ml-2 my-0.5 truncate">
								<div class="truncate text-base font-medium">
									{{ employee.employee_name }}
								</div>
								<div class="mt-auto text-xs text-ink-gray-5 truncate">
									{{ employee.designation }}
								</div>
								<div v-if="employee.contract_hours_by_weekday" class="text-xs text-ink-gray-5" :title="__('Scheduled hours / contract hours')">
									{{ formatHours(scheduledHours(employee)) }} h / {{ formatHours(contractHours(employee)) }} h
								</div>
							</div>
						</div>
					</td>

					<!-- Events -->
					<td
						v-if="
						!employeeSearch?.length || employeeSearch.includes(employee?.name)
						"
						v-for="(day, colIdx) in daysOfMonth"
						:key="colIdx"
						class="p-1.5"
						:class="{
							'border-l': colIdx,
							'border-t': rowIdx,
							'align-top': events.data?.[employee.name]?.[day.date],
							'align-middle bg-surface-blue-1':
								events.data?.[employee.name]?.[day.date]?.holiday,
							'align-middle bg-surface-pink-1':
								events.data?.[employee.name]?.[day.date]?.leave?.length,
							'bg-surface-gray-2':
								dropCell.employee === employee.name &&
								dropCell.date === day.date &&
								!hasSameShift(employee.name, day.date),
						}"
						@mouseenter="
							hoveredCell.employee = employee.name;
							hoveredCell.date = day.date;
						"
						@mouseleave="
							hoveredCell.employee = '';
							hoveredCell.date = '';
						"
						@dragover.prevent
						@dragenter="
							dropCell.employee = employee.name;
							dropCell.date = day.date;
						"
						@drop="handleDrop(employee.name, day.date)"
					>
						<div class="group flex flex-col space-y-1.5 translate-x-0 translate-y-0">
							<!-- Holiday -->
							<div
								v-if="events.data?.[employee.name]?.[day.date]?.holiday"
								class="blocked-cell"
							>
								<strong
									v-if="events.data[employee.name][day.date].holiday.weekly_off"
								>
									{{ __("WO") }}
								</strong>
								<span v-else>
									{{ events.data[employee.name][day.date].holiday.description }}
								</span>
							</div>

							<!-- Leave -->
							<div
								v-else-if="events.data?.[employee.name]?.[day.date]?.leave?.length"
								class="flex flex-col space-y-1.5"
							>
								<div
									v-for="leave in events.data[employee.name][day.date].leave"
									:key="leave.leave"
									class="rounded border-2 p-2 cursor-pointer"
									:class="
										leave.status === 'Open'
											? 'border-dashed border-orange-300'
											: 'border-outline-gray-2'
									"
									@click.stop="openLeaveDialog(leave)"
								>
									<div class="truncate mb-1.5 text-base font-medium">
										{{ leave.leave_type }}
									</div>

									<div class="text-xs text-ink-gray-5">
										{{
											leave.status === "Open"
												? __("Pending Request")
												: __("Approved")
										}}
									</div>
								</div>
							</div>

							<!-- Shifts -->
							<template v-for="shift in events.data?.[employee.name]?.[day.date]?.shift || []" :key="shift.name">
							<div
								@mouseenter="
									hoveredCell.shift = shift.name;
									hoveredCell.shift_type = shift.shift_type;
									hoveredCell.shift_location = shift.shift_location;
									hoveredCell.shift_status = shift.status;
								"
								@mouseleave="
									hoveredCell.shift = '';
									hoveredCell.shift_type = '';
									hoveredCell.shift_location = '';
									hoveredCell.shift_status = '';
								"
								@dragenter="dropCell.shift = shift.name"
								@dragleave="dropCell.shift = ''"
								:draggable="!props.readOnly"
								:role="props.readOnly ? 'group' : 'button'"
								:tabindex="props.readOnly ? undefined : 0"
								:aria-label="!props.readOnly ? __('Edit shift {0} for {1} on {2}', [shift.shift_type, employee.employee_name, dayjs(day.date).format('D MMMM YYYY')]) : undefined"
								@dragstart="onDragstart($event, shift.name, day.date)"
								@dragend="onDragend"
								@keydown.enter.prevent="openShiftAssignment(shift.name, employee.name, day.date)"
								@keydown.space.prevent="openShiftAssignment(shift.name, employee.name, day.date)"
				class="rounded border-2 p-1.5"
								:class="[
									!props.readOnly && 'cursor-pointer',
									'focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4',
									shift.status === 'Inactive' && 'border-dashed',
									dropCell.employee === employee.name &&
										dropCell.date === day.date &&
										dropCell.shift === shift.name &&
										!hasSameShift(employee.name, day.date) &&
										'scale-105',
									hoveredCell.employee === employee.name &&
										hoveredCell.date === day.date &&
										hoveredCell.shift === shift.name &&
										dropCell.employee &&
										'opacity-0',
								]"
								:style="{
									borderColor:
										hoveredCell.shift === shift.name &&
										hoveredCell.date === day.date
											? colors[shift.color as Color][300]
											: colors[shift.color as Color][200],
									backgroundColor:
										shift.status === 'Active'
											? currentTheme === 'dark'
												? colors[shift.color as Color][800]
												: colors[shift.color as Color][50]
											: 'var(--surface-white)',
								}"
								@click="openShiftAssignment(shift.name, employee.name, day.date)"
							>
								<div
					class="truncate pointer-events-none text-sm font-medium"
								>
									{{ shift["shift_type"] }}
								</div>

								<div
					class="text-xs pointer-events-none"
									:class="
										currentTheme === 'dark'
											? 'text-ink-gray-8'
											: 'text-ink-gray-5'
									"
								>
					<div class="truncate">
						{{ shift["start_time"] }}–{{ shift["end_time"] }}<span v-if="shift['shift_location']"> · {{ shift["shift_location"] }}</span>
					</div>

								</div>
							</div>
							<Button v-if="!props.readOnly" variant="ghost" class="-mt-1 mb-1 w-full justify-start opacity-70 hover:opacity-100 focus-visible:opacity-100" :aria-label="__('Move shift {0} for {1} on {2}', [shift.shift_type, employee.employee_name, dayjs(day.date).format('LL')])" @click="openMoveDialog(shift.name, employee.name, day.date)">{{ __('Move shift') }}</Button>
							</template>

							<!-- Add Shift -->
							<Button
								v-if="!props.readOnly"
								variant="outline"
								icon="lucide-plus"
								class="border-2 active:bg-[var(--surface-white)] w-full"
								:aria-label="__('Add shift for {0} on {1}', [employee.employee_name, dayjs(day.date).format('LL')])"
								:class="[
									hoveredCell.employee === employee.name &&
									hoveredCell.date === day.date &&
									!dropCell.employee
										? 'opacity-100'
										: 'opacity-0 group-hover:opacity-100 group-focus-within:opacity-100',
									'focus-visible:opacity-100 focus-visible:ring-2 focus-visible:ring-outline-gray-4',
								]"
								@click="
									shiftAssignment = '';
									selectedShiftCell = { employee: employee.name, date: day.date };
									showShiftAssignmentDialog = true;
								"
							/>
						</div>
					</td>
				</tr>
			</tbody>
		</table>
	</div>

	<ShiftAssignmentDialog
		v-if="!props.readOnly"
		v-model="showShiftAssignmentDialog"
		:shiftAssignmentName="shiftAssignment"
		:selectedCell="selectedShiftCell"
		:employees="employees"
		@fetchEvents="events.fetch()"
	/>
	<MoveShiftDialog
		v-if="!props.readOnly"
		v-model="showMoveDialog"
		:source-employee="moveSourceEmployee"
		:source-date="sourceDate"
		:employees="employees"
		:days="daysOfMonth"
		:events="events.data || {}"
		:loading="swapShift.loading"
		@move="submitMove"
	/>

	<Dialog
		v-model="showLeaveDialog"
		:title="selectedLeave?.leave_type || __('Leave')"
	>
		<template #default>
			<div v-if="selectedLeave" class="space-y-4">
				<dl class="space-y-2 rounded-lg bg-surface-gray-2 p-3 text-sm">
					<div class="flex justify-between">
						<dt class="text-ink-gray-5">{{ __("Status") }}</dt>
						<dd class="font-medium text-ink-gray-9">
							{{
								selectedLeave.status === "Open"
									? __("Pending Request")
									: __("Approved")
							}}
						</dd>
					</div>

					<div class="flex justify-between">
						<dt class="text-ink-gray-5">{{ __("From") }}</dt>
						<dd class="font-medium text-ink-gray-9">
							{{ selectedLeave.from_date }}
						</dd>
					</div>

					<div class="flex justify-between">
						<dt class="text-ink-gray-5">{{ __("To") }}</dt>
						<dd class="font-medium text-ink-gray-9">
							{{ selectedLeave.to_date }}
						</dd>
					</div>
				</dl>
			</div>
		</template>

		<template #actions>
			<div class="flex justify-end gap-2">
				<Button
					v-if="!props.readOnly && selectedLeave?.status === 'Open'"
					variant="outline"
					:loading="rejectRequest.loading"
					@click="rejectLeave"
				>
					{{ __("Reject") }}
				</Button>

				<Button
					v-if="!props.readOnly && selectedLeave?.status === 'Open'"
					variant="solid"
					:loading="approveRequest.loading"
					@click="approveLeave"
				>
					{{ __("Approve") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { ChevronDown } from "lucide-vue-next";
import colors from "tailwindcss/colors";
import {
	Avatar,
	MultiSelect,
	Button,
	Dialog,
	createResource,
} from "frappe-ui";
import AppIcon from "@/components/AppIcon.vue";
import { approveRequest, rejectRequest } from "@/data/requests";
import { currentTheme } from "@/data/theme";
import { Dayjs } from "dayjs";

import { dayjs, raiseToast } from "./utils";
import type { EmployeeFilters, ShiftFilters } from "./types";
import ShiftAssignmentDialog from "./ShiftAssignmentDialog.vue";
import MoveShiftDialog from "./MoveShiftDialog.vue";

interface Holiday {
	holiday: string;
	description: string;
	weekly_off: 0 | 1;
}

interface HolidayWithDate extends Holiday {
	holiday_date: string;
}

interface Leave {
	leave: string;
	leave_type: string;
	status: string;
	from_date: string;
	to_date: string;
	include_holiday: boolean | 0 | 1;
}

interface LeaveApplication extends Leave {}

type Color =
	| "blue"
	| "cyan"
	| "fuchsia"
	| "green"
	| "lime"
	| "orange"
	| "pink"
	| "red"
	| "violet"
	| "yellow";

type Shift = {
	[K in
		| "name"
		| "shift_type"
		| "status"
		| "start_time"
		| "end_time"
		| "shift_location"]: string;
} & {
	color: Color;
};

interface ShiftAssignment extends Shift {
	start_date: string;
	end_date: string;
}

type Events = Record<
	string,
	(HolidayWithDate | LeaveApplication | ShiftAssignment)[]
>;

interface DateEvents {
	holiday?: Holiday;
	leave?: Leave[];
	shift?: Shift[];
}

type MappedEvents = Record<string, Record<string, DateEvents>>;

const props = defineProps<{
	firstOfMonth: Dayjs;
	viewMode?: "month" | "week";
	employees: Array<{
		[K in "name" | "employee_name" | "designation" | "image"]: string;
	} & { contract_hours_by_weekday?: Record<string, number> }>;
	employeeFilters: { [K in keyof EmployeeFilters]?: string };
	shiftFilters: { [K in keyof ShiftFilters]?: string };
	eventsUrl?: string;
	readOnly?: boolean;
}>();

const loading = ref(true);
const employeeSearch = ref<string[]>([]);
const expandedDay = ref<string | null>(null);
const shiftAssignment = ref<string>();
const selectedShiftCell = ref({ employee: "", date: "" });
const showShiftAssignmentDialog = ref(false);
const showMoveDialog = ref(false);
const moveSourceEmployee = ref("");
const showLeaveDialog = ref(false);
const selectedLeave = ref<Leave | null>(null);

const hoveredCell = ref({
	employee: "",
	date: "",
	shift: "",
	shift_type: "",
	shift_location: "",
	shift_status: "",
});

const sourceShift = ref("");
const sourceDate = ref("");

const dropCell = ref({
	employee: "",
	date: "",
	shift: "",
});

const onDragstart = (event: DragEvent, shiftName: string, date: string) => {
	if (event.dataTransfer) {
		event.dataTransfer.effectAllowed = 'move';
	}
	sourceShift.value = shiftName;
	sourceDate.value = date;
};

function openShiftAssignment(shiftName: string, employee: string, date: string) {
	if (props.readOnly) return;
	shiftAssignment.value = shiftName;
	selectedShiftCell.value = { employee, date };
	showShiftAssignmentDialog.value = true;
}

function openMoveDialog(shiftName: string, employee: string, date: string) {
	if (props.readOnly) return;
	sourceShift.value = shiftName;
	sourceDate.value = date;
	moveSourceEmployee.value = employee;
	dropCell.value = { employee, date, shift: "" };
	showMoveDialog.value = true;
}

function submitMove(target: { employee: string; date: string; shift: string }) {
	dropCell.value = target;
	loading.value = true;
	swapShift.submit();
}

function handleDrop(employee: string, date: string) {
	if (!props.readOnly) onDrop(employee, date);
}

const onDragend = () => {
	dropCell.value = { employee: "", date: "", shift: "" };
	sourceShift.value = "";
	sourceDate.value = "";
};

const onDrop = (employeeName: string, date: string) => {
	if (hasSameShift(employeeName, date)) return;
	if (!sourceShift.value || !sourceDate.value) return;
	if (!dropCell.value.employee || !dropCell.value.date) return;
	if (sourceShift.value === dropCell.value.shift) return;

	loading.value = true;
	swapShift.submit();
};

const daysOfMonth = computed(() => {
	const daysOfMonth = [];
	const dayCount = props.viewMode === "week" ? 7 : props.firstOfMonth.daysInMonth();

	for (let i = 0; i < dayCount; i++) {
		const date = props.viewMode === "week" ? props.firstOfMonth.add(i, "day") : props.firstOfMonth.date(i + 1);

		daysOfMonth.push({
			dayName: date.format("ddd"),
			date: date.format("YYYY-MM-DD"),
		});
	}

	return daysOfMonth;
});

const contractHours = (employee: (typeof props.employees)[number]) =>
	daysOfMonth.value.reduce((total, day) => {
		const date = dayjs(day.date);
		if (events.data?.[employee.name]?.[day.date]?.holiday) return total;
		return total + Number(employee.contract_hours_by_weekday?.[date.format("dddd").toLowerCase()] || 0);
	}, 0);

const scheduledHours = (employee: (typeof props.employees)[number]) =>
	daysOfMonth.value.reduce((total, day) => {
		const shifts = events.data?.[employee.name]?.[day.date]?.shift || [];
		return total + shifts.reduce((dayTotal, shift) => {
			const [startHour, startMinute] = shift.start_time.split(":").map(Number);
			const [endHour, endMinute] = shift.end_time.split(":").map(Number);
			let duration = endHour * 60 + endMinute - (startHour * 60 + startMinute);
			if (duration < 0) duration += 24 * 60;
			return dayTotal + duration / 60;
		}, 0);
	}, 0);

const formatHours = (hours: number) =>
	new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 }).format(hours);

const employeeSearchOptions = computed(() => {
	return props.employees.map(
		(employee: { name: string; employee_name: string }) => ({
			value: employee.name,
			label: `${employee.name}: ${employee.employee_name}`,
		}),
	);
});

const employeesWithEvents = (date: string) =>
	props.employees.filter((employee) => {
		if (employeeSearch.value.length && !employeeSearch.value.includes(employee.name)) return false;
		const day = events.data?.[employee.name]?.[date];
		return !!(day?.holiday || day?.leave?.length || day?.shift?.length);
	});

const toggleDay = (date: string) => {
	expandedDay.value = expandedDay.value === date ? null : date;
};

watch(
	() => [props.firstOfMonth, props.viewMode, props.employeeFilters, props.shiftFilters],
	() => {
		loading.value = true;
		events.fetch();
	},
	{ deep: true },
);

watch(loading, (val) => {
	if (!val) {
		dropCell.value = { employee: "", date: "", shift: "" };
	}
});

const hasSameShift = (employee: string, day: string) =>
	Array.isArray(events.data?.[employee]?.[day]?.shift) &&
	events.data?.[employee]?.[day].shift.some(
		(shift: Shift) =>
			shift.shift_type === hoveredCell.value.shift_type &&
			shift.shift_location === hoveredCell.value.shift_location &&
			shift.status === hoveredCell.value.shift_status,
	);

const openLeaveDialog = (leave: Leave) => {
	selectedLeave.value = leave;
	showLeaveDialog.value = true;
};

const closeLeaveDialog = () => {
	showLeaveDialog.value = false;
	selectedLeave.value = null;
};

const approveLeave = async () => {
	if (!selectedLeave.value) return;

	try {
		await approveRequest.submit({
			doctype: "Leave Application",
			name: selectedLeave.value.leave,
		});

		raiseToast("success", __("Leave approved"));

		await events.fetch();
		closeLeaveDialog();
	} catch (error: any) {
		raiseToast(
			"error",
			error?.messages?.[0] || __("Error approving leave"),
		);
	}
};

const rejectLeave = async () => {
	if (!selectedLeave.value) return;

	try {
		await rejectRequest.submit({
			doctype: "Leave Application",
			name: selectedLeave.value.leave,
		});

		raiseToast("success", __("Leave rejected"));

		await events.fetch();
		closeLeaveDialog();
	} catch (error: any) {
		raiseToast(
			"error",
			error?.messages?.[0] || __("Error rejecting leave"),
		);
	}
};

// RESOURCES

const events = createResource({
	url: props.eventsUrl || "hrms.api.roster.get_events",
	auto: true,

	makeParams() {
		return {
			month_start: props.firstOfMonth.format("YYYY-MM-DD"),
			month_end: (props.viewMode === "week" ? props.firstOfMonth.add(6, "day") : props.firstOfMonth.endOf("month")).format("YYYY-MM-DD"),
			employee_filters: props.employeeFilters,
			shift_filters: props.shiftFilters,
		};
	},

	onSuccess() {
		loading.value = false;
	},

	onError(error: { messages: string[] }) {
		raiseToast("error", error.messages[0]);
	},

	transform: (data: Events) => {
		const mappedEvents: MappedEvents = {};

		for (const employee in data) {
			mapEventsToDates(data, mappedEvents, employee);
		}

		return mappedEvents;
	},
});

defineExpose({ events });

const swapShift = createResource({
	url: "hrms.api.roster.swap_shift",

	makeParams() {
		return {
			src_shift: sourceShift.value,
			src_date: sourceDate.value,
			tgt_employee: dropCell.value.employee,
			tgt_date: dropCell.value.date,
			tgt_shift: dropCell.value.shift,
		};
	},

	onSuccess: () => {
		raiseToast(
			"success",
			`Shift ${
				dropCell.value.shift ? "swapped" : "moved"
			} successfully!`,
		);
		events.fetch();
		sourceShift.value = "";
		sourceDate.value = "";
	},

	onError(error: { messages: string[] }) {
		loading.value = false;
		raiseToast("error", error.messages[0]);
	},
});

const mapEventsToDates = (
	data: Events,
	mappedEvents: MappedEvents,
	employee: string,
) => {
	mappedEvents[employee] = {};

	for (const day of daysOfMonth.value) {
		const date = dayjs(day.date);
		const key = day.date;

		mappedEvents[employee][key] = {
			leave: [],
		};

		for (const event of Object.values(data[employee])) {
			let result;

			if ("holiday" in event) {
				result = handleHoliday(event, date);

				if (result) {
					mappedEvents[employee][key].holiday = result;
				}
			} else if ("leave" in event) {
				result = handleLeave(event, date);

				if (result) {
					if (!Array.isArray(mappedEvents[employee][key].leave)) {
						mappedEvents[employee][key].leave = [];
					}

					mappedEvents[employee][key].leave.push(result);
				}
			} else {
				handleShifts(event, date, mappedEvents, employee, key);
			}
		}

		const dayEvents = mappedEvents[employee][key];
		if (dayEvents.holiday && dayEvents.leave?.length) {
			const leavesCountingHoliday = dayEvents.leave.filter((leave) => leave.include_holiday);
			if (leavesCountingHoliday.length) {
				dayEvents.leave = leavesCountingHoliday;
				delete dayEvents.holiday;
			} else {
				dayEvents.leave = [];
			}
		}

		sortShiftsByStartTime(mappedEvents, employee, key);
	}
};

const handleHoliday = (event: HolidayWithDate, date: Dayjs) => {
	if (date.isSame(event.holiday_date)) {
		return {
			holiday: event.holiday,
			description: event.description,
			weekly_off: event.weekly_off,
		};
	}
};

const handleLeave = (event: LeaveApplication, date: Dayjs) => {
	if (
		dayjs(event.from_date).isSameOrBefore(date) &&
		dayjs(event.to_date).isSameOrAfter(date)
	) {
		return {
			leave: event.leave,
			leave_type: event.leave_type,
			status: event.status,
			from_date: event.from_date,
			to_date: event.to_date,
			include_holiday: event.include_holiday,
		};
	}
};

const handleShifts = (
	event: ShiftAssignment,
	date: Dayjs,
	mappedEvents: MappedEvents,
	employee: string,
	key: string,
) => {
	if (
		dayjs(event.start_date).isSameOrBefore(date) &&
		(dayjs(event.end_date).isSameOrAfter(date) || !event.end_date)
	) {
		if (!Array.isArray(mappedEvents[employee][key].shift)) {
			mappedEvents[employee][key].shift = [];
		}

		mappedEvents[employee][key].shift.push({
			name: event.name,
			shift_type: event.shift_type,
			shift_location: event.shift_location,
			status: event.status,
			start_time: dayjs(event.start_time, "hh:mm:ss").format("HH:mm"),
			end_time: dayjs(event.end_time, "hh:mm:ss").format("HH:mm"),
			color: event.color.toLowerCase() as Color,
		});
	}
};

const sortShiftsByStartTime = (
	mappedEvents: MappedEvents,
	employee: string,
	key: string,
) => {
	const entry = mappedEvents[employee][key];

	if (
		entry &&
		typeof entry === "object" &&
		"shift" in entry &&
		Array.isArray(entry.shift)
	) {
		entry.shift.sort((a: Shift, b: Shift) =>
			a.start_time.localeCompare(b.start_time),
		);
	}
};

/* FOR TRANSLATIONS */
/*
	__("Sun")
	__("Mon")
	__("Tue")
	__("Wed")
	__("Thu")
	__("Fri")
	__("Sat")
*/
</script>

<style>
th,
td {
	@apply max-w-36 min-w-36;
	font-size: 0.875rem;
}

th:first-child,
td:first-child {
	@apply sticky left-0 max-w-64 min-w-64 bg-[var(--surface-white)] border-r;
}

.blocked-cell {
	@apply text-sm text-ink-gray-5 text-center p-2;
}

.pending-cell {
	@apply text-sm text-ink-gray-5 text-center p-2 bg-surface-gray-2;
}

.blocked-cell-approved {
	@apply text-sm text-ink-gray-8 font-medium;
}

.blocked-cell-pending {
	@apply text-sm text-ink-gray-6;
}
</style>
