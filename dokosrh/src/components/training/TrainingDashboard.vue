<script setup>
import { computed } from "vue";
import { useRouter } from "vue-router";
import {
    Button,
    Card,
    FeatherIcon,
    createResource,
} from "frappe-ui";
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

const featuredEvent = computed(() => upcomingEvents.value[0] || null);

const planningEvents = computed(() =>
    upcomingEvents.value.slice(1, 5),
);

const planningRequests = computed(() =>
    pendingRequests.value.slice(0, 4),
);

/* -------------------------------------------------------------------------- */
/* Budget                                                                     */
/* -------------------------------------------------------------------------- */

const budgetPercentage = computed(() => {
    const total = Number(budget.value.total_budget || 0);
    const spent = Number(budget.value.spent_amount || 0);

    if (!total) return 0;

    return Math.min(Math.round((spent / total) * 100), 100);
});

/* -------------------------------------------------------------------------- */
/* Formatting                                                                 */
/* -------------------------------------------------------------------------- */

const formatDate = (date) => {
    if (!date) return "";

    return new Intl.DateTimeFormat("fr-FR", {
        day: "numeric",
        month: "short",
    }).format(new Date(date));
};

const formatWeekday = (date) => {
    if (!date) return "";

    return new Intl.DateTimeFormat("fr-FR", {
        weekday: "long",
    }).format(new Date(date));
};

const formatTime = (date) => {
    if (!date) return "";

    return new Intl.DateTimeFormat("fr-FR", {
        hour: "2-digit",
        minute: "2-digit",
    }).format(new Date(date));
};

const formatAmount = (value) => {
    if (value == null) return "0 €";

    return new Intl.NumberFormat("fr-FR", {
        style: "currency",
        currency: "EUR",
        maximumFractionDigits: 0,
    }).format(Number(value));
};

/* -------------------------------------------------------------------------- */
/* Training helpers                                                           */
/* -------------------------------------------------------------------------- */

const eventParticipants = (event) =>
    event?.participants || [];

const eventModeIcon = (mode) =>
    mode === "Online" ? "monitor" : "map-pin";

const priorityTheme = (priority) => {
    return {
        High: "red",
        Medium: "orange",
        Low: "gray",
    }[priority] || "gray";
};

const priorityLabel = (priority) => {
    return {
        High: __("Haute"),
        Medium: __("Normale"),
        Low: __("Faible"),
    }[priority] || priority;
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

/* -------------------------------------------------------------------------- */
/* Alerts                                                                     */
/* -------------------------------------------------------------------------- */

const alertTheme = (type) => {
    return {
        danger: {
            icon: "alert-circle",
            iconClass: "text-red-600 bg-red-50",
            titleClass: "text-red-900",
        },
        warning: {
            icon: "clock",
            iconClass: "text-orange-600 bg-orange-50",
            titleClass: "text-gray-900",
        },
        info: {
            icon: "shield",
            iconClass: "text-blue-600 bg-blue-50",
            titleClass: "text-gray-900",
        },
    }[type] || {
        icon: "info",
        iconClass: "text-gray-600 bg-gray-50",
        titleClass: "text-gray-900",
    };
};

const openAlert = (alert) => {
    if (!alert?.route) return;

    window.location.href = `/dokosrh${alert.route}`;
};
</script>

<template>
    <div class="space-y-5 pb-8">

        <!-- ================================================= -->
        <!-- PROCHAINE SESSION + À SURVEILLER -->
        <!-- ================================================= -->

        <div class="grid gap-5 xl:grid-cols-[1.6fr_1fr]">

            <!-- PROCHAINE SESSION -->

            <Card v-if="featuredEvent" class="cursor-pointer overflow-hidden !rounded-2xl transition hover:shadow-md"
                @click="openTrainingEvent(featuredEvent)">
                <div class="border-b border-gray-100 px-5 py-4 sm:px-6">
                    <div class="flex items-center justify-between gap-3">
                        <div>
                            <p class="text-xs font-semibold uppercase tracking-wider text-blue-600">
                                {{ __("Prochaine session") }}
                            </p>

                            <h2 class="mt-1 text-xl font-semibold text-gray-900">
                                {{ featuredEvent.event_name }}
                            </h2>
                        </div>

                        <StatusBadge :status="featuredEvent.event_status" doctype="Training Event" />
                    </div>
                </div>

                <div class="p-5 sm:p-6">
                    <div class="grid gap-5 md:grid-cols-[110px_1fr]">

                        <!-- DATE -->

                        <div
                            class="flex h-fit flex-col items-center justify-center rounded-2xl bg-blue-50 px-4 py-5 text-center">
                            <span class="text-xs font-semibold uppercase text-blue-500">
                                {{ formatWeekday(featuredEvent.start_time) }}
                            </span>

                            <span class="mt-1 text-3xl font-bold tracking-tight text-blue-700">
                                {{ formatDate(featuredEvent.start_time).split(" ")[0] }}
                            </span>

                            <span class="text-sm font-medium text-blue-600">
                                {{ formatDate(featuredEvent.start_time).split(" ").slice(1).join(" ") }}
                            </span>
                        </div>

                        <!-- DETAILS -->

                        <div class="min-w-0">

                            <p class="text-sm text-gray-500">
                                {{ featuredEvent.training_program }}
                            </p>

                            <div class="mt-4 grid gap-3 sm:grid-cols-2">

                                <div class="flex items-center gap-3">
                                    <div class="rounded-lg bg-gray-50 p-2 text-gray-500">
                                        <FeatherIcon name="clock" class="h-4 w-4" />
                                    </div>

                                    <div>
                                        <p class="text-xs text-gray-400">
                                            {{ __("Horaire") }}
                                        </p>

                                        <p class="text-sm font-medium text-gray-900">
                                            {{ formatTime(featuredEvent.start_time) }}
                                            —
                                            {{ formatTime(featuredEvent.end_time) }}
                                        </p>
                                    </div>
                                </div>

                                <div class="flex items-center gap-3">
                                    <div class="rounded-lg bg-gray-50 p-2 text-gray-500">
                                        <FeatherIcon :name="eventModeIcon(featuredEvent.delivery_mode)"
                                            class="h-4 w-4" />
                                    </div>

                                    <div class="min-w-0">
                                        <p class="text-xs text-gray-400">
                                            {{ __("Lieu") }}
                                        </p>

                                        <p class="truncate text-sm font-medium text-gray-900">
                                            {{ featuredEvent.location || __("À définir") }}
                                        </p>
                                    </div>
                                </div>

                            </div>

                            <!-- PARTICIPANTS -->

                            <div class="mt-6 flex flex-wrap items-center justify-between gap-4">

                                <div class="flex items-center">

                                    <div class="flex -space-x-2">
                                        <BAvatar v-for="participant in eventParticipants(featuredEvent).slice(0, 5)"
                                            :key="participant.employee" :label="participant.employee_name" size="sm"
                                            class="ring-2 ring-white" />

                                        <div v-if="featuredEvent.participant_count > 5"
                                            class="flex h-8 w-8 items-center justify-center rounded-full bg-gray-100 text-xs font-medium text-gray-600 ring-2 ring-white">
                                            +{{ featuredEvent.participant_count - 5 }}
                                        </div>
                                    </div>

                                    <span class="ml-3 text-sm text-gray-500">
                                        <strong class="font-semibold text-gray-900">
                                            {{ featuredEvent.participant_count }}
                                        </strong>
                                        /
                                        {{ __("participants") }}
                                    </span>
                                </div>

                                <div v-if="featuredEvent.has_certificate"
                                    class="flex items-center gap-1.5 text-xs font-medium text-green-600">
                                    <FeatherIcon name="award" class="h-4 w-4" />

                                    {{ __("Certificat") }}
                                </div>

                            </div>

                            <div class="mt-5">
                                <Button appearance="minimal" size="sm" @click.stop="openTrainingEvent(featuredEvent)">
                                    {{ __("Voir les inscrits") }}

                                    <template #suffix>
                                        <FeatherIcon name="arrow-right" class="h-4 w-4" />
                                    </template>
                                </Button>
                            </div>

                        </div>
                    </div>
                </div>
            </Card>

            <!-- À SURVEILLER -->

            <Card class="overflow-hidden !rounded-2xl">

                <div class="border-b border-gray-100 px-5 py-4">
                    <p class="text-xs font-semibold uppercase tracking-wider text-orange-600">
                        {{ __("À surveiller") }}
                    </p>

                    <h2 class="mt-1 text-lg font-semibold text-gray-900">
                        {{ __("Points d'attention") }}
                    </h2>
                </div>

                <div class="divide-y divide-gray-100">

                    <!-- DEMANDES -->

                    <div class="flex gap-3 px-5 py-4">
                        <div class="mt-0.5 text-orange-500">
                            <FeatherIcon name="clock" class="h-4 w-4" />
                        </div>

                        <div class="min-w-0 flex-1">
                            <p class="text-sm font-medium text-gray-900">
                                {{ stats.open_requests || 0 }}
                                {{ __("demandes en attente") }}
                            </p>

                            <p class="mt-1 text-xs text-gray-500">
                                {{ __("Nécessitent une action RH") }}
                            </p>
                        </div>
                    </div>

                    <!-- PARTICIPANTS -->

                    <div class="flex gap-3 px-5 py-4">
                        <div class="mt-0.5 text-blue-500">
                            <FeatherIcon name="users" class="h-4 w-4" />
                        </div>

                        <div class="min-w-0 flex-1">
                            <p class="text-sm font-medium text-gray-900">
                                {{ stats.mandatory_participants || 0 }}
                                {{ __("participants obligatoires") }}
                            </p>

                            <p class="mt-1 text-xs text-gray-500">
                                {{ __("Sur les prochaines sessions") }}
                            </p>
                        </div>
                    </div>

                    <!-- SESSIONS -->

                    <div class="flex gap-3 px-5 py-4">
                        <div class="mt-0.5 text-gray-500">
                            <FeatherIcon name="calendar" class="h-4 w-4" />
                        </div>

                        <div class="min-w-0 flex-1">
                            <p class="text-sm font-medium text-gray-900">
                                {{ stats.upcoming_events || 0 }}
                                {{ __("sessions à venir") }}
                            </p>

                            <p class="mt-1 text-xs text-gray-500">
                                {{ __("Planning des prochaines semaines") }}
                            </p>
                        </div>
                    </div>

                </div>
            </Card>
        </div>

        <!-- ================================================= -->
        <!-- À PLANIFIER -->
        <!-- ================================================= -->

        <Card class="overflow-hidden !rounded-2xl">

            <div class="flex items-center justify-between border-b border-gray-100 px-5 py-4 sm:px-6">

                <div>
                    <p class="text-xs font-semibold uppercase tracking-wider text-orange-600">
                        {{ __("À planifier") }}
                    </p>

                    <h2 class="mt-1 text-lg font-semibold text-gray-900">
                        {{ __("Demandes nécessitant une action") }}
                    </h2>
                </div>

                <Button appearance="minimal" size="sm">
                    {{ __("Voir toutes les demandes") }}

                    <template #suffix>
                        <FeatherIcon name="arrow-right" class="h-4 w-4" />
                    </template>
                </Button>
            </div>

            <div v-if="planningRequests.length" class="divide-y divide-gray-100">

                <div v-for="request in planningRequests" :key="request.name"
                    class="flex cursor-pointer items-center gap-4 px-5 py-4 transition hover:bg-gray-50 sm:px-6"
                    @click="openTrainingRequest(request)">

                    <BAvatar :label="request.employee_name" size="sm" />

                    <div class="min-w-0 flex-1">
                        <p class="truncate text-sm font-semibold text-gray-900">
                            {{ request.employee_name }}
                        </p>

                        <p class="truncate text-xs text-gray-500">
                            {{ request.training_program }}
                        </p>
                    </div>

                    <BBadge :theme="priorityTheme(request.priority)" variant="subtle">
                        {{ priorityLabel(request.priority) }}
                    </BBadge>

                    <StatusBadge :status="request.status" doctype="Training Request" />

                    <Button appearance="minimal" size="sm" @click.stop="openTrainingRequest(request)">
                        <FeatherIcon name="arrow-right" class="h-4 w-4" />
                    </Button>

                </div>

            </div>

            <div v-else class="flex min-h-32 items-center justify-center px-5 text-sm text-gray-500">
                {{ __("Aucune demande à planifier.") }}
            </div>

        </Card>

        <!-- ================================================= -->
        <!-- PLANNING + BUDGET -->
        <!-- ================================================= -->

        <div class="grid gap-5 lg:grid-cols-2">

            <!-- PLANNING -->

            <Card class="overflow-hidden !rounded-2xl">

                <div class="border-b border-gray-100 px-5 py-4">
                    <p class="text-xs font-semibold uppercase tracking-wider text-gray-400">
                        {{ __("Planning") }}
                    </p>

                    <h2 class="mt-1 text-lg font-semibold text-gray-900">
                        {{ __("Prochaines sessions") }}
                    </h2>
                </div>

                <div v-if="planningEvents.length" class="divide-y divide-gray-100">

                    <div v-for="event in planningEvents" :key="event.name"
                        class="flex cursor-pointer items-center gap-4 px-5 py-4 transition hover:bg-gray-50"
                        @click="openTrainingEvent(event)">

                        <div class="flex h-11 w-11 shrink-0 flex-col items-center justify-center rounded-xl bg-blue-50">
                            <span class="text-[10px] font-semibold uppercase text-blue-500">
                                {{ formatWeekday(event.start_time).slice(0, 3) }}
                            </span>

                            <span class="text-base font-bold text-blue-700">
                                {{ formatDate(event.start_time).split(" ")[0] }}
                            </span>
                        </div>

                        <div class="min-w-0 flex-1">
                            <p class="truncate text-sm font-semibold text-gray-900">
                                {{ event.event_name }}
                            </p>

                            <p class="mt-1 text-xs text-gray-500">
                                {{ formatTime(event.start_time) }}
                                —
                                {{ formatTime(event.end_time) }}
                            </p>
                        </div>

                        <span class="shrink-0 text-xs font-medium text-gray-500">
                            {{ event.participant_count }}
                            {{ __("participants") }}
                        </span>

                        <FeatherIcon name="arrow-right" class="h-4 w-4 shrink-0 text-gray-400" />

                    </div>

                </div>

                <div v-else class="flex min-h-32 items-center justify-center text-sm text-gray-500">
                    {{ __("Aucune session à venir.") }}
                </div>

            </Card>

            <!-- BUDGET -->

            <Card class="overflow-hidden !rounded-2xl">

                <div class="border-b border-gray-100 px-5 py-4">
                    <p class="text-xs font-semibold uppercase tracking-wider text-gray-400">
                        {{ __("Budget formation") }}
                    </p>

                    <h2 class="mt-1 text-lg font-semibold text-gray-900">
                        {{ new Date().getFullYear() }}
                    </h2>
                </div>

                <div class="p-5">

                    <div class="flex items-end justify-between gap-4">
                        <div>
                            <p class="text-3xl font-bold tracking-tight text-gray-900">
                                {{ budgetPercentage }}%
                            </p>

                            <p class="mt-1 text-xs text-gray-500">
                                {{ __("du budget consommé") }}
                            </p>
                        </div>

                        <p class="text-sm font-medium text-gray-600">
                            {{ formatAmount(budget.total_budget) }}
                        </p>
                    </div>

                    <div class="mt-5 h-3 overflow-hidden rounded-full bg-gray-100">
                        <div class="h-full rounded-full bg-blue-500 transition-all duration-700"
                            :style="{ width: `${budgetPercentage}%` }"></div>
                    </div>

                    <div class="mt-5 grid grid-cols-3 gap-4">

                        <div>
                            <p class="text-xs text-gray-400">
                                {{ __("Consommé") }}
                            </p>

                            <p class="mt-1 text-sm font-semibold text-gray-900">
                                {{ formatAmount(budget.spent_amount) }}
                            </p>
                        </div>

                        <div>
                            <p class="text-xs text-gray-400">
                                {{ __("Engagé") }}
                            </p>

                            <p class="mt-1 text-sm font-semibold text-gray-900">
                                {{ formatAmount(budget.committed_amount) }}
                            </p>
                        </div>

                        <div>
                            <p class="text-xs text-gray-400">
                                {{ __("Restant") }}
                            </p>

                            <p class="mt-1 text-sm font-semibold text-gray-900">
                                {{ formatAmount(budget.remaining_budget) }}
                            </p>
                        </div>

                    </div>

                </div>
            </Card>

        </div>

    </div>
</template>