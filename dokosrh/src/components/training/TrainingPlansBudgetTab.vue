<script setup>
// Plan & Budget tab of the Training area: one card per Training Plan.
//
// Replaces the generic table for this tab only — every figure on a card is a
// server-provided field (the plan recomputes them on save), including the
// utilization percentage. The states below are presentation only, never
// business rules: an overrun or a nearly-exhausted envelope is surfaced so an
// HR manager sees it without opening the record, but nothing here decides
// what a plan may do.
//
// Cards navigate exactly like the dashboard's interactive cards (detailRoute,
// Enter/Space/focus-visible), and creation still goes through the generic
// ResourceFormDialog — this view changes the list presentation, not the flow.
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { Button, FormControl, createListResource } from "frappe-ui";
import { Plus, Search } from "lucide-vue-next";

import StatusBadge from "@/components/StatusBadge.vue";
import AppCard from "@/components/AppCard.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import ResourceFormDialog from "@/components/area/ResourceFormDialog.vue";
import { detailRoute } from "@/utils/recordRoute";
import { formatAmount, formatDateRange } from "@/utils/format";

const emit = defineEmits(["submitted"]);

const router = useRouter();

const STATUSES = ["Draft", "Active", "Closed"];

const statusFilter = ref("All");
const search = ref("");

const plans = createListResource({
	doctype: "Training Plan",
	fields: [
		"name",
		"plan_name",
		"fiscal_year",
		"from_date",
		"to_date",
		"status",
		"total_budget",
		"committed_amount",
		"spent_amount",
		"remaining_budget",
		"budget_utilisation",
		"currency",
	],
	orderBy: "from_date desc",
	pageLength: 100,
	auto: true,
});

// The dataset is one small page (same ceiling as the generic tabs), so the
// chips and the free-text search narrow what is loaded rather than lying
// about hidden rows.
const rows = computed(() => {
	let data = plans.data || [];

	if (statusFilter.value !== "All") {
		data = data.filter((plan) => plan.status === statusFilter.value);
	}

	const term = search.value.trim().toLowerCase();
	if (term) {
		data = data.filter((plan) =>
			[plan.plan_name, plan.fiscal_year, plan.name].some(
				(value) => value && String(value).toLowerCase().includes(term),
			),
		);
	}

	return data;
});

const isNarrowed = computed(() => statusFilter.value !== "All" || !!search.value.trim());

function resetView() {
	statusFilter.value = "All";
	search.value = "";
}

/* -------------------------------------------------------------------------- */
/* Visual states — presentation only                                           */
/* -------------------------------------------------------------------------- */

const isOver = (plan) => Number(plan.remaining_budget) < 0;

const isClosed = (plan) => plan.status === "Closed";

// Rounded for display; the percentage itself always comes from the server.
const utilizationPercent = (plan) => Math.round(Number(plan.budget_utilisation || 0));

const isNearLimit = (plan) =>
	!isOver(plan) && !isClosed(plan) && utilizationPercent(plan) >= 90;

function barTheme(plan) {
	if (isOver(plan)) return "bg-red-500";
	if (isNearLimit(plan)) return "bg-orange-500";
	if (isClosed(plan)) return "bg-gray-400";

	return "bg-blue-500";
}

/* -------------------------------------------------------------------------- */
/* Navigation & creation                                                       */
/* -------------------------------------------------------------------------- */

function openPlan(plan) {
	router.push(detailRoute("Training Plan", plan.name));
}

const showDialog = ref(false);
const editName = ref(null);

function openNew() {
	editName.value = null;
	showDialog.value = true;
}

function onSubmitted() {
	plans.reload();
	emit("submitted");
}
</script>

<template>
	<div class="space-y-3">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<div class="flex flex-wrap items-center gap-2">
				<div role="search" class="w-56">
					<FormControl
						v-model="search"
						type="text"
						:placeholder="__('Search plans…')"
						:aria-label="__('Search plans')"
					>
						<template #prefix>
							<Search class="h-4 w-4 text-ink-gray-5" />
						</template>
					</FormControl>
				</div>

				<div
					class="flex items-center gap-1"
					role="group"
					:aria-label="__('Filter by status')"
				>
					<Button
						v-for="option in ['All', ...STATUSES]"
						:key="option"
						size="sm"
						:variant="statusFilter === option ? 'solid' : 'subtle'"
						:aria-pressed="statusFilter === option"
						@click="statusFilter = option"
					>
						{{ option === "All" ? __("All") : __(option) }}
					</Button>
				</div>

				<Button v-if="isNarrowed" variant="ghost" @click="resetView">
					{{ __("Reset") }}
				</Button>
			</div>

			<Button variant="solid" @click="openNew">
				<template #prefix>
					<Plus class="h-4 w-4" />
				</template>
				{{ __("New development plan") }}
			</Button>
		</div>

		<!-- Filtering changes the grid without moving focus. -->
		<p aria-live="polite" class="sr-only">
			{{ plans.loading ? __("Loading…") : __("{0} plans shown", [rows.length]) }}
		</p>

		<div v-if="plans.loading && !rows.length" class="py-8 text-center text-ink-gray-5">
			{{ __("Loading…") }}
		</div>

		<AppEmptyState
			v-else-if="!rows.length && isNarrowed"
			icon="lucide-search-x"
			:title="__('No matching plans')"
			:description="__('No plan matches this search and filters.')"
		>
			<Button variant="subtle" @click="resetView">
				{{ __("Clear search and filters") }}
			</Button>
		</AppEmptyState>

		<AppEmptyState
			v-else-if="!rows.length"
			icon="lucide-inbox"
			:title="__('Nothing here yet')"
			:description="__('Create the first development plan to get started.')"
		/>

		<div v-else class="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
			<AppCard
				v-for="plan in rows"
				:key="plan.name"
				class="!bg-[var(--surface-white)] cursor-pointer overflow-hidden !rounded-2xl transition hover:shadow-md focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:outline-none"
				role="button"
				tabindex="0"
				:aria-label="__('Open plan {0}', [plan.plan_name])"
				@click="openPlan(plan)"
				@keydown.enter.prevent="openPlan(plan)"
				@keydown.space.prevent="openPlan(plan)"
			>
				<div class="p-5">
					<!-- IDENTITY -->

					<div class="flex items-start justify-between gap-3">
						<h3 class="min-w-0 truncate text-base font-semibold text-ink-gray-9">
							{{ plan.plan_name }}
						</h3>

						<StatusBadge :status="plan.status" doctype="Training Plan" />
					</div>

					<p
						class="mt-1 truncate text-xs text-ink-gray-5"
						:class="{ 'opacity-70': isClosed(plan) }"
					>
						{{ [plan.fiscal_year, formatDateRange(plan.from_date, plan.to_date)].filter(Boolean).join(" · ") }}
					</p>

					<!-- ENVELOPE -->

					<div class="mt-4">
						<p class="text-xs uppercase tracking-wide text-ink-gray-5">
							{{ __("Budget") }}
						</p>

						<p class="mt-0.5 text-xl font-bold tracking-tight text-ink-gray-9">
							{{ formatAmount(plan.total_budget, plan.currency) }}
						</p>
					</div>

					<div
						class="mt-3 grid grid-cols-2 gap-4"
						:class="{ 'opacity-70': isClosed(plan) }"
					>
						<div>
							<p class="text-xs text-ink-gray-5">
								{{ __("Committed") }}
							</p>

							<p class="mt-0.5 truncate text-sm font-semibold text-ink-gray-9">
								{{ formatAmount(plan.committed_amount, plan.currency) }}
							</p>
						</div>

						<div>
							<p class="text-xs text-ink-gray-5">
								{{ __("Spent") }}
							</p>

							<p class="mt-0.5 truncate text-sm font-semibold text-ink-gray-9">
								{{ formatAmount(plan.spent_amount, plan.currency) }}
							</p>
						</div>
					</div>

					<!-- UTILIZATION -->

					<div class="mt-4" :class="{ 'opacity-70': isClosed(plan) }">
						<div class="flex items-center justify-between gap-2">
							<p class="text-xs text-ink-gray-5">
								{{ __("Budget utilization") }}
							</p>

							<div class="flex items-center gap-2">
								<span
									v-if="isNearLimit(plan)"
									class="text-xs font-medium text-ink-orange-7"
								>
									{{ __("Close to limit") }}
								</span>

								<span class="text-sm font-semibold text-ink-gray-9">
									{{ utilizationPercent(plan) }}%
								</span>
							</div>
						</div>

						<div class="mt-1.5 h-2 overflow-hidden rounded-full bg-surface-gray-2">
							<div
								class="h-full rounded-full transition-all duration-700"
								:class="barTheme(plan)"
								:style="{
									width: `${Math.min(utilizationPercent(plan), 100)}%`,
								}"
							></div>
						</div>
					</div>

					<!-- REMAINING — the figure the card is built around -->

					<div class="mt-4 border-t border-outline-gray-1 pt-3">
						<p
							class="text-xs"
							:class="isOver(plan) ? 'font-semibold text-ink-red-7' : 'text-ink-gray-5'"
						>
							{{ isOver(plan) ? __("Over budget") : __("Remaining") }}
						</p>

						<p
							class="mt-1 text-2xl font-bold tracking-tight"
							:class="isOver(plan) ? 'text-ink-red-7' : 'text-ink-gray-9'"
						>
							{{ formatAmount(plan.remaining_budget, plan.currency) }}
						</p>
					</div>
				</div>
			</AppCard>
		</div>

		<ResourceFormDialog
			v-model="showDialog"
			doctype="Training Plan"
			:name="editName"
			@submitted="onSubmitted"
		/>
	</div>
</template>
