<script setup>
import { computed, ref, watch } from "vue";
import { call } from "frappe-ui";

const props = defineProps({
    modelValue: {
        type: Object,
        default: null,
    },
});

const emit = defineEmits([
    "update:modelValue",
    "submitted",
]);

const show = computed({
    get: () => !!props.modelValue?.show,
    set: (value) => {
        if (!value) {
            close();
        }
    },
});

const applicant = computed(
    () => props.modelValue?.applicant || null,
);

const interviewType = ref("");
const scheduledOn = ref("");
const fromTime = ref("09:00");
const toTime = ref("10:00");

const interviewTypes = ref([]);
const loading = ref(false);
const submitting = ref(false);
const errorMessage = ref("");

watch(
    () => props.modelValue,
    async (value) => {
        if (!value?.show) {
            return;
        }

        errorMessage.value = "";
        scheduledOn.value = getTomorrow();

        await loadInterviewTypes();
    },
    { immediate: true },
);

function getTomorrow() {
    const date = new Date();
    date.setDate(date.getDate() + 1);

    return date.toISOString().slice(0, 10);
}

async function loadInterviewTypes() {
    loading.value = true;

    try {
        const result = await call(
            "frappe.client.get_list",
            {
                doctype: "Interview Type",
                fields: ["name"],
                order_by: "name asc",
                limit_page_length: 100,
            },
        );

        interviewTypes.value =
            result || [];

        if (
            !interviewType.value &&
            interviewTypes.value.length
        ) {
            interviewType.value =
                interviewTypes.value[0].name;
        }
    } catch (error) {
        console.error(
            "Could not load interview types:",
            error,
        );

        errorMessage.value = __(
            "Could not load interview types.",
        );
    } finally {
        loading.value = false;
    }
}

function close() {
    emit(
        "update:modelValue",
        null,
    );
}

async function submit() {
    if (!applicant.value) {
        return;
    }

    errorMessage.value = "";

    if (!interviewType.value) {
        errorMessage.value = __(
            "Please select an interview type.",
        );
        return;
    }

    if (!scheduledOn.value) {
        errorMessage.value = __(
            "Please select a date.",
        );
        return;
    }

    if (!fromTime.value || !toTime.value) {
        errorMessage.value = __(
            "Please select the interview times.",
        );
        return;
    }

    submitting.value = true;

    try {
        await call(
            "frappe.client.insert",
            {
                doc: {
                    doctype: "Interview",
                    interview_type:
                        interviewType.value,
                    job_applicant:
                        applicant.value.name,
                    job_opening:
                        applicant.value.job_title,
                    designation:
                        applicant.value.designation,
                    status: "Pending",
                    scheduled_on:
                        scheduledOn.value,
                    from_time:
                        `${fromTime.value}:00`,
                    to_time:
                        `${toTime.value}:00`,
                },
            },
        );

        emit("submitted");
        close();
    } catch (error) {
        console.error(
            "Could not schedule interview:",
            error,
        );

        errorMessage.value =
            error?.messages?.join(" ") ||
            error?.message ||
            __(
                "Could not schedule the interview.",
            );
    } finally {
        submitting.value = false;
    }
}
</script>

<template>
    <Dialog
        v-model="show"
        :options="{
            title: __('Schedule interview'),
            size: 'lg',
        }"
    >
        <template #body-content>
            <div
                v-if="applicant"
                class="space-y-5"
            >
                <!-- Candidate -->
                <div
                    class="rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-4"
                >
                    <div
                        class="text-xs font-medium uppercase tracking-wide text-ink-gray-5"
                    >
                        {{ __("Candidate") }}
                    </div>

                    <div
                        class="mt-1 text-base font-semibold text-ink-gray-9"
                    >
                        {{
                            applicant.applicant_name
                        }}
                    </div>

                    <div
                        v-if="applicant.name"
                        class="mt-1 text-xs text-ink-gray-5"
                    >
                        {{ applicant.name }}
                    </div>
                </div>

                <!-- Error -->
                <div
                    v-if="errorMessage"
                    class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
                >
                    {{ errorMessage }}
                </div>

                <!-- Interview type -->
                <FormControl
                    v-model="interviewType"
                    type="select"
                    :label="
                        __('Interview type')
                    "
                    :options="
                        interviewTypes.map(
                            (item) => ({
                                label: item.name,
                                value: item.name,
                            }),
                        )
                    "
                    :disabled="
                        loading ||
                        submitting
                    "
                />

                <!-- Date -->
                <FormControl
                    v-model="scheduledOn"
                    type="date"
                    :label="__('Date')"
                    :disabled="submitting"
                />

                <!-- Times -->
                <div
                    class="grid grid-cols-2 gap-3"
                >
                    <FormControl
                        v-model="fromTime"
                        type="time"
                        :label="__('From')"
                        :disabled="submitting"
                    />

                    <FormControl
                        v-model="toTime"
                        type="time"
                        :label="__('To')"
                        :disabled="submitting"
                    />
                </div>
            </div>
        </template>

        <template #actions>
            <div
                class="flex w-full justify-end gap-2"
            >
                <Button
                    variant="ghost"
                    :disabled="submitting"
                    @click="close"
                >
                    {{ __("Cancel") }}
                </Button>

                <Button
                    variant="solid"
                    :loading="submitting"
                    :disabled="loading"
                    @click="submit"
                >
                    {{ __("Schedule interview") }}
                </Button>
            </div>
        </template>
    </Dialog>
</template>
