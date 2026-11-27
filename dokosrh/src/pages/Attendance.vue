<script setup>
// My Attendance — calendar, check-in/out, shifts, and requests.
import { ref, computed, onMounted, watch } from "vue";
import { toast } from "frappe-ui";
import { useRouter } from "vue-router";
import { LogIn, LogOut, Plus } from "lucide-vue-next";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import { session } from "@/data/session";
import {
	myShifts,
	myShiftRequests,
	myAttendanceRequests,
	myCheckinCorrectionRequests,
	checkinStatus,
	checkin,
	submitCheckin,
	withdrawRequest,
	fetchAttendanceData,
} from "@/data/attendance";
import { formatDate, formatDateRange } from "@/utils/format";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import AttendanceCalendar from "@/components/attendance/AttendanceCalendar.vue";
import AttendanceRequestDialog from "@/components/attendance/AttendanceRequestDialog.vue";
import CheckinCorrectionDialog from "@/components/attendance/CheckinCorrectionDialog.vue";
import { detailRoute } from "@/utils/recordRoute";

const showDialog = ref(false);
const showCorrectionDialog = ref(false);
const router = useRouter();
const hasEmployee = computed(() => !!session.employee?.name);

const shifts = computed(() => myShifts.data || []);
const shiftRequests = computed(() => myShiftRequests.data || []);
const attendanceRequests = computed(() => myAttendanceRequests.data || []);
const checkinCorrectionRequests = computed(() => myCheckinCorrectionRequests.data || []);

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
		await submitCheckin(nextLog.value);
		toast.success(nextLog.value === "IN" ? __("Checked in") : __("Checked out"));
		checkinStatus.reload();
		loadAll();
	} catch (error) {
		toast.error(
			error?.name === "GeolocationError"
				? error.message
				: checkin.error?.messages?.[0] || __("Check-in failed"),
		);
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

function openCorrectionRequest(request) {
	router.push(detailRoute("Employee Checkin Correction Request", request.name));
}
</script>

<template>
	<BPage>
		<BHeader :title="__('Attendance')">
			<template #title>
				<div class="flex items-center gap-2">
					<AppBackButton :to="{ name: 'Home' }" />
					<AppBreadcrumbs :items="[{ label: __('My Space'), route: { name: 'Home' } }, { label: __('Attendance') }]" />
				</div>
			</template>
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
		</BHeader>

		<AppEmptyState
			v-if="!hasEmployee"
			icon="lucide-user"
			:title="__('No employee profile')"
			:description="__('Your user is not linked to an employee record yet.')"
		/>

		<template v-else>
			<!-- Calendar -->
			<AttendanceCalendar />

			<!-- Shifts -->
			<section v-if="shifts.length">
				<h3 class="mb-2 text-base font-medium text-ink-gray-9">
					{{ __("My shifts") }}
				</h3>
				<ul class="divide-y divide-outline-gray-1">
					<li
						v-for="shift in shifts"
						:key="shift.name"
						class="flex items-center justify-between gap-3 py-3"
					>
						<div>
							<div class="text-sm font-medium text-ink-gray-9">
								{{ shift.shift_type }}
							</div>
							<div class="text-xs text-ink-gray-5">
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
					<h3 class="mb-2 text-base font-medium text-ink-gray-9">
						{{ __("Attendance requests") }}
					</h3>
					<AppEmptyState
						v-if="!attendanceRequests.length"
						icon="lucide-clock"
						:title="__('No requests')"
						:description="__('Work-from-home / on-duty requests appear here.')"
					/>
					<ul v-else class="divide-y divide-outline-gray-1">
						<li
							v-for="req in attendanceRequests"
							:key="req.name"
							class="flex items-center justify-between gap-2 py-3"
						>
							<div class="min-w-0">
								<div class="truncate text-sm font-medium text-ink-gray-9">
									{{ __(req.reason) }}
								</div>
								<div class="text-xs text-ink-gray-5">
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
					<h3 class="mb-2 text-base font-medium text-ink-gray-9">
						{{ __("Shift requests") }}
					</h3>
					<AppEmptyState
						v-if="!shiftRequests.length"
						icon="lucide-clock"
						:title="__('No shift requests')"
						:description="__('Your shift change requests appear here.')"
					/>
					<ul v-else class="divide-y divide-outline-gray-1">
						<li
							v-for="req in shiftRequests"
							:key="req.name"
							class="flex items-center justify-between gap-2 py-3"
						>
							<div class="min-w-0">
								<div class="truncate text-sm font-medium text-ink-gray-9">
									{{ req.shift_type }}
								</div>
								<div class="text-xs text-ink-gray-5">
									{{ formatDateRange(req.from_date, req.to_date) }}
								</div>
							</div>
							<StatusBadge :status="req.status" />
						</li>
					</ul>
				</div>
			</section>

			<section>
				<div class="mb-2 flex items-center justify-between gap-2">
					<h3 class="text-base font-medium text-ink-gray-9">{{ __("Check-in correction requests") }}</h3>
					<Button @click="showCorrectionDialog = true">{{ __("Request a correction") }}</Button>
				</div>
				<AppEmptyState
					v-if="!checkinCorrectionRequests.length"
					icon="lucide-clock"
					:title="__('No correction requests')"
					:description="__('Requests to correct or report a missing check-in appear here.')"
				/>
				<ul v-else class="divide-y divide-outline-gray-1">
					<li
						v-for="req in checkinCorrectionRequests"
						:key="req.name"
						class="flex items-center justify-between gap-3 py-3"
					>
						<button class="min-w-0 text-left" @click="openCorrectionRequest(req)">
							<div class="truncate text-sm font-medium text-ink-gray-9">{{ __(req.correction_type) }}</div>
							<div class="text-xs text-ink-gray-5">
								{{ req.requested_time }} <span v-if="req.decision_on">· {{ __("Decision recorded") }}</span>
							</div>
						</button>
						<div class="flex shrink-0 items-center gap-2">
							<StatusBadge :status="req.status" />
							<Button
								v-if="req.docstatus === 0"
								theme="red"
								variant="ghost"
								@click="withdraw('Employee Checkin Correction Request', req.name)"
							>{{ __("Withdraw") }}</Button>
						</div>
					</li>
				</ul>
			</section>
		</template>

		<AttendanceRequestDialog v-model="showDialog" @submitted="loadAll" />
		<CheckinCorrectionDialog v-model="showCorrectionDialog" @submitted="loadAll" />
	</BPage>
</template>
