<script setup>
import { computed } from "vue";
import { createResource } from "frappe-ui";
import { useRouter } from "vue-router";
import {
    GraduationCap,
    Calendar,
    MapPin,
    ArrowRight,
    ClipboardCheck,
} from "lucide-vue-next";

import SectionCard from "@/components/SectionCard.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import { formatDate } from "@/utils/format";

const router = useRouter();

const training = createResource({
    url: "hrms.api.dokosrh.get_my_training",
    auto: true,
});

const data = computed(() => training.data || {});

const stats = computed(() => data.value.stats || {});

const upcoming = computed(() => data.value.upcoming || []);

const completed = computed(() => data.value.completed || []);

function openTraining(event) {
    // Pour l'instant on garde le contexte.
    // La page de détail viendra ensuite.
    console.log("Training event:", event.name);
}

function openCatalog() {
    // Route ajoutée quand le catalogue sera créé.
    console.log("Open training catalog");
}
</script>

<template>
    <BPage>
        <div class="space-y-6">

            <!-- HEADER -->
            <div>
                <div class="flex items-center gap-2 text-sm text-ink-gray-5">
                    <span class="flex h-8 w-8 items-center justify-center rounded-lg bg-surface-gray-2">
                        <GraduationCap class="h-4 w-4" />
                    </span>

                    {{ __("My Space") }}
                </div>

                <h1 class="mt-3 text-2xl font-semibold text-ink-gray-9">
                    {{ __("My Training") }}
                </h1>

                <p class="mt-1 text-sm text-ink-gray-5">
                    {{ __("Suivez votre parcours de formation et développez vos compétences.") }}
                </p>
            </div>

            <!-- LOADING -->
            <div v-if="training.loading && !training.data"
                class="rounded-xl border border-outline-gray-2 bg-surface-white p-8 text-center text-sm text-ink-gray-5">
                {{ __("Loading…") }}
            </div>

            <template v-else>

                <!-- KPI -->
                <section class="grid grid-cols-1 gap-3 sm:grid-cols-3">

                    <div class="rounded-xl border border-outline-gray-2 bg-surface-white p-4">
                        <div class="text-sm text-ink-gray-5">
                            {{ __("This year") }}
                        </div>

                        <div class="mt-1 text-2xl font-semibold text-ink-gray-9">
                            {{ stats.this_year || 0 }}
                        </div>

                        <div class="mt-1 text-xs text-ink-gray-5">
                            {{ __("training(s) completed or scheduled") }}
                        </div>
                    </div>

                    <div class="rounded-xl border border-outline-gray-2 bg-surface-white p-4">
                        <div class="text-sm text-ink-gray-5">
                            {{ __("Upcoming") }}
                        </div>

                        <div class="mt-1 text-2xl font-semibold text-ink-gray-9">
                            {{ stats.upcoming || 0 }}
                        </div>

                        <div class="mt-1 text-xs text-ink-gray-5">
                            {{ __("upcoming session(s)") }}
                        </div>
                    </div>

                    <div class="rounded-xl border border-outline-gray-2 bg-surface-white p-4"
                        :class="stats.to_evaluate ? 'border-orange-200 bg-orange-50/40' : ''">
                        <div class="flex items-center gap-2 text-sm text-ink-gray-5">
                            <ClipboardCheck v-if="stats.to_evaluate" class="h-4 w-4 text-orange-600" />

                            {{ __("To evaluate") }}
                        </div>

                        <div class="mt-1 text-2xl font-semibold text-ink-gray-9">
                            {{ stats.to_evaluate || 0 }}
                        </div>

                        <div class="mt-1 text-xs text-ink-gray-5">
                            {{ stats.to_evaluate
                                ? __("evaluation(s) waiting")
                                : __("Nothing to evaluate")
                            }}
                        </div>
                    </div>

                </section>

                <!-- UPCOMING -->
                <SectionCard :title="__('Upcoming')">

                    <AppEmptyState v-if="!upcoming.length" icon="lucide-graduation-cap"
                        :title="__('No upcoming training')"
                        :description="__('Your upcoming training sessions will appear here.')" />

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

                                <ArrowRight
                                    class="mt-1 h-4 w-4 shrink-0 text-ink-gray-4 transition group-hover:translate-x-0.5 group-hover:text-ink-gray-7" />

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

                <!-- COMPLETED -->
                <SectionCard :title="__('Completed')">

                    <AppEmptyState v-if="!completed.length" icon="lucide-graduation-cap"
                        :title="__('No completed training')"
                        :description="__('Your completed training sessions will appear here.')" />

                    <div v-else class="space-y-3">

                        <div v-for="event in completed" :key="event.name"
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

                                <span v-if="event.participant_status === 'Feedback Submitted'"
                                    class="shrink-0 text-xs font-medium text-green-600">
                                    ✓ {{ __("Evaluated") }}
                                </span>

                            </div>

                            <div v-if="event.participant_status !== 'Feedback Submitted'"
                                class="mt-3 flex items-center justify-between rounded-lg bg-orange-50 px-3 py-2">

                                <div class="flex items-center gap-2 text-xs text-orange-700">
                                    <ClipboardCheck class="h-4 w-4" />

                                    {{ __("Evaluation to complete") }}
                                </div>

                                <button type="button"
                                    class="text-xs font-semibold text-orange-700 hover:text-orange-900"
                                    @click="openTraining(event)">
                                    {{ __("Evaluate") }}
                                </button>

                            </div>

                        </div>

                    </div>

                </SectionCard>

                <!-- CATALOG CTA -->
                <section
                    class="flex flex-col gap-4 rounded-xl border border-outline-gray-2 bg-surface-gray-2 p-5 sm:flex-row sm:items-center sm:justify-between">

                    <div>
                        <h2 class="text-sm font-semibold text-ink-gray-9">
                            {{ __("Want to learn something new?") }}
                        </h2>

                        <p class="mt-1 text-sm text-ink-gray-5">
                            {{ __("Discover the training courses available to you.") }}
                        </p>
                    </div>

                    <button type="button"
                        class="inline-flex items-center justify-center gap-2 rounded-lg bg-ink-gray-9 px-4 py-2 text-sm font-medium text-white transition hover:bg-ink-gray-8"
                        @click="openCatalog">
                        {{ __("Browse training catalog") }}

                        <ArrowRight class="h-4 w-4" />
                    </button>

                </section>

            </template>

        </div>
    </BPage>
</template>