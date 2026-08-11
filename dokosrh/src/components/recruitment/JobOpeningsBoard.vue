<script setup>
import { computed } from "vue";
import { useRouter } from "vue-router";
import {
    BriefcaseBusiness,
    CalendarDays,
    MapPin,
    Users,
} from "lucide-vue-next";

import { createResource } from "frappe-ui";
import { detailRoute } from "@/utils/recordRoute";

defineProps({
    dashboard: {
        type: Object,
        required: true,
    },
});

const router = useRouter();

/* -------------------------------------------------------------------------- */
/* Job openings                                                               */
/* -------------------------------------------------------------------------- */

const jobOpenings = createResource({
    url: "hrms.api.dokosrh.get_job_openings",
    params: {
        limit_page_length: 100,
    },
    auto: true,
});

/* -------------------------------------------------------------------------- */
/* Columns                                                                    */
/* -------------------------------------------------------------------------- */

/*
 * On garde Open et Closed comme colonnes principales.
 *
 * Si une installation utilise un autre statut sur un Job Opening,
 * celui-ci sera automatiquement ajouté comme colonne.
 */
const baseColumns = [
    {
        value: "Open",
        label: __("Open"),
    },
    {
        value: "Closed",
        label: __("Closed"),
    },
];

const columns = computed(() => {
    const openings = jobOpenings.data || [];

    const knownStatuses = new Set(
        baseColumns.map((column) => column.value),
    );

    const extraStatuses = [];

    for (const opening of openings) {
        const status = opening.status;

        if (
            status &&
            !knownStatuses.has(status) &&
            !extraStatuses.includes(status)
        ) {
            extraStatuses.push(status);
        }
    }

    return [
        ...baseColumns,
        ...extraStatuses.map((status) => ({
            value: status,
            label: status,
        })),
    ];
});

/* -------------------------------------------------------------------------- */
/* Helpers                                                                    */
/* -------------------------------------------------------------------------- */

function openingsForStatus(status) {
    return (jobOpenings.data || []).filter(
        (opening) => opening.status === status,
    );
}

function formatDate(value) {
    if (!value) {
        return "";
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return value;
    }

    return date.toLocaleDateString(undefined, {
        day: "numeric",
        month: "short",
        year: "numeric",
    });
}

function applicantLabel(count) {
    return count === 1
        ? __("applicant")
        : __("applicants");
}

/* -------------------------------------------------------------------------- */
/* Navigation                                                                 */
/* -------------------------------------------------------------------------- */

function openJobOpening(opening) {
    if (!opening?.name) {
        return;
    }

    router.push(
        detailRoute(
            "Job Opening",
            opening.name,
        ),
    );
}

/* -------------------------------------------------------------------------- */
/* Refresh                                                                    */
/* -------------------------------------------------------------------------- */

function refresh() {
    jobOpenings.reload();
}
</script>

<template>
    <div class="space-y-4">
        <!-- ================================================================= -->
        <!-- Header                                                            -->
        <!-- ================================================================= -->

        <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
                <h2 class="text-base font-semibold text-ink-gray-9">
                    {{ __("Job openings") }}
                </h2>

                <p class="mt-1 text-sm text-ink-gray-5">
                    {{
                        __(
                            "Manage and follow your open positions.",
                        )
                    }}
                </p>
            </div>

            <Button
                variant="subtle"
                :loading="jobOpenings.loading"
                @click="refresh"
            >
                {{ __("Refresh") }}
            </Button>
        </div>

        <!-- ================================================================= -->
        <!-- Loading                                                           -->
        <!-- ================================================================= -->

        <div
            v-if="
                jobOpenings.loading &&
                !jobOpenings.data
            "
            class="rounded-xl border border-outline-gray-2 bg-white p-10 text-center"
        >
            <BriefcaseBusiness
                class="mx-auto h-8 w-8 text-ink-gray-4"
            />

            <p class="mt-3 text-sm text-ink-gray-5">
                {{ __("Loading job openings…") }}
            </p>
        </div>

        <!-- ================================================================= -->
        <!-- Error                                                             -->
        <!-- ================================================================= -->

        <div
            v-else-if="jobOpenings.error"
            class="rounded-xl border border-red-200 bg-red-50 p-5"
        >
            <p class="text-sm font-medium text-red-700">
                {{
                    __(
                        "Unable to load job openings.",
                    )
                }}
            </p>

            <p class="mt-1 text-xs text-red-600">
                {{
                    jobOpenings.error?.message ||
                    jobOpenings.error
                }}
            </p>

            <Button
                class="mt-3"
                variant="subtle"
                @click="refresh"
            >
                {{ __("Retry") }}
            </Button>
        </div>

        <!-- ================================================================= -->
        <!-- Kanban                                                            -->
        <!-- ================================================================= -->

        <div
            v-else
            class="w-full overflow-x-auto pb-3"
        >
            <div class="flex min-w-max items-start gap-4">
                <!-- ========================================================= -->
                <!-- Column                                                      -->
                <!-- ========================================================= -->

                <div
                    v-for="column in columns"
                    :key="column.value"
                    class="flex h-[calc(100vh-280px)] w-80 shrink-0 flex-col rounded-xl border border-outline-gray-2 bg-surface-gray-1 p-3"
                >
                    <!-- Column header -->

                    <div
                        class="mb-3 shrink-0 border-b border-outline-gray-2 px-1 pb-3"
                    >
                        <div
                            class="flex items-center justify-between gap-2"
                        >
                            <h3
                                class="text-sm font-semibold text-ink-gray-8"
                            >
                                {{ column.label }}
                            </h3>

                            <span
                                class="flex h-5 min-w-5 items-center justify-center rounded-full bg-surface-gray-3 px-1.5 text-xs font-medium text-ink-gray-6"
                            >
                                {{
                                    openingsForStatus(
                                        column.value,
                                    ).length
                                }}
                            </span>
                        </div>
                    </div>

                    <!-- ===================================================== -->
                    <!-- Cards                                                   -->
                    <!-- ===================================================== -->

                    <div
                        v-if="
                            openingsForStatus(
                                column.value,
                            ).length
                        "
                        class="min-h-0 flex-1 space-y-2 overflow-y-auto pr-1"
                    >
                        <button
                            v-for="opening in openingsForStatus(
                                column.value,
                            )"
                            :key="opening.name"
                            type="button"
                            class="group w-full rounded-xl border border-outline-gray-2 bg-white p-4 text-left shadow-sm transition hover:border-outline-gray-3 hover:shadow-md"
                            @click="
                                openJobOpening(
                                    opening,
                                )
                            "
                        >
                            <!-- Card header -->

                            <div
                                class="flex items-start justify-between gap-3"
                            >
                                <div class="min-w-0">
                                    <p
                                        class="truncate text-sm font-semibold text-ink-gray-9"
                                    >
                                        {{
                                            opening.job_title ||
                                            opening.name
                                        }}
                                    </p>

                                    <p
                                        class="mt-1 truncate text-xs text-ink-gray-5"
                                    >
                                        {{ opening.name }}
                                    </p>
                                </div>

                                <BriefcaseBusiness
                                    class="h-4 w-4 shrink-0 text-ink-gray-4"
                                />
                            </div>

                            <!-- Card information -->

                            <div class="mt-4 space-y-2">
                                <div
                                    v-if="
                                        opening.department
                                    "
                                    class="flex items-center gap-2 text-xs text-ink-gray-6"
                                >
                                    <BriefcaseBusiness
                                        class="h-3.5 w-3.5 shrink-0"
                                    />

                                    <span class="truncate">
                                        {{
                                            opening.department
                                        }}
                                    </span>
                                </div>

                                <div
                                    v-if="
                                        opening.location
                                    "
                                    class="flex items-center gap-2 text-xs text-ink-gray-6"
                                >
                                    <MapPin
                                        class="h-3.5 w-3.5 shrink-0"
                                    />

                                    <span class="truncate">
                                        {{
                                            opening.location
                                        }}
                                    </span>
                                </div>

                                <div
                                    v-if="
                                        opening.posted_on
                                    "
                                    class="flex items-center gap-2 text-xs text-ink-gray-6"
                                >
                                    <CalendarDays
                                        class="h-3.5 w-3.5 shrink-0"
                                    />

                                    <span>
                                        {{
                                            formatDate(
                                                opening.posted_on,
                                            )
                                        }}
                                    </span>
                                </div>
                            </div>

                            <!-- Card footer -->

                            <div
                                class="mt-4 flex items-center justify-between border-t border-outline-gray-1 pt-3"
                            >
                                <div
                                    class="flex items-center gap-1.5 text-xs text-ink-gray-6"
                                >
                                    <Users
                                        class="h-3.5 w-3.5"
                                    />

                                    <span>
                                        {{
                                            opening.applicants_count ||
                                            0
                                        }}
                                    </span>

                                    <span>
                                        {{
                                            applicantLabel(
                                                opening.applicants_count ||
                                                0,
                                            )
                                        }}
                                    </span>
                                </div>

                                <span
                                    class="text-xs font-medium text-ink-gray-5 transition-colors group-hover:text-ink-gray-8"
                                >
                                    {{ __("Open") }}
                                </span>
                            </div>
                        </button>
                    </div>

                    <!-- ===================================================== -->
                    <!-- Empty column                                            -->
                    <!-- ===================================================== -->

                    <div
                        v-else
                        class="flex min-h-24 flex-1 items-center justify-center rounded-lg border border-dashed border-outline-gray-3 bg-white/50 px-4 py-8 text-center"
                    >
                        <div>
                            <BriefcaseBusiness
                                class="mx-auto h-6 w-6 text-ink-gray-4"
                            />

                            <p
                                class="mt-2 text-xs text-ink-gray-5"
                            >
                                {{
                                    __(
                                        "No job openings",
                                    )
                                }}
                            </p>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
</template>

