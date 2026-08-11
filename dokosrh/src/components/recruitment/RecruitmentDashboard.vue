<script setup>
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { Plus } from "lucide-vue-next";

import CandidatePipeline from "@/components/recruitment/CandidatePipeline.vue";
import JobOpeningsBoard from "@/components/recruitment/JobOpeningsBoard.vue";
import OnboardingBoard from "@/components/recruitment/OnboardingBoard.vue";
import JobOpeningDialog from "@/components/recruitment/JobOpeningDialog.vue";

const props = defineProps({
    dashboard: {
        type: Object,
        required: true,
    },
});

const router = useRouter();

const activeTab = ref("candidates");
const showJobOpeningDialog = ref(false);

/* -------------------------------------------------------------------------- */
/* Tabs                                                                       */
/* -------------------------------------------------------------------------- */

const tabs = computed(() => [
    {
        value: "candidates",
        label: __("Candidates"),
    },
    {
        value: "openings",
        label: __("Job openings"),
    },
    {
        value: "onboarding",
        label: __("Onboarding"),
    },
]);

/* -------------------------------------------------------------------------- */
/* Quick actions                                                              */
/* -------------------------------------------------------------------------- */

function runAction(action) {
    if (
        action.doctype === "Job Opening" ||
        action.tab === "openings"
    ) {
        activeTab.value = "openings";
        showJobOpeningDialog.value = true;
        return;
    }

    if (action.tab === "onboarding") {
        activeTab.value = "onboarding";
        return;
    }

    if (
        action.tab === "candidates" ||
        action.tab === "applicants"
    ) {
        activeTab.value = "candidates";
        return;
    }

    if (action.tab) {
        router.push({
            name: "Recruitment",
            params: {
                tab: action.tab,
            },
        });
    }
}

function onOpeningSubmitted() {
    showJobOpeningDialog.value = false;
    activeTab.value = "openings";
}
</script>

<template>
    <div
        class="space-y-5"
        data-area="recruitment"
    >
        <!-- ================================================================= -->
        <!-- Header                                                            -->
        <!-- ================================================================= -->

        <div
            class="flex flex-wrap items-center justify-between gap-3"
        >
            <div>
                <h1
                    class="text-xl font-semibold text-ink-gray-9"
                >
                    {{ dashboard.title }}
                </h1>

                <p
                    class="mt-1 text-sm text-ink-gray-5"
                >
                    {{
                        __("Manage recruitment, candidates and onboarding")
                    }}
                </p>
            </div>

            <div
                v-if="dashboard.quickActions?.length"
                class="flex flex-wrap gap-2"
            >
                <Button
                    v-for="action in dashboard.quickActions"
                    :key="action.label"
                    variant="solid"
                    @click="runAction(action)"
                >
                    <template #prefix>
                        <Plus class="h-4 w-4" />
                    </template>

                    {{ action.label }}
                </Button>
            </div>
        </div>

        <!-- ================================================================= -->
        <!-- Tabs                                                               -->
        <!-- ================================================================= -->

        <div
            class="border-b border-outline-gray-2"
        >
            <nav
                class="flex gap-6 overflow-x-auto"
            >
                <button
                    v-for="tab in tabs"
                    :key="tab.value"
                    type="button"
                    class="relative shrink-0 px-1 pb-3 text-sm font-medium transition-colors"
                    :class="
                        activeTab === tab.value
                            ? 'text-ink-gray-9'
                            : 'text-ink-gray-5 hover:text-ink-gray-8'
                    "
                    @click="activeTab = tab.value"
                >
                    {{ tab.label }}

                    <span
                        v-if="activeTab === tab.value"
                        class="absolute inset-x-0 bottom-0 h-0.5 rounded-full bg-ink-gray-9"
                    />
                </button>
            </nav>
        </div>

        <!-- ================================================================= -->
        <!-- Candidates                                                         -->
        <!-- ================================================================= -->

        <CandidatePipeline
            v-if="activeTab === 'candidates'"
            :dashboard="dashboard"
        />

        <!-- ================================================================= -->
        <!-- Job openings                                                       -->
        <!-- ================================================================= -->

        <JobOpeningsBoard
            v-else-if="activeTab === 'openings'"
            :dashboard="dashboard"
        />

        <!-- ================================================================= -->
        <!-- Onboarding                                                         -->
        <!-- ================================================================= -->

        <OnboardingBoard
            v-else-if="activeTab === 'onboarding'"
            :dashboard="dashboard"
        />

        <!-- ================================================================= -->
        <!-- Job Opening dialog                                                 -->
        <!-- ================================================================= -->

        <JobOpeningDialog
            v-model="showJobOpeningDialog"
            @submitted="onOpeningSubmitted"
        />
    </div>
</template>
