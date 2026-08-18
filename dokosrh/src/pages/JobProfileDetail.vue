<script setup>
import { createResource } from "frappe-ui";
import { useRoute, useRouter } from "vue-router";
import { ArrowLeft, Check, Pencil } from "lucide-vue-next";

const route = useRoute();
const router = useRouter();

const jobProfile = createResource({
    url: "frappe.client.get",
    params: {
        doctype: "Job Profile",
        name: route.params.name,
    },
    auto: true,
});

function goBack() {
    router.push({
        name: "Skills",
        params: {
            tab: "job-profiles",
        },
    });
}
</script>

<template>
    <BPage>
        <div class="space-y-6">
            <!-- Back -->
            <Button variant="ghost" size="sm" @click="goBack">
                <template #prefix>
                    <ArrowLeft class="h-4 w-4" />
                </template>

                {{ __("Job Profiles") }}
            </Button>

            <!-- Loading -->
            <div v-if="jobProfile.loading" class="py-12 text-center text-ink-gray-5">
                {{ __("Loading...") }}
            </div>

            <!-- Error -->
            <div v-else-if="jobProfile.error" class="py-12 text-center text-red-500">
                {{ __("Unable to load job profile.") }}
            </div>

            <!-- Content -->
            <template v-else-if="jobProfile.data">
                <!-- Header -->
                <div>
                    <h1 class="text-2xl font-semibold text-ink-gray-9">
                        {{ jobProfile.data.job_title }}
                    </h1>

                    <p class="mt-1 text-sm text-ink-gray-5">
                        {{ jobProfile.data.designation }}

                        <span v-if="jobProfile.data.department">
                            · {{ jobProfile.data.department }}
                        </span>
                    </p>
                </div>

                <!-- Main content -->
                <div class="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
                    <!-- Main -->
                    <div class="space-y-6">
                        <!-- Mission -->
                        <section class="rounded-xl border border-outline-gray-2 bg-surface-white p-5">
                            <h2 class="text-base font-semibold text-ink-gray-9">
                                {{ __("Mission") }}
                            </h2>

                            <div v-if="jobProfile.data.mission" class="prose prose-sm mt-4 max-w-none text-ink-gray-7"
                                v-html="jobProfile.data.mission" />

                            <p v-else class="mt-4 text-sm text-ink-gray-5">
                                {{ __("No mission defined.") }}
                            </p>
                        </section>

                        <!-- Required skills -->
                        <section class="rounded-xl border border-outline-gray-2 bg-surface-white p-5">
                            <div class="flex items-center justify-between">
                                <h2 class="text-base font-semibold text-ink-gray-9">
                                    {{ __("Required skills") }}
                                </h2>

                                <span class="text-sm text-ink-gray-5">
                                    {{ jobProfile.data.required_skills?.length || 0 }}
                                </span>
                            </div>

                            <div v-if="jobProfile.data.required_skills?.length"
                                class="mt-4 divide-y divide-outline-gray-2">
                                <div v-for="skill in jobProfile.data.required_skills" :key="skill.name"
                                    class="flex items-center justify-between py-3">
                                    <div>
                                        <div class="font-medium text-ink-gray-8">
                                            {{ skill.skill }}
                                        </div>

                                        <div v-if="skill.is_essential" class="mt-1 text-xs text-ink-gray-5">
                                            {{ __("Essential") }}
                                        </div>
                                    </div>

                                    <div class="text-sm text-ink-gray-6">
                                        {{ skill.required_proficiency }}/5
                                    </div>
                                </div>
                            </div>

                            <p v-else class="mt-4 text-sm text-ink-gray-5">
                                {{ __("No required skills defined.") }}
                            </p>
                        </section>
                    </div>

                    <!-- Sidebar -->
                    <aside class="h-fit rounded-xl border border-outline-gray-2 bg-surface-white p-5">
                        <div class="flex items-center justify-between">
                            <h2 class="text-base font-semibold text-ink-gray-9">
                                {{ __("Job profile") }}
                            </h2>

                            <Button variant="ghost" size="sm">
                                <template #prefix>
                                    <Pencil class="h-4 w-4" />
                                </template>

                                {{ __("Edit") }}
                            </Button>
                        </div>

                        <div class="mt-5 space-y-5">
                            <div>
                                <div class="text-xs font-medium text-ink-gray-5">
                                    {{ __("Designation") }}
                                </div>
                                <div class="mt-1 text-sm text-ink-gray-8">
                                    {{ jobProfile.data.designation || "—" }}
                                </div>
                            </div>

                            <div>
                                <div class="text-xs font-medium text-ink-gray-5">
                                    {{ __("Job family") }}
                                </div>
                                <div class="mt-1 text-sm text-ink-gray-8">
                                    {{ jobProfile.data.job_family || "—" }}
                                </div>
                            </div>

                            <div>
                                <div class="text-xs font-medium text-ink-gray-5">
                                    {{ __("Department") }}
                                </div>
                                <div class="mt-1 text-sm text-ink-gray-8">
                                    {{ jobProfile.data.department || "—" }}
                                </div>
                            </div>

                            <div>
                                <div class="text-xs font-medium text-ink-gray-5">
                                    {{ __("Employee grade") }}
                                </div>
                                <div class="mt-1 text-sm text-ink-gray-8">
                                    {{ jobProfile.data.employee_grade || "—" }}
                                </div>
                            </div>

                            <div class="border-t border-outline-gray-2 pt-4">
                                <div class="flex items-center justify-between">
                                    <span class="text-sm text-ink-gray-7">
                                        {{ __("Key position") }}
                                    </span>

                                    <Check v-if="jobProfile.data.is_key_position" class="h-4 w-4 text-ink-green-6" />

                                    <span v-else class="text-sm text-ink-gray-5">
                                        —
                                    </span>
                                </div>

                                <div class="mt-3 flex items-center justify-between">
                                    <span class="text-sm text-ink-gray-7">
                                        {{ __("Active") }}
                                    </span>

                                    <Check v-if="jobProfile.data.is_active" class="h-4 w-4 text-ink-green-6" />

                                    <span v-else class="text-sm text-ink-gray-5">
                                        —
                                    </span>
                                </div>
                            </div>
                        </div>
                    </aside>
                </div>
            </template>
        </div>
    </BPage>
</template>