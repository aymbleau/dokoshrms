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
import AreaHeader from "@/components/area/AreaHeader.vue";
import { employeeTrainingArea } from "@/data/areas/employeeTraining";

const router = useRouter();

const training = createResource({
    url: "hrms.api.dokosrh.get_my_training",
    auto: true,
});

const data = computed(() => training.data || {});

const stats = computed(() => data.value.stats || {});

const summaryItems = computed(() => {
    const stats = data.value.stats || {};

    return employeeTrainingArea.summary.widgets.map((widget) => ({
        key: widget.key,
        label: widget.label,
        value: stats[widget.key] || 0,
        icon: widget.icon,
        description: widget.description,
    }));
});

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
            <AreaHeader :area="employeeTrainingArea" :summary-items="summaryItems" :loading="training.loading" />

            <!-- LOADING -->
            <div v-if="training.loading && !training.data"
                class="rounded-xl border border-outline-gray-2 bg-surface-white p-8 text-center text-sm text-ink-gray-5">
                {{ __("Loading…") }}
            </div>

            <template v-else>
                <!-- TRAINING LISTS -->
                <div class="grid grid-cols-1 gap-5 lg:grid-cols-2">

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

                </div>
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