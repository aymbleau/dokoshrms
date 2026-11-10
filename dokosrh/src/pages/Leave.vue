<script setup>
// My Leave — balances, history, and a request dialog. Employee self-service.
import { ref, computed, watch, onMounted } from "vue";
import { toast } from "frappe-ui";
import { Plus } from "lucide-vue-next";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import { session } from "@/data/session";
import { leaveBalance, myLeaves, withdrawRequest, fetchLeaveData } from "@/data/leave";
import { formatNumber, formatDateRange, formatDate } from "@/utils/format";
import dayjs from "@/utils/dayjs";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import LeaveCalendar from "@/components/leave/LeaveCalendar.vue";
import LeaveRequestDialog from "@/components/leave/LeaveRequestDialog.vue";

const showDialog = ref(false);

const balances = computed(() => Object.entries(leaveBalance.data || {}));
const leaves = computed(() => myLeaves.data || []);
const hasEmployee = computed(() => !!session.employee?.name);

// Leaves whose end is today or later, soonest first — a quick "what's coming up".
const upcomingLeaves = computed(() => {
	const today = dayjs().startOf("day");
	return (myLeaves.data || [])
		.filter((l) => dayjs(l.to_date).isSameOrAfter(today, "day"))
		.sort((a, b) => dayjs(a.from_date).valueOf() - dayjs(b.from_date).valueOf())
		.slice(0, 5);
});

function loadAll() {
	if (!hasEmployee.value) return;
	leaveBalance.reload();
	fetchLeaveData();
}

onMounted(loadAll);
// Employee resolves asynchronously on a cold load.
watch(() => session.employee?.name, loadAll);

function onSubmitted() {
	leaveBalance.reload();
	myLeaves.reload();
}

// A leave can be withdrawn while still Open (pending approval).
function canWithdraw(leave) {
	return leave.status === "Open";
}

async function withdraw(leave) {
	try {
		await withdrawRequest.submit({ doctype: "Leave Application", name: leave.name });
		toast.success(__("Leave request withdrawn"));
		onSubmitted();
	} catch (e) {
		toast.error(withdrawRequest.error?.messages?.[0] || __("Could not withdraw"));
	}
}
</script>

<template>
	<BPage>
		<BHeader :title="__('Leave')">
			<template #title>
				<div class="flex items-center gap-2">
					<AppBackButton :to="{ name: 'Home' }" />
					<AppBreadcrumbs :items="[{ label: __('My Space'), route: { name: 'Home' } }, { label: __('Leave') }]" />
				</div>
			</template>
			<Button variant="solid" :disabled="!hasEmployee || session.employeeLoading" @click="showDialog = true">
				<template #prefix><Plus class="h-4 w-4" /></template>
				{{ __("Request leave") }}
			</Button>
		</BHeader>

		<p v-if="session.employeeLoading" class="py-8 text-center text-sm text-ink-gray-5">
			{{ __("Loading your employee profile…") }}
		</p>
		<AppEmptyState
			v-else-if="!hasEmployee"
			icon="lucide-user"
			:title="__('No employee profile')"
			:description="__('Your user is not linked to an employee record yet.')"
		/>

		<template v-else>
			<!-- Balances -->
			<section>
				<h3 class="mb-2 text-base font-medium text-ink-gray-9">
					{{ __("Balance") }}
				</h3>
				<AppEmptyState
					v-if="!balances.length && !leaveBalance.loading"
					icon="lucide-calendar"
					:title="__('No leave balance')"
					:description="__('Your leave allocations will appear here.')"
				/>
				<ul v-else class="divide-y divide-outline-gray-1">
					<li
						v-for="[type, bal] in balances"
						:key="type"
						class="flex items-center justify-between gap-4 py-3"
					>
						<span class="truncate text-sm font-medium text-ink-gray-8" :title="type">
							{{ __(type) }}
						</span>
						<span class="shrink-0 text-sm text-ink-gray-6">
							{{ formatNumber(bal.balance_leaves, 1) }}
							{{ __("of {0} allocated", [formatNumber(bal.allocated_leaves, 1)]) }}
						</span>
					</li>
				</ul>
			</section>

			<!-- Calendar -->
			<LeaveCalendar />

			<!-- Upcoming -->
			<section v-if="upcomingLeaves.length">
				<h3 class="mb-2 text-base font-medium text-ink-gray-9">
					{{ __("Upcoming leaves") }}
				</h3>
				<ul class="divide-y divide-outline-gray-1">
					<li
						v-for="leave in upcomingLeaves"
						:key="leave.name"
						class="flex items-center justify-between gap-3 py-3"
					>
						<div class="min-w-0">
							<div class="truncate text-sm font-medium text-ink-gray-9">
								{{ __(leave.leave_type) }}
							</div>
							<div class="text-xs text-ink-gray-5">
								{{ formatDateRange(leave.from_date, leave.to_date) }}
							</div>
						</div>
						<StatusBadge :status="leave.status" />
					</li>
				</ul>
			</section>

			<!-- History -->
			<section>
				<h3 class="mb-2 text-base font-medium text-ink-gray-9">
					{{ __("My requests") }}
				</h3>
				<div
					v-if="myLeaves.loading && !leaves.length"
					class="py-6 text-center text-ink-gray-5"
				>
					{{ __("Loading…") }}
				</div>
				<AppEmptyState
					v-else-if="!leaves.length"
					icon="lucide-calendar"
					:title="__('No leave requests')"
					:description="__('Request leave to see it here.')"
				/>
				<ul v-else class="divide-y divide-outline-gray-1">
					<li
						v-for="leave in leaves"
						:key="leave.name"
						class="flex items-center justify-between gap-3 py-3"
					>
						<div class="min-w-0">
							<div class="truncate text-sm font-medium text-ink-gray-9">
								{{ __(leave.leave_type) }}
								<span class="font-normal text-ink-gray-5">
									· {{ formatNumber(leave.total_leave_days, 1) }}
									{{ __("day(s)") }}
								</span>
							</div>
							<div class="text-xs text-ink-gray-5">
								{{ formatDateRange(leave.from_date, leave.to_date) }}
								<span v-if="leave.posting_date">
									· {{ __("requested {0}", [formatDate(leave.posting_date)]) }}
								</span>
							</div>
						</div>
						<div class="flex items-center gap-2">
							<StatusBadge :status="leave.status" />
							<Button
								v-if="canWithdraw(leave)"
								theme="red"
								variant="ghost"
								:loading="withdrawRequest.loading"
								@click="withdraw(leave)"
							>
								{{ __("Withdraw") }}
							</Button>
						</div>
					</li>
				</ul>
			</section>
		</template>

		<LeaveRequestDialog v-model="showDialog" @submitted="onSubmitted" />
	</BPage>
</template>
