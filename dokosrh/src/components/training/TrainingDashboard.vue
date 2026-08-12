//#dokosrh/src/components/training/TrainingDashboard.vue
<script setup>
import { computed } from "vue";
import {
    Button,
    Card,
    FeatherIcon,
    createResource,
} from "frappe-ui";
import { BAvatar, BBadge } from "dokos-ui";
import StatusBadge from "@/components/StatusBadge.vue";
import SummaryWidget from "@/components/area/SummaryWidget.vue";
import { trainingArea } from "@/data/areas/training";

const dashboard = createResource({
    url: "hrms.api.dokosrh.get_training_dashboard",
    auto: true,
});

const data = computed(() => dashboard.data || {});
const stats = computed(() => data.value.stats || {});
const budget = computed(() => data.value.budget || null);
const upcomingEvents = computed(() => data.value.upcoming_events || []);
const pendingRequests = computed(() => data.value.pending_requests || []);

const featuredEvent = computed(() => upcomingEvents.value[0] || null);
const otherEvents = computed(() => upcomingEvents.value.slice(1));

// ---------------------------------------------------------
// À surveiller — flux d'alertes priorisées
// ---------------------------------------------------------
const daysSince = (date) => {
    if (!date) return 0;
    return Math.floor((Date.now() - new Date(date)) / (1000 * 60 * 60 * 24));
};

const attentionItems = computed(() => {
    const items = [];

    if (stats.value.mandatory_participants) {
        items.push({
            severity: "urgent",
            label: __("{0} participant(s) concernés par une formation obligatoire cette semaine", [
                stats.value.mandatory_participants,
            ]),
            route: { name: "Training", params: { tab: "events" } },
        });
    }

    pendingRequests.value
        .filter((r) => r.status === "Open")
        .forEach((r) => {
            const days = daysSince(r.request_date);
            items.push({
                severity: days > 5 ? "high" : "normal",
                label: `${r.employee_name} — ${r.training_program}`,
                sublabel:
                    days > 5
                        ? __("en attente depuis {0} jours", [days])
                        : __("à traiter"),
                route: { name: "Training", params: { tab: "requests" } },
                docname: r.name,
            });
        });

    const severityOrder = { urgent: 0, high: 1, normal: 2 };
    return items
        .sort((a, b) => severityOrder[a.severity] - severityOrder[b.severity])
        .slice(0, 5);
});

const severityDotClass = (severity) => {
    return {
        urgent: "bg-red-500",
        high: "bg-orange-500",
        normal: "bg-gray-300",
    }[severity];
};

// ---------------------------------------------------------
// À planifier — demandes ouvertes uniquement
// ---------------------------------------------------------
const toPlanRequests = computed(() =>
    pendingRequests.value.filter((r) => r.action_required)
);

// ---------------------------------------------------------
// Planning — timeline groupée par semaine
// ---------------------------------------------------------
const weekLabel = (date) => {
    const days = Math.floor((new Date(date) - Date.now()) / (1000 * 60 * 60 * 24));
    if (days < 7) return __("Cette semaine");
    if (days < 14) return __("Semaine prochaine");
    return __("Dans {0} semaines", [Math.ceil(days / 7)]);
};

const timelineGroups = computed(() => {
    const groups = [];

    otherEvents.value.forEach((event) => {
        const label = weekLabel(event.start_time);
        let group = groups.find((g) => g.label === label);
        if (!group) {
            group = { label, events: [] };
            groups.push(group);
        }
        group.events.push(event);
    });

    return groups;
});

// ---------------------------------------------------------
// Budget — barre segmentée
// ---------------------------------------------------------
const budgetPercents = computed(() => {
    if (!budget.value || !budget.value.total_budget) return null;

    const total = budget.value.total_budget;
    return {
        spent: (budget.value.spent_amount / total) * 100,
        committed: (budget.value.committed_amount / total) * 100,
    };
});

// ---------------------------------------------------------
// Formatting helpers
// ---------------------------------------------------------
const formatDate = (date, options = {}) => {
    if (!date) return "";
    return new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", ...options }).format(
        new Date(date)
    );
};

const formatWeekday = (date) => {
    if (!date) return "";
    return new Intl.DateTimeFormat("fr-FR", { weekday: "long" }).format(new Date(date));
};

const formatTime = (date) => {
    if (!date) return "";
    return new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" }).format(
        new Date(date)
    );
};

const formatCurrency = (amount) => {
    return new Intl.NumberFormat("fr-FR", {
        style: "currency",
        currency: "EUR",
        maximumFractionDigits: 0,
    }).format(amount || 0);
};

const eventParticipants = (event) => event?.participants || [];

const priorityTheme = (priority) => {
    return { High: "red", Medium: "orange", Low: "gray" }[priority] || "gray";
};

const priorityLabel = (priority) => {
    return { High: __("High"), Medium: __("Medium"), Low: __("Low") }[priority] || priority;
};

const eventModeIcon = (mode) => (mode === "Online" ? "monitor" : "map-pin");
</script>

<template>
    <div class="space-y-6 pb-8">
        <!-- ================================================= -->
        <!-- KPI -->
        <!-- ================================================= -->

        <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <SummaryWidget v-for="widget in kpiWidgets" :key="widget.key" :label="widget.label" :value="widget.value"
                :icon="widget.icon" :description="widget.description" :variant="widget.variant" :route="widget.route"
                :loading="dashboard.loading" />
        </div>

        <!-- ================================================= -->
        <!-- PROCHAINE SESSION + À SURVEILLER -->
        <!-- ================================================= -->

        <div class="grid gap-6 xl:grid-cols-[1.6fr_1fr]">
            <!-- PROCHAINE SESSION -->
            <Card v-if="featuredEvent" class="overflow-hidden !rounded-2xl !bg-surface-gray-1">
                <div class="border-b border-outline-gray-1 px-5 py-4 sm:px-6">
                    <div class="flex items-center justify-between gap-3">
                        <div>
                            <p class="text-xs font-semibold uppercase tracking-wider text-ink-amber-6">
                                {{ __("Prochaine session") }}
                            </p>

                            <h2 class="mt-1 font-serif text-xl font-semibold text-ink-gray-9">
                                {{ featuredEvent.event_name }}
                            </h2>
                        </div>

                        <StatusBadge :status="featuredEvent.event_status" doctype="Training Event" />
                    </div>
                </div>

                <div class="p-5 sm:p-6">
                    <div class="grid gap-6 md:grid-cols-[auto_1fr]">
                        <div
                            class="flex h-fit w-full flex-row items-center gap-4 rounded-2xl bg-surface-white p-4 md:w-28 md:flex-col md:gap-1 md:p-5">
                            <span class="text-xs font-semibold uppercase text-ink-gray-5">
                                {{ formatWeekday(featuredEvent.start_time) }}
                            </span>
                            <span class="text-3xl font-bold tracking-tight text-ink-gray-9">
                                {{ formatDate(featuredEvent.start_time) }}
                            </span>
                        </div>

                        <div class="min-w-0">
                            <p class="text-sm font-medium text-ink-gray-5">
                                {{ featuredEvent.training_program }}
                            </p>

                            <div class="mt-4 grid gap-3 sm:grid-cols-2">
                                <div class="flex items-center gap-3">
                                    <div class="rounded-lg bg-surface-white p-2 text-ink-gray-5">
                                        <FeatherIcon name="clock" class="h-4 w-4" />
                                    </div>
                                    <div>
                                        <p class="text-xs text-ink-gray-4">{{ __("Horaire") }}</p>
                                        <p class="text-sm font-medium text-ink-gray-9">
                                            {{ formatTime(featuredEvent.start_time) }} —
                                            {{ formatTime(featuredEvent.end_time) }}
                                        </p>
                                    </div>
                                </div>

                                <div class="flex items-center gap-3">
                                    <div class="rounded-lg bg-surface-white p-2 text-ink-gray-5">
                                        <FeatherIcon :name="eventModeIcon(featuredEvent.delivery_mode)"
                                            class="h-4 w-4" />
                                    </div>
                                    <div>
                                        <p class="text-xs text-ink-gray-4">{{ __("Lieu") }}</p>
                                        <p class="text-sm font-medium text-ink-gray-9">
                                            {{ featuredEvent.location || __("À définir") }}
                                        </p>
                                    </div>
                                </div>
                            </div>

                            <div class="mt-6 flex items-center justify-between gap-4">
                                <div class="flex items-center">
                                    <div class="flex -space-x-2">
                                        <BAvatar v-for="participant in eventParticipants(featuredEvent).slice(0, 5)"
                                            :key="participant.employee" :label="participant.employee_name" size="sm"
                                            class="ring-2 ring-white" />
                                        <div v-if="featuredEvent.participant_count > 5"
                                            class="flex h-8 w-8 items-center justify-center rounded-full bg-surface-gray-2 text-xs font-medium text-ink-gray-6 ring-2 ring-white">
                                            +{{ featuredEvent.participant_count - 5 }}
                                        </div>
                                    </div>
                                    <span class="ml-3 text-sm text-ink-gray-5">
                                        <strong class="font-semibold text-ink-gray-9">{{
                                            featuredEvent.participant_count
                                            }}</strong>
                                        {{ __("participant(s)") }}
                                        <template v-if="featuredEvent.mandatory_count">
                                            · {{ featuredEvent.mandatory_count }} {{ __("obligatoires") }}
                                        </template>
                                    </span>
                                </div>

                                <div v-if="featuredEvent.has_certificate"
                                    class="hidden items-center gap-1.5 text-xs font-medium text-green-600 sm:flex">
                                    <FeatherIcon name="award" class="h-4 w-4" />
                                    {{ __("Certificat") }}
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </Card>

            <Card v-else class="flex min-h-64 flex-col items-center justify-center !rounded-2xl">
                <FeatherIcon name="calendar" class="h-6 w-6 text-ink-gray-4" />
                <p class="mt-3 text-sm text-ink-gray-5">{{ __("Aucune session à venir.") }}</p>
            </Card>

            <!-- À SURVEILLER -->
            <Card class="overflow-hidden !rounded-2xl">
                <div class="border-b border-outline-gray-1 px-5 py-4 sm:px-6">
                    <p class="text-xs font-semibold uppercase tracking-wider text-ink-gray-5">
                        {{ __("À surveiller") }}
                    </p>
                    <h2 class="mt-1 text-lg font-semibold text-ink-gray-9">
                        {{ __("Ce qui nécessite votre attention") }}
                    </h2>
                </div>

                <div v-if="attentionItems.length" class="divide-y divide-outline-gray-1">
                    <BFrappeLink v-for="(item, idx) in attentionItems" :key="idx" :to="item.route"
                        class="flex items-start gap-3 p-4 transition hover:bg-surface-gray-1 sm:px-5">
                        <span class="mt-1.5 h-2 w-2 shrink-0 rounded-full" :class="severityDotClass(item.severity)" />
                        <div class="min-w-0 flex-1">
                            <p class="truncate text-sm font-medium text-ink-gray-9">{{ item.label }}</p>
                            <p v-if="item.sublabel" class="mt-0.5 truncate text-xs text-ink-gray-5">
                                {{ item.sublabel }}
                            </p>
                        </div>
                        <FeatherIcon name="chevron-right" class="mt-1 h-4 w-4 shrink-0 text-ink-gray-4" />
                    </BFrappeLink>
                </div>

                <div v-else class="flex min-h-48 flex-col items-center justify-center px-5 text-center">
                    <div class="rounded-full bg-green-50 p-3 text-green-600">
                        <FeatherIcon name="check" class="h-5 w-5" />
                    </div>
                    <p class="mt-3 text-sm font-medium text-ink-gray-9">{{ __("Tout est à jour") }}</p>
                    <p class="mt-1 text-xs text-ink-gray-5">
                        {{ __("Aucune demande ne nécessite votre attention.") }}
                    </p>
                </div>
            </Card>
        </div>

        <!-- ================================================= -->
        <!-- À PLANIFIER -->
        <!-- ================================================= -->

        <Card class="overflow-hidden !rounded-2xl">
            <div class="flex items-center justify-between border-b border-outline-gray-1 px-5 py-4 sm:px-6">
                <div>
                    <p class="text-xs font-semibold uppercase tracking-wider text-ink-gray-5">
                        {{ __("À planifier") }}
                    </p>
                    <h2 class="mt-1 text-lg font-semibold text-ink-gray-9">
                        {{ __("Demandes en attente de planification") }}
                    </h2>
                </div>
                <Button appearance="minimal" size="sm" route="/training/requests">
                    {{ __("Voir toutes les demandes") }}
                    <template #suffix>
                        <FeatherIcon name="arrow-right" class="h-3.5 w-3.5" />
                    </template>
                </Button>
            </div>

            <div v-if="toPlanRequests.length" class="overflow-x-auto">
                <table class="w-full text-sm">
                    <thead>
                        <tr class="border-b border-outline-gray-1 text-left text-xs uppercase text-ink-gray-4">
                            <th class="px-5 py-3 font-medium">{{ __("Employé") }}</th>
                            <th class="px-5 py-3 font-medium">{{ __("Formation") }}</th>
                            <th class="px-5 py-3 font-medium">{{ __("Priorité") }}</th>
                            <th class="px-5 py-3 font-medium">{{ __("Statut") }}</th>
                            <th class="px-5 py-3 font-medium"></th>
                        </tr>
                    </thead>
                    <tbody class="divide-y divide-outline-gray-1">
                        <tr v-for="request in toPlanRequests" :key="request.name" class="hover:bg-surface-gray-1">
                            <td class="px-5 py-3">
                                <div class="flex items-center gap-2">
                                    <BAvatar :label="request.employee_name" size="sm" />
                                    <span class="font-medium text-ink-gray-9">{{ request.employee_name }}</span>
                                </div>
                            </td>
                            <td class="px-5 py-3 text-ink-gray-6">{{ request.training_program }}</td>
                            <td class="px-5 py-3">
                                <BBadge :theme="priorityTheme(request.priority)" variant="subtle">
                                    {{ priorityLabel(request.priority) }}
                                </BBadge>
                            </td>
                            <td class="px-5 py-3">
                                <StatusBadge :status="request.status" doctype="Training Request" />
                            </td>
                            <td class="px-5 py-3 text-right">
                                <Button appearance="minimal" size="sm">
                                    {{ __("Planifier") }}
                                </Button>
                            </td>
                        </tr>
                    </tbody>
                </table>
            </div>

            <div v-else class="flex min-h-32 flex-col items-center justify-center px-5 text-center">
                <p class="text-sm text-ink-gray-5">{{ __("Aucune demande à planifier.") }}</p>
            </div>
        </Card>

        <!-- ================================================= -->
        <!-- PLANNING + BUDGET -->
        <!-- ================================================= -->

        <div class="grid gap-6 lg:grid-cols-[1.6fr_1fr]">
            <!-- PLANNING TIMELINE -->
            <Card class="overflow-hidden !rounded-2xl">
                <div class="border-b border-outline-gray-1 px-5 py-4 sm:px-6">
                    <p class="text-xs font-semibold uppercase tracking-wider text-ink-gray-5">{{ __("Planning") }}</p>
                    <h2 class="mt-1 text-lg font-semibold text-ink-gray-9">{{ __("Prochaines formations") }}</h2>
                </div>

                <div v-if="timelineGroups.length" class="px-5 py-4 sm:px-6">
                    <div v-for="group in timelineGroups" :key="group.label" class="mb-5 last:mb-0">
                        <p class="mb-2 text-xs font-semibold uppercase text-ink-gray-4">{{ group.label }}</p>
                        <div class="space-y-1 border-l-2 border-outline-gray-2 pl-4">
                            <div v-for="event in group.events" :key="event.name"
                                class="flex items-center gap-3 rounded-lg py-2 pl-2 -ml-[1px] transition hover:bg-surface-gray-1">
                                <div class="w-14 shrink-0 text-xs font-medium text-ink-gray-5">
                                    {{ formatDate(event.start_time) }}
                                </div>
                                <div class="min-w-0 flex-1">
                                    <p class="truncate text-sm font-medium text-ink-gray-9">{{ event.event_name }}</p>
                                    <p class="truncate text-xs text-ink-gray-5">
                                        {{ formatTime(event.start_time) }} ·
                                        {{ event.location || __("À définir") }}
                                    </p>
                                </div>
                                <span class="shrink-0 text-xs text-ink-gray-5">
                                    {{ event.participant_count }} {{ __("participants") }}
                                </span>
                            </div>
                        </div>
                    </div>
                </div>

                <div v-else class="flex min-h-32 flex-col items-center justify-center px-5 text-center">
                    <p class="text-sm text-ink-gray-5">{{ __("Aucune autre session planifiée.") }}</p>
                </div>
            </Card>

            <!-- BUDGET -->
            <Card v-if="budgetPercents" class="overflow-hidden !rounded-2xl">
                <div class="border-b border-outline-gray-1 px-5 py-4 sm:px-6">
                    <p class="text-xs font-semibold uppercase tracking-wider text-ink-gray-5">
                        {{ __("Budget formation") }}
                    </p>
                    <h2 class="mt-1 text-lg font-semibold text-ink-gray-9">
                        {{ formatCurrency(budget.total_budget) }}
                    </h2>
                </div>

                <div class="p-5 sm:px-6">
                    <div class="h-3 w-full overflow-hidden rounded-full bg-surface-gray-2">
                        <div class="flex h-full">
                            <div class="h-full bg-ink-amber-6" :style="{ width: budgetPercents.spent + '%' }" />
                            <div class="h-full bg-ink-amber-3" :style="{ width: budgetPercents.committed + '%' }" />
                        </div>
                    </div>

                    <div class="mt-4 space-y-2 text-sm">
                        <div class="flex items-center justify-between">
                            <span class="flex items-center gap-2 text-ink-gray-6">
                                <span class="h-2 w-2 rounded-full bg-ink-amber-6" />
                                {{ __("Consommé") }}
                            </span>
                            <span class="font-medium text-ink-gray-9">{{ formatCurrency(budget.spent_amount) }}</span>
                        </div>
                        <div class="flex items-center justify-between">
                            <span class="flex items-center gap-2 text-ink-gray-6">
                                <span class="h-2 w-2 rounded-full bg-ink-amber-3" />
                                {{ __("Engagé") }}
                            </span>
                            <span class="font-medium text-ink-gray-9">{{
                                formatCurrency(budget.committed_amount)
                                }}</span>
                        </div>
                        <div class="flex items-center justify-between border-t border-outline-gray-1 pt-2">
                            <span class="text-ink-gray-6">{{ __("Restant") }}</span>
                            <span class="font-semibold text-ink-gray-9">{{
                                formatCurrency(budget.remaining_budget)
                                }}</span>
                        </div>
                    </div>
                </div>
            </Card>
        </div>
    </div>
</template>