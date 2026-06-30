<script setup>
// Monthly attendance calendar for the current employee. Colour-codes each day
// by attendance status, marks shift days, and opens a detail dialog with the
// relevant action: quick check-in/out today, or an attendance request for a
// past day with no record.
import { ref, computed } from "vue";
import { createResource, Dialog, toast } from "frappe-ui";
import { ChevronLeft, ChevronRight, Clock } from "lucide-vue-next";
import dayjs from "@/utils/dayjs";
import { checkin, checkinStatus } from "@/data/attendance";
import AttendanceRequestDialog from "@/components/attendance/AttendanceRequestDialog.vue";

const firstOfMonth = ref(dayjs().date(1).startOf("day"));
const detailOpen = ref(false);
const selectedDate = ref(null); // "YYYY-MM-DD"

const showRequestDialog = ref(false);
const requestDefaults = ref(null);

const colorMap = {
	Present: "bg-green-500",
	"Work From Home": "bg-green-500",
	"Half Day": "bg-yellow-400",
	Absent: "bg-red-400",
	"On Leave": "bg-blue-400",
	Holiday: "bg-gray-300",
};
const summaryStatuses = ["Present", "Half Day", "Absent", "On Leave"];

// Resources — events are month-scoped, so refetch on navigation. Shifts span a
// range and are fetched once. Check-in state is shared with the page.
const calendarEvents = createResource({
	url: "hrms.api.get_attendance_calendar_events",
	makeParams: () => ({
		from_date: firstOfMonth.value.format("YYYY-MM-DD"),
		to_date: firstOfMonth.value.endOf("month").format("YYYY-MM-DD"),
	}),
	auto: true,
});
const shifts = createResource({
	url: "hrms.api.get_shifts",
	auto: true,
	transform: (data) =>
		(data || []).map((s) => ({
			...s,
			shift_timing: `${s.start_time?.slice(0, 5)} – ${s.end_time?.slice(0, 5)}`,
		})),
});

const events = computed(() => calendarEvents.data || {});
const summary = computed(() => {
	const counts = {};
	for (const status of Object.values(events.value)) {
		const key = status === "Work From Home" ? "Present" : status;
		counts[key] = (counts[key] || 0) + 1;
	}
	return counts;
});

const monthLabel = computed(() => firstOfMonth.value.format("MMMM YYYY"));
const leadingSpacers = computed(() => firstOfMonth.value.day());
const daysInMonth = computed(() => firstOfMonth.value.daysInMonth());

function dateStr(day) {
	return firstOfMonth.value.date(day).format("YYYY-MM-DD");
}
function eventOn(day) {
	return events.value[dateStr(day)] || null;
}
function shiftOn(date) {
	const target = dayjs(date);
	return (shifts.data || []).find((s) => {
		const start = dayjs(s.start_date);
		const end = s.end_date ? dayjs(s.end_date) : null;
		return target.isSameOrAfter(start, "day") && (!end || target.isSameOrBefore(end, "day"));
	});
}
function isToday(day) {
	return dateStr(day) === dayjs().format("YYYY-MM-DD");
}
function dayAriaLabel(day) {
	const human = firstOfMonth.value.date(day).format("D MMMM YYYY");
	const status = eventOn(day);
	return status ? `${human} — ${__(status)}` : `${human} — ${__("No record")}`;
}

const DAYS = [
	__("Sunday"),
	__("Monday"),
	__("Tuesday"),
	__("Wednesday"),
	__("Thursday"),
	__("Friday"),
	__("Saturday"),
].map((d) => Array.from(d.trim())[0]);

function prevMonth() {
	firstOfMonth.value = firstOfMonth.value.subtract(1, "month");
	calendarEvents.reload();
}
function nextMonth() {
	firstOfMonth.value = firstOfMonth.value.add(1, "month");
	calendarEvents.reload();
}

// Detail dialog
function openDay(day) {
	selectedDate.value = dateStr(day);
	detailOpen.value = true;
}
const selectedStatus = computed(() => events.value[selectedDate.value] || null);
const selectedShift = computed(() => (selectedDate.value ? shiftOn(selectedDate.value) : null));
const selectedDateLabel = computed(() =>
	selectedDate.value ? dayjs(selectedDate.value).format("dddd, D MMMM YYYY") : "",
);
const isSelectedToday = computed(() => selectedDate.value === dayjs().format("YYYY-MM-DD"));
const isSelectedPast = computed(() =>
	selectedDate.value ? dayjs(selectedDate.value).isBefore(dayjs().startOf("day")) : false,
);

const checkinAllowed = computed(() => checkinStatus.data?.allowed);
const nextLog = computed(() => checkinStatus.data?.next_log_type || "IN");
const lastPunch = computed(() => checkinStatus.data?.last?.time);

async function punch() {
	try {
		await checkin.submit({ log_type: nextLog.value });
		toast.success(nextLog.value === "IN" ? __("Checked in") : __("Checked out"));
		detailOpen.value = false;
		checkinStatus.reload();
		calendarEvents.reload();
	} catch (e) {
		toast.error(checkin.error?.messages?.[0] || __("Check-in failed"));
	}
}

function requestAttendance() {
	requestDefaults.value = { from_date: selectedDate.value, to_date: selectedDate.value };
	detailOpen.value = false;
	showRequestDialog.value = true;
}
function onRequestSubmitted() {
	requestDefaults.value = null;
	calendarEvents.reload();
}
</script>

<template>
	<section v-if="calendarEvents.data">
		<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-700">
			{{ __("Attendance calendar") }}
		</h3>

		<div class="rounded-lg border border-gray-200 bg-white p-4">
			<!-- Month navigation -->
			<div class="mb-4 flex items-center justify-between">
				<Button variant="ghost" :aria-label="__('Previous month')" @click="prevMonth">
					<ChevronLeft class="h-4 w-4" />
				</Button>
				<span class="text-sm font-semibold text-gray-900">{{ monthLabel }}</span>
				<Button variant="ghost" :aria-label="__('Next month')" @click="nextMonth">
					<ChevronRight class="h-4 w-4" />
				</Button>
			</div>

			<!-- Grid -->
			<div
				class="grid grid-cols-7 gap-y-2"
				role="grid"
				:aria-label="__('Attendance calendar')"
			>
				<div
					v-for="(day, i) in DAYS"
					:key="'dow-' + i"
					class="flex justify-center text-xs font-medium text-gray-500"
					role="columnheader"
				>
					{{ day }}
				</div>
				<div v-for="s in leadingSpacers" :key="'spacer-' + s" aria-hidden="true" />
				<div v-for="day in daysInMonth" :key="'day-' + day" class="flex justify-center">
					<button
						type="button"
						class="relative flex h-9 w-9 items-center justify-center rounded-full text-sm text-gray-800 transition hover:bg-gray-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-1"
						:class="[
							eventOn(day) ? colorMap[eventOn(day)] : '',
							isToday(day) ? 'ring-2 ring-blue-500 ring-offset-1' : '',
						]"
						:aria-label="dayAriaLabel(day)"
						@click="openDay(day)"
					>
						{{ day }}
						<span
							v-if="!eventOn(day) && shiftOn(dateStr(day))"
							class="absolute bottom-1 h-1 w-1 rounded-full bg-blue-400"
							aria-hidden="true"
						/>
					</button>
				</div>
			</div>

			<hr class="my-4 border-gray-100" />

			<!-- Summary -->
			<div class="grid grid-cols-4">
				<div
					v-for="status in summaryStatuses"
					:key="status"
					class="flex flex-col items-center gap-1"
				>
					<div class="flex items-center gap-1.5">
						<span
							class="h-3 w-3 rounded-full"
							:class="colorMap[status]"
							aria-hidden="true"
						/>
						<span class="text-xs font-medium text-gray-500">{{ __(status) }}</span>
					</div>
					<span class="text-base font-semibold text-gray-900">{{
						summary[status] || 0
					}}</span>
				</div>
			</div>
		</div>

		<!-- Day detail dialog -->
		<Dialog v-model="detailOpen" :options="{ title: selectedDateLabel }">
			<template #body-content>
				<div class="space-y-4">
					<!-- Status -->
					<div class="flex items-center justify-between">
						<span class="text-sm font-medium text-gray-500">
							{{ __("Attendance status") }}
						</span>
						<StatusBadge v-if="selectedStatus" :status="selectedStatus" />
						<span v-else class="text-sm text-gray-500">{{ __("No record") }}</span>
					</div>

					<!-- Shift -->
					<div v-if="selectedShift" class="rounded-lg bg-gray-50 p-3 text-sm">
						<div class="mb-1 flex items-center gap-1.5 font-semibold text-gray-700">
							<Clock class="h-4 w-4" />
							{{ __("Assigned shift") }}
						</div>
						<div class="flex justify-between">
							<span class="text-gray-500">{{ __("Shift type") }}</span>
							<span class="font-medium text-gray-900">{{
								selectedShift.shift_type
							}}</span>
						</div>
						<div class="flex justify-between">
							<span class="text-gray-500">{{ __("Timing") }}</span>
							<span class="font-medium text-gray-900">{{
								selectedShift.shift_timing
							}}</span>
						</div>
					</div>
					<p v-else class="text-sm italic text-gray-500">
						{{ __("No shift assigned for this day.") }}
					</p>

					<p
						v-if="isSelectedToday && checkinAllowed && lastPunch"
						class="text-center text-xs text-gray-400"
					>
						{{ __("Last punch at {0}", [dayjs(lastPunch).format("HH:mm")]) }}
					</p>
				</div>
			</template>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button
						v-if="isSelectedToday && checkinAllowed"
						variant="solid"
						:loading="checkin.loading"
						@click="punch"
					>
						{{ nextLog === "IN" ? __("Check in") : __("Check out") }}
					</Button>
					<Button
						v-else-if="
							isSelectedPast && (!selectedStatus || selectedStatus === 'Absent')
						"
						variant="solid"
						@click="requestAttendance"
					>
						{{ __("Submit attendance request") }}
					</Button>
				</div>
			</template>
		</Dialog>

		<AttendanceRequestDialog
			v-model="showRequestDialog"
			:defaults="requestDefaults"
			@submitted="onRequestSubmitted"
		/>
	</section>
</template>
