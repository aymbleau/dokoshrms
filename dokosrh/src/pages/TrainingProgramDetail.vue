<script setup>
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { createResource, Button } from "frappe-ui";
import {
    ArrowLeft,
    Calendar,
    MapPin,
    Monitor,
    User,
    Building2,
    Award,
} from "lucide-vue-next";

import SectionCard from "@/components/SectionCard.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import { formatDate } from "@/utils/format";

const route = useRoute();
const router = useRouter();

const programName = computed(() => route.params.name);

const detail = createResource({
    url: "hrms.api.dokosrh.get_training_program_detail",
    params: {
        training_program: programName.value,
    },
    auto: true,
});

const request = createResource({
    url: "hrms.api.dokosrh.request_training",
});

const program = computed(() => detail.data?.program || null);
const events = computed(() => detail.data?.upcoming_events || []);

const requested = computed(() => !!request.data);

function goBack() {
    router.push({
        name: "MyTraining",
        params: {
            tab: "catalog",
        },
    });
}

async function requestTraining() {
    if (!program.value?.name || request.loading || requested.value) {
        return;
    }

    await request.submit({
        training_program: program.value.name,
    });
}
</script>

<template>
    <BPage>
        <div class="space-y-5">

            <!-- HEADER -->
            <div class="flex items-center gap-3">
                <Button appearance="minimal" icon-left="arrow-left" @click="goBack">
                    {{ __("Back") }}
                </Button>
            </div>

            <!-- LOADING -->
            <div v-if="detail.loading && !detail.data"
                class="rounded-xl border border-outline-gray-2 bg-surface-white p-8 text-center text-sm text-ink-gray-5">
                {{ __("Loading…") }}
            </div>

            <!-- PROGRAM -->
            <template v-else-if="program">

                <SectionCard>

                    <div class="flex items-start justify-between gap-5">

                        <div class="min-w-0">

                            <div class="flex items-center gap-2">
                                <h1 class="text-xl font-semibold text-ink-gray-9">
                                    {{ program.training_program }}
                                </h1>

                                <StatusBadge v-if="program.status" :status="program.status" />
                            </div>

                            <p v-if="program.description" class="mt-3 max-w-3xl text-sm leading-6 text-ink-gray-6">
                                {{ program.description }}
                            </p>

                        </div>

                    </div>

                    <!-- DETAILS -->

                    <div class="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">

                        <div v-if="program.trainer_name" class="flex gap-3">
                            <User class="h-5 w-5 shrink-0 text-ink-gray-5" />

                            <div>
                                <div class="text-xs text-ink-gray-5">
                                    {{ __("Trainer") }}
                                </div>

                                <div class="mt-1 text-sm font-medium text-ink-gray-8">
                                    {{ program.trainer_name }}
                                </div>

                                <div v-if="program.trainer_email" class="mt-0.5 text-xs text-ink-gray-5">
                                    {{ program.trainer_email }}
                                </div>
                            </div>
                        </div>

                        <div v-if="program.supplier" class="flex gap-3">
                            <Building2 class="h-5 w-5 shrink-0 text-ink-gray-5" />

                            <div>
                                <div class="text-xs text-ink-gray-5">
                                    {{ __("Supplier") }}
                                </div>

                                <div class="mt-1 text-sm font-medium text-ink-gray-8">
                                    {{ program.supplier }}
                                </div>
                            </div>
                        </div>

                    </div>

                    <!-- REQUEST -->

                    <div class="mt-7 border-t border-outline-gray-2 pt-5">

                        <div v-if="requested" class="flex items-center justify-between gap-4">
                            <div>
                                <div class="text-sm font-semibold text-ink-gray-8">
                                    {{ __("Request sent") }}
                                </div>

                                <div class="mt-1 text-xs text-ink-gray-5">
                                    {{ __("Your request has been sent to HR.") }}
                                </div>
                            </div>

                            <StatusBadge status="Open" />
                        </div>

                        <div v-else class="flex items-center justify-between gap-4">

                            <div>
                                <div class="text-sm font-semibold text-ink-gray-8">
                                    {{ __("Interested in this training?") }}
                                </div>

                                <div class="mt-1 text-xs text-ink-gray-5">
                                    {{ __("Send a request to HR to participate.") }}
                                </div>
                            </div>

                            <Button appearance="solid" :loading="request.loading" @click="requestTraining">
                                {{ __("Request this training") }}
                            </Button>

                        </div>

                    </div>

                </SectionCard>

                <!-- UPCOMING SESSIONS -->

                <SectionCard :title="__('Upcoming sessions')">

                    <AppEmptyState v-if="!events.length" icon="lucide-calendar" :title="__('No scheduled session')"
                        :description="__('There is currently no scheduled session for this training.')" />

                    <div v-else class="space-y-3">

                        <div v-for="event in events" :key="event.name"
                            class="rounded-xl border border-outline-gray-2 bg-surface-white p-4">

                            <div class="flex items-start justify-between gap-4">

                                <div>
                                    <h3 class="text-sm font-semibold text-ink-gray-9">
                                        {{ event.event_name }}
                                    </h3>

                                    <div class="mt-1 flex flex-wrap gap-x-4 gap-y-2 text-xs text-ink-gray-5">

                                        <span class="inline-flex items-center gap-1.5">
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

                                        <span v-if="event.delivery_mode" class="inline-flex items-center gap-1.5">
                                            <Monitor class="h-3.5 w-3.5" />
                                            {{ event.delivery_mode }}
                                        </span>

                                    </div>
                                </div>

                                <div class="flex flex-wrap gap-2">
                                    <span v-if="event.type"
                                        class="rounded-full bg-surface-gray-2 px-2.5 py-1 text-xs text-ink-gray-6">
                                        {{ event.type }}
                                    </span>

                                    <span v-if="event.level"
                                        class="rounded-full bg-surface-gray-2 px-2.5 py-1 text-xs text-ink-gray-6">
                                        {{ event.level }}
                                    </span>

                                    <span v-if="event.has_certificate"
                                        class="inline-flex items-center gap-1 rounded-full bg-surface-gray-2 px-2.5 py-1 text-xs text-ink-gray-6">
                                        <Award class="h-3.5 w-3.5" />
                                        {{ __("Certificate") }}
                                    </span>
                                </div>

                            </div>

                        </div>

                    </div>

                </SectionCard>

            </template>

        </div>
    </BPage>
</template>