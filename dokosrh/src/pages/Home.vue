<script setup>
// Home dashboard — the Lucca/Payfit-style "everything I need today" landing.
// Driven by hrms.api.dokosrh.get_dashboard.
import { computed } from "vue";
import { useRouter } from "vue-router";
import { createResource } from "frappe-ui";
import {
	Plus,
	Calendar,
	CreditCard,
	ClipboardCheck,
	ClipboardList,
	BookOpen,
	Monitor,
	MapPin,
	ArrowRight,
} from "lucide-vue-next";
import { session } from "@/data/session";
import { dashboard } from "@/data/dashboard";
import { formatDate, formatDateRange, formatNumber, formatAmount } from "@/utils/format";
import AppEmptyState from "@/components/AppEmptyState.vue";
import AppErrorState from "@/components/AppErrorState.vue";
import SectionCard from "@/components/SectionCard.vue";
import StatusBadge from "@/components/StatusBadge.vue";

const router = useRouter();

const greetingName = computed(
	() => session.employee?.first_name || session.user?.first_name || "",
);

const data = computed(() => dashboard.data || {});
// The resource is cached, so a failed refetch can still have a payload to show —
// only take over the page when there is nothing at all to render.
const failed = computed(() => Boolean(dashboard.error) && !dashboard.data);
const leaveBalances = computed(() => Object.entries(data.value.leave_balances || {}));
const todaysShift = computed(() => data.value.todays_shift);
const recentLeaves = computed(() => data.value.recent_leaves || []);
const recentExpenses = computed(() => data.value.recent_expenses || []);
const pendingApprovals = computed(() => data.value.pending_approvals_count || 0);
const team = computed(() => data.value.team);
const onLeaveToday = computed(() => team.value?.on_leave_today || []);

// The employee's training journey powers the "Your actions" and "Upcoming"
// sections. Same endpoint as My Training, so the counts can never disagree.
const myTraining = createResource({
	url: "hrms.api.dokosrh.get_my_training",
	auto: true,
});

const trainingStats = computed(() => myTraining.data?.stats || {});

const toEvaluateCount = computed(() => trainingStats.value.to_evaluate || 0);

// get_my_training orders events newest-first; a chronological "Upcoming" reads
// better, and capping at three keeps it a teaser rather than a list page.
const upcomingTrainings = computed(() =>
	[...(myTraining.data?.upcoming || [])]
		.filter((event) => event.start_time)
		.sort((a, b) => new Date(a.start_time) - new Date(b.start_time))
		.slice(0, 3),
);

const quickActions = computed(() => {
	const actions = [
		{ label: __("Request leave"), icon: Calendar, to: { name: "MyLeave" } },
		{ label: __("New expense"), icon: CreditCard, to: { name: "MyExpenses" } },
		{ label: __("My Training"), icon: BookOpen, to: { name: "MyTraining" } },
		{ label: __("My HR Requests"), icon: ClipboardList, to: { name: "MyRequests" } },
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

		<div class="mb-6">
			<div class="flex items-center gap-2 text-sm text-ink-gray-5">
				<span
					class="flex h-7 w-7 items-center justify-center rounded-lg bg-surface-gray-2"
				>
					<svg
						class="h-4 w-4"
						viewBox="0 0 24 24"
						fill="none"
						stroke="currentColor"
						stroke-width="2"
					>
						<path d="M20 21a8 8 0 0 0-16 0" />
						<circle cx="12" cy="7" r="4" />
					</svg>
				</span>

				{{ __("My Space") }}
			</div>

			<p class="mt-1 text-sm text-ink-gray-5">
				{{ __("Here's what's happening today") }}
			</p>
		</div>

		<AppErrorState v-if="failed" :error="dashboard.error" :retry="() => dashboard.fetch()" />

		<template v-else>
			<!-- Quick actions -->
			<section class="flex flex-wrap gap-2">
				<button
					v-for="action in quickActions"
					:key="action.label"
					type="button"
					class="inline-flex items-center gap-2 rounded-lg border border-outline-gray-2 bg-white px-3.5 py-2 text-sm font-medium text-ink-gray-8 transition hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					@click="router.push(action.to)"
				>
					<component :is="action.icon" class="h-4 w-4 text-ink-gray-5" />
					{{ action.label }}
				</button>
			</section>

			<!-- Your actions -->
			<SectionCard v-if="toEvaluateCount" :title="__('Your actions')">
				<button
					type="button"
					class="flex w-full items-center justify-between rounded-lg text-left transition hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					@click="router.push({ name: 'MyTraining', params: { tab: 'to-evaluate' } })"
				>
					<div class="flex items-center gap-3">
						<span class="rounded-md bg-orange-50 p-2 text-orange-600">
							<ClipboardCheck class="h-5 w-5" />
						</span>

						<div>
							<div class="text-sm font-semibold text-ink-gray-9">
								{{ __("Training feedback") }}
							</div>

							<div class="text-xs text-ink-gray-5">
								{{
									__("{0} training(s) waiting for your feedback", [toEvaluateCount])
								}}
							</div>
						</div>
					</div>

					<ArrowRight class="h-4 w-4 text-ink-gray-4" />
				</button>
			</SectionCard>

			<!-- Upcoming -->
			<SectionCard v-if="upcomingTrainings.length" :title="__('Upcoming')">
				<template #actions>
					<RouterLink
						:to="{ name: 'MyTraining', params: { tab: 'upcoming' } }"
						class="inline-flex items-center gap-1 text-xs text-ink-gray-5 hover:text-ink-gray-8"
					>
						{{ __("View all") }}
						<ArrowRight class="h-3.5 w-3.5" />
					</RouterLink>
				</template>

				<ul class="space-y-2">
					<li
						v-for="event in upcomingTrainings"
						:key="event.name"
						class="flex items-center justify-between gap-3 rounded-lg border border-outline-gray-2 px-3 py-2"
					>
						<div class="min-w-0">
							<div class="truncate text-sm font-medium text-ink-gray-9">
								{{ event.event_name }}
							</div>

							<div class="text-xs text-ink-gray-5">
								{{ formatDate(event.start_time) }}
							</div>
						</div>

						<div class="flex shrink-0 items-center gap-1.5 text-xs text-ink-gray-5">
							<Monitor v-if="event.delivery_mode === 'Online'" class="h-3.5 w-3.5" />
							<MapPin v-else class="h-3.5 w-3.5" />

							<span class="max-w-[10rem] truncate">
								{{ event.location || __("Not set") }}
							</span>
						</div>
					</li>
				</ul>
			</SectionCard>

			<!-- Team overview (HR/Admin and managers) -->
			<SectionCard v-if="team?.is_manager_view" :title="__('Team')">
				<template #actions>
					<RouterLink
						:to="{ name: 'Directory' }"
						class="inline-flex items-center gap-1 text-xs text-ink-gray-5 hover:text-ink-gray-8"
					>
						{{ __("View all") }}
						<ArrowRight class="h-3.5 w-3.5" />
					</RouterLink>
				</template>

				<div class="grid grid-cols-3 gap-3">
					<div
						class="rounded-lg border border-outline-gray-2 bg-surface-gray-2 p-3 text-center"
					>
						<div class="text-2xl font-semibold text-ink-gray-9">
							{{ team.headcount }}
						</div>
						<div class="text-xs text-ink-gray-5">{{ __("people") }}</div>
					</div>
					<div
						class="rounded-lg border border-outline-gray-2 bg-surface-gray-2 p-3 text-center"
					>
						<div class="text-2xl font-semibold text-ink-gray-9">
							{{ onLeaveToday.length }}
						</div>
						<div class="text-xs text-ink-gray-5">{{ __("off today") }}</div>
					</div>
					<RouterLink
						:to="{ name: 'Approvals' }"
						class="rounded-lg border border-outline-gray-2 bg-surface-gray-2 p-3 text-center transition hover:bg-surface-gray-3 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					>
						<div class="text-2xl font-semibold text-ink-gray-9">
							{{ pendingApprovals }}
						</div>
						<div class="text-xs text-ink-gray-5">{{ __("approvals") }}</div>
					</RouterLink>
				</div>

				<div class="mt-4">
					<h4 class="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-gray-5">
						{{ __("Off today") }}
					</h4>
					<p v-if="!onLeaveToday.length" class="text-sm text-ink-gray-5">
						{{ __("No one is off today.") }}
					</p>
					<ul v-else class="space-y-2">
						<li
							v-for="leave in onLeaveToday"
							:key="leave.name || leave.employee"
							class="flex items-center justify-between rounded-lg border border-outline-gray-2 px-3 py-2"
						>
							<span class="truncate text-sm font-medium text-ink-gray-9">
								{{ leave.employee_name }}
							</span>
							<span class="ml-3 shrink-0 text-xs text-ink-gray-5">
								{{ __(leave.leave_type) }} ·
								{{ formatDateRange(leave.from_date, leave.to_date) }}
							</span>
						</li>
					</ul>
				</div>
			</SectionCard>

			<!-- Pending approvals (managers without the team view, but still approving) -->
			<SectionCard v-else-if="session.isHR || pendingApprovals">
				<button
					type="button"
					class="flex w-full items-center justify-between rounded-lg text-left transition focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					@click="router.push({ name: 'Approvals' })"
				>
					<div class="flex items-center gap-3">
						<span class="rounded-md bg-orange-50 p-2 text-orange-600">
							<ClipboardCheck class="h-5 w-5" />
						</span>
						<div>
							<div class="text-sm font-semibold text-ink-gray-9">
								{{ __("Approvals") }}
							</div>
							<div class="text-xs text-ink-gray-5">
								{{
									pendingApprovals
										? __("{0} item(s) waiting for you", [pendingApprovals])
										: __("Nothing waiting for you")
								}}
							</div>
						</div>
					</div>
					<ArrowRight class="h-4 w-4 text-ink-gray-4" />
				</button>
			</SectionCard>

			<!-- Leave balances -->
			<SectionCard :title="__('Leave balance')">
				<div
					v-if="dashboard.loading && !leaveBalances.length"
					class="py-6 text-center text-ink-gray-5"
				>
					{{ __("Loading…") }}
				</div>
				<AppEmptyState
					v-else-if="!leaveBalances.length"
					icon="lucide-calendar"
					:title="__('No leave balance')"
					:description="__('Your leave allocations will appear here.')"
				/>
				<div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
					<div
						v-for="[type, bal] in leaveBalances"
						:key="type"
						class="rounded-lg border border-outline-gray-2 bg-surface-gray-2 p-4"
					>
						<div class="truncate text-xs font-medium text-ink-gray-5" :title="type">
							{{ __(type) }}
						</div>
						<div class="mt-1 text-2xl font-semibold text-ink-gray-9">
							{{ formatNumber(bal.balance_leaves, 1) }}
						</div>
						<div class="text-xs text-ink-gray-5">
							{{ __("of {0} allocated", [formatNumber(bal.allocated_leaves, 1)]) }}
						</div>
					</div>
				</div>
			</SectionCard>

			<!-- Today's shift -->
			<SectionCard v-if="todaysShift" :title="__('Today\'s shift')">
				<div class="text-sm font-medium text-ink-gray-9">{{ todaysShift.shift_type }}</div>
				<div class="mt-1 text-xs text-ink-gray-5">
					{{ todaysShift.start_time }} – {{ todaysShift.end_time }}
				</div>
			</SectionCard>

			<!-- Recent activity -->
			<section class="grid grid-cols-1 gap-4 lg:grid-cols-2">
				<SectionCard :title="__('Recent leave')">
					<template #actions>
						<RouterLink
							:to="{ name: 'MyLeave' }"
							class="text-xs text-ink-gray-5 hover:text-ink-gray-8"
						>
							{{ __("View all") }}
						</RouterLink>
					</template>
					<AppEmptyState
						v-if="!recentLeaves.length"
						icon="lucide-calendar"
						:title="__('No leave yet')"
						:description="__('Your leave requests will appear here.')"
					/>
					<ul v-else class="space-y-2">
						<li
							v-for="leave in recentLeaves"
							:key="leave.name"
							class="flex items-center justify-between rounded-lg border border-outline-gray-2 px-3 py-2"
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
				</SectionCard>

				<SectionCard :title="__('Recent expenses')">
					<template #actions>
						<RouterLink
							:to="{ name: 'MyExpenses' }"
							class="text-xs text-ink-gray-5 hover:text-ink-gray-8"
						>
							{{ __("View all") }}
						</RouterLink>
					</template>
					<AppEmptyState
						v-if="!recentExpenses.length"
						icon="lucide-credit-card"
						:title="__('No expenses yet')"
						:description="__('Your expense claims will appear here.')"
					/>
					<ul v-else class="space-y-2">
						<li
							v-for="claim in recentExpenses"
							:key="claim.name"
							class="flex items-center justify-between rounded-lg border border-outline-gray-2 px-3 py-2"
						>
							<div class="min-w-0">
								<div class="truncate text-sm font-medium text-ink-gray-9">
									{{ formatAmount(claim.total_claimed_amount, claim.currency) }}
								</div>
								<div class="text-xs text-ink-gray-5">
									{{ formatDate(claim.posting_date) }}
								</div>
							</div>
							<StatusBadge :status="claim.status || claim.approval_status" />
						</li>
					</ul>
				</SectionCard>
			</section>
		</template>
	</BPage>
</template>
