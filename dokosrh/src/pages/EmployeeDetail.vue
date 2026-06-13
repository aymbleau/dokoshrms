<script setup>
// Employee detail — a manager's (or HR's) read-only view of someone they may
// see: profile, leave balances, and recent leaves / expenses / attendance
// requests. Access is enforced server-side by get_employee_profile.
import { computed, watch } from "vue";
import { useRoute } from "vue-router";
import { BAvatar } from "dokos-ui";
import { employeeProfile, fetchEmployeeProfile } from "@/data/employeeProfile";
import { formatNumber, formatAmount, formatDate, formatDateRange } from "@/utils/format";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";

const route = useRoute();

const data = computed(() => employeeProfile.data || {});
const emp = computed(() => data.value.employee || null);
const balances = computed(() => Object.entries(data.value.leave_balances || {}));
const leaves = computed(() => data.value.leaves || []);
const expenses = computed(() => data.value.expenses || []);
const attendanceRequests = computed(() => data.value.attendance_requests || []);
const forbidden = computed(() => employeeProfile.error?.exc_type === "PermissionError");

const rows = computed(() => {
	if (!emp.value) return [];
	return [
		{ label: __("Employee ID"), value: emp.value.name },
		{ label: __("Designation"), value: emp.value.designation },
		{ label: __("Department"), value: emp.value.department },
		{ label: __("Company"), value: emp.value.company },
		{ label: __("Reports to"), value: emp.value.reports_to },
	].filter((r) => r.value);
});

// Attendance Request has no decision field — map docstatus to a label.
function attendanceStatus(docstatus) {
	if (docstatus === 1) return "Approved";
	if (docstatus === 2) return "Cancelled";
	return "Pending Approval";
}

watch(
	() => route.params.employee,
	(employee) => {
		if (employee) fetchEmployeeProfile(employee);
	},
	{ immediate: true },
);
</script>

<template>
	<BPage>
		<BHeader :title="emp?.employee_name || __('Employee')" :back-to="true" />

		<div v-if="employeeProfile.loading && !emp" class="py-8 text-center text-gray-500">
			{{ __("Loading…") }}
		</div>
		<AppEmptyState
			v-else-if="forbidden"
			icon="lock"
			:title="__('Not permitted')"
			:description="__('You are not allowed to view this employee.')"
		/>
		<AppEmptyState
			v-else-if="!emp"
			icon="user-x"
			:title="__('Employee not found')"
			:description="__('This employee could not be loaded.')"
		/>

		<div v-else class="space-y-6">
			<!-- Identity -->
			<div class="flex items-center gap-4 rounded-lg border border-gray-200 bg-white p-4">
				<BAvatar :label="emp.employee_name" :image="emp.image" size="2xl" />
				<div class="min-w-0">
					<div class="truncate text-lg font-semibold text-gray-900">
						{{ emp.employee_name }}
					</div>
					<div class="truncate text-sm text-gray-500">
						{{ emp.designation || __("—") }}
						<span v-if="emp.department"> · {{ emp.department }}</span>
					</div>
				</div>
			</div>

			<dl class="divide-y divide-gray-100 rounded-lg border border-gray-200 bg-white">
				<div
					v-for="row in rows"
					:key="row.label"
					class="flex items-center justify-between gap-4 px-4 py-3"
				>
					<dt class="text-sm text-gray-500">{{ row.label }}</dt>
					<dd class="truncate text-sm font-medium text-gray-900">{{ row.value }}</dd>
				</div>
			</dl>

			<!-- Leave balances -->
			<section>
				<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-700">
					{{ __("Leave balance") }}
				</h3>
				<AppEmptyState
					v-if="!balances.length"
					icon="calendar"
					:title="__('No leave balance')"
					:description="__('No leave allocations for this employee.')"
				/>
				<div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
					<div
						v-for="[type, bal] in balances"
						:key="type"
						class="rounded-lg border border-gray-200 bg-white p-4"
					>
						<div class="truncate text-xs font-medium text-gray-500" :title="type">
							{{ __(type) }}
						</div>
						<div class="mt-1 text-2xl font-semibold text-gray-900">
							{{ formatNumber(bal.balance_leaves, 1) }}
						</div>
						<div class="text-xs text-gray-500">
							{{ __("of {0} allocated", [formatNumber(bal.allocated_leaves, 1)]) }}
						</div>
					</div>
				</div>
			</section>

			<!-- Recent leaves -->
			<section>
				<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-700">
					{{ __("Recent leave") }}
				</h3>
				<AppEmptyState
					v-if="!leaves.length"
					icon="calendar"
					:title="__('No leave requests')"
					:description="__('This employee has no leave requests.')"
				/>
				<ul v-else class="space-y-2">
					<li
						v-for="leave in leaves"
						:key="leave.name"
						class="flex items-center justify-between gap-3 rounded-lg border border-gray-200 bg-white px-3 py-2.5"
					>
						<div class="min-w-0">
							<div class="truncate text-sm font-medium text-gray-900">
								{{ __(leave.leave_type) }}
								<span class="font-normal text-gray-500">
									· {{ formatNumber(leave.total_leave_days, 1) }}
									{{ __("day(s)") }}
								</span>
							</div>
							<div class="text-xs text-gray-500">
								{{ formatDateRange(leave.from_date, leave.to_date) }}
							</div>
						</div>
						<StatusBadge :status="leave.status" />
					</li>
				</ul>
			</section>

			<!-- Recent expenses -->
			<section>
				<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-700">
					{{ __("Recent expenses") }}
				</h3>
				<AppEmptyState
					v-if="!expenses.length"
					icon="credit-card"
					:title="__('No expense claims')"
					:description="__('This employee has no expense claims.')"
				/>
				<ul v-else class="space-y-2">
					<li
						v-for="claim in expenses"
						:key="claim.name"
						class="flex items-center justify-between gap-3 rounded-lg border border-gray-200 bg-white px-3 py-2.5"
					>
						<div class="min-w-0">
							<div class="truncate text-sm font-medium text-gray-900">
								{{ formatAmount(claim.total_claimed_amount, claim.currency) }}
							</div>
							<div class="text-xs text-gray-500">
								{{ formatDate(claim.posting_date) }}
							</div>
						</div>
						<StatusBadge :status="claim.approval_status || claim.status" />
					</li>
				</ul>
			</section>

			<!-- Attendance requests -->
			<section>
				<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-700">
					{{ __("Attendance requests") }}
				</h3>
				<AppEmptyState
					v-if="!attendanceRequests.length"
					icon="clock"
					:title="__('No attendance requests')"
					:description="__('This employee has no attendance requests.')"
				/>
				<ul v-else class="space-y-2">
					<li
						v-for="req in attendanceRequests"
						:key="req.name"
						class="flex items-center justify-between gap-3 rounded-lg border border-gray-200 bg-white px-3 py-2.5"
					>
						<div class="min-w-0">
							<div class="truncate text-sm font-medium text-gray-900">
								{{ __(req.reason) }}
							</div>
							<div class="text-xs text-gray-500">
								{{ formatDateRange(req.from_date, req.to_date) }}
							</div>
						</div>
						<StatusBadge :status="attendanceStatus(req.docstatus)" />
					</li>
				</ul>
			</section>
		</div>
	</BPage>
</template>
