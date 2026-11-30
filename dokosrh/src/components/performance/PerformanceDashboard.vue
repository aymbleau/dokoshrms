<script setup>
import { userLocale } from "@/utils/format";
import { computed } from "vue";
import { useRouter } from "vue-router";
import { createResource } from "frappe-ui";
import { Activity, ClipboardCheck, Flag, MessageSquare, RefreshCw, Users } from "lucide-vue-next";
import AppCard from "@/components/AppCard.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import { detailRoute } from "@/utils/recordRoute";

const router = useRouter();
const dashboard = createResource({ url: "hrms.api.dokosrh.get_performance_dashboard", auto: true });
const data = computed(() => dashboard.data || {});
const stats = computed(() => data.value.stats || {});

const summaryCards = computed(() => [
	{
		label: __("Open evaluations"),
		value: stats.value.open_appraisals || 0,
		icon: ClipboardCheck,
		tab: "appraisals",
	},
	{
		label: __("Goals to follow up"),
		value: stats.value.goals_in_progress || 0,
		icon: Flag,
		tab: "goals",
	},
	{
		label: __("Feedback pending"),
		value: stats.value.pending_feedback || 0,
		icon: MessageSquare,
		tab: "feedback",
		query: { docstatus: 0 },
	},
	{
		label: __("Professional reviews overdue"),
		value: stats.value.professional_reviews_overdue || 0,
		icon: Activity,
		tab: "professional-reviews",
		query: { overdue_only: 1 },
	},
]);

function openTab(tab, query = {}) {
	router.push({ name: "Performance", params: { tab }, query });
}

function openRecord(doctype, name) {
	if (name) router.push(detailRoute(doctype, name));
}

function formatDate(value) {
	if (!value) return "";
	return new Intl.DateTimeFormat(userLocale(), { day: "numeric", month: "short", year: "numeric" }).format(new Date(value));
}

function progressPercent(campaign) {
	if (!campaign.expected) return 0;
	return Math.round((campaign.received / campaign.expected) * 100);
}
</script>

<template>
	<div class="space-y-5 pb-8">
		<div class="flex items-center justify-end">
			<Button variant="subtle" :disabled="dashboard.loading" @click="dashboard.reload()">
				<template #prefix><RefreshCw class="h-4 w-4" :class="dashboard.loading && 'animate-spin'" /></template>
				{{ __("Refresh") }}
			</Button>
		</div>

		<div class="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
			<AppCard
				v-for="card in summaryCards"
				:key="card.tab"
				class="cursor-pointer transition hover:border-outline-gray-2 hover:shadow-sm focus-within:ring-2 focus-within:ring-outline-gray-3"
				role="button"
				tabindex="0"
				@click="openTab(card.tab, card.query)"
				@keydown.enter.prevent="openTab(card.tab, card.query)"
				@keydown.space.prevent="openTab(card.tab, card.query)"
			>
				<div class="flex items-start justify-between gap-3 p-4">
					<div>
						<p class="text-sm text-ink-gray-5">{{ card.label }}</p>
						<p class="mt-2 text-2xl font-semibold tabular-nums text-ink-gray-9">
							{{ dashboard.loading && !dashboard.data ? "—" : card.value }}
						</p>
					</div>
					<component :is="card.icon" class="h-5 w-5 text-ink-gray-5" aria-hidden="true" />
				</div>
			</AppCard>
		</div>

		<div v-if="dashboard.loading && !dashboard.data" class="py-8 text-center text-sm text-ink-gray-5">
			{{ __("Loading evaluation data…") }}
		</div>

		<div v-else class="grid gap-4 xl:grid-cols-2">
			<AppCard>
				<div class="flex items-center justify-between gap-3 border-b border-outline-gray-1 px-4 py-3">
					<h2 class="font-semibold text-ink-gray-9">{{ __("Professional reviews to schedule") }}</h2>
					<Button variant="ghost" @click="openTab('professional-reviews')">{{ __("View all") }}</Button>
				</div>
				<div v-if="data.professional_reviews?.length" class="divide-y divide-outline-gray-1">
					<button
						v-for="review in data.professional_reviews"
						:key="review.employee"
						type="button"
						class="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition hover:bg-surface-gray-1"
						@click="openTab('professional-reviews', { employee: review.employee, company: review.company })"
					>
						<span class="min-w-0">
							<span class="block truncate text-sm font-medium text-ink-gray-8">{{ review.employee_name }}</span>
							<span class="mt-0.5 block text-xs text-ink-gray-5">{{ __("Due {0}", [formatDate(review.due_date)]) }}</span>
						</span>
						<StatusBadge :status="review.status" />
					</button>
				</div>
				<AppEmptyState v-else icon="lucide-circle-check" :title="__('No professional review due soon')" :description="__('Active employees are up to date.')" />
			</AppCard>

			<AppCard>
				<div class="flex items-center justify-between gap-3 border-b border-outline-gray-1 px-4 py-3">
					<h2 class="font-semibold text-ink-gray-9">{{ __("360° campaigns in progress") }}</h2>
					<Button variant="ghost" @click="openTab('campaigns')">{{ __("View all") }}</Button>
				</div>
				<div v-if="data.campaigns?.length" class="divide-y divide-outline-gray-1">
					<button
						v-for="campaign in data.campaigns"
						:key="campaign.name"
						type="button"
						class="w-full px-4 py-3 text-left transition hover:bg-surface-gray-1"
						@click="openRecord('Feedback Campaign', campaign.name)"
					>
						<span class="flex items-center justify-between gap-3">
							<span class="truncate text-sm font-medium text-ink-gray-8">{{ campaign.employee_name }}</span>
							<span class="shrink-0 text-xs text-ink-gray-5">{{ campaign.received }} / {{ campaign.expected }}</span>
						</span>
						<span class="mt-2 block h-1.5 overflow-hidden rounded-full bg-surface-gray-2">
							<span class="block h-full rounded-full bg-ink-blue-5" :style="{ width: `${progressPercent(campaign)}%` }" />
						</span>
						<span class="mt-1 block text-xs text-ink-gray-5">{{ campaign.due_date ? __("Due {0}", [formatDate(campaign.due_date)]) : __("No due date") }}</span>
					</button>
				</div>
				<AppEmptyState v-else icon="lucide-users" :title="__('No active campaigns')" :description="__('Launch a 360° campaign to collect feedback.')">
					<Button variant="subtle" @click="openTab('campaigns', { new: 1 })">{{ __("Create a campaign") }}</Button>
				</AppEmptyState>
			</AppCard>

			<AppCard>
				<div class="flex items-center justify-between gap-3 border-b border-outline-gray-1 px-4 py-3">
					<h2 class="font-semibold text-ink-gray-9">{{ __("Goals in progress") }}</h2>
					<Button variant="ghost" @click="openTab('goals')">{{ __("View all") }}</Button>
				</div>
				<div v-if="data.goals?.length" class="divide-y divide-outline-gray-1">
					<button
						v-for="goal in data.goals"
						:key="goal.name"
						type="button"
						class="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition hover:bg-surface-gray-1"
						@click="openRecord('Goal', goal.name)"
					>
						<span class="min-w-0">
							<span class="block truncate text-sm font-medium text-ink-gray-8">{{ goal.goal_name }}</span>
							<span class="mt-0.5 block text-xs text-ink-gray-5">{{ goal.employee_name }} · {{ goal.end_date ? formatDate(goal.end_date) : __('No end date') }}</span>
						</span>
						<span class="shrink-0 text-sm tabular-nums text-ink-gray-6">{{ goal.progress || 0 }}%</span>
					</button>
				</div>
				<AppEmptyState v-else icon="lucide-target" :title="__('No goals to follow up')" :description="__('New goals will appear here.')" />
			</AppCard>

			<AppCard>
				<div class="flex items-center justify-between gap-3 border-b border-outline-gray-1 px-4 py-3">
					<h2 class="font-semibold text-ink-gray-9">{{ __("Open evaluations") }}</h2>
					<Button variant="ghost" @click="openTab('appraisals')">{{ __("View all") }}</Button>
				</div>
				<div v-if="data.open_appraisals?.length" class="divide-y divide-outline-gray-1">
					<button
						v-for="appraisal in data.open_appraisals"
						:key="appraisal.name"
						type="button"
						class="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition hover:bg-surface-gray-1"
						@click="openRecord('Appraisal', appraisal.name)"
					>
						<span class="min-w-0">
							<span class="block truncate text-sm font-medium text-ink-gray-8">{{ appraisal.employee_name }}</span>
							<span class="mt-0.5 block text-xs text-ink-gray-5">{{ appraisal.appraisal_cycle }} · {{ __(appraisal.appraisal_type) }}</span>
						</span>
						<Users class="h-4 w-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
					</button>
				</div>
				<AppEmptyState v-else icon="lucide-clipboard-check" :title="__('No open evaluations')" :description="__('New evaluations will appear here.')" />
			</AppCard>
		</div>
	</div>
</template>
