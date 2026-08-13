<script setup>
import { computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { createResource, Button } from "frappe-ui";
import {
    Calendar,
    MapPin,
    ArrowRight,
    ClipboardCheck,
    BookOpen,
} from "lucide-vue-next";

import AreaHeader from "@/components/area/AreaHeader.vue";
import SectionCard from "@/components/SectionCard.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import { formatDate } from "@/utils/format";

import { detailRoute } from "@/utils/recordRoute";

import { employeeTrainingArea } from "@/data/areas/employeeTraining";

const route = useRoute();
const router = useRouter();

/* -------------------------------------------------------------------------- */
/* Resources                                                                  */
/* -------------------------------------------------------------------------- */

const training = createResource({
    url: "hrms.api.dokosrh.get_my_training",
    auto: true,
});

const catalogue = createResource({
    url: "hrms.api.dokosrh.get_training_catalogue",
});

/* -------------------------------------------------------------------------- */
/* Data                                                                       */
/* -------------------------------------------------------------------------- */

const data = computed(() => training.data || {});

const stats = computed(() => data.value.stats || {});

const upcoming = computed(() => data.value.upcoming || []);
const ongoing = computed(() => data.value.ongoing || []);
const completed = computed(() => data.value.completed || []);

const programs = computed(() => catalogue.data?.programs || []);

/* -------------------------------------------------------------------------- */
/* Current view                                                               */
/* -------------------------------------------------------------------------- */

const currentTab = computed(() => route.params.tab || "this-year");

/* -------------------------------------------------------------------------- */
/* KPI                                                                        */
/* -------------------------------------------------------------------------- */

const summaryItems = computed(() => {
    const widgets = employeeTrainingArea.summary?.widgets || [];

    return widgets.map((widget) => ({
        key: widget.key,
        label: widget.label,
        value: stats.value[widget.key] ?? 0,
        icon: widget.icon,
        description: widget.description,
        trend: widget.trend,
        variant: widget.variant,

        route: widget.route,
    }));
});

/* -------------------------------------------------------------------------- */
/* Navigation                                                                 */
/* -------------------------------------------------------------------------- */

function goTo(tab) {
    router.push({
        name: "MyTraining",
        params: {
            tab,
        },
    });
}

/* -------------------------------------------------------------------------- */
/* Views                                                                      */
/* -------------------------------------------------------------------------- */

const thisYearEvents = computed(() => {
    const year = new Date().getFullYear();

    return [
        ...ongoing.value,
        ...upcoming.value,
        ...completed.value,
    ]
        .filter(
            (event) =>
                event.start_time &&
                new Date(event.start_time).getFullYear() === year,
        )
        .sort(
            (a, b) =>
                new Date(a.start_time) - new Date(b.start_time),
        );
});

const evaluateEvents = computed(() =>
    completed.value.filter(
        (event) => event.participant_status !== "Feedback Submitted",
    ),
);

/* -------------------------------------------------------------------------- */
/* Actions                                                                    */
/* -------------------------------------------------------------------------- */

function refresh() {
    training.reload();

    if (currentTab.value === "catalog") {
        catalogue.reload();
    }
}

function openTraining(event) {
    if (!event?.name) return;

    router.push(detailRoute("Training Event", event.name));
}

function openProgram(program) {
    if (!program?.name) return;

    router.push(detailRoute("Training Program", program.name));
}

/* -------------------------------------------------------------------------- */
/* Catalogue                                                                  */
/* -------------------------------------------------------------------------- */

function loadCatalogue() {
    if (!catalogue.data && !catalogue.loading) {
        catalogue.reload();
    }
}

onMounted(() => {
    employeeTrainingArea.summary?.resource?.fetch?.();

    if (currentTab.value === "catalog") {
        loadCatalogue();
    }
});
</script>

<template>
    <BPage>
        <div class="space-y-5">

            <!-- HEADER + KPI -->
            <AreaHeader :area="employeeTrainingArea" :summary-items="summaryItems" :loading="training.loading"
                @refresh="refresh" />

            <!-- ============================================================= -->
            <!-- THIS YEAR                                                     -->
            <!-- ============================================================= -->

            <template v-if="currentTab === 'this-year'">

                <SectionCard :title="__('Training this year')">

                    <div v-if="training.loading && !training.data" class="p-8 text-center text-sm text-ink-gray-5">
                        {{ __("Loading…") }}
                    </div>

                    <AppEmptyState v-else-if="!thisYearEvents.length" icon="lucide-graduation-cap"
                        :title="__('No training this year')" :description="__('Your training sessions for this year will appear here.')
                            " />

                    <div v-else class="space-y-3">

                        <button v-for="event in thisYearEvents" :key="event.name" type="button"
                            class="group w-full rounded-xl border border-outline-gray-2 bg-surface-white p-4 text-left transition hover:border-outline-gray-3 hover:bg-surface-gray-1"
                            @click="openTraining(event)">

                            <div class="flex items-start justify-between gap-4">

                                <div class="min-w-0">

                                    <div class="flex items-center gap-2">

                                        <h3 class="truncate text-sm font-semibold text-ink-gray-9">
                                            {{ event.event_name }}
                                        </h3>

                                        <StatusBadge :status="event.participant_status" />

                                    </div>

                                    <div v-if="event.training_program" class="mt-1 text-xs text-ink-gray-5">
                                        {{ event.training_program }}
                                    </div>

                                </div>

                                <ArrowRight
                                    class="mt-1 h-4 w-4 shrink-0 text-ink-gray-4 transition group-hover:translate-x-0.5" />

                            </div>

                            <div class="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-xs text-ink-gray-5">

                                <span v-if="event.start_time" class="inline-flex items-center gap-1.5">
                                    <Calendar class="h-3.5 w-3.5" />

                                    {{ formatDate(event.start_time) }}

                                    <span v-if="event.end_time">
                                        – {{ formatDate(event.end_time) }}
                                    </span>
                                </span>

                                <span v-if="event.location" class="inline-flex items-center gap-1.5">
                                    <MapPin class="h-3.5 w-3.5" />

                                    {{ event.location }}
                                </span>

                                <span v-if="event.delivery_mode">
                                    {{ event.delivery_mode }}
                                </span>

                            </div>

                        </button>

                    </div>

                </SectionCard>

            </template>

            <!-- ============================================================= -->
            <!-- UPCOMING                                                       -->
            <!-- ============================================================= -->

            <template v-else-if="currentTab === 'upcoming'">

                <SectionCard :title="__('Upcoming training')">

                    <AppEmptyState v-if="!upcoming.length" icon="lucide-graduation-cap"
                        :title="__('No upcoming training')" :description="__('Your upcoming training sessions will appear here.')
                            " />

                    <div v-else class="space-y-3">

                        <button v-for="event in upcoming" :key="event.name" type="button"
                            class="group w-full rounded-xl border border-outline-gray-2 bg-surface-white p-4 text-left transition hover:border-outline-gray-3 hover:bg-surface-gray-1"
                            @click="openTraining(event)">

                            <div class="flex items-start justify-between gap-4">

                                <div class="min-w-0">

                                    <div class="flex items-center gap-2">

                                        <h3 class="truncate text-sm font-semibold text-ink-gray-9">
                                            {{ event.event_name }}
                                        </h3>

                                        <StatusBadge :status="event.participant_status" />

                                    </div>

                                    <div v-if="event.training_program" class="mt-1 text-xs text-ink-gray-5">
                                        {{ event.training_program }}
                                    </div>

                                </div>

                                <ArrowRight class="mt-1 h-4 w-4 shrink-0 text-ink-gray-4" />

                            </div>

                            <div class="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-xs text-ink-gray-5">

                                <span v-if="event.start_time" class="inline-flex items-center gap-1.5">
                                    <Calendar class="h-3.5 w-3.5" />

                                    {{ formatDate(event.start_time) }}

                                    <span v-if="event.end_time">
                                        – {{ formatDate(event.end_time) }}
                                    </span>
                                </span>

                                <span v-if="event.location" class="inline-flex items-center gap-1.5">
                                    <MapPin class="h-3.5 w-3.5" />

                                    {{ event.location }}
                                </span>

                                <span v-if="event.delivery_mode">
                                    {{ event.delivery_mode }}
                                </span>

                            </div>

                        </button>

                    </div>

                </SectionCard>

            </template>

            <!-- ============================================================= -->
            <!-- TO EVALUATE                                                    -->
            <!-- ============================================================= -->

            <template v-else-if="currentTab === 'to-evaluate'">

                <SectionCard :title="__('Training to evaluate')">

                    <AppEmptyState v-if="!evaluateEvents.length" icon="lucide-clipboard-check"
                        :title="__('Nothing to evaluate')" :description="__('You have no pending training evaluations.')
                            " />

                    <div v-else class="space-y-3">

                        <div v-for="event in evaluateEvents" :key="event.name"
                            class="rounded-xl border border-outline-gray-2 bg-surface-white p-4">

                            <div class="flex items-start justify-between gap-4">

                                <div class="min-w-0">

                                    <h3 class="truncate text-sm font-semibold text-ink-gray-9">
                                        {{ event.event_name }}
                                    </h3>

                                    <div class="mt-1 text-xs text-ink-gray-5">

                                        <span v-if="event.start_time">
                                            {{ formatDate(event.start_time) }}
                                        </span>

                                        <span v-if="event.training_program">
                                            · {{ event.training_program }}
                                        </span>

                                    </div>

                                </div>

                                <Button appearance="solid" size="sm" @click="openTraining(event)">
                                    {{ __("Evaluate") }}
                                </Button>

                            </div>

                        </div>

                    </div>

                </SectionCard>

            </template>

            <!-- ============================================================= -->
            <!-- CATALOGUE                                                       -->
            <!-- ============================================================= -->

            <template v-else-if="currentTab === 'catalog'">

                <div>
                    <h2 class="text-lg font-semibold text-ink-gray-9">
                        {{ __("Training catalogue") }}
                    </h2>

                    <p class="mt-1 text-sm text-ink-gray-5">
                        {{ __("Discover the training programmes available to you.") }}
                    </p>
                </div>

                <div v-if="catalogue.loading && !catalogue.data"
                    class="rounded-xl border border-outline-gray-2 bg-surface-white p-8 text-center text-sm text-ink-gray-5">
                    {{ __("Loading catalogue…") }}
                </div>

                <AppEmptyState v-else-if="!programs.length" icon="lucide-book-open" :title="__('No training available')"
                    :description="__('No training programme is currently available.')
                        " />

                <div v-else class="grid gap-4 md:grid-cols-2 xl:grid-cols-3">

                    <button v-for="program in programs" :key="program.name" type="button"
                        class="group rounded-2xl border border-outline-gray-2 bg-surface-white p-5 text-left transition hover:-translate-y-0.5 hover:border-outline-gray-3 hover:shadow-sm"
                        @click="openProgram(program)">

                        <div class="flex items-start justify-between gap-4">

                            <div
                                class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-surface-gray-2">
                                <BookOpen class="h-5 w-5 text-ink-gray-7" />
                            </div>

                            <ArrowRight class="h-4 w-4 text-ink-gray-4 transition group-hover:translate-x-0.5" />

                        </div>

                        <h3 class="mt-4 text-sm font-semibold leading-5 text-ink-gray-9">
                            {{ program.training_program }}
                        </h3>

                        <p v-if="program.description" class="mt-2 line-clamp-3 text-xs leading-5 text-ink-gray-5">
                            {{ program.description }}
                        </p>

                        <div class="mt-4 flex flex-wrap gap-2">

                            <StatusBadge v-if="program.status" :status="program.status" />

                            <span v-if="program.next_event"
                                class="rounded-full bg-surface-gray-2 px-2.5 py-1 text-xs text-ink-gray-6">
                                {{ formatDate(program.next_event.start_time) }}
                            </span>

                        </div>

                        <div v-if="program.next_event" class="mt-4 border-t border-outline-gray-2 pt-3">

                            <div class="flex items-center gap-2 text-xs text-ink-gray-5">
                                <Calendar class="h-3.5 w-3.5" />

                                <span>
                                    {{ __("Next session") }} :
                                    {{ formatDate(program.next_event.start_time) }}
                                </span>
                            </div>

                            <div v-if="program.next_event.location"
                                class="mt-2 flex items-center gap-2 text-xs text-ink-gray-5">
                                <MapPin class="h-3.5 w-3.5" />

                                {{ program.next_event.location }}
                            </div>

                        </div>

                        <div v-else class="mt-4 border-t border-outline-gray-2 pt-3 text-xs text-ink-gray-4">
                            {{ __("No scheduled session") }}
                        </div>

                    </button>

                </div>

            </template>

        </div>
    </BPage>
</template>