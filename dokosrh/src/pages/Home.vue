<script setup>
// Home dashboard — the Lucca/Payfit-style "everything I need today" landing.
// Driven by hrms.api.dokosrh.get_dashboard.
import { computed } from "vue";
import { useRouter } from "vue-router";
import { Plus, Calendar, CreditCard, ClipboardCheck, ArrowRight } from "lucide-vue-next";
import { session } from "@/data/session";
import { dashboard } from "@/data/dashboard";
import { formatDate, formatDateRange, formatNumber, formatAmount } from "@/utils/format";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";

const router = useRouter();

const greetingName = computed(
	() => session.employee?.first_name || session.user?.first_name || "",
);

const data = computed(() => dashboard.data || {});
const leaveBalances = computed(() => Object.entries(data.value.leave_balances || {}));
const todaysShift = computed(() => data.value.todays_shift);
const recentLeaves = computed(() => data.value.recent_leaves || []);
const recentExpenses = computed(() => data.value.recent_expenses || []);
const pendingApprovals = computed(() => data.value.pending_approvals_count || 0);

const quickActions = computed(() => {
	const actions = [
		{ label: __("Request leave"), icon: Calendar, to: { name: "MyLeave" } },
		{ label: __("New expense"), icon: CreditCard, to: { name: "MyExpenses" } },
	];
	if (session.isHR) {
		actions.push({ label: __("Open roster"), icon: Plus, to: { name: "Roster" } });
	}
	return actions;
});
</script>

<template>
	<BPage>
		<BHeader :title="greetingName ? __('Hello, {0}', [greetingName]) : __('Home')" />

		<!-- Quick actions -->
		<section class="flex flex-wrap gap-2">
			<button
				v-for="action in quickActions"
				:key="action.label"
				type="button"
				class="inline-flex items-center gap-2 rounded-lg border border-gray-200 bg-white px-3.5 py-2 text-sm font-medium text-gray-800 transition hover:bg-gray-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-gray-500"
				@click="router.push(action.to)"
			>
				<component :is="action.icon" class="h-4 w-4 text-gray-500" />
				{{ action.label }}
			</button>
		</section>

		<!-- Pending approvals (managers) -->
		<section v-if="session.isHR || pendingApprovals">
			<button
				type="button"
				class="flex w-full items-center justify-between rounded-lg border border-gray-200 bg-white p-4 text-left transition hover:bg-gray-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-gray-500"
				@click="router.push({ name: 'Approvals' })"
			>
				<div class="flex items-center gap-3">
					<span class="rounded-md bg-orange-50 p-2 text-orange-600">
						<ClipboardCheck class="h-5 w-5" />
					</span>
					<div>
						<div class="text-sm font-semibold text-gray-900">
							{{ __("Approvals") }}
						</div>
						<div class="text-xs text-gray-500">
							{{
								pendingApprovals
									? __("{0} item(s) waiting for you", [pendingApprovals])
									: __("Nothing waiting for you")
							}}
						</div>
					</div>
				</div>
				<ArrowRight class="h-4 w-4 text-gray-400" />
			</button>
		</section>

		<!-- Leave balances -->
		<section>
			<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-700">
				{{ __("Leave balance") }}
			</h3>
			<div
				v-if="dashboard.loading && !leaveBalances.length"
				class="py-6 text-center text-gray-500"
			>
				{{ __("Loading…") }}
			</div>
			<AppEmptyState
				v-else-if="!leaveBalances.length"
				icon="calendar"
				:title="__('No leave balance')"
				:description="__('Your leave allocations will appear here.')"
			/>
			<div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
				<div
					v-for="[type, bal] in leaveBalances"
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

		<!-- Today's shift -->
		<section v-if="todaysShift">
			<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-700">
				{{ __("Today's shift") }}
			</h3>
			<div class="rounded-lg border border-gray-200 bg-white p-4">
				<div class="text-sm font-medium text-gray-900">{{ todaysShift.shift_type }}</div>
				<div class="mt-1 text-xs text-gray-500">
					{{ todaysShift.start_time }} – {{ todaysShift.end_time }}
				</div>
			</div>
		</section>

		<!-- Recent activity -->
		<section class="grid grid-cols-1 gap-6 lg:grid-cols-2">
			<div>
				<div class="mb-2 flex items-center justify-between">
					<h3 class="text-sm font-semibold uppercase tracking-wide text-gray-700">
						{{ __("Recent leave") }}
					</h3>
					<RouterLink
						:to="{ name: 'MyLeave' }"
						class="text-xs text-gray-500 hover:text-gray-800"
					>
						{{ __("View all") }}
					</RouterLink>
				</div>
				<AppEmptyState
					v-if="!recentLeaves.length"
					icon="calendar"
					:title="__('No leave yet')"
					:description="__('Your leave requests will appear here.')"
				/>
				<ul v-else class="space-y-2">
					<li
						v-for="leave in recentLeaves"
						:key="leave.name"
						class="flex items-center justify-between rounded-lg border border-gray-200 bg-white px-3 py-2"
					>
						<div class="min-w-0">
							<div class="truncate text-sm font-medium text-gray-900">
								{{ __(leave.leave_type) }}
							</div>
							<div class="text-xs text-gray-500">
								{{ formatDateRange(leave.from_date, leave.to_date) }}
							</div>
						</div>
						<StatusBadge :status="leave.status" />
					</li>
				</ul>
			</div>

			<div>
				<div class="mb-2 flex items-center justify-between">
					<h3 class="text-sm font-semibold uppercase tracking-wide text-gray-700">
						{{ __("Recent expenses") }}
					</h3>
					<RouterLink
						:to="{ name: 'MyExpenses' }"
						class="text-xs text-gray-500 hover:text-gray-800"
					>
						{{ __("View all") }}
					</RouterLink>
				</div>
				<AppEmptyState
					v-if="!recentExpenses.length"
					icon="credit-card"
					:title="__('No expenses yet')"
					:description="__('Your expense claims will appear here.')"
				/>
				<ul v-else class="space-y-2">
					<li
						v-for="claim in recentExpenses"
						:key="claim.name"
						class="flex items-center justify-between rounded-lg border border-gray-200 bg-white px-3 py-2"
					>
						<div class="min-w-0">
							<div class="truncate text-sm font-medium text-gray-900">
								{{ formatAmount(claim.total_claimed_amount, claim.currency) }}
							</div>
							<div class="text-xs text-gray-500">
								{{ formatDate(claim.posting_date) }}
							</div>
						</div>
						<StatusBadge :status="claim.status || claim.approval_status" />
					</li>
				</ul>
			</div>
		</section>
	</BPage>
</template>
