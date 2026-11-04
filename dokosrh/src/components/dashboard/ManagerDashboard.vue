<script setup>
// Manager dashboard — "what needs my attention today?".
//
// Deliberately bespoke (not an AreaPage): a manager is not an HR area, and the
// generic summary stub cannot answer this question. Everything here reuses
// server-scoped payloads that already exist: the approvals inbox (items
// awaiting THIS user, with inline approve/reject), and the team snapshot +
// scoped directory that back the Home screen. No manager-specific endpoint,
// no hierarchy logic client-side — the server decides who is visible.
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { Button, toast } from "frappe-ui";
import { ArrowRight, Check, ChevronRight, X } from "lucide-vue-next";
import { BAvatar, BBadge } from "dokos-ui";

import AppEmptyState from "@/components/AppEmptyState.vue";
import AppErrorState from "@/components/AppErrorState.vue";
import SectionCard from "@/components/SectionCard.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import AppKpiCard from "@/components/cards/AppKpiCard.vue";
import AppKpiGrid from "@/components/cards/AppKpiGrid.vue";
import { session } from "@/data/session";
import { dashboard } from "@/data/dashboard";
import { allEmployees } from "@/data/directory";
import { approvalsInbox, approveRequest, rejectRequest } from "@/data/approvals";
import { detailRoute, recordRoute } from "@/utils/recordRoute";
import { formatDateRange } from "@/utils/format";

const router = useRouter();

const greetingName = computed(
	() => session.employee?.first_name || session.user?.first_name || "",
);

/* -------------------------------------------------------------------------- */
/* Data                                                                        */
/* -------------------------------------------------------------------------- */

const team = computed(() => dashboard.data?.team || null);
const awayToday = computed(() => team.value?.on_leave_today || []);

// The subtree includes the manager themselves; "my team" reads better without.
const TEAM_LIMIT = 8;
const teamMembers = computed(() =>
	(allEmployees.data || [])
		.filter((member) => member.status === "Active" && member.name !== session.employee?.name)
		.slice(0, TEAM_LIMIT),
);

const approvals = computed(() =>
	(approvalsInbox.data || []).filter((item) => item.pending === true),
);

const kpis = computed(() => [
	{ key: "team", label: __("Team"), value: team.value?.headcount ?? 0 },
	{ key: "away", label: __("Away today"), value: awayToday.value.length },
	{ key: "pending", label: __("Pending"), value: approvals.value.length },
]);

/* -------------------------------------------------------------------------- */
/* Approvals — same flow as the Approvals inbox                                */
/* -------------------------------------------------------------------------- */

const busy = ref(""); // name of the row currently being actioned

async function decide(item, approve) {
	busy.value = item.name;
	try {
		const fn = approve ? approveRequest : rejectRequest;
		await fn.submit({ doctype: item.doctype, name: item.name });
		toast.success(approve ? __("Approved") : __("Rejected"));
		// The Pending KPI derives from this same resource, so one reload
		// refreshes both the list and the counter. The page stays mounted.
		approvalsInbox.reload();
	} catch (e) {
		const err = (approve ? approveRequest : rejectRequest).error;
		toast.error(err?.messages?.[0] || __("Action failed"));
	} finally {
		busy.value = "";
	}
}

function openApproval(item) {
	router.push(detailRoute(item.doctype, item.name));
}

function openMember(member) {
	router.push(recordRoute("Employee", member.name));
}

function retryAll() {
	dashboard.fetch();
	approvalsInbox.fetch();
	allEmployees.fetch();
}

const failed = computed(
	() =>
		Boolean(dashboard.error) &&
		!dashboard.data &&
		Boolean(approvalsInbox.error) &&
		!approvalsInbox.data,
);
</script>

<template>
	<BPage>
		<BHeader
			:title="greetingName ? __('Hello, {0}', [greetingName]) : __('Manager Dashboard')"
		/>

		<p class="mb-6 text-sm text-ink-gray-5">
			{{ __("Here's what needs your attention today") }}
		</p>

		<AppErrorState v-if="failed" :error="dashboard.error" :retry="retryAll" />

		<template v-else>
			<!-- KPIs -->
			<AppKpiGrid v-if="team?.is_manager_view" cols="base-1 sm-3 lg-3" gap="3">
				<AppKpiCard
					v-for="kpi in kpis"
					:key="kpi.key"
					:label="kpi.label"
					:value="kpi.value"
				/>
			</AppKpiGrid>

			<!-- Needs your attention -->
			<SectionCard :title="__('Needs your attention')">
				<template #actions>
					<RouterLink
						v-if="session.isHR"
						:to="{ name: 'Approvals' }"
						class="inline-flex items-center gap-1 text-xs text-ink-gray-5 hover:text-ink-gray-8"
					>
						{{ __("View all") }}
						<ArrowRight class="h-3.5 w-3.5" />
					</RouterLink>
				</template>

				<div
					v-if="approvalsInbox.loading && !approvals.length"
					class="py-6 text-center text-ink-gray-5"
				>
					{{ __("Loading…") }}
				</div>

				<AppErrorState
					v-else-if="approvalsInbox.error"
					:error="approvalsInbox.error"
					:retry="() => approvalsInbox.reload()"
				/>

				<AppEmptyState
					v-else-if="!approvals.length"
					icon="lucide-inbox"
					:title="__('All caught up')"
					:description="__('Nothing is waiting for your approval.')"
				/>

				<ul v-else class="space-y-2">
					<li
						v-for="item in approvals"
						:key="`${item.doctype}:${item.name}`"
						class="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-outline-gray-2 px-3 py-2.5 transition hover:bg-surface-gray-2 focus-visible:bg-surface-gray-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						role="button"
						tabindex="0"
						:aria-label="
							__('Open {0} for {1}', [__(item.doctype), item.employee_name])
						"
						@click="openApproval(item)"
						@keydown.enter.prevent="openApproval(item)"
						@keydown.space.prevent="openApproval(item)"
					>
						<div class="min-w-0 flex-1">
							<div class="flex items-center gap-2">
								<BBadge theme="gray" variant="subtle">{{
									__(item.doctype)
								}}</BBadge>

								<span class="truncate text-sm font-medium text-ink-gray-9">
									{{ item.employee_name || item.employee }}
								</span>

								<StatusBadge :status="item.status" :doctype="item.doctype" />
							</div>

							<div class="mt-0.5 truncate text-xs text-ink-gray-5">
								<span v-if="item.title">{{ __(String(item.title)) }}</span>

								<span v-if="item.from_date">
									{{ item.title ? " · " : ""
									}}{{ formatDateRange(item.from_date, item.to_date) }}
								</span>
							</div>
						</div>

						<div class="flex items-center gap-1.5">
							<Button
								theme="green"
								variant="subtle"
								:loading="busy === item.name"
								:aria-label="
									__('Approve {0} for {1}', [
										__(item.doctype),
										item.employee_name,
									])
								"
								@click.stop="decide(item, true)"
							>
								<template #prefix><Check class="h-4 w-4" /></template>
								{{ __("Approve") }}
							</Button>

							<Button
								theme="red"
								variant="subtle"
								:loading="busy === item.name"
								:aria-label="
									__('Reject {0} for {1}', [
										__(item.doctype),
										item.employee_name,
									])
								"
								@click.stop="decide(item, false)"
							>
								<template #prefix><X class="h-4 w-4" /></template>
								{{ __("Reject") }}
							</Button>
						</div>
					</li>
				</ul>
			</SectionCard>

			<!-- My team -->
			<SectionCard :title="__('My team')">
				<template #actions>
					<RouterLink
						:to="{ name: 'Directory' }"
						class="inline-flex items-center gap-1 text-xs text-ink-gray-5 hover:text-ink-gray-8"
					>
						{{ __("View all") }}
						<ArrowRight class="h-3.5 w-3.5" />
					</RouterLink>
				</template>

				<div
					v-if="allEmployees.loading && !teamMembers.length"
					class="py-6 text-center text-ink-gray-5"
				>
					{{ __("Loading…") }}
				</div>

				<AppErrorState
					v-else-if="allEmployees.error"
					:error="allEmployees.error"
					:retry="() => allEmployees.reload()"
				/>

				<AppEmptyState
					v-else-if="!teamMembers.length"
					icon="lucide-users"
					:title="
						team?.is_manager_view
							? __('No team members to show')
							: __('You have no direct reports')
					"
					:description="
						team?.is_manager_view
							? __('Your team members will appear here once they report to you.')
							: __('People who report to you will appear here.')
					"
				/>

				<ul v-else class="divide-y divide-outline-gray-1">
					<li
						v-for="member in teamMembers"
						:key="member.name"
						class="flex cursor-pointer items-center gap-3 py-2.5 transition hover:bg-surface-gray-2 focus-visible:bg-surface-gray-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3 sm:px-2"
						role="button"
						tabindex="0"
						:aria-label="__('Open employee file for {0}', [member.employee_name])"
						@click="openMember(member)"
						@keydown.enter.prevent="openMember(member)"
						@keydown.space.prevent="openMember(member)"
					>
						<BAvatar :label="member.employee_name" :image="member.image" size="sm" />

						<div class="min-w-0 flex-1">
							<p class="truncate text-sm font-medium text-ink-gray-9">
								{{ member.employee_name }}
							</p>

							<p class="truncate text-xs text-ink-gray-5">
								{{
									[member.designation, member.department]
										.filter(Boolean)
										.join(" · ")
								}}
							</p>
						</div>

						<ChevronRight class="h-4 w-4 shrink-0 text-ink-gray-4" />
					</li>
				</ul>
			</SectionCard>
		</template>
	</BPage>
</template>
