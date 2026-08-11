<script setup>
import { computed, ref } from "vue";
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

const offerDate = ref(
    new Date()
        .toISOString()
        .slice(0, 10),
);

const submitting = ref(false);
const errorMessage = ref("");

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
    submitting.value = true;

    try {
        await call(
            "frappe.client.insert",
            {
                doc: {
                    doctype: "Job Offer",
                    job_applicant:
                        applicant.value.name,
                    offer_date:
                        offerDate.value,
                },
            },
        );

        emit("submitted");
        close();
    } catch (error) {
        console.error(
            "Could not create job offer:",
            error,
        );

        errorMessage.value =
            error?.messages?.join(" ") ||
            error?.message ||
            __(
                "Could not send the job offer.",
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
            title: __('Send offer'),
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

                <!-- Explanation -->
                <div
                    class="text-sm text-ink-gray-6"
                >
                    {{
                        __(
                            "A job offer will be created for this candidate.",
                        )
                    }}
                </div>

                <!-- Error -->
                <div
                    v-if="errorMessage"
                    class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
                >
                    {{ errorMessage }}
                </div>

                <!-- Offer date -->
                <FormControl
                    v-model="offerDate"
                    type="date"
                    :label="
                        __('Offer date')
                    "
                    :disabled="submitting"
                />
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
                    @click="submit"
                >
                    {{ __("Send offer") }}
                </Button>
            </div>
        </template>
    </Dialog>
</template>
