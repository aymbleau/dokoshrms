<script setup>
import { userLocale } from "@/utils/format";
import { computed } from "vue";
import { useRouter } from "vue-router";
import { Button, createResource } from "frappe-ui";
import AppIcon from "@/components/AppIcon.vue";
import AppCard from "@/components/AppCard.vue";
import { BAvatar, BBadge } from "dokos-ui";

import StatusBadge from "@/components/StatusBadge.vue";
import { detailRoute } from "@/utils/recordRoute";

const router = useRouter();

/* -------------------------------------------------------------------------- */
/* Resource                                                                  */
/* -------------------------------------------------------------------------- */

const dashboard = createResource({
	url: "hrms.api.dokosrh.get_training_dashboard",
	auto: true,
});

/* -------------------------------------------------------------------------- */
/* Data                                                                       */
/* -------------------------------------------------------------------------- */

const data = computed(() => dashboard.data || {});

const alerts = computed(() => data.value.alerts || []);
const stats = computed(() => data.value.stats || {});
const upcomingEvents = computed(() => data.value.upcoming_events || []);
const pendingRequests = computed(() => data.value.pending_requests || []);
const budget = computed(() => data.value.budget || {});
const lmsAvailable = computed(() => data.value.lms_available);

const featuredEvent = computed(() => upcomingEvents.value[0] || null);

const planningEvents = computed(() => upcomingEvents.value.slice(1, 5));

const planningRequests = computed(() => pendingRequests.value.slice(0, 4));

/* -------------------------------------------------------------------------- */
/* Navigation                                                                 */
/* -------------------------------------------------------------------------- */

// Destinations reuse the area's own tab routes — the same pattern the summary
// widgets in areas/training.js already rely on. No new route is introduced.
const openTab = (tab, query = {}) => {
	router.push({ name: "Training", params: { tab }, query });
};

// One entry per watchlist row; every row leads where its number can be acted on.
const watchlistItems = computed(() => [
	{
		key: "requests",
		icon: "clock",
		iconClass: "text-ink-orange-7",
		value: stats.value.open_requests || 0,
		label: __("Pending requests"),
		description: __("Require HR action"),
		route: { name: "Training", params: { tab: "requests" }, query: { status: "Open" } },
	},
	{
		key: "mandatory",
		icon: "users",
		iconClass: "text-ink-blue-5",
		value: stats.value.mandatory_participants || 0,
		label: __("Mandatory participants"),
		description: __("On upcoming sessions"),
		route: {
			name: "Training",
			params: { tab: "events" },
			query: { event_status: "Scheduled" },
		},
	},
	{
		key: "sessions",
		icon: "calendar",
		iconClass: "text-ink-gray-5",
		value: stats.value.upcoming_events || 0,
		label: __("Upcoming sessions"),
		description: __("Schedule for the coming weeks"),
		route: {
			name: "Training",
			params: { tab: "events" },
			query: { event_status: "Scheduled" },
		},
	},
]);

/* -------------------------------------------------------------------------- */
/* Budget                                                                     */
/* -------------------------------------------------------------------------- */

// Same definition as the server (TrainingPlan.calculate_budget): consumption is
// whichever of committed and spent is larger — never their sum, which would
// double-count a delivered line.
const budgetPercentage = computed(() => {
	const total = Number(budget.value.total_budget || 0);
	const consumed = Math.max(
		Number(budget.value.committed_amount || 0),
		Number(budget.value.spent_amount || 0),
	);

	if (!total) return 0;

	return Math.round((consumed / total) * 100);
});

/* -------------------------------------------------------------------------- */
/* Formatting                                                                 */
/* -------------------------------------------------------------------------- */

const formatDate = (date) => {
	if (!date) return "";

	return new Intl.DateTimeFormat(userLocale(), {
		day: "numeric",
		month: "short",
	}).format(new Date(date));
};

const formatWeekday = (date) => {
	if (!date) return "";

	return new Intl.DateTimeFormat(userLocale(), {
		weekday: "long",
	}).format(new Date(date));
};

const formatTime = (date) => {
	if (!date) return "";

	return new Intl.DateTimeFormat(userLocale(), {
		hour: "2-digit",
		minute: "2-digit",
	}).format(new Date(date));
};

// Plans in several currencies come back without one: show plain numbers then.
const formatAmount = (value) => {
	const currency = budget.value.currency;
	return new Intl.NumberFormat(userLocale(), {
		...(currency ? { style: "currency", currency } : {}),
		maximumFractionDigits: 0,
	}).format(Number(value || 0));
};

/* -------------------------------------------------------------------------- */
/* Training helpers                                                           */
/* -------------------------------------------------------------------------- */

const eventParticipants = (event) => event?.participants || [];

const eventModeIcon = (mode) => (mode === "Online" ? "monitor" : "map-pin");

const priorityTheme = (priority) => {
	return (
		{
			High: "red",
			Medium: "orange",
			Low: "gray",
		}[priority] || "gray"
	);
};

const priorityLabel = (priority) => {
	return (
		{
			High: __("High"),
			Medium: __("Medium"),
			Low: __("Low"),
		}[priority] || priority
	);
};

/* -------------------------------------------------------------------------- */
/* Navigation                                                                 */
/* -------------------------------------------------------------------------- */

const openRecord = (doctype, name) => {
	if (!name) return;

	router.push(detailRoute(doctype, name));
};

const openTrainingEvent = (event) => {
	openRecord("Training Event", event?.name);
};

const openTrainingRequest = (request) => {
	openRecord("Training Request", request?.name);
};

/* -------------------------------------------------------------------------- */
/* Actions                                                                    */
/* -------------------------------------------------------------------------- */

const reload = () => {
	dashboard.reload();
};
</script>

<template>
	<div class="space-y-5 pb-8">
		<!-- OUVRIR LMS -->

		<div v-if="lmsAvailable" class="flex justify-end">
			<Button link="/lms" variant="subtle" size="sm">
				{{ __("Open LMS") }}

				<template #suffix>
					<AppIcon name="external-link" class="h-4 w-4" />
				</template>
			</Button>
		</div>

		<!-- ================================================= -->
		<!-- PROCHAINE SESSION + À SURVEILLER -->
		<!-- ================================================= -->

		<div class="grid gap-5 xl:grid-cols-[1.6fr_1fr]">
			<!-- PROCHAINE SESSION -->

			<AppCard
				v-if="featuredEvent"
				class="!bg-[var(--surface-white)] cursor-pointer overflow-hidden !rounded-2xl transition hover:shadow-md focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:outline-none"
				role="button"
				tabindex="0"
				:aria-label="__('Open session {0}', [featuredEvent.event_name])"
				@click="openTrainingEvent(featuredEvent)"
				@keydown.enter.prevent="openTrainingEvent(featuredEvent)"
				@keydown.space.prevent="openTrainingEvent(featuredEvent)"
			>
				<div class="border-b border-outline-gray-1 px-5 py-4 sm:px-6">
					<div class="flex items-center justify-between gap-3">
						<div>
							<p
								class="text-xs font-semibold uppercase tracking-wider text-ink-blue-5"
							>
								{{ __("Next session") }}
							</p>

							<h2 class="mt-1 text-xl font-semibold text-ink-gray-9">
								{{ featuredEvent.event_name }}
							</h2>
						</div>

						<StatusBadge
							:status="featuredEvent.event_status"
							doctype="Training Event"
						/>
					</div>
				</div>

				<div class="p-5 sm:p-6">
					<div class="grid gap-5 md:grid-cols-[110px_1fr]">
						<!-- DATE -->

						<div
							class="flex h-fit flex-col items-center justify-center rounded-2xl bg-surface-blue-1 px-4 py-5 text-center"
						>
							<span class="text-xs font-semibold uppercase text-ink-blue-5">
								{{ formatWeekday(featuredEvent.start_time) }}
							</span>

							<span class="mt-1 text-3xl font-bold tracking-tight text-ink-blue-6">
								{{ formatDate(featuredEvent.start_time).split(" ")[0] }}
							</span>

							<span class="text-sm font-medium text-ink-blue-5">
								{{
									formatDate(featuredEvent.start_time)
										.split(" ")
										.slice(1)
										.join(" ")
								}}
							</span>
						</div>

						<!-- DETAILS -->

						<div class="min-w-0">
							<p class="text-sm text-ink-gray-5">
								{{ featuredEvent.training_program }}
							</p>

							<div class="mt-4 grid gap-3 sm:grid-cols-2">
								<div class="flex items-center gap-3">
									<div class="rounded-lg bg-surface-gray-1 p-2 text-ink-gray-5">
										<AppIcon name="clock" class="h-4 w-4" />
									</div>

									<div>
										<p class="text-xs text-ink-gray-5">
											{{ __("Time") }}
										</p>

										<p class="text-sm font-medium text-ink-gray-9">
											{{ formatTime(featuredEvent.start_time) }}
											—
											{{ formatTime(featuredEvent.end_time) }}
										</p>
									</div>
								</div>

								<div class="flex items-center gap-3">
									<div class="rounded-lg bg-surface-gray-1 p-2 text-ink-gray-5">
										<AppIcon
											:name="eventModeIcon(featuredEvent.delivery_mode)"
											class="h-4 w-4"
										/>
									</div>

									<div class="min-w-0">
										<p class="text-xs text-ink-gray-5">
											{{ __("Location") }}
										</p>

										<p class="truncate text-sm font-medium text-ink-gray-9">
											{{ featuredEvent.location || __("Not set") }}
										</p>
									</div>
								</div>
							</div>

							<!-- PARTICIPANTS -->

							<div class="mt-6 flex flex-wrap items-center justify-between gap-4">
								<div class="flex items-center">
									<div class="flex -space-x-2">
										<BAvatar
											v-for="participant in eventParticipants(
												featuredEvent,
											).slice(0, 5)"
											:key="participant.employee"
											:label="participant.employee_name"
											size="sm"
											class="ring-2 ring-[var(--surface-white)]"
										/>

										<div
											v-if="featuredEvent.participant_count > 5"
											class="flex h-8 w-8 items-center justify-center rounded-full bg-surface-gray-2 text-xs font-medium text-ink-gray-7 ring-2 ring-[var(--surface-white)]"
										>
											+{{ featuredEvent.participant_count - 5 }}
										</div>
									</div>

									<span class="ml-3 text-sm text-ink-gray-5">
										<strong class="font-semibold text-ink-gray-9">
											{{ featuredEvent.participant_count }}
										</strong>
										/
										{{ __("participants") }}
									</span>
								</div>

								<div
									v-if="featuredEvent.has_certificate"
									class="flex items-center gap-1.5 text-xs font-medium text-ink-green-7"
								>
									<AppIcon name="award" class="h-4 w-4" />

									{{ __("Certificate") }}
								</div>
							</div>

							<div class="mt-5">
								<Button
									appearance="minimal"
									size="sm"
									@click.stop="openTrainingEvent(featuredEvent)"
								>
									{{ __("View attendees") }}

									<template #suffix>
									<AppIcon name="arrow-right" class="h-4 w-4" />
									</template>
								</Button>
							</div>
						</div>
					</div>
				</div>
			</AppCard>

			<!-- À SURVEILLER -->

			<AppCard class="!bg-[var(--surface-white)] overflow-hidden !rounded-2xl">
				<div class="border-b border-outline-gray-1 px-5 py-4">
					<p class="text-xs font-semibold uppercase tracking-wider text-ink-orange-7">
						{{ __("Watchlist") }}
					</p>

					<h2 class="mt-1 text-lg font-semibold text-ink-gray-9">
						{{ __("Points of attention") }}
					</h2>
				</div>

				<div class="divide-y divide-outline-gray-1">
					<button
						v-for="item in watchlistItems"
						:key="item.key"
						type="button"
						class="flex w-full gap-3 px-5 py-4 text-left transition hover:bg-surface-gray-1 focus-visible:bg-surface-gray-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-blue-500"
						@click="router.push(item.route)"
					>
						<div class="mt-0.5" :class="item.iconClass">
							<AppIcon :name="item.icon" class="h-4 w-4" />
						</div>

						<div class="min-w-0 flex-1">
							<p class="text-sm font-medium text-ink-gray-9">
								{{ item.value }}
								{{ item.label }}
							</p>

							<p class="mt-1 text-xs text-ink-gray-5">
								{{ item.description }}
							</p>
						</div>

						<AppIcon
							name="arrow-right"
							class="mt-1 h-4 w-4 shrink-0 text-ink-gray-4"
						/>
					</button>
				</div>
			</AppCard>
		</div>

		<!-- ================================================= -->
		<!-- À PLANIFIER -->
		<!-- ================================================= -->

		<AppCard class="!bg-[var(--surface-white)] overflow-hidden !rounded-2xl">
			<div
				class="flex items-center justify-between border-b border-outline-gray-1 px-5 py-4 sm:px-6"
			>
				<div>
					<p class="text-xs font-semibold uppercase tracking-wider text-ink-orange-7">
						{{ __("To schedule") }}
					</p>

					<h2 class="mt-1 text-lg font-semibold text-ink-gray-9">
						{{ __("Requests requiring action") }}
					</h2>
				</div>

				<Button appearance="minimal" size="sm" @click="openTab('requests')">
					{{ __("View all requests") }}

					<template #suffix>
									<AppIcon name="arrow-right" class="h-4 w-4" />
					</template>
				</Button>
			</div>

			<div v-if="planningRequests.length" class="divide-y divide-outline-gray-1">
				<div
					v-for="request in planningRequests"
					:key="request.name"
					class="flex cursor-pointer items-center gap-4 px-5 py-4 transition hover:bg-surface-gray-1 focus-visible:bg-surface-gray-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-blue-500 sm:px-6"
					role="button"
					tabindex="0"
					@click="openTrainingRequest(request)"
					@keydown.enter.prevent="openTrainingRequest(request)"
					@keydown.space.prevent="openTrainingRequest(request)"
				>
					<BAvatar :label="request.employee_name" size="sm" />

					<div class="min-w-0 flex-1">
						<p class="truncate text-sm font-semibold text-ink-gray-9">
							{{ request.employee_name }}
						</p>

						<p class="truncate text-xs text-ink-gray-5">
							{{ request.training_program }}
						</p>
					</div>

					<BBadge :theme="priorityTheme(request.priority)" variant="subtle">
						{{ priorityLabel(request.priority) }}
					</BBadge>

					<StatusBadge :status="request.status" doctype="Training Request" />

					<Button
						appearance="minimal"
						size="sm"
						@click.stop="openTrainingRequest(request)"
					>
									<AppIcon name="arrow-right" class="h-4 w-4" />
					</Button>
				</div>
			</div>

			<div
				v-else
				class="flex min-h-32 items-center justify-center px-5 text-sm text-ink-gray-5"
			>
				{{ __("No requests to schedule.") }}
			</div>
		</AppCard>

		<!-- ================================================= -->
		<!-- PLANNING + BUDGET -->
		<!-- ================================================= -->

		<div class="grid gap-5 lg:grid-cols-2">
			<!-- PLANNING -->

			<AppCard class="!bg-[var(--surface-white)] overflow-hidden !rounded-2xl">
				<div class="border-b border-outline-gray-1 px-5 py-4">
					<p class="text-xs font-semibold uppercase tracking-wider text-ink-gray-5">
						{{ __("Schedule") }}
					</p>

					<h2 class="mt-1 text-lg font-semibold text-ink-gray-9">
						{{ __("Upcoming sessions") }}
					</h2>
				</div>

				<div v-if="planningEvents.length" class="divide-y divide-outline-gray-1">
					<div
						v-for="event in planningEvents"
						:key="event.name"
						class="flex cursor-pointer items-center gap-4 px-5 py-4 transition hover:bg-surface-gray-1 focus-visible:bg-surface-gray-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-blue-500"
						role="button"
						tabindex="0"
						@click="openTrainingEvent(event)"
						@keydown.enter.prevent="openTrainingEvent(event)"
						@keydown.space.prevent="openTrainingEvent(event)"
					>
						<div
							class="flex h-11 w-11 shrink-0 flex-col items-center justify-center rounded-xl bg-surface-blue-1"
						>
							<span class="text-[10px] font-semibold uppercase text-ink-blue-5">
								{{ formatWeekday(event.start_time).slice(0, 3) }}
							</span>

							<span class="text-base font-bold text-ink-blue-6">
								{{ formatDate(event.start_time).split(" ")[0] }}
							</span>
						</div>

						<div class="min-w-0 flex-1">
							<p class="truncate text-sm font-semibold text-ink-gray-9">
								{{ event.event_name }}
							</p>

							<p class="mt-1 text-xs text-ink-gray-5">
								{{ formatTime(event.start_time) }}
								—
								{{ formatTime(event.end_time) }}
							</p>
						</div>

						<span class="shrink-0 text-xs font-medium text-ink-gray-5">
							{{ event.participant_count }}
							{{ __("participants") }}
						</span>

						<AppIcon name="arrow-right" class="h-4 w-4 shrink-0 text-ink-gray-5" />
					</div>
				</div>

				<div
					v-else
					class="flex min-h-32 items-center justify-center text-sm text-ink-gray-5"
				>
					{{ __("No upcoming sessions.") }}
				</div>
			</AppCard>

			<!-- BUDGET -->

			<AppCard
				class="!bg-[var(--surface-white)] cursor-pointer overflow-hidden !rounded-2xl transition hover:shadow-md focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:outline-none"
				role="button"
				tabindex="0"
				:aria-label="__('Open training plans and budgets')"
				@click="openTab('plans')"
				@keydown.enter.prevent="openTab('plans')"
				@keydown.space.prevent="openTab('plans')"
			>
				<div class="border-b border-outline-gray-1 px-5 py-4">
					<p class="text-xs font-semibold uppercase tracking-wider text-ink-gray-5">
						{{ __("Training budget") }}
					</p>

					<!-- The aggregate covers every plan regardless of fiscal year,
					     so the heading must not claim the current year. -->
					<h2 class="mt-1 text-lg font-semibold text-ink-gray-9">
						{{ __("All plans") }}
					</h2>
				</div>

				<div class="p-5">
					<div class="flex items-end justify-between gap-4">
						<div>
							<p class="text-3xl font-bold tracking-tight text-ink-gray-9">
								{{ budgetPercentage }}%
							</p>

							<p class="mt-1 text-xs text-ink-gray-5">
								{{ __("of budget consumed") }}
							</p>
						</div>

						<p class="text-sm font-medium text-ink-gray-7">
							{{ formatAmount(budget.total_budget) }}
						</p>
					</div>

					<div class="mt-5 h-3 overflow-hidden rounded-full bg-surface-gray-2">
						<div
							class="h-full rounded-full bg-blue-500 transition-all duration-700"
							:style="{ width: `${Math.min(budgetPercentage, 100)}%` }"
						></div>
					</div>

					<div class="mt-5 grid grid-cols-3 gap-4">
						<div>
							<p class="text-xs text-ink-gray-5">
								{{ __("Consumed") }}
							</p>

							<p class="mt-1 text-sm font-semibold text-ink-gray-9">
								{{ formatAmount(budget.spent_amount) }}
							</p>
						</div>

						<div>
							<p class="text-xs text-ink-gray-5">
								{{ __("Committed") }}
							</p>

							<p class="mt-1 text-sm font-semibold text-ink-gray-9">
								{{ formatAmount(budget.committed_amount) }}
							</p>
						</div>

						<div>
							<p class="text-xs text-ink-gray-5">
								{{ __("Remaining") }}
							</p>

							<p class="mt-1 text-sm font-semibold text-ink-gray-9">
								{{ formatAmount(budget.remaining_budget) }}
							</p>
						</div>
					</div>

					<div class="mt-4 flex justify-end border-t border-outline-gray-1 pt-3">
						<Button appearance="minimal" size="sm" @click.stop="openTab('plans')">
							{{ __("View plans") }}

							<template #suffix>
								<AppIcon name="arrow-right" class="h-4 w-4" />
							</template>
						</Button>
					</div>
				</div>
			</AppCard>
		</div>
	</div>
</template>
