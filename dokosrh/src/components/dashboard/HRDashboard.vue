<script setup>
import { watch } from "vue";

import {
    Badge,
    createResource,
} from "frappe-ui";

import { useRouter } from "vue-router";
import AppCard from "@/components/AppCard.vue";
import { recordRoute } from "@/utils/recordRoute";

const router = useRouter();

function openOnboarding(name) {
    router.push({ name: "OnboardingDetail", params: { name } });
}

/*
|--------------------------------------------------------------------------
| Recruitment
|--------------------------------------------------------------------------
*/

const applicants = createResource({
    url: "frappe.client.get_list",

    params: {
        doctype: "Job Applicant",

        fields: [
            "name",
            "applicant_name",
            "status",
        ],

        filters: {
            status: [
                "not in",
                [
                    "Rejected",
                    "Withdrawn",
                    "Accepted",
                ],
            ],
        },

        limit_page_length: 0,
    },

    auto: true,
});

/*
|--------------------------------------------------------------------------
| Onboarding
|--------------------------------------------------------------------------
*/

const onboardings = createResource({
    url: "frappe.client.get_list",

    params: {
        doctype: "Employee Onboarding",

        fields: [
            "name",
            "employee_name",
            "boarding_status",
            "project",
        ],

        filters: {
            docstatus: [
                "!=",
                2,
            ],
        },

        limit_page_length: 0,
    },

    auto: true,
});

/*
|--------------------------------------------------------------------------
| Onboarding projects
|--------------------------------------------------------------------------
*/

const onboardingProjects = createResource({
    url: "frappe.client.get_list",

    params: {
        doctype: "Employee Onboarding",

        fields: [
            "project",
        ],

        filters: {
            docstatus: [
                "!=",
                2,
            ],
        },

        limit_page_length: 0,
    },

    auto: true,
});

/*
|--------------------------------------------------------------------------
| HR tasks
|--------------------------------------------------------------------------
*/

const onboardingTasks = createResource({
    url: "frappe.client.get_list",

    params: {
        doctype: "Task",

        fields: [
            "name",
            "subject",
            "status",
            "project",
        ],

        limit_page_length: 20,
    },

    auto: false,
});

watch(
    () => onboardingProjects.data,
    (projects) => {
        if (!projects?.length) {
            return;
        }

        const projectNames = projects
            .map((project) => project.project)
            .filter(Boolean);

        onboardingTasks.update({
            params: {
                doctype: "Task",

                fields: [
                    "name",
                    "subject",
                    "status",
                    "project",
                ],

                filters: {
                    project: [
                        "in",
                        projectNames,
                    ],

                    status: [
                        "not in",
                        [
                            "Completed",
                            "Cancelled",
                        ],
                    ],
                },

                limit_page_length: 20,
            },
        });

        onboardingTasks.reload();
    },
    {
        immediate: true,
    },
);
</script>

<template>
    <div class="space-y-6">
        <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <!-- Job applications -->

            <AppCard class="!bg-[var(--surface-white)]">
                <div class="p-5">
                    <h3 class="font-semibold">
                        {{ __("Latest job applications") }}
                    </h3>

                    <div class="mt-4 space-y-3">
                        <div
                            v-for="applicant in applicants.data?.slice(0, 5)"
                            :key="applicant.name"
                            class="flex cursor-pointer items-center justify-between rounded-lg p-2 -mx-2 transition-colors hover:bg-surface-gray-2"
                            @click="
                                router.push(
                                    `/recruitment/applicants/${applicant.name}`,
                                )
                            "
                        >
                            <span>
                                {{ applicant.applicant_name }}
                            </span>

                            <Badge>
                                {{ applicant.status }}
                            </Badge>
                        </div>
                    </div>
                </div>
            </AppCard>

            <!-- Onboarding -->

            <AppCard class="!bg-[var(--surface-white)]">
                <div class="p-5">
                    <h3 class="font-semibold">
                        {{ __("Active onboardings") }}
                    </h3>

                    <div class="mt-4 space-y-3">
                        <div
                            v-for="onboarding in onboardings.data
                                ?.filter(
                                    (item) =>
                                        item.boarding_status !== 'Completed',
                                )
                                .slice(0, 5)"
                            :key="onboarding.name"
                            class="flex cursor-pointer items-center justify-between rounded-lg p-2 -mx-2 transition-colors hover:bg-surface-gray-2"
                            @click="openOnboarding(onboarding.name)"
                        >
                            <span>
                                {{ onboarding.employee_name }}
                            </span>

                            <Badge>
                                {{ onboarding.boarding_status }}
                            </Badge>
                        </div>
                    </div>
                </div>
            </AppCard>

            <!-- HR actions -->

            <AppCard class="!bg-[var(--surface-white)]">
                <div class="p-5">
                    <h3 class="font-semibold">
                        {{ __("Priority HR actions") }}
                    </h3>

                    <div class="mt-4 space-y-4">
                        <div
                            v-for="task in onboardingTasks.data?.slice(0, 5)"
                            :key="task.name"
                            class="cursor-pointer rounded-lg p-2 -mx-2 transition-colors hover:bg-surface-gray-2"
                            @click="router.push(recordRoute('Task', task.name))"
                        >
                            <div class="flex justify-between gap-2">
                                <span class="text-sm font-medium">
                                    {{ task.subject }}
                                </span>

                                <Badge>
                                    {{ task.status }}
                                </Badge>
                            </div>

                            <p class="text-xs text-ink-gray-5">
                                {{ task.project }}
                            </p>
                        </div>
                    </div>
                </div>
            </AppCard>
        </div>
    </div>
</template>
