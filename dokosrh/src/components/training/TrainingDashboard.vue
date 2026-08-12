<script setup>
import { computed } from "vue";
import {
    Button,
    Card,
    FeatherIcon,
    createResource,
} from "frappe-ui";
import { BAvatar, BBadge, BFrappeLink } from "dokos-ui";
import StatusBadge from "@/components/StatusBadge.vue";

const dashboard = createResource({
    url: "hrms.api.dokosrh.get_training_dashboard",
    auto: true,
});

const data = computed(() => dashboard.data || {});
const stats = computed(() => data.value.stats || {});
const upcomingEvents = computed(() => data.value.upcoming_events || []);
const pendingRequests = computed(() => data.value.pending_requests || []);

const featuredEvent = computed(() => upcomingEvents.value[0] || null);
const otherEvents = computed(() => upcomingEvents.value.slice(1, 5));

const formatDate = (date, options = {}) => {
    if (!date) return "";

    return new Intl.DateTimeFormat("fr-FR", {
        day: "numeric",
        month: "short",
        ...options,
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

const eventParticipants = (event) => event?.participants || [];

const initials = (name) => {
    if (!name) return "?";

    return name
        .split(" ")
        .filter(Boolean)
        .map((part) => part[0])
        .slice(0, 2)
        .join("")
        .toUpperCase();
};

const priorityTheme = (priority) => {
    return {
        High: "red",
        Medium: "orange",
        Low: "gray",
    }[priority] || "gray";
};

const priorityLabel = (priority) => {
    return {
        High: __("High"),
        Medium: __("Medium"),
        Low: __("Low"),
    }[priority] || priority;
};

const eventModeIcon = (mode) => {
    return mode === "Online" ? "monitor" : "map-pin";
};

const reload = () => {
    dashboard.reload();
};
</script>

<template>
    <div class="space-y-6 pb-8">
        <!-- ================================================= -->
        <!-- HERO -->
        <!-- ================================================= -->

        <section
            class="relative overflow-hidden rounded-2xl border border-gray-200 bg-white shadow-sm"
        >
            <div
                class="absolute -right-20 -top-24 h-64 w-64 rounded-full bg-blue-50"
            ></div>

            <div
                class="absolute -bottom-28 right-24 h-48 w-48 rounded-full bg-purple-50"
            ></div>

            <div class="relative px-5 py-6 sm:px-7 sm:py-7">
                <div class="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
                    <div class="max-w-2xl">
                        <div class="mb-3 flex items-center gap-2">
                            <div
                                class="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-blue-600"
                            >
                                <FeatherIcon name="book-open" class="h-5 w-5" />
                            </div>

                            <span class="text-xs font-semibold uppercase tracking-wider text-blue-600">
                                {{ __("Learning & Development") }}
                            </span>
                        </div>

                        <h1 class="text-2xl font-bold tracking-tight text-gray-900 sm:text-3xl">
                            {{ __("Formation") }}
                        </h1>

                        <p class="mt-2 max-w-xl text-sm leading-6 text-gray-500 sm:text-base">
                            {{
                                __("Pilotez les besoins, planifiez les sessions et accompagnez le développement des compétences.")
                            }}
                        </p>
                    </div>

                    <div class="flex flex-wrap gap-2">
                        <Button
                            appearance="minimal"
                            :loading="dashboard.loading"
                            @click="reload"
                        >
                            <template #prefix>
                                <FeatherIcon name="refresh-cw" class="h-4 w-4" />
                            </template>

                            {{ __("Actualiser") }}
                        </Button>

                        <Button variant="solid">
                            <template #prefix>
                                <FeatherIcon name="plus" class="h-4 w-4" />
                            </template>

                            {{ __("Nouvelle demande") }}
                        </Button>
                    </div>
                </div>
            </div>
        </section>

        <!-- ================================================= -->
        <!-- FEATURED + ACTIONS -->
        <!-- ================================================= -->

        <div class="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
            <!-- FEATURED EVENT -->

            <Card
                v-if="featuredEvent"
                class="overflow-hidden !rounded-2xl"
            >
                <div class="border-b border-gray-100 px-5 py-4 sm:px-6">
                    <div class="flex items-center justify-between gap-3">
                        <div>
                            <p class="text-xs font-semibold uppercase tracking-wider text-blue-600">
                                {{ __("Prochaine session") }}
                            </p>

                            <h2 class="mt-1 text-lg font-semibold text-gray-900">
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
                    <div class="grid gap-6 md:grid-cols-[auto_1fr]">
                        <!-- DATE BLOCK -->

                        <div
                            class="flex h-fit w-full flex-row items-center gap-4 rounded-2xl bg-gray-50 p-4 md:w-28 md:flex-col md:gap-1 md:p-5"
                        >
                            <span class="text-xs font-semibold uppercase text-gray-500">
                                {{ formatWeekday(featuredEvent.start_time) }}
                            </span>

                            <span class="text-3xl font-bold tracking-tight text-gray-900">
                                {{ formatDate(featuredEvent.start_time) }}
                            </span>
                        </div>

                        <!-- DETAILS -->

                        <div class="min-w-0">
                            <p class="text-sm font-medium text-gray-500">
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
                                        <FeatherIcon
                                            :name="eventModeIcon(featuredEvent.delivery_mode)"
                                            class="h-4 w-4"
                                        />
                                    </div>

                                    <div>
                                        <p class="text-xs text-gray-400">
                                            {{ __("Lieu") }}
                                        </p>

                                        <p class="text-sm font-medium text-gray-900">
                                            {{ featuredEvent.location || __("À définir") }}
                                        </p>
                                    </div>
                                </div>
                            </div>

                            <!-- PARTICIPANTS -->

                            <div class="mt-6 flex items-center justify-between gap-4">
                                <div class="flex items-center">
                                    <div class="flex -space-x-2">
                                        <BAvatar
                                            v-for="participant in eventParticipants(featuredEvent).slice(0, 5)"
                                            :key="participant.employee"
                                            :label="participant.employee_name"
                                            size="sm"
                                            class="ring-2 ring-white"
                                        />

                                        <div
                                            v-if="featuredEvent.participant_count > 5"
                                            class="flex h-8 w-8 items-center justify-center rounded-full bg-gray-100 text-xs font-medium text-gray-600 ring-2 ring-white"
                                        >
                                            +{{ featuredEvent.participant_count - 5 }}
                                        </div>
                                    </div>

                                    <span class="ml-3 text-sm text-gray-500">
                                        <strong class="font-semibold text-gray-900">
                                            {{ featuredEvent.participant_count }}
                                        </strong>
                                        {{ __("participant(s)") }}
                                    </span>
                                </div>

                                <div
                                    v-if="featuredEvent.has_certificate"
                                    class="hidden items-center gap-1.5 text-xs font-medium text-green-600 sm:flex"
                                >
                                    <FeatherIcon name="award" class="h-4 w-4" />
                                    {{ __("Certificat") }}
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </Card>

            <!-- ACTIONS -->

            <Card class="overflow-hidden !rounded-2xl">
                <div class="border-b border-gray-100 px-5 py-4 sm:px-6">
                    <div class="flex items-center justify-between">
                        <div>
                            <p class="text-xs font-semibold uppercase tracking-wider text-orange-600">
                                {{ __("Action RH") }}
                            </p>

                            <h2 class="mt-1 text-lg font-semibold text-gray-900">
                                {{ __("À votre attention") }}
                            </h2>
                        </div>

                        <div
                            class="flex h-8 min-w-8 items-center justify-center rounded-full bg-orange-50 px-2 text-xs font-semibold text-orange-700"
                        >
                            {{ pendingRequests.length }}
                        </div>
                    </div>
                </div>

                <div
                    v-if="pendingRequests.length"
                    class="divide-y divide-gray-100"
                >
                    <div
                        v-for="request in pendingRequests.slice(0, 4)"
                        :key="request.name"
                        class="p-4 transition hover:bg-gray-50 sm:px-5"
                    >
                        <div class="flex gap-3">
                            <BAvatar
                                :label="request.employee_name"
                                size="sm"
                            />

                            <div class="min-w-0 flex-1">
                                <div class="flex items-start justify-between gap-2">
                                    <div class="min-w-0">
                                        <p class="truncate text-sm font-semibold text-gray-900">
                                            {{ request.employee_name }}
                                        </p>

                                        <p class="mt-0.5 truncate text-xs text-gray-500">
                                            {{ request.training_program }}
                                        </p>
                                    </div>

                                    <BBadge
                                        :theme="priorityTheme(request.priority)"
                                        variant="subtle"
                                    >
                                        {{ priorityLabel(request.priority) }}
                                    </BBadge>
                                </div>

                                <div class="mt-3 flex items-center justify-between gap-3">
                                    <StatusBadge
                                        :status="request.status"
                                        doctype="Training Request"
                                    />

                                    <Button
                                        appearance="minimal"
                                        size="sm"
                                    >
                                        {{
                                            request.action_required
                                                ? __("Examiner")
                                                : __("Planifier")
                                        }}

                                        <template #suffix>
                                            <FeatherIcon
                                                name="arrow-right"
                                                class="h-3.5 w-3.5"
                                            />
                                        </template>
                                    </Button>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>

                <div
                    v-else
                    class="flex min-h-48 flex-col items-center justify-center px-5 text-center"
                >
                    <div class="rounded-full bg-green-50 p-3 text-green-600">
                        <FeatherIcon name="check" class="h-5 w-5" />
                    </div>

                    <p class="mt-3 text-sm font-medium text-gray-900">
                        {{ __("Tout est à jour") }}
                    </p>

                    <p class="mt-1 text-xs text-gray-500">
                        {{ __("Aucune demande ne nécessite votre attention.") }}
                    </p>
                </div>
            </Card>
        </div>

        <!-- ================================================= -->
        <!-- OTHER UPCOMING EVENTS -->
        <!-- ================================================= -->

        <Card class="overflow-hidden !rounded-2xl">
            <div class="flex items-center justify-between border-b border-gray-100 px-5 py-4 sm:px-6">
                <div>
                    <p class="text-xs font-semibold uppercase tracking-wider text-gray-400">
                        {{ __("Planning") }}
                    </p>

                    <h2 class="mt-1 text-lg font-semibold text-gray-900">
                        {{ __("Prochaines formations") }}
                    </h2>
                </div>

                <span class="text-sm text-gray-500">
                    {{ upcomingEvents.length }}
                    {{ __("sessions") }}
                </span>
            </div>

            <div
                v-if="otherEvents.length"
                class="grid gap-px bg-gray-100 md:grid-cols-2 xl:grid-cols-4"
            >
                <div
                    v-for="event in otherEvents"
                    :key="event.name"
                    class="group bg-white p-5 transition hover:bg-gray-50"
                >
                    <div class="flex items-start justify-between gap-3">
                        <div
                            class="flex h-11 w-11 shrink-0 flex-col items-center justify-center rounded-xl bg-blue-50"
                        >
                            <span class="text-[10px] font-semibold uppercase text-blue-500">
                                {{ formatWeekday(event.start_time).slice(0, 3) }}
                            </span>

                            <span class="text-base font-bold text-blue-700">
                                {{ formatDate(event.start_time).split(" ")[0] }}
                            </span>
                        </div>

                        <StatusBadge
                            :status="event.event_status"
                            doctype="Training Event"
                        />
                    </div>

                    <h3
                        class="mt-4 line-clamp-2 text-sm font-semibold text-gray-900 transition group-hover:text-blue-600"
                    >
                        {{ event.event_name }}
                    </h3>

                    <p class="mt-1 line-clamp-1 text-xs text-gray-500">
                        {{ event.training_program }}
                    </p>

                    <div class="mt-4 space-y-2">
                        <div class="flex items-center gap-2 text-xs text-gray-500">
                            <FeatherIcon name="clock" class="h-3.5 w-3.5 shrink-0" />

                            {{ formatTime(event.start_time) }}
                            —
                            {{ formatTime(event.end_time) }}
                        </div>

                        <div class="flex items-center gap-2 text-xs text-gray-500">
                            <FeatherIcon
                                :name="eventModeIcon(event.delivery_mode)"
                                class="h-3.5 w-3.5 shrink-0"
                            />

                            {{ event.location || __("À définir") }}
                        </div>
                    </div>

                    <div class="mt-5 flex items-center justify-between">
                        <div class="flex -space-x-2">
                            <BAvatar
                                v-for="participant in eventParticipants(event).slice(0, 3)"
                                :key="participant.employee"
                                :label="participant.employee_name"
                                size="xs"
                                class="ring-2 ring-white"
                            />
                        </div>

                        <span class="text-xs font-medium text-gray-500">
                            {{ event.participant_count }}
                            {{ __("participants") }}
                        </span>
                    </div>
                </div>
            </div>

            <div
                v-else
                class="flex min-h-40 flex-col items-center justify-center px-5 text-center"
            >
                <FeatherIcon
                    name="calendar"
                    class="h-6 w-6 text-gray-300"
                />

                <p class="mt-3 text-sm text-gray-500">
                    {{ __("Aucune session à venir.") }}
                </p>
            </div>
        </Card>

        <!-- ================================================= -->
        <!-- INSIGHT -->
        <!-- ================================================= -->

        <div
            class="flex items-start gap-3 rounded-2xl border border-blue-100 bg-blue-50/70 px-5 py-4"
        >
            <div class="rounded-lg bg-white p-2 text-blue-600 shadow-sm">
                <FeatherIcon name="lightbulb" class="h-4 w-4" />
            </div>

            <div class="min-w-0">
                <p class="text-sm font-semibold text-blue-900">
                    {{ __("Point d'attention") }}
                </p>

                <p class="mt-1 text-sm leading-5 text-blue-700">
                    <template v-if="stats.mandatory_participants">
    {{ __("Cette semaine,") }}
    {{ stats.mandatory_participants }}
    {{ __("participant(s) sont concernés par une formation obligatoire.") }}
</template>

                    <template v-else>
                        {{
                            __("Aucune formation obligatoire n'est actuellement planifiée.")
                        }}
                    </template>
                </p>
            </div>
        </div>
    </div>
</template>