<script setup>
import { ref, computed, watch } from "vue";
import { useRouter } from "vue-router";
import { createResource, call } from "frappe-ui";
import {
    Plus,
    Search,
    UserRoundCheck,
    Send,
    Rocket,
    UserRound,
} from "lucide-vue-next";
import JobOpeningDialog from "@/components/recruitment/JobOpeningDialog.vue";
import ApplicantCard from "@/components/recruitment/ApplicantCard.vue";

const stageLabels = {
    Applicant: {
        label: __("To qualify"),
        icon: UserRoundCheck,
    },
    Offer: {
        label: __("Offer sent"),
        icon: Send,
    },
    Onboarding: {
        label: __("Onboarding"),
        icon: Rocket,
    },
    Employee: {
        label: __("Employees"),
        icon: UserRound,
    },
};

const props = defineProps({
    dashboard: {
        type: Object,
        required: true,
    },
});

const router = useRouter();

/* -------------------------------------------------------------------------- */
/* Pipeline                                                                    */
/* -------------------------------------------------------------------------- */

const pipelineResource = createResource({
    url: props.dashboard.widgets?.find(
        (w) => w.type === "pipeline",
    )?.resource,
    auto: true,
});

/*
 * Local mutable copy for optimistic drag & drop.
 */
const localColumns = ref([]);

watch(
    () => pipelineResource.data?.pipeline,
    (pipeline) => {
        localColumns.value = (pipeline || []).map(
            (column) => ({
                ...column,
                applicants: [
                    ...(column.applicants || []),
                ],
            }),
        );
    },
    {
        immediate: true,
    },
);

/* -------------------------------------------------------------------------- */
/* Filters                                                                     */
/* -------------------------------------------------------------------------- */

const search = ref("");
const jobFilter = ref("");

const jobTitles = computed(() => {
    const all = localColumns.value.flatMap(
        (column) =>
            column.applicants?.map(
                (applicant) =>
                    applicant.job_title,
            ) || [],
    );

    return [
        ...new Set(
            all.filter(Boolean),
        ),
    ].sort();
});

const filteredColumns = computed(() => {
    const term = search.value
        .trim()
        .toLowerCase();

    return localColumns.value.map(
        (column) => ({
            ...column,

            applicants:
                column.applicants.filter(
                    (applicant) => {
                        const matchesSearch =
                            !term ||
                            applicant.applicant_name
                                ?.toLowerCase()
                                .includes(term);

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
        }),
    );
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
/* Column helpers                                                              */
/* -------------------------------------------------------------------------- */

function getTotalApplicants(status) {
    const column =
        localColumns.value.find(
            (item) =>
                item.status === status,
        );

    return column?.applicants?.length || 0;
}

function getVisibleApplicants(status) {
    const column =
        filteredColumns.value.find(
            (item) =>
                item.status === status,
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
/* Actions                                                                     */
/* -------------------------------------------------------------------------- */

const showJobOpeningDialog =
    ref(false);

function runAction(action) {
    if (
        action.doctype === "Job Opening" ||
        action.tab === "openings"
    ) {
        showJobOpeningDialog.value = true;
        return;
    }

    router.push({
        name: "Recruitment",
        params: {
            tab: action.tab,
        },
    });
}

function openApplicant(applicant) {
    router.push({
        name: "ApplicantDetail",
        params: {
            name: applicant.name,
        },
    });
}

function onOpeningSubmitted() {
    router.push({
        name: "Recruitment",
        params: {
            tab: "openings",
        },
    });
}

/* -------------------------------------------------------------------------- */
/* Drag & drop                                                                 */
/* -------------------------------------------------------------------------- */

const dragging = ref(null);
const dragOverStatus = ref(null);
const moveError = ref("");

function onDragStart(
    applicant,
    fromStatus,
) {
    dragging.value = {
        applicant,
        fromStatus,
    };
}

function onDrop(toStatus) {
    dragOverStatus.value = null;

    if (
        !dragging.value ||
        dragging.value.fromStatus ===
            toStatus
    ) {
        dragging.value = null;
        return;
    }

    const {
        applicant,
        fromStatus,
    } = dragging.value;

    dragging.value = null;

    moveApplicant(
        applicant,
        fromStatus,
        toStatus,
    );
}

async function moveApplicant(
    applicant,
    fromStatus,
    toStatus,
) {
    moveError.value = "";

    const from =
        localColumns.value.find(
            (column) =>
                column.status ===
                fromStatus,
        );

    const to =
        localColumns.value.find(
            (column) =>
                column.status ===
                toStatus,
        );

    if (!from || !to) {
        return;
    }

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
            status: toStatus,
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
                    status: toStatus,
                },
            },
        );
    } catch (error) {
        /*
         * Roll back on failure.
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
                status: fromStatus,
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
</script>

<template>
    <div
        class="space-y-4"
        data-area="recruitment"
    >
        <!-- ================================================================= -->
        <!-- Header                                                            -->
        <!-- ================================================================= -->

        <div
            class="flex flex-wrap items-center justify-between gap-3"
        >
            <div>
                <h2
                    class="text-xl font-semibold text-ink-gray-9"
                >
                    {{ dashboard.title }}
                </h2>

                <p
                    class="text-sm text-ink-gray-5"
                >
                    {{
                        __(
                            "Candidate pipeline",
                        )
                    }}
                </p>
            </div>

            <div class="flex gap-2">
                <Button
                    v-for="action in dashboard.quickActions ||
                    []"
                    :key="action.label"
                    variant="solid"
                    @click="runAction(action)"
                >
                    <template #prefix>
                        <Plus
                            class="h-4 w-4"
                        />
                    </template>

                    {{ action.label }}
                </Button>
            </div>
        </div>

        <!-- ================================================================= -->
        <!-- Filters                                                           -->
        <!-- ================================================================= -->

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

        <!-- ================================================================= -->
        <!-- Move error                                                        -->
        <!-- ================================================================= -->

        <div
            v-if="moveError"
            class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
        >
            {{ moveError }}
        </div>

        <!-- ================================================================= -->
        <!-- Loading                                                           -->
        <!-- ================================================================= -->

        <div
            v-if="
                pipelineResource.loading &&
                !localColumns.length
            "
            class="py-12 text-center text-ink-gray-5"
        >
            {{ __("Loading…") }}
        </div>

        <!-- ================================================================= -->
        <!-- Kanban                                                            -->
        <!-- ================================================================= -->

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
                    dragOverStatus =
                        column.status
                "
                @dragleave="
                    dragOverStatus =
                        dragOverStatus ===
                        column.status
                            ? null
                            : dragOverStatus
                "
                @drop.prevent="
                    onDrop(column.status)
                "
            >
                <!-- ========================================================= -->
                <!-- Column header                                              -->
                <!-- ========================================================= -->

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

                <!-- ========================================================= -->
                <!-- Cards                                                       -->
                <!-- ========================================================= -->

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

        <!-- ================================================================= -->
        <!-- Empty pipeline                                                    -->
        <!-- ================================================================= -->

        <div
            v-else
            class="rounded-xl border border-dashed border-outline-gray-3 p-8 text-center text-ink-gray-5"
        >
            {{ __("No applicants yet") }}
        </div>

        <!-- ================================================================= -->
        <!-- Job Opening dialog                                                -->
        <!-- ================================================================= -->

        <JobOpeningDialog
            v-model="showJobOpeningDialog"
            @submitted="onOpeningSubmitted"
        />
    </div>
</template>
