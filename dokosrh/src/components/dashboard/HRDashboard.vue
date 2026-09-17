<script setup>

import { computed, watch, ref } from "vue";

import {
    Button,
    Card,
    Badge,
    createResource,
} from "frappe-ui";


import {
    Users,
    UserPlus,
    ClipboardList,
    AlertTriangle,
    RefreshCcw,
} from "lucide-vue-next";


import AppKpiCard from "@/components/cards/AppKpiCard.vue";
import AppKpiGrid from "@/components/cards/AppKpiGrid.vue";
import { useRouter } from "vue-router";

const router = useRouter();

/*
|--------------------------------------------------------------------------
| Employees
|--------------------------------------------------------------------------
*/

const employees = createResource({

    url: "frappe.client.get_list",

    params: {

        doctype: "Employee",

        fields: [
            "name",
            "employee_name",
            "status",
        ],

        filters: {
            status: "Active",
        },

        limit_page_length: 0,

    },

    auto: true,

});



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
| Projects onboarding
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
| Tasks RH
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


        if (!projects?.length)
            return;


        const projectNames =
            projects
                .map(p => p.project)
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
    }

);



/*
|--------------------------------------------------------------------------
| KPI
|--------------------------------------------------------------------------
*/


const kpis = computed(() => [

    {
        label: __("Active employees"),
        value: employees.data?.length || 0,
        icon: Users,
        route: "/people/employees",
    },


    {
        label: __("Open applications"),
        value: applicants.data?.length || 0,
        icon: UserPlus,
        route: "/recruitment",
    },


    {
        label: __("Active Onboardings"),
        value:
            onboardings.data
                ?.filter(o => o.boarding_status !== "Completed")
                .length || 0,
        icon: ClipboardList,
        route: "/onboarding",
    },


    {
        label: __("HR actions to process"),
        value: onboardingTasks.data?.length || 0,
        icon: ClipboardList,
        route: "/onboarding",
    },


    {
        label: __("Overdue actions"),
        value:
            onboardingTasks.data
                ?.filter(
                    task => task.status === "Overdue"
                )
                .length || 0,
        icon: AlertTriangle,
        route: "/tasks",
    },

]);

const refreshing = ref(false);

async function refresh() {
    refreshing.value = true;

    try {
        await Promise.all([
            employees.reload(),
            applicants.reload(),
            onboardings.reload(),
            onboardingProjects.reload(),
            onboardingTasks.reload(),
        ]);
    } finally {
        refreshing.value = false;
    }
}

</script>



<template>
        <div class="space-y-6">
          <AppKpiGrid cols="base-2 sm-3 lg-5">
            <AppKpiCard v-for="kpi in kpis" :key="kpi.label" :label="kpi.label" :value="kpi.value" :icon="kpi.icon" :route="kpi.route" />
          </AppKpiGrid>

          <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">


            <!-- CANDIDATS -->


            <Card>


                <div class="p-5">


                    <h3 class="font-semibold">

                        {{ __("Latest job applications") }}

                    </h3>



                    <div class="mt-4 space-y-3">


                        <div v-for="applicant in applicants.data?.slice(0, 5)" :key="applicant.name"
                            class="flex items-center justify-between p-2 -mx-2 rounded-lg cursor-pointer hover:bg-surface-gray-2 transition-colors"
                            @click="router.push(`/recruitment/applicants/${applicant.name}`)">
                            <span>
                                {{ applicant.applicant_name }}
                            </span>

                            <Badge>
                                {{ applicant.status }}
                            </Badge>
                        </div>


                    </div>


                </div>


            </Card>




            <!-- ONBOARDING -->


            <Card>


                <div class="p-5">


                    <h3 class="font-semibold">

                        {{ __("Active onboardings") }}

                    </h3>


                    <div class="mt-4 space-y-3">


                        <div v-for="onboarding in onboardings.data
                            ?.filter(o => o.boarding_status !== 'Completed')
                            .slice(0, 5)" :key="onboarding.name"
                            class="flex items-center justify-between p-2 -mx-2 rounded-lg cursor-pointer hover:bg-surface-gray-2 transition-colors"
                            @click="router.push(`/onboarding/${onboarding.name}`)">
                            <span>
                                {{ onboarding.employee_name }}
                            </span>

                            <Badge>
                                {{ onboarding.boarding_status }}
                            </Badge>
                        </div>


                    </div>


                </div>


            </Card>




            <!-- ACTIONS RH -->


            <Card>


                <div class="p-5">


                    <h3 class="font-semibold">

                        {{ __("Priority HR actions") }}

                    </h3>



                    <div class="mt-4 space-y-4">


                        <div v-for="task in onboardingTasks.data?.slice(0, 5)" :key="task.name"
                            class="p-2 -mx-2 rounded-lg cursor-pointer hover:bg-surface-gray-2 transition-colors"
                            @click="router.push(`/tasks/${task.name}`)">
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


            </Card>
        </div>
      </div>
</template>