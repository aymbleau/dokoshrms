<script setup>
// Recruitment area dashboard: a Kanban-style pipeline of Job Applicants,
// grouped by status. Mirrors the "one bespoke widget per dashboard type"
// split that AreaDashboard.vue dispatches on.
//
// Columns are NOT hardcoded to specific status labels: the backend groups by
// whatever `status` values actually occur. Drag & drop between columns
// updates Job Applicant.status via frappe.client.set_value — the same
// generic method already used for Task completion in OnboardingDetail.vue,
// so no new backend endpoint is needed for this.
import { ref, computed, watch } from "vue";
import { useRouter } from "vue-router";
import { createResource, call } from "frappe-ui";
import { Plus, Search } from "lucide-vue-next";
import JobOpeningDialog from "@/components/recruitment/JobOpeningDialog.vue";
import ApplicantCard from "@/components/recruitment/ApplicantCard.vue";

const stageLabels = {
    Applicant: {
        label: __("To qualify"),
        icon: "🆕",
    },
    Offer: {
        label: __("Offer sent"),
        icon: "💼",
    },
    Onboarding: {
        label: __("Onboarding"),
        icon: "🚀",
    },
    Employee: {
        label: __("Employees"),
        icon: "👤",
    },
};

const props = defineProps({
    dashboard: { type: Object, required: true },
});

const router = useRouter();

const pipelineResource = createResource({
    url: props.dashboard.widgets?.find((w) => w.type === "pipeline")?.resource,
    auto: true,
});

// Local, mutable copy for optimistic drag & drop — the fetched resource data
// stays the source of truth on reload, but a drag needs to move a card
// between arrays immediately without waiting on a round trip.
const localColumns = ref([]);
watch(
    () => pipelineResource.data?.pipeline,
    (pipeline) => {
        localColumns.value = (pipeline || []).map((c) => ({
            ...c,
            applicants: [...(c.applicants || [])],
        }));
    },
    { immediate: true },
);

const search = ref("");
const jobFilter = ref("");

const jobTitles = computed(() => {
    const all = localColumns.value.flatMap((c) => c.applicants.map((a) => a.job_title));
    return [...new Set(all.filter(Boolean))].sort();
});

const filteredColumns = computed(() => {
    const term = search.value.trim().toLowerCase();
    return localColumns.value.map((column) => ({
        ...column,
        applicants: column.applicants.filter((a) => {
            const matchesSearch = !term || a.applicant_name?.toLowerCase().includes(term);
            const matchesJob = !jobFilter.value || a.job_title === jobFilter.value;
            return matchesSearch && matchesJob;
        }),
    }));
});

const isFiltered = computed(() => !!(search.value.trim() || jobFilter.value));

function resetFilters() {
    search.value = "";
    jobFilter.value = "";
}

const showJobOpeningDialog = ref(false);

function runAction(action) {
    if (action.doctype === "Job Opening" || action.tab === "openings") {
        showJobOpeningDialog.value = true;
        return;
    }
    router.push({ name: "Recruitment", params: { tab: action.tab } });
}

function openApplicant(applicant) {
    router.push({ name: "ApplicantDetail", params: { name: applicant.name } });
}

function onOpeningSubmitted() {
    router.push({ name: "Recruitment", params: { tab: "openings" } });
}

// Drag & drop: HTML5 drag events, no library — the card being dragged is
// tracked in a plain ref (not dataTransfer alone) so drop logic can find its
// exact source column without re-parsing strings.
const dragging = ref(null); // { applicant, fromStatus }
const dragOverStatus = ref(null);
const moveError = ref("");

function onDragStart(applicant, fromStatus) {
    dragging.value = { applicant, fromStatus };
}

function onDrop(toStatus) {
    dragOverStatus.value = null;
    if (!dragging.value || dragging.value.fromStatus === toStatus) return;
    const { applicant, fromStatus } = dragging.value;
    dragging.value = null;
    moveApplicant(applicant, fromStatus, toStatus);
}

async function moveApplicant(applicant, fromStatus, toStatus) {
    // Optimistic move.
    const from = localColumns.value.find((c) => c.status === fromStatus);
    const to = localColumns.value.find((c) => c.status === toStatus);
    if (!from || !to) return;
    from.applicants = from.applicants.filter((a) => a.name !== applicant.name);
    to.applicants = [{ ...applicant, status: toStatus }, ...to.applicants];

    try {
        await call("frappe.client.set_value", {
            doctype: "Job Applicant",
            name: applicant.name,
            fieldname: { status: toStatus },
        });
    } catch (e) {
        // Roll back on failure.
        to.applicants = to.applicants.filter((a) => a.name !== applicant.name);
        from.applicants = [{ ...applicant, status: fromStatus }, ...from.applicants];
        moveError.value = __("Could not update {0}'s status", [applicant.applicant_name]);
    }
}
</script>

<template>
    <div class="space-y-4" data-area="recruitment">
        <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
                <h2 class="text-xl font-semibold text-ink-gray-9">{{ dashboard.title }}</h2>
                <p class="text-sm text-ink-gray-5">{{ __("Candidate pipeline") }}</p>
            </div>
            <div class="flex gap-2">
                <Button v-for="action in dashboard.quickActions || []" :key="action.label" variant="solid"
                    @click="runAction(action)">
                    <template #prefix>
                        <Plus class="h-4 w-4" />
                    </template>
                    {{ action.label }}
                </Button>
            </div>
        </div>

        <div v-if="localColumns.length" class="flex flex-wrap items-center gap-2">
            <div class="w-56">
                <FormControl v-model="search" type="text" :placeholder="__('Search candidates…')">
                    <template #prefix>
                        <Search class="h-4 w-4 text-ink-gray-5" />
                    </template>
                </FormControl>
            </div>
            <FormControl v-model="jobFilter" type="select"
                :options="[{ label: __('All positions'), value: '' }, ...jobTitles.map((j) => ({ label: j, value: j }))]" />
            <Button v-if="isFiltered" variant="ghost" @click="resetFilters">{{ __("Reset") }}</Button>
        </div>

        <p v-if="moveError" class="text-sm text-red-600">{{ moveError }}</p>

        <div v-if="pipelineResource.loading && !localColumns.length" class="py-12 text-center text-ink-gray-5">
            {{ __("Loading…") }}
        </div>

        <div v-else-if="localColumns.length" class="flex gap-4 overflow-x-auto pb-2">
            <div v-for="column in filteredColumns" :key="column.status"
                class="w-72 shrink-0 rounded-xl border p-3 transition-colors" :class="dragOverStatus === column.status
                    ? 'border-[var(--area-ink,theme(colors.ink.gray.9))] bg-surface-gray-2'
                    : 'border-outline-gray-2 bg-surface-gray-1'
                    " @dragover.prevent="dragOverStatus = column.status"
                @dragleave="dragOverStatus = dragOverStatus === column.status ? null : dragOverStatus"
                @drop.prevent="onDrop(column.status)">
                <div class="mb-3 flex items-center justify-between px-1">
                    <h3 class="text-sm font-semibold text-ink-gray-7">
                        {{ stageLabels[column.status]?.icon }}
                        {{ stageLabels[column.status]?.label || column.status }}
                    </h3>
                    <span class="rounded-full bg-surface-gray-3 px-2 py-0.5 text-xs font-medium text-ink-gray-6">
                        {{ column.applicants.length }}
                    </span>
                </div>

                <div class="space-y-2">
                    <ApplicantCard v-for="applicant in column.applicants" :key="applicant.name" :applicant="applicant"
                        :status="column.status" draggable="true" @dragstart="onDragStart(applicant, column.status)"
                        @click="openApplicant(applicant)" />

                    <p v-if="!column.applicants.length" class="px-1 py-2 text-xs text-ink-gray-4">
                        {{ __("Empty") }}
                    </p>
                </div>
            </div>
        </div>

        <div v-else class="rounded-xl border border-dashed border-outline-gray-3 p-8 text-center text-ink-gray-5">
            {{ __("No applicants yet") }}
        </div>

        <JobOpeningDialog v-model="showJobOpeningDialog" @submitted="onOpeningSubmitted" />
    </div>
</template>