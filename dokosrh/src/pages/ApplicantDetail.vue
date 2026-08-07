<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { createResource } from "frappe-ui";
import { Mail, Briefcase, CalendarClock, CheckCircle2, Circle } from "lucide-vue-next";

import StatusBadge from "@/components/StatusBadge.vue";


const route = useRoute();
const router = useRouter();



const applicant = createResource({
    url: "frappe.client.get",
    params: {
        doctype: "Job Applicant",
        name: route.params.name,
    },
    auto: true,
});



const interviews = createResource({
    url: "frappe.client.get_list",
    params: {
        doctype: "Interview",
        fields: [
            "name",
            "interview_type",
            "designation",
            "scheduled_on",
            "status",
        ],
        filters: {
            job_applicant: route.params.name,
        },
        order_by: "scheduled_on asc",
    },
    auto: true,
});



const offer = createResource({
    url: "frappe.client.get_list",
    params: {
        doctype: "Job Offer",
        fields: [
            "name",
            "status",
            "offer_date",
        ],
        filters: {
            job_applicant: route.params.name,
        },
        order_by: "offer_date desc",
        limit_page_length: 1,
    },
    auto: true,
});



const onboarding = createResource({
    url: "frappe.client.get_list",
    params: {
        doctype: "Employee Onboarding",
        fields: [
            "name",
            "employee",
            "employee_name",
            "boarding_status",
            "date_of_joining",
            "boarding_begins_on",
        ],
        filters: {
            job_applicant: route.params.name,
            docstatus: ["!=", 2],
        },
        limit_page_length: 1,
    },
    auto: true,
});



const latestOffer = computed(() => {
    return offer.data?.[0] || null;
});



/*
 * Full onboarding detail
 */
const onboardingDetail = createResource({
    url: "hrms.api.dokosrh.get_applicant_onboarding",
    params: {
        name: null,
    },
});



watch(
    () => onboarding.data,
    (data) => {

        const name = data?.[0]?.name;


        if (!name) {
            return;
        }


        onboardingDetail.update({
            params: {
                name,
            },
        });


        onboardingDetail.reload();

    },
    {
        immediate: true,
    },
);



const currentOnboarding = computed(() => {

    return onboardingDetail.data || null;

});



const onboardingTasks = computed(() => {

    return onboardingDetail.data?.activities || [];

});



const completedTasks = computed(() => {

    return onboardingTasks.value.filter(
        (task) => task.status === "Completed",
    ).length;

});



const totalTasks = computed(() => {

    return onboardingTasks.value.length;

});



const onboardingProgress = computed(() => {

    if (!totalTasks.value) {
        return 0;
    }


    return Math.round(
        (completedTasks.value / totalTasks.value) * 100,
    );

});



const nextInterview = computed(() => {

    const now = new Date();


    return (
        interviews.data?.find(
            (i) =>
                i.scheduled_on &&
                new Date(i.scheduled_on) >= now &&
                i.status !== "Cleared",
        ) || null
    );

});



function initials(name) {

    if (!name) {
        return "?";
    }


    return name
        .split(" ")
        .map((part) => part[0])
        .slice(0, 2)
        .join("")
        .toUpperCase();

}



function formatWhen(value) {

    if (!value) {
        return "";
    }


    return new Date(value).toLocaleString(undefined, {
        day: "numeric",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
    });

}



function openOnboarding() {

    if (!currentOnboarding.value) {
        return;
    }


    router.push({
        name: "OnboardingDetail",
        params: {
            name: currentOnboarding.value.name,
        },
    });

}



function backToRecruitment() {

    router.push({
        name: "Recruitment",
        params: {
            tab: "applicants",
        },
    });

}



watch(
    () => onboardingDetail.data,
    (data) => {

        console.log(
            "ONBOARDING DETAIL JSON",
            JSON.stringify(data, null, 2),
        );


        console.log(
            "RAW ONBOARDING",
            data,
        );

    },
);

</script>

<template>
    <BPage>
        <BHeader :title="__('Applicant')">
            <template #actions>
                <Button variant="subtle" @click="backToRecruitment">
                    {{ __("Back to Applicants") }}
                </Button>
            </template>
        </BHeader>


        <div v-if="applicant.loading && !applicant.data" class="py-12 text-center text-ink-gray-5">
            {{ __("Loading…") }}
        </div>


        <div v-else-if="applicant.data" data-area="recruitment" class="space-y-4 p-4">


            <!-- Candidate header -->
            <div class="rounded-xl border border-outline-gray-2 bg-white p-5">

                <div class="flex flex-wrap items-start justify-between gap-4">

                    <div class="flex items-center gap-4">

                        <div
                            class="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-surface-gray-2 text-lg font-semibold text-ink-gray-8">
                            {{ initials(applicant.data.applicant_name) }}
                        </div>


                        <div>

                            <h1 class="text-xl font-semibold text-ink-gray-9">
                                {{ applicant.data.applicant_name }}
                            </h1>


                            <p class="mt-1 flex items-center gap-1 text-sm text-ink-gray-5">
                                <Mail class="h-3.5 w-3.5" />
                                {{ applicant.data.email_id }}
                            </p>


                            <p class="mt-1 flex items-center gap-1 text-sm text-ink-gray-5">
                                <Briefcase class="h-3.5 w-3.5" />
                                {{ applicant.data.job_title }}
                            </p>

                        </div>

                    </div>


                    <StatusBadge :status="applicant.data.status" />

                </div>



                <!-- Next interview -->
                <div v-if="nextInterview && !currentOnboarding"
                    class="mt-4 flex items-center gap-3 rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-3">

                    <CalendarClock class="h-5 w-5" />

                    <div class="text-sm">

                        <span class="font-medium text-ink-gray-9">
                            {{ __("Next up") }}:
                        </span>

                        {{ nextInterview.interview_type }}

                        —

                        {{ formatWhen(nextInterview.scheduled_on) }}

                    </div>

                </div>



                <!-- Offer -->
                <div v-if="latestOffer" class="mt-3 flex items-center gap-2 text-sm text-ink-gray-6">

                    {{ __("Offer") }}

                    <StatusBadge :status="latestOffer.status" />

                    <span>
                        {{ formatWhen(latestOffer.offer_date) }}
                    </span>

                </div>




                <!-- ONBOARDING -->
                <div v-if="currentOnboarding" class="mt-5 rounded-lg border border-outline-gray-2 bg-white p-4">

                    <div class="flex items-center justify-between">

                        <h2 class="text-sm font-semibold uppercase tracking-wide text-ink-gray-6">
                            {{ __("Onboarding") }}
                        </h2>


                        <StatusBadge :status="currentOnboarding.boarding_status" />

                    </div>



                    <div class="mt-3 space-y-1 text-sm text-ink-gray-7">

                        <p>
                            {{ __("Employee") }}:

                            <strong>
                                {{ currentOnboarding.employee_name }}
                            </strong>
                        </p>


                        <p v-if="currentOnboarding.date_of_joining">

                            {{ __("Joining date") }}:

                            {{ currentOnboarding.date_of_joining }}

                        </p>

                    </div>




                    <!-- Progress -->
                    <div v-if="totalTasks" class="mt-4">

                        <div class="mb-2 flex justify-between text-sm">

                            <span>
                                {{ __("Progress") }}
                            </span>


                            <span>
                                {{ completedTasks }} / {{ totalTasks }}
                            </span>

                        </div>


                        <div class="h-2 overflow-hidden rounded bg-gray-200">

                            <div class="h-full rounded bg-green-500 transition-all" :style="{
                                width: `${onboardingProgress}%`,
                            }" />

                        </div>

                    </div>




                    <!-- Tasks -->
                    <div v-if="onboardingTasks.length" class="mt-5 space-y-2">

                        <h3 class="text-xs font-semibold uppercase tracking-wide text-ink-gray-6">
                            {{ __("Tasks") }}
                        </h3>



                        <div v-for="task in onboardingTasks" :key="task.task"
                            class="flex items-start gap-3 rounded-lg border border-outline-gray-2 p-3">

                            <CheckCircle2 v-if="task.status === 'Completed'" class="mt-0.5 h-5 w-5 text-green-600" />

                            <Circle v-else class="mt-0.5 h-5 w-5 text-gray-400" />

                            <div>

                                <p class="text-sm font-medium text-ink-gray-9">
                                    {{ task.name }}
                                </p>

                                <p class="text-xs text-ink-gray-5">
                                    {{ task.status || __("Pending") }}
                                </p>

                            </div>

                        </div>

<Button
    variant="solid"
    @click="openOnboarding"
>
    {{ __("Open onboarding") }}
</Button>


                    </div>

                </div>
            </div>






            <!-- Interview timeline -->
            <div class="rounded-xl border border-outline-gray-2 bg-white p-5">

                <h2 class="mb-4 text-sm font-semibold uppercase tracking-wide text-ink-gray-6">
                    {{ __("Interview timeline") }}
                </h2>



                <div v-if="interviews.loading" class="py-6 text-center text-sm text-ink-gray-5">
                    {{ __("Loading…") }}
                </div>



                <ol v-else-if="interviews.data?.length" class="space-y-5">

                    <li v-for="interview in interviews.data" :key="interview.name"
                        class="flex items-center justify-between gap-4">


                        <div>

                            <p class="font-medium text-ink-gray-9">
                                {{ interview.interview_type }}
                            </p>


                            <p class="text-xs text-ink-gray-5">
                                {{ interview.designation }}
                            </p>

                        </div>



                        <div class="flex items-center gap-2">

                            <span class="text-xs text-ink-gray-5">
                                {{ formatWhen(interview.scheduled_on) }}
                            </span>


                            <StatusBadge :status="interview.status" />

                        </div>


                    </li>

                </ol>



                <p v-else class="py-6 text-center text-sm text-ink-gray-5">
                    {{ __("No interviews scheduled yet.") }}
                </p>


            </div>


        </div>

    </BPage>
</template>