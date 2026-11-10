//#dokosrh/src/components/recruitment/OnboardingBoard.vue
<script setup>
import { computed } from "vue";
import { useRouter } from "vue-router";
import { createResource } from "frappe-ui";
import { UserRound, ArrowRight } from "lucide-vue-next";

const props = defineProps({
    dashboard: {
        type: Object,
        required: true,
    },
});

const router = useRouter();

const onboardings = createResource({
    url: "frappe.client.get_list",
    params: {
        doctype: "Employee Onboarding",
        fields: [
            "name",
            "employee",
            "employee_name",
            "designation",
            "department",
            "boarding_status",
        ],
        filters: {
            boarding_status: ["in", ["Pending", "In Process"]],
        },
        order_by: "modified desc",
        limit_page_length: 100,
    },
    auto: true,
});

const pending = computed(() =>
    (onboardings.data || []).filter(
        (item) => item.boarding_status === "Pending",
    ),
);

const inProgress = computed(() =>
    (onboardings.data || []).filter(
        (item) => item.boarding_status === "In Process",
    ),
);

function openOnboarding(item) {
    if (!item?.name) return;

    router.push({
        name: "OnboardingDetail",
        params: {
            name: item.name,
        },
    });
}
</script>

<template>
    <div class="space-y-4">
        <div class="flex items-center justify-between">
            <div>
                <h2 class="text-lg font-semibold text-ink-gray-9">
                    {{ __("Onboarding") }}
                </h2>

                <p class="mt-1 text-sm text-ink-gray-5">
                    {{ __("Follow employee onboarding currently in progress.") }}
                </p>
            </div>

            <Button variant="subtle" :loading="onboardings.loading" @click="onboarding.reload()">
                {{ __("Refresh") }}
            </Button>
        </div>

        <div v-if="onboardings.loading && !onboardings.data"
            class="rounded-xl border border-outline-gray-2 bg-[var(--surface-white)] p-8 text-center text-sm text-ink-gray-5">
            {{ __("Loading…") }}
        </div>

        <div v-else-if="onboardings.error" class="rounded-xl border border-red-200 bg-red-50 p-5">
            <p class="text-sm font-medium text-red-700">
                {{ __("Unable to load onboarding.") }}
            </p>

            <p class="mt-1 text-xs text-ink-red-7">
                {{ onboardings.error?.message || onboardings.error }}
            </p>
        </div>

        <div v-else class="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <!-- Pending -->
            <div class="flex min-h-[300px] flex-col rounded-xl border border-outline-gray-2 bg-surface-gray-1 p-3">
                <div class="mb-3 flex items-center justify-between border-b border-outline-gray-2 px-1 pb-3">
                    <h3 class="text-sm font-semibold text-ink-gray-8">
                        {{ __("En attente") }}
                    </h3>

                    <span
                        class="flex h-5 min-w-5 items-center justify-center rounded-full bg-surface-gray-3 px-1.5 text-xs font-medium text-ink-gray-6">
                        {{ pending.length }}
                    </span>
                </div>

                <div class="space-y-2">
                    <button v-for="item in pending" :key="item.name" type="button"
                        class="group w-full rounded-xl border border-outline-gray-2 bg-[var(--surface-white)] p-4 text-left shadow-sm transition hover:border-outline-gray-3 hover:shadow-md"
                        @click="openOnboarding(item)">
                        <div class="flex items-start justify-between gap-3">
                            <div class="flex min-w-0 items-start gap-3">
                                <UserRound class="mt-0.5 h-4 w-4 shrink-0 text-ink-gray-4" />

                                <div class="min-w-0">
                                    <p class="truncate text-sm font-semibold text-ink-gray-9">
                                        {{ item.employee_name || item.employee || item.name }}
                                    </p>

                                    <p v-if="item.designation" class="mt-1 truncate text-xs text-ink-gray-5">
                                        {{ item.designation }}
                                    </p>

                                    <p v-if="item.department" class="mt-1 truncate text-xs text-ink-gray-5">
                                        {{ item.department }}
                                    </p>
                                </div>
                            </div>

                            <ArrowRight
                                class="h-4 w-4 shrink-0 text-ink-gray-4 transition group-hover:text-ink-gray-7" />
                        </div>
                    </button>

                    <div v-if="!pending.length"
                        class="flex min-h-32 items-center justify-center rounded-lg border border-dashed border-outline-gray-3 bg-white/50 px-4 text-center">
                        <p class="text-xs text-ink-gray-5">
                            {{ __("No onboarding pending.") }}
                        </p>
                    </div>
                </div>
            </div>

            <!-- In Progress -->
            <div class="flex min-h-[300px] flex-col rounded-xl border border-outline-gray-2 bg-surface-gray-1 p-3">
                <div class="mb-3 flex items-center justify-between border-b border-outline-gray-2 px-1 pb-3">
                    <h3 class="text-sm font-semibold text-ink-gray-8">
                        {{ __("En cours") }}
                    </h3>

                    <span
                        class="flex h-5 min-w-5 items-center justify-center rounded-full bg-surface-gray-3 px-1.5 text-xs font-medium text-ink-gray-6">
                        {{ inProgress.length }}
                    </span>
                </div>

                <div class="space-y-2">
                    <button v-for="item in inProgress" :key="item.name" type="button"
                        class="group w-full rounded-xl border border-outline-gray-2 bg-[var(--surface-white)] p-4 text-left shadow-sm transition hover:border-outline-gray-3 hover:shadow-md"
                        @click="openOnboarding(item)">
                        <div class="flex items-start justify-between gap-3">
                            <div class="flex min-w-0 items-start gap-3">
                                <UserRound class="mt-0.5 h-4 w-4 shrink-0 text-ink-gray-4" />

                                <div class="min-w-0">
                                    <p class="truncate text-sm font-semibold text-ink-gray-9">
                                        {{ item.employee_name || item.employee || item.name }}
                                    </p>

                                    <p v-if="item.designation" class="mt-1 truncate text-xs text-ink-gray-5">
                                        {{ item.designation }}
                                    </p>

                                    <p v-if="item.department" class="mt-1 truncate text-xs text-ink-gray-5">
                                        {{ item.department }}
                                    </p>
                                </div>
                            </div>

                            <ArrowRight
                                class="h-4 w-4 shrink-0 text-ink-gray-4 transition group-hover:text-ink-gray-7" />
                        </div>
                    </button>

                    <div v-if="!inProgress.length"
                        class="flex min-h-32 items-center justify-center rounded-lg border border-dashed border-outline-gray-3 bg-white/50 px-4 text-center">
                        <p class="text-xs text-ink-gray-5">
                            {{ __("No onboarding in progress.") }}
                        </p>
                    </div>
                </div>
            </div>
        </div>
    </div>
</template>