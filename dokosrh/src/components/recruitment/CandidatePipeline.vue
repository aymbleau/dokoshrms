<script setup>
import { ref, computed, watch } from "vue";
import { useRouter } from "vue-router";
import { createResource, call } from "frappe-ui";
import {
    Search,
    UserRoundCheck,
    Send,
    Rocket,
    UserRound,
} from "lucide-vue-next";

import ApplicantCard from "@/components/recruitment/ApplicantCard.vue";
import ScheduleInterviewDialog from "@/components/recruitment/ScheduleInterviewDialog.vue";
import SendOfferDialog from "@/components/recruitment/SendOfferDialog.vue";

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

/* -------------------------------------------------------------------------- */
/* Pipeline resource                                                          */
/* -------------------------------------------------------------------------- */

const pipelineResource = createResource({
    url: props.dashboard.widgets?.find(
        (widget) => widget.type === "pipeline",
    )?.resource,
    auto: true,
});

/*
 * Local mutable copy.
 *
 * The backend remains the source of truth, but we keep a local copy so
 * drag & drop can move cards immediately.
 */
const localColumns = ref([]);

watch(
    () => pipelineResource.data?.pipeline,
    (pipeline) => {
        localColumns.value = (pipeline || []).map((column) => ({
            ...column,
            applicants: [...(column.applicants || [])],
        }));
    },
    {
        immediate: true,
    },
);

/* -------------------------------------------------------------------------- */
/* Filters                                                                    */
/* -------------------------------------------------------------------------- */

const search = ref("");
const jobFilter = ref("");

const jobTitles = computed(() => {
    const all = localColumns.value.flatMap(
        (column) =>
            column.applicants?.map(
                (applicant) => applicant.job_title,
            ) || [],
    );

    return [
        ...new Set(all.filter(Boolean)),
    ].sort();
});

const filteredColumns = computed(() => {
    const term = search.value
        .trim()
        .toLowerCase();

    return localColumns.value.map((column) => ({
        ...column,

        applicants: column.applicants.filter(
            (applicant) => {
                const applicantName =
                    applicant.applicant_name
                        ?.toLowerCase() || "";

                const matchesSearch =
                    !term ||
                    applicantName.includes(term);

                const matchesJob =
                    !jobFilter.value ||
                    applicant.job_title ===
                        jobFilter.value;

                return (
                    matchesSearch &&
                    matchesJob
                );
            },
        ),
    }));
});

const isFiltered = computed(
    () =>
        !!(
            search.value.trim() ||
            jobFilter.value
        ),
);

function resetFilters() {
    search.value = "";
    jobFilter.value = "";
}

/* -------------------------------------------------------------------------- */
/* Column helpers                                                             */
/* -------------------------------------------------------------------------- */

function getTotalApplicants(status) {
    const column = localColumns.value.find(
        (item) => item.status === status,
    );

    return column?.applicants?.length || 0;
}

function getVisibleApplicants(status) {
    const column = filteredColumns.value.find(
        (item) => item.status === status,
    );

    return column?.applicants?.length || 0;
}

function getColumnCountLabel(status) {
    const visible =
        getVisibleApplicants(status);

    const total =
        getTotalApplicants(status);

    if (
        isFiltered.value &&
        visible !== total
    ) {
        return `${visible} / ${total}`;
    }

    return total;
}

/* -------------------------------------------------------------------------- */
/* Applicant navigation                                                       */
/* -------------------------------------------------------------------------- */

function openApplicant(applicant) {
    router.push({
        name: "ApplicantDetail",
        params: {
            name: applicant.name,
        },
    });
}

/* -------------------------------------------------------------------------- */
/* Drag & drop                                                                */
/* -------------------------------------------------------------------------- */

const dragging = ref(null);
const dragOverStatus = ref(null);
const moveError = ref("");

function onDragStart(
    applicant,
    fromStatus,
) {
    moveError.value = "";

    dragging.value = {
        applicant,
        fromStage: fromStatus,
    };
}

function onDragEnd() {
    dragging.value = null;
    dragOverStatus.value = null;
}

/*
 * Defines what happens when a card is dropped into each column.
 *
 * "status"
 *   Directly changes Job Applicant.status.
 *
 * "action"
 *   Opens a dialog. The document is created by the dialog and the pipeline
 *   is then refreshed.
 *
 * "readonly"
 *   The column is derived automatically from related documents.
 */
const columnConfig = {
    to_qualify: {
        dragTarget: "status",
        value: "Open",
    },

    interview_to_schedule: {
        dragTarget: "status",
        value: "Shortlisted",
    },

    interviews_in_progress: {
        dragTarget: "action",
        action: "scheduleInterview",
    },

    ready_for_offer: {
        dragTarget: "readonly",
    },

    offer_sent: {
        dragTarget: "action",
        action: "sendOffer",
    },

    offer_accepted: {
        dragTarget: "readonly",
    },

    onboarding: {
        dragTarget: "readonly",
    },

    hold: {
        dragTarget: "status",
        value: "Hold",
    },

    rejected: {
        dragTarget: "status",
        value: "Rejected",
    },
};

function onDragOver(columnStatus) {
    if (!dragging.value) {
        return;
    }

    dragOverStatus.value = columnStatus;
}

function onDragLeave(columnStatus) {
    if (
        dragOverStatus.value ===
        columnStatus
    ) {
        dragOverStatus.value = null;
    }
}

function onDrop(toStatus) {
    dragOverStatus.value = null;

    if (!dragging.value) {
        return;
    }

    const {
        applicant,
        fromStage,
    } = dragging.value;

    dragging.value = null;

    /*
     * Dropped in the same column.
     */
    if (fromStage === toStatus) {
        return;
    }

    const config =
        columnConfig[toStatus];

    /*
     * Unknown column.
     */
    if (!config) {
        console.warn(
            "Kanban: no drag configuration for column",
            toStatus,
        );
        return;
    }

    /*
     * Automatically calculated column.
     */
    if (
        config.dragTarget ===
        "readonly"
    ) {
        moveError.value = __(
            "{0} passe automatiquement dans cette colonne, on ne peut pas l'y déplacer manuellement.",
            [applicant.applicant_name],
        );

        return;
    }

    /*
     * Action column.
     *
     * Do not move the card optimistically.
     * The card will move after the related document has been created
     * and the pipeline has been reloaded.
     */
    if (
        config.dragTarget ===
        "action"
    ) {
        openActionDialog(
            config.action,
            applicant,
            fromStage,
        );

        return;
    }

    /*
     * Direct status change.
     */
    moveApplicantStatus(
        applicant,
        fromStage,
        toStatus,
        config.value,
    );
}

/* -------------------------------------------------------------------------- */
/* Direct status change                                                       */
/* -------------------------------------------------------------------------- */

async function moveApplicantStatus(
    applicant,
    fromStage,
    toStage,
    newStatus,
) {
    moveError.value = "";

    const from =
        localColumns.value.find(
            (column) =>
                column.status ===
                fromStage,
        );

    const to =
        localColumns.value.find(
            (column) =>
                column.status ===
                toStage,
        );

    if (!from || !to) {
        console.warn(
            "Kanban: column not found",
            {
                fromStage,
                toStage,
                availableColumns:
                    localColumns.value.map(
                        (column) =>
                            column.status,
                    ),
            },
        );

        return;
    }

    /*
     * Save the original status for rollback.
     */
    const originalStatus =
        applicant.status;

    /*
     * Optimistic move.
     */
    from.applicants =
        from.applicants.filter(
            (item) =>
                item.name !==
                applicant.name,
        );

    to.applicants = [
        {
            ...applicant,
            status: newStatus,
        },
        ...to.applicants,
    ];

    try {
        await call(
            "frappe.client.set_value",
            {
                doctype: "Job Applicant",
                name: applicant.name,
                fieldname: {
                    status: newStatus,
                },
            },
        );

        /*
         * Backend is the source of truth.
         *
         * Reload because the recruitment pipeline may calculate
         * the destination column from the applicant's related documents.
         */
        await pipelineResource.reload();
    } catch (error) {
        /*
         * Rollback.
         */
        to.applicants =
            to.applicants.filter(
                (item) =>
                    item.name !==
                    applicant.name,
            );

        from.applicants = [
            {
                ...applicant,
                status: originalStatus,
            },
            ...from.applicants,
        ];

        moveError.value = __(
            "Could not update {0}'s status",
            [
                applicant.applicant_name,
            ],
        );

        console.error(
            "Could not update applicant status:",
            error,
        );
    }
}

/* -------------------------------------------------------------------------- */
/* Action dialogs                                                             */
/* -------------------------------------------------------------------------- */

const scheduleInterviewDialog =
    ref({
        show: false,
        applicant: null,
        fromStage: null,
    });

const sendOfferDialog =
    ref({
        show: false,
        applicant: null,
        fromStage: null,
    });

function openActionDialog(
    action,
    applicant,
    fromStage,
) {
    moveError.value = "";

    if (
        action ===
        "scheduleInterview"
    ) {
        scheduleInterviewDialog.value = {
            show: true,
            applicant,
            fromStage,
        };

        return;
    }

    if (
        action === "sendOffer"
    ) {
        sendOfferDialog.value = {
            show: true,
            applicant,
            fromStage,
        };

        return;
    }

    console.warn(
        "Unknown Kanban action:",
        action,
    );
}

/*
 * Dialog finished successfully.
 *
 * We close the dialog and reload the pipeline.
 */
async function onInterviewScheduled() {
    scheduleInterviewDialog.value = {
        show: false,
        applicant: null,
        fromStage: null,
    };

    await pipelineResource.reload();
}

async function onOfferSent() {
    sendOfferDialog.value = {
        show: false,
        applicant: null,
        fromStage: null,
    };

    await pipelineResource.reload();
}

function closeScheduleInterviewDialog() {
    scheduleInterviewDialog.value = {
        show: false,
        applicant: null,
        fromStage: null,
    };
}

function closeSendOfferDialog() {
    sendOfferDialog.value = {
        show: false,
        applicant: null,
        fromStage: null,
    };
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

        <div
            v-if="moveError"
            class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
        >
            {{ moveError }}
        </div>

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
            <div
                v-for="column in filteredColumns"
                :key="column.status"
                class="flex h-[calc(100vh-280px)] w-80 shrink-0 flex-col rounded-xl border p-3 transition-colors"
                :class="
                    dragOverStatus ===
                    column.status
                        ? 'border-[var(--area-ink,theme(colors.ink.gray.9))] bg-surface-gray-2'
                        : 'border-outline-gray-2 bg-surface-gray-1'
                "
                @dragover.prevent="
                    onDragOver(
                        column.status,
                    )
                "
                @dragleave="
                    onDragLeave(
                        column.status,
                    )
                "
                @drop.prevent="
                    onDrop(
                        column.status,
                    )
                "
            >
                <!-- ======================================================= -->
                <!-- Column header                                            -->
                <!-- ======================================================= -->

                <div
                    class="mb-3 shrink-0 border-b border-outline-gray-2 px-1 pb-3"
                >
                    <div
                        class="flex items-center justify-between gap-2"
                    >
                        <h3
                            class="flex min-w-0 items-center gap-2 text-sm font-semibold text-ink-gray-8"
                        >
                            <component
                                :is="
                                    stageLabels[
                                        column.status
                                    ]?.icon
                                "
                                v-if="
                                    stageLabels[
                                        column.status
                                    ]?.icon
                                "
                                class="h-4 w-4 shrink-0 text-ink-gray-6"
                            />

                            <span
                                class="truncate"
                            >
                                {{
                                    stageLabels[
                                        column.status
                                    ]?.label ||
                                    column.status
                                }}
                            </span>
                        </h3>

                        <span
                            class="shrink-0 rounded-full bg-surface-gray-3 px-2 py-0.5 text-xs font-semibold text-ink-gray-6"
                        >
                            {{
                                getColumnCountLabel(
                                    column.status,
                                )
                            }}
                        </span>
                    </div>

                    <p
                        class="mt-1 text-xs text-ink-gray-5"
                    >
                        {{
                            getTotalApplicants(
                                column.status,
                            ) === 1
                                ? __(
                                      "1 candidate",
                                  )
                                : __(
                                      "{0} candidates",
                                      [
                                          getTotalApplicants(
                                              column.status,
                                          ),
                                      ],
                                  )
                        }}
                    </p>
                </div>

                <!-- ======================================================= -->
                <!-- Cards                                                     -->
                <!-- ======================================================= -->

                <div
                    class="min-h-0 flex-1 space-y-2 overflow-y-auto pr-1"
                >
                    <ApplicantCard
                        v-for="applicant in column.applicants"
                        :key="applicant.name"
                        :applicant="applicant"
                        :status="column.status"
                        draggable="true"
                        @dragstart="
                            onDragStart(
                                applicant,
                                column.status,
                            )
                        "
                        @dragend="
                            onDragEnd
                        "
                        @click="
                            openApplicant(
                                applicant,
                            )
                        "
                    />

                    <div
                        v-if="
                            !column.applicants
                                .length
                        "
                        class="flex min-h-24 items-center justify-center rounded-lg border border-dashed border-outline-gray-2 px-3 py-6 text-center"
                    >
                        <p
                            class="text-xs text-ink-gray-4"
                        >
                            {{
                                isFiltered
                                    ? __(
                                          "No matching candidates",
                                      )
                                    : __(
                                          "Drop candidates here",
                                      )
                            }}
                        </p>
                    </div>
                </div>
            </div>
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