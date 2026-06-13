<script setup>
// My Attendance — month summary, check-in/out, shifts, and requests.
import { ref, computed, onMounted, watch } from "vue";
import { toast } from "frappe-ui";
import { LogIn, LogOut, Plus } from "lucide-vue-next";
import dayjs from "@/utils/dayjs";
import { session } from "@/data/session";
import {
	attendanceCalendar,
	myShifts,
	myShiftRequests,
	myAttendanceRequests,
	checkinStatus,
	checkin,
	withdrawRequest,
	fetchAttendanceData,
} from "@/data/attendance";
import { formatDate, formatDateRange } from "@/utils/format";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import AttendanceRequestDialog from "@/components/attendance/AttendanceRequestDialog.vue";

const showDialog = ref(false);
const hasEmployee = computed(() => !!session.employee?.name);
const monthLabel = computed(() => dayjs().format("MMMM YYYY"));

// Roll the date->status map into status counts for the month summary.
const summary = computed(() => {
	const counts = {};
	for (const status of Object.values(attendanceCalendar.data || {})) {
		counts[status] = (counts[status] || 0) + 1;
	}
	return Object.entries(counts);
});

const shifts = computed(() => myShifts.data || []);
const shiftRequests = computed(() => myShiftRequests.data || []);
const attendanceRequests = computed(() => myAttendanceRequests.data || []);

const checkinAllowed = computed(() => checkinStatus.data?.allowed);
const nextLog = computed(() => checkinStatus.data?.next_log_type || "IN");

function loadAll() {
	if (!hasEmployee.value) return;
	fetchAttendanceData();
}
onMounted(loadAll);
watch(() => session.employee?.name, loadAll);

async function punch() {
	try {
		await checkin.submit({ log_type: nextLog.value });
		toast.success(nextLog.value === "IN" ? __("Checked in") : __("Checked out"));
		checkinStatus.reload();
	} catch (e) {
		toast.error(checkin.error?.messages?.[0] || __("Check-in failed"));
	}
}

async function withdraw(doctype, name) {
	try {
		await withdrawRequest.submit({ doctype, name });
		toast.success(__("Request withdrawn"));
		loadAll();
	} catch (e) {
		toast.error(withdrawRequest.error?.messages?.[0] || __("Could not withdraw"));
	}
}
</script>

<template>
	<BPage>
		<BHeader :title="__('Attendance')">
			<template #actions>
				<div class="flex gap-2">
					<Button
						v-if="checkinAllowed && hasEmployee"
						variant="solid"
						:loading="checkin.loading"
						@click="punch"
					>
						<template #prefix>
							<LogIn v-if="nextLog === 'IN'" class="h-4 w-4" />
							<LogOut v-else class="h-4 w-4" />
						</template>
						{{ nextLog === "IN" ? __("Check in") : __("Check out") }}
					</Button>
					<Button :disabled="!hasEmployee" @click="showDialog = true">
						<template #prefix><Plus class="h-4 w-4" /></template>
						{{ __("Request") }}
					</Button>
				</div>
			</template>
		</BHeader>

		<AppEmptyState
			v-if="!hasEmployee"
			icon="user"
			:title="__('No employee profile')"
			:description="__('Your user is not linked to an employee record yet.')"
		/>

		<template v-else>
			<!-- Month summary -->
			<section>
				<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-700">
					{{ __("This month") }} · {{ monthLabel }}
				</h3>
				<AppEmptyState
					v-if="!summary.length && !attendanceCalendar.loading"
					icon="clock"
					:title="__('No attendance yet')"
					:description="__('Marked attendance for this month will appear here.')"
				/>
				<div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-4">
					<div
						v-for="[status, count] in summary"
						:key="status"
						class="rounded-lg border border-gray-200 bg-white p-4"
					>
						<div class="text-2xl font-semibold text-gray-900">{{ count }}</div>
						<div class="mt-1 text-xs font-medium text-gray-500">{{ __(status) }}</div>
					</div>
				</div>
			</section>

			<!-- Shifts -->
			<section v-if="shifts.length">
				<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-700">
					{{ __("My shifts") }}
				</h3>
				<ul class="space-y-2">
					<li
						v-for="shift in shifts"
						:key="shift.name"
						class="flex items-center justify-between rounded-lg border border-gray-200 bg-white px-3 py-2.5"
					>
						<div>
							<div class="text-sm font-medium text-gray-900">
								{{ shift.shift_type }}
							</div>
							<div class="text-xs text-gray-500">
								{{ shift.start_time }} – {{ shift.end_time }}
								<span v-if="shift.start_date">
									· {{ __("from {0}", [formatDate(shift.start_date)]) }}
								</span>
							</div>
						</div>
					</li>
				</ul>
			</section>

			<!-- Requests -->
			<section class="grid grid-cols-1 gap-6 lg:grid-cols-2">
				<div>
					<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-700">
						{{ __("Attendance requests") }}
					</h3>
					<AppEmptyState
						v-if="!attendanceRequests.length"
						icon="clock"
						:title="__('No requests')"
						:description="__('Work-from-home / on-duty requests appear here.')"
					/>
					<ul v-else class="space-y-2">
						<li
							v-for="req in attendanceRequests"
							:key="req.name"
							class="flex items-center justify-between gap-2 rounded-lg border border-gray-200 bg-white px-3 py-2.5"
						>
							<div class="min-w-0">
								<div class="truncate text-sm font-medium text-gray-900">
									{{ __(req.reason) }}
								</div>
								<div class="text-xs text-gray-500">
									{{ formatDateRange(req.from_date, req.to_date) }}
								</div>
							</div>
							<Button
								v-if="req.docstatus === 0"
								theme="red"
								variant="ghost"
								@click="withdraw('Attendance Request', req.name)"
							>
								{{ __("Withdraw") }}
							</Button>
						</li>
					</ul>
				</div>

				<div>
					<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-700">
						{{ __("Shift requests") }}
					</h3>
					<AppEmptyState
						v-if="!shiftRequests.length"
						icon="clock"
						:title="__('No shift requests')"
						:description="__('Your shift change requests appear here.')"
					/>
					<ul v-else class="space-y-2">
						<li
							v-for="req in shiftRequests"
							:key="req.name"
							class="flex items-center justify-between gap-2 rounded-lg border border-gray-200 bg-white px-3 py-2.5"
						>
							<div class="min-w-0">
								<div class="truncate text-sm font-medium text-gray-900">
									{{ req.shift_type }}
								</div>
								<div class="text-xs text-gray-500">
									{{ formatDateRange(req.from_date, req.to_date) }}
								</div>
							</div>
							<StatusBadge :status="req.status" />
						</li>
					</ul>
				</div>
			</section>
		</template>

		<AttendanceRequestDialog v-model="showDialog" @submitted="loadAll" />
	</BPage>
</template>
