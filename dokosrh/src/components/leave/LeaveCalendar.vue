<script setup>
// Monthly leave calendar for the current employee. Colour-codes each day by
// leave status (approved / pending / rejected) or holiday, and opens a detail
// dialog on click with the relevant action (withdraw a pending request, or
// apply for leave on a free day).
import { ref, computed } from "vue";
import { createResource, Dialog, toast } from "frappe-ui";
import { ChevronLeft, ChevronRight, CalendarDays } from "lucide-vue-next";
import dayjs from "@/utils/dayjs";
import { session } from "@/data/session";
import { withdrawRequest } from "@/data/leave";
import { statusSoft } from "@/data/statusColors";
import LeaveRequestDialog from "@/components/leave/LeaveRequestDialog.vue";

const PENDING = ["Open", "Draft", "Pending"];

const firstOfMonth = ref(dayjs().date(1).startOf("day"));
const detailOpen = ref(false);
const selectedDate = ref(null); // "YYYY-MM-DD"

const showRequestDialog = ref(false);
const requestDefaults = ref(null);

// Resources — the endpoints return the full set (recent leaves / the employee's
// holiday list), so we fetch once and map client-side as the month changes.
const myLeaves = createResource({
	url: "hrms.api.get_leave_applications",
	makeParams: () => ({ employee: session.employee?.name, limit: 200 }),
	auto: true,
});
const holidays = createResource({
	url: "hrms.api.get_holidays_for_employee",
	makeParams: () => ({ employee: session.employee?.name }),
	auto: true,
});

const leavesMap = computed(() => {
	const map = {};
	const holidayDates = new Set(
		(holidays.data || []).map((holiday) => dayjs(holiday.holiday_date).format("YYYY-MM-DD")),
	);
	for (const leave of myLeaves.data || []) {
		let cursor = dayjs(leave.from_date);
		const end = dayjs(leave.to_date);
		while (cursor.isSameOrBefore(end, "day")) {
			const date = cursor.format("YYYY-MM-DD");
			if (leave.include_holiday || !holidayDates.has(date)) {
				map[date] = leave;
			}
			cursor = cursor.add(1, "day");
		}
	}
	return map;
});
const holidaysMap = computed(() => {
	const map = {};
	for (const holiday of holidays.data || []) {
		map[dayjs(holiday.holiday_date).format("YYYY-MM-DD")] = holiday;
	}
	return map;
});

const monthLabel = computed(() => firstOfMonth.value.format("MMMM YYYY"));
const leadingSpacers = computed(() => firstOfMonth.value.day());
const daysInMonth = computed(() => firstOfMonth.value.daysInMonth());

function dateStr(day) {
	return firstOfMonth.value.date(day).format("YYYY-MM-DD");
}
function leaveOn(day) {
	return leavesMap.value[dateStr(day)] || null;
}
function holidayOn(day) {
	return holidaysMap.value[dateStr(day)] || null;
}
function isToday(day) {
	return dateStr(day) === dayjs().format("YYYY-MM-DD");
}
function isPending(leave) {
	return leave && PENDING.includes(leave.status);
}

function dayClass(day) {
	const leave = leaveOn(day);
	if (leave) {
		// Pending keeps its dashed outline: the pastel fills alone would leave
		// "awaiting a decision" distinguishable by hue only.
		const pending = isPending(leave) ? " border border-dashed border-amber-400" : "";
		return `${statusSoft(leave.status)} font-medium${pending}`;
	}
	if (holidayOn(day)) return statusSoft("Holiday") + " font-medium";
	return "text-ink-gray-8 hover:bg-surface-gray-2";
}

function dayAriaLabel(day) {
	const human = firstOfMonth.value.date(day).format("D MMMM YYYY");
	const leave = leaveOn(day);
	if (leave) return `${human} — ${__(leave.leave_type)}, ${__(leave.status)}`;
	const holiday = holidayOn(day);
	if (holiday) return `${human} — ${__("Holiday")}`;
	return `${human} — ${__("No leave")}`;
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
}
function nextMonth() {
	firstOfMonth.value = firstOfMonth.value.add(1, "month");
}

// Detail dialog
function openDay(day) {
	selectedDate.value = dateStr(day);
	detailOpen.value = true;
}
const selectedLeave = computed(() => leavesMap.value[selectedDate.value] || null);
const selectedHoliday = computed(() => holidaysMap.value[selectedDate.value] || null);
const selectedDateLabel = computed(() =>
	selectedDate.value ? dayjs(selectedDate.value).format("dddd, D MMMM YYYY") : "",
);
function rangeLabel(from, to) {
	if (from === to) return dayjs(from).format("D MMM YYYY");
	return `${dayjs(from).format("D MMM YYYY")} → ${dayjs(to).format("D MMM YYYY")}`;
}

async function withdraw(name) {
	try {
		await withdrawRequest.submit({ doctype: "Leave Application", name });
		toast.success(__("Leave request withdrawn"));
		detailOpen.value = false;
		myLeaves.reload();
	} catch (e) {
		toast.error(withdrawRequest.error?.messages?.[0] || __("Could not withdraw"));
	}
}

function applyForLeave() {
	requestDefaults.value = { from_date: selectedDate.value, to_date: selectedDate.value };
	detailOpen.value = false;
	showRequestDialog.value = true;
}
function onRequestSubmitted() {
	requestDefaults.value = null;
	myLeaves.reload();
}
</script>

<template>
	<section>
		<h3 class="mb-2 text-base font-medium text-ink-gray-9">
			{{ __("Leave calendar") }}
		</h3>

		<div class="rounded-5 border border-outline-gray-1 bg-[var(--surface-white)] p-4 sm:p-5">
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

			<!-- Grid -->
			<div class="grid grid-cols-7 gap-y-2" role="grid" :aria-label="__('Leave calendar')">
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
							dayClass(day),
							isToday(day) ? 'ring-2 ring-blue-500 ring-offset-1' : '',
						]"
						:aria-label="dayAriaLabel(day)"
						@click="openDay(day)"
					>
						{{ day }}
						<span
							v-if="holidayOn(day) && !leaveOn(day)"
							class="absolute bottom-1 h-1 w-1 rounded-full bg-surface-gray-6"
							aria-hidden="true"
						/>
					</button>
				</div>
			</div>

			<hr class="my-4 border-outline-gray-1" />

			<!-- Legend -->
			<ul class="flex flex-wrap justify-around gap-2 text-xs font-medium text-ink-gray-5">
				<li class="flex items-center gap-1.5">
					<span class="h-3 w-3 rounded-full bg-green-600" aria-hidden="true" />
					{{ __("Approved") }}
				</li>
				<li class="flex items-center gap-1.5">
					<span
						class="h-3 w-3 rounded border border-dashed border-orange-400 bg-orange-50"
						aria-hidden="true"
					/>
					{{ __("Pending") }}
				</li>
				<li class="flex items-center gap-1.5">
					<span class="h-3 w-3 rounded-full bg-surface-gray-4" aria-hidden="true" />
					{{ __("Holiday") }}
				</li>
			</ul>
		</div>

		<!-- Day detail dialog -->
		<Dialog v-model="detailOpen" :title="selectedDateLabel">
			<template #default>
				<!-- Leave -->
				<div v-if="selectedLeave" class="space-y-4">
					<div class="flex items-center gap-2">
						<StatusBadge :status="selectedLeave.status" />
						<span class="text-sm font-medium text-ink-gray-5">
							{{ __(selectedLeave.leave_type) }}
						</span>
					</div>
					<dl class="space-y-2 rounded-lg bg-surface-gray-2 p-3 text-sm">
						<div class="flex justify-between">
							<dt class="text-ink-gray-5">{{ __("Duration") }}</dt>
							<dd class="font-medium text-ink-gray-9">
								{{ selectedLeave.total_leave_days }} {{ __("day(s)") }}
							</dd>
						</div>
						<div class="flex justify-between">
							<dt class="text-ink-gray-5">{{ __("From → To") }}</dt>
							<dd class="font-medium text-ink-gray-9">
								{{ rangeLabel(selectedLeave.from_date, selectedLeave.to_date) }}
							</dd>
						</div>
						<div v-if="selectedLeave.leave_approver" class="flex justify-between">
							<dt class="text-ink-gray-5">{{ __("Approver") }}</dt>
							<dd class="font-medium text-ink-gray-9">
								{{ selectedLeave.leave_approver }}
							</dd>
						</div>
						<div
							v-if="selectedLeave.description"
							class="border-t border-outline-gray-2 pt-2 text-ink-gray-7"
						>
							{{ selectedLeave.description }}
						</div>
					</dl>
				</div>

				<!-- Holiday -->
				<div v-else-if="selectedHoliday" class="space-y-2">
					<div class="flex items-center gap-2 text-sm font-semibold text-ink-gray-7">
						<CalendarDays class="h-4 w-4" />
						{{ __("Holiday") }}
					</div>
					<p class="rounded-lg bg-surface-gray-2 p-3 text-sm text-ink-gray-8">
						{{ __(selectedHoliday.description) || __("Holiday") }}
					</p>
				</div>

				<!-- Free day -->
				<div v-else class="space-y-4">
					<p class="text-sm text-ink-gray-5">
						{{ __("No leave requested or holiday scheduled for this day.") }}
					</p>
				</div>
			</template>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button
						v-if="isPending(selectedLeave)"
						theme="red"
						:loading="withdrawRequest.loading"
						@click="withdraw(selectedLeave.name)"
					>
						{{ __("Withdraw request") }}
					</Button>
					<Button
						v-if="!selectedLeave && !selectedHoliday"
						variant="solid"
						@click="applyForLeave"
					>
						{{ __("Apply for leave") }}
					</Button>
				</div>
			</template>
		</Dialog>

		<LeaveRequestDialog
			v-model="showRequestDialog"
			:defaults="requestDefaults"
			@submitted="onRequestSubmitted"
		/>
	</section>
</template>
