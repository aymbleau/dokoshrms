<script setup>
import { ref, computed } from "vue";
import { createResource, Dialog, toast } from "frappe-ui";
import { ChevronLeft, ChevronRight, CalendarDays, Clock, MapPin } from "lucide-vue-next";
import dayjs from "@/utils/dayjs";
import { session } from "@/data/session";
import { statusSoft } from "@/data/statusColors";
import SectionCard from "@/components/SectionCard.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";

const firstOfMonth = ref(dayjs().date(1).startOf("day"));
const detailOpen = ref(false);
const selectedDate = ref(null);
const selectedEvent = ref(null);
const selectedEventType = ref(null);

const planning = createResource({
	url: "hrms.api.dokosrh.get_employee_planning",
	makeParams: () => ({
		month_start: firstOfMonth.value.format("YYYY-MM-DD"),
		month_end: firstOfMonth.value.endOf("month").format("YYYY-MM-DD"),
	}),
	auto: true,
});
defineExpose({ reload: () => planning.reload() });

const leavesMap = computed(() => {
	const map = {};
	for (const leave of planning.data?.leaves || []) {
		let cursor = dayjs(leave.from_date);
		const end = dayjs(leave.to_date);
		while (cursor.isSameOrBefore(end, "day")) {
			if (!map[cursor.format("YYYY-MM-DD")]) map[cursor.format("YYYY-MM-DD")] = { leaves: [], shifts: [] };
			map[cursor.format("YYYY-MM-DD")].leaves.push(leave);
			cursor = cursor.add(1, "day");
		}
	}
	return map;
});

const shiftsMap = computed(() => {
	const map = {};
	for (const shift of planning.data?.shifts || []) {
		let cursor = dayjs(shift.start_date);
		const end = shift.end_date ? dayjs(shift.end_date) : dayjs(shift.start_date).add(1, "year");
		while (cursor.isSameOrBefore(end, "day")) {
			if (!map[cursor.format("YYYY-MM-DD")]) map[cursor.format("YYYY-MM-DD")] = { leaves: [], shifts: [] };
			map[cursor.format("YYYY-MM-DD")].shifts.push(shift);
			cursor = cursor.add(1, "day");
		}
	}
	return map;
});

const checkinsMap = computed(() => {
	const map = {};
	for (const checkin of planning.data?.checkins || []) {
		const date = checkin.user_date || dayjs(checkin.time).format("YYYY-MM-DD");
		if (!map[date]) map[date] = [];
		map[date].push(checkin);
	}
	return map;
});
const todaysCheckins = computed(() => checkinsMap.value[dayjs().format("YYYY-MM-DD")] || []);

const combinedMap = computed(() => {
	const map = {};
	const allDates = new Set([
		...Object.keys(leavesMap.value),
		...Object.keys(shiftsMap.value),
		...Object.keys(checkinsMap.value),
	]);
	for (const date of allDates) {
		map[date] = {
			leaves: leavesMap.value[date]?.leaves || [],
			shifts: shiftsMap.value[date]?.shifts || [],
			checkins: checkinsMap.value[date] || [],
		};
	}
	return map;
});

const monthLabel = computed(() => firstOfMonth.value.format("MMMM YYYY"));
const leadingSpacers = computed(() => firstOfMonth.value.day());
const daysInMonth = computed(() => firstOfMonth.value.daysInMonth());

function dateStr(day) {
	return firstOfMonth.value.date(day).format("YYYY-MM-DD");
}
function eventsOn(day) {
	return combinedMap.value[dateStr(day)] || { leaves: [], shifts: [], checkins: [] };
}
function isToday(day) {
	return dateStr(day) === dayjs().format("YYYY-MM-DD");
}
function leaveColor(status) {
	return statusSoft(status);
}
function dayAriaLabel(day) {
	const human = firstOfMonth.value.date(day).format("D MMMM YYYY");
	const ev = eventsOn(day);
	const labels = [];
	if (ev.leaves.length) {
		const leave = ev.leaves[0];
		labels.push(`${__(leave.leave_type)}, ${__(leave.status)}`);
	}
	if (ev.shifts.length) {
		const shift = ev.shifts[0];
		labels.push(`${__(shift.shift_type)}, ${shift.start_time}–${shift.end_time}`);
	}
	if (ev.checkins.length) {
		labels.push(
			ev.checkins
				.map((c) => `${c.log_type} ${c.user_time || dayjs(c.time).format("HH:mm")}`)
				.join(", "),
		);
	}
	return labels.length ? `${human} — ${labels.join("; ")}` : `${human} — ${__("No event")}`;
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
	planning.reload();
}
function nextMonth() {
	firstOfMonth.value = firstOfMonth.value.add(1, "month");
	planning.reload();
}

function openDay(day) {
	const date = dateStr(day);
	const ev = eventsOn(day);
	if (ev.leaves.length || ev.shifts.length || ev.checkins.length) {
		selectedDate.value = date;
		if (ev.leaves.length) {
			selectedEvent.value = ev.leaves[0];
			selectedEventType.value = "leave";
		} else if (ev.shifts.length) {
			selectedEvent.value = ev.shifts[0];
			selectedEventType.value = "shift";
		} else {
			selectedEvent.value = null;
			selectedEventType.value = "checkin";
		}
		detailOpen.value = true;
	}
}

const selectedDateLabel = computed(() =>
	selectedDate.value ? dayjs(selectedDate.value).format("dddd, D MMMM YYYY") : "",
);
const selectedCheckins = computed(() =>
	selectedDate.value ? combinedMap.value[selectedDate.value]?.checkins || [] : [],
);

function rangeLabel(from, to) {
	if (from === to) return dayjs(from).format("D MMM YYYY");
	return `${dayjs(from).format("D MMM YYYY")} → ${dayjs(to).format("D MMM YYYY")}`;
}
</script>

<template>
	<SectionCard :title="__('Planning')" :subtitle="__('Leaves, shifts and check-ins')">
		<div class="rounded-lg border border-outline-gray-2 bg-[var(--surface-white)] p-4">
			<!-- Month navigation -->
			<div class="mb-4 flex items-center justify-between">
				<Button variant="ghost" :aria-label="__('Previous month')" @click="prevMonth">
					<ChevronLeft class="h-4 w-4" />
				</Button>
				<span class="text-sm font-semibold text-ink-gray-9">{{ monthLabel }}</span>
				<Button variant="ghost" :aria-label="__('Next month')" @click="nextMonth">
					<ChevronRight class="h-4 w-4" />
				</Button>
			</div>
			<div
				v-if="todaysCheckins.length"
				class="mb-4 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg bg-surface-gray-2 px-3 py-2 text-sm"
			>
				<span class="font-medium text-ink-gray-7">{{ __("Today's check-ins") }}</span>
				<span
					v-for="checkin in todaysCheckins"
					:key="checkin.name"
					class="text-ink-gray-8"
				>
					{{ checkin.log_type === "IN" ? __("Clock in") : __("Clock out") }}:
					{{ checkin.user_time || dayjs(checkin.time).format("HH:mm") }}
				</span>
			</div>

			<!-- Grid -->
			<div class="grid grid-cols-7 gap-y-2" role="grid" :aria-label="__('Planning calendar')">
				<div
					v-for="(day, i) in DAYS"
					:key="'dow-' + i"
					class="flex justify-center text-xs font-medium text-ink-gray-5"
					role="columnheader"
				>
					{{ day }}
				</div>
				<div v-for="s in leadingSpacers" :key="'spacer-' + s" aria-hidden="true" />
				<div v-for="day in daysInMonth" :key="'day-' + day" class="flex justify-center">
					<button
						type="button"
						class="relative flex h-9 w-9 items-center justify-center rounded-full text-sm transition focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-1"
						:class="[
							eventsOn(day).leaves.length ? leaveColor(eventsOn(day).leaves[0].status) + ' font-medium' : '',
							eventsOn(day).shifts.length ? 'bg-[var(--surface-white)] border border-blue-200 font-medium' : '',
							!eventsOn(day).leaves.length && !eventsOn(day).shifts.length ? 'text-ink-gray-8 hover:bg-surface-gray-2' : '',
							isToday(day) ? 'ring-2 ring-blue-500 ring-offset-1' : '',
						]"
						:aria-label="dayAriaLabel(day)"
						:title="
							(eventsOn(day).leaves.length ||
								eventsOn(day).shifts.length ||
								eventsOn(day).checkins.length) && dayAriaLabel(day)
						"
						@click="openDay(day)"
					>
						{{ day }}
						<div
							v-if="
								eventsOn(day).leaves.length ||
								eventsOn(day).shifts.length ||
								eventsOn(day).checkins.length
							"
							class="absolute bottom-1 left-1/2 -translate-x-1/2 flex gap-0.5"
						>
							<span
								v-for="leave in eventsOn(day).leaves"
								:key="'leave-' + leave.name"
								class="h-1.5 w-1.5 rounded-full"
								:class="leaveColor(leave.status).replace('bg-', 'bg-').replace('text-', 'bg-')"
								aria-hidden="true"
							/>
							<span
								v-for="shift in eventsOn(day).shifts"
								:key="'shift-' + shift.name"
								class="h-1.5 w-1.5 rounded-full bg-blue-500"
								aria-hidden="true"
							/>
							<span
								v-for="checkin in eventsOn(day).checkins"
								:key="'checkin-' + checkin.name"
								class="h-1.5 w-1.5 rounded-full bg-emerald-500"
								aria-hidden="true"
							/>
						</div>
					</button>
				</div>
			</div>

			<hr class="my-4 border-outline-gray-1" />

			<!-- Legend -->
			<ul class="flex flex-wrap justify-around gap-2 text-xs font-medium text-ink-gray-5">
				<li class="flex items-center gap-1.5">
					<span class="h-3 w-3 rounded-full bg-green-600" aria-hidden="true" />
					{{ __("Approved leave") }}
				</li>
				<li class="flex items-center gap-1.5">
					<span class="h-3 w-3 rounded border border-dashed border-orange-400 bg-orange-50" aria-hidden="true" />
					{{ __("Pending leave") }}
				</li>
				<li class="flex items-center gap-1.5">
					<span class="h-3 w-3 rounded-full bg-blue-500" aria-hidden="true" />
					{{ __("Shift") }}
				</li>
				<li class="flex items-center gap-1.5">
					<span class="h-3 w-3 rounded-full bg-emerald-500" aria-hidden="true" />
					{{ __("Punch") }}
				</li>
			</ul>
		</div>

		<!-- Day detail dialog -->
		<Dialog v-model="detailOpen" :title="selectedDateLabel">
			<template #default>
				<!-- Leave -->
				<div v-if="selectedEventType === 'leave' && selectedEvent" class="space-y-4">
					<div class="flex items-center gap-2">
						<StatusBadge :status="selectedEvent.status" />
						<span class="text-sm font-medium text-ink-gray-5">{{ __(selectedEvent.leave_type) }}</span>
					</div>
					<dl class="space-y-2 rounded-lg bg-surface-gray-2 p-3 text-sm">
						<div class="flex justify-between">
							<dt class="text-ink-gray-5">{{ __("Type") }}</dt>
							<dd class="font-medium text-ink-gray-9">{{ __("Leave") }}</dd>
						</div>
						<div class="flex justify-between">
							<dt class="text-ink-gray-5">{{ __("Duration") }}</dt>
							<dd class="font-medium text-ink-gray-9">{{ selectedEvent.total_leave_days }} {{ __("jour(s)") }}</dd>
						</div>
						<div class="flex justify-between">
							<dt class="text-ink-gray-5">{{ __("From → To") }}</dt>
							<dd class="font-medium text-ink-gray-9">{{ rangeLabel(selectedEvent.from_date, selectedEvent.to_date) }}</dd>
						</div>
						<div v-if="selectedEvent.leave_approver" class="flex justify-between">
							<dt class="text-ink-gray-5">{{ __("Approver") }}</dt>
							<dd class="font-medium text-ink-gray-9">{{ selectedEvent.leave_approver }}</dd>
						</div>
						<div v-if="selectedEvent.description" class="border-t border-outline-gray-2 pt-2 text-ink-gray-7">
							{{ selectedEvent.description }}
						</div>
					</dl>
				</div>

				<!-- Shift -->
				<div v-else-if="selectedEventType === 'shift' && selectedEvent" class="space-y-4">
					<div class="flex items-center gap-2 text-sm font-semibold text-ink-gray-7">
						<Clock class="h-4 w-4" />
						{{ __("Shift") }}
					</div>
					<dl class="space-y-2 rounded-lg bg-surface-gray-2 p-3 text-sm">
						<div class="flex justify-between">
							<dt class="text-ink-gray-5">{{ __("Shift") }}</dt>
							<dd class="font-medium text-ink-gray-9">{{ selectedEvent.shift_type }}</dd>
						</div>
						<div class="flex justify-between">
							<dt class="text-ink-gray-5">{{ __("Heures") }}</dt>
							<dd class="font-medium text-ink-gray-9">{{ selectedEvent.start_time }} – {{ selectedEvent.end_time }}</dd>
						</div>
						<div class="flex justify-between">
							<dt class="text-ink-gray-5">{{ __("Period") }}</dt>
							<dd class="font-medium text-ink-gray-9">{{ rangeLabel(selectedEvent.start_date, selectedEvent.end_date || __("Open-ended")) }}</dd>
						</div>
						<div v-if="selectedEvent.shift_location" class="flex justify-between">
							<dt class="text-ink-gray-5">{{ __("Lieu") }}</dt>
							<dd class="font-medium text-ink-gray-9 flex items-center gap-1.5">
								<MapPin class="h-3.5 w-3.5" />
								{{ selectedEvent.shift_location }}
							</dd>
						</div>
					</dl>
				</div>

				<!-- Check-ins for this day -->
				<div v-if="selectedCheckins.length" class="space-y-2">
					<div class="flex items-center gap-2 text-sm font-semibold text-ink-gray-7">
						<Clock class="h-4 w-4" />
						{{ __("Pointages") }}
					</div>
					<dl class="space-y-2 rounded-lg bg-surface-gray-2 p-3 text-sm">
						<div
							v-for="checkin in selectedCheckins"
							:key="checkin.name"
							class="flex justify-between"
						>
							<dt class="text-ink-gray-5">
								{{ checkin.log_type === "IN" ? __("Clock in") : __("Clock out") }}
							</dt>
							<dd class="font-medium text-ink-gray-9">
								{{ checkin.user_time || dayjs(checkin.time).format("HH:mm") }}
							</dd>
						</div>
					</dl>
				</div>
			</template>
		</Dialog>
	</SectionCard>
</template>
