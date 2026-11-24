<script setup>
import { BAlert } from "dokos-ui";
import { useRouter } from "vue-router";
import {
    Search,
    UserRoundCheck,
    Send,
    Rocket,
    UserRound,
} from "lucide-vue-next";

import PipelineColumn from "@/components/recruitment/PipelineColumn.vue";
import ScheduleInterviewDialog from "@/components/recruitment/ScheduleInterviewDialog.vue";
import SendOfferDialog from "@/components/recruitment/SendOfferDialog.vue";
import { useCandidatePipeline } from "@/composables/useCandidatePipeline";
import { detailRoute } from "@/utils/recordRoute";

/* -------------------------------------------------------------------------- */
/* Props                                                                      */
/* -------------------------------------------------------------------------- */

const props = defineProps({
    dashboard: {
        type: Object,
        required: true,
    },
});

const router = useRouter();

/* -------------------------------------------------------------------------- */
/* Stage labels                                                               */
/* -------------------------------------------------------------------------- */

const stageLabels = {
    to_qualify: {
        label: __("To qualify"),
        icon: UserRoundCheck,
    },

    interview_to_schedule: {
        label: __("Interview to schedule"),
        icon: UserRoundCheck,
    },

    interviews_in_progress: {
        label: __("Interviews in progress"),
        icon: UserRoundCheck,
    },

    ready_for_offer: {
        label: __("Ready for offer"),
        icon: Send,
    },

    offer_sent: {
        label: __("Offer sent"),
        icon: Send,
    },

    offer_accepted: {
        label: __("Offer accepted"),
        icon: Send,
    },

    onboarding: {
        label: __("Onboarding"),
        icon: Rocket,
    },

    hold: {
        label: __("On hold"),
        icon: UserRound,
    },

    rejected: {
        label: __("Rejected"),
        icon: UserRound,
    },
};

const {
    pipelineResource,
    localColumns,
    search,
    jobFilter,
    jobTitles,
    filteredColumns,
    isFiltered,
    resetFilters,
    getTotalApplicants,
    getColumnCountLabel,
    dragOverStatus,
    moveError,
    onDragStart,
    onDragEnd,
    onDragOver,
    onDragLeave,
    onDrop,
    scheduleInterviewDialog,
    sendOfferDialog,
    onInterviewScheduled,
    onOfferSent,
    closeScheduleInterviewDialog,
    closeSendOfferDialog,
} = useCandidatePipeline(props.dashboard);

/* -------------------------------------------------------------------------- */
/* Applicant navigation                                                       */
/* -------------------------------------------------------------------------- */

function openApplicant(applicant) {
	if (!applicant?.name) return;
	router.push(detailRoute("Job Applicant", applicant.name));
}

</script>

<template>
    <div class="space-y-4">
        <!-- =============================================================== -->
        <!-- Filters                                                         -->
        <!-- =============================================================== -->

        <div
            v-if="localColumns.length"
            class="flex flex-wrap items-center gap-2"
        >
            <div class="w-56">
                <FormControl
                    v-model="search"
                    type="text"
                    :placeholder="
                        __(
                            'Search candidates…',
                        )
                    "
                >
                    <template #prefix>
                        <Search
                            class="h-4 w-4 text-ink-gray-5"
                        />
                    </template>
                </FormControl>
            </div>

            <FormControl
                v-model="jobFilter"
                type="select"
                :options="[
                    {
                        label: __(
                            'All positions',
                        ),
                        value: '',
                    },
                    ...jobTitles.map(
                        (job) => ({
                            label: job,
                            value: job,
                        }),
                    ),
                ]"
            />

            <Button
                v-if="isFiltered"
                variant="ghost"
                @click="resetFilters"
            >
                {{ __("Reset") }}
            </Button>
        </div>

        <!-- =============================================================== -->
        <!-- Error                                                           -->
        <!-- =============================================================== -->

        <BAlert v-if="moveError" theme="red" variant="soft" size="sm">
            {{ moveError }}
        </BAlert>

        <!-- =============================================================== -->
        <!-- Loading                                                         -->
        <!-- =============================================================== -->

        <div
            v-if="
                pipelineResource.loading &&
                !localColumns.length
            "
            class="py-12 text-center text-ink-gray-5"
        >
            {{ __("Loading…") }}
        </div>

        <!-- =============================================================== -->
        <!-- Kanban                                                          -->
        <!-- =============================================================== -->

        <div
            v-else-if="localColumns.length"
            class="flex gap-4 overflow-x-auto pb-3"
        >
			<PipelineColumn
				v-for="column in filteredColumns"
				:key="column.status"
				:column="column"
				:stage="stageLabels[column.status]"
				:count-label="getColumnCountLabel(column.status)"
				:total-applicants="getTotalApplicants(column.status)"
				:is-filtered="isFiltered"
				:is-drag-over="dragOverStatus === column.status"
				@drag-over="onDragOver"
				@drag-leave="onDragLeave"
				@drop="onDrop"
				@drag-start="onDragStart"
				@drag-end="onDragEnd"
				@open-applicant="openApplicant"
			/>
        </div>

        <!-- =============================================================== -->
        <!-- Empty pipeline                                                  -->
        <!-- =============================================================== -->

        <div
            v-else
            class="rounded-xl border border-dashed border-outline-gray-3 p-8 text-center text-ink-gray-5"
        >
            {{ __("No applicants yet") }}
        </div>

        <!-- =============================================================== -->
        <!-- Schedule interview dialog                                      -->
        <!-- =============================================================== -->

        <ScheduleInterviewDialog
            v-if="
                scheduleInterviewDialog.show
            "
            v-model="
                scheduleInterviewDialog.show
            "
            :applicant="
                scheduleInterviewDialog.applicant
            "
            @submitted="
                onInterviewScheduled
            "
            @close="
                closeScheduleInterviewDialog
            "
        />

        <!-- =============================================================== -->
        <!-- Send offer dialog                                               -->
        <!-- =============================================================== -->

        <SendOfferDialog
            v-if="
                sendOfferDialog.show
            "
            v-model="
                sendOfferDialog.show
            "
            :applicant="
                sendOfferDialog.applicant
            "
            @submitted="
                onOfferSent
            "
            @close="
                closeSendOfferDialog
            "
        />
    </div>
</template>
