<script setup>
import { computed, ref, watch } from "vue";
import { Button, Dialog, createResource, toast } from "frappe-ui";
import { errorMessage } from "@/utils/errors";
import RatingInput from "@/components/interview/RatingInput.vue";

const props = defineProps({
	doctype: { type: String, required: true },
	record: { type: Object, required: true },
	values: { type: Object, required: true },
});
const emit = defineEmits(["saved"]);
const open = ref(false);
const saving = ref(false);
const error = ref("");
const reflections = ref("");
const feedback = ref("");
const response = computed({
	get: () => isSelfAppraisal.value ? reflections.value : feedback.value,
	set: (value) => {
		if (isSelfAppraisal.value) reflections.value = value;
		else feedback.value = value;
	},
});
const ratings = ref([]);
const isSelfAppraisal = computed(() => props.doctype === "Appraisal");
const rowsField = computed(() => isSelfAppraisal.value ? "self_ratings" : "feedback_ratings");
const submitResource = createResource({
	url: isSelfAppraisal.value
		? "hrms.api.dokosrh.save_self_appraisal"
		: "hrms.api.dokosrh.save_assigned_feedback",
});
const submitFeedbackResource = createResource({ url: "hrms.api.dokosrh.submit_assigned_feedback" });

watch(() => [props.record.name, props.record.child_tables], () => {
	const table = props.record.child_tables?.find((item) => item.fieldname === rowsField.value);
	ratings.value = (table?.rows || []).map((row) => ({
		name: row.name,
		criteria: row.criteria,
		weightage: row.per_weightage,
		rating: Number(row.rating || 0),
	}));
	reflections.value = props.values.reflections || "";
	feedback.value = props.values.feedback || "";
}, { immediate: true });

async function save(submitFeedback = false) {
	error.value = "";
	saving.value = true;
	try {
		await submitResource.submit({
			name: props.record.name,
			ratings: ratings.value.map(({ name, rating }) => ({ name, rating })),
			...(isSelfAppraisal.value ? { reflections: reflections.value } : { feedback: feedback.value }),
		});
		if (submitFeedback && !isSelfAppraisal.value) {
			await submitFeedbackResource.submit({ name: props.record.name });
		}
		open.value = false;
		emit("saved");
		toast.success(submitFeedback ? __("Feedback submitted") : __("Evaluation saved"));
	} catch (exception) {
		error.value = errorMessage(exception) || __("Could not save the evaluation");
	} finally {
		saving.value = false;
	}
}
</script>

<template>
	<div>
		<Button variant="solid" @click="open = true">
			{{ isSelfAppraisal ? __("Complete self-appraisal") : __("Write feedback") }}
		</Button>
		<Dialog v-model="open" :title="isSelfAppraisal ? __('Self-appraisal') : __('Reviewer feedback')" size="2xl">
			<template #default>
				<div class="max-h-[65vh] space-y-5 overflow-y-auto p-4">
					<p class="text-sm text-ink-gray-6">
						{{ isSelfAppraisal ? __('Rate each criterion and add your reflections.') : __('Rate each criterion and add your feedback.') }}
					</p>
					<div v-if="ratings.length" class="divide-y divide-outline-gray-1 rounded-5 border border-outline-gray-1">
						<div v-for="row in ratings" :key="row.name" class="flex flex-wrap items-center justify-between gap-3 p-3">
							<div class="min-w-0">
								<p class="text-sm font-medium text-ink-gray-8">{{ row.criteria }}</p>
								<p class="text-xs text-ink-gray-5">{{ __('Weight: {0}%', [row.weightage]) }}</p>
							</div>
							<RatingInput v-model="row.rating" />
						</div>
					</div>
					<div>
						<label class="mb-1 block text-sm font-medium text-ink-gray-7" for="performance-response">
							{{ isSelfAppraisal ? __('Reflections') : __('Feedback') }}
						</label>
						<textarea
							id="performance-response"
							v-model="response"
							rows="5"
							class="w-full rounded-5 border border-outline-gray-2 bg-surface-white px-3 py-2 text-sm text-ink-gray-9 focus:outline-none focus:ring-2 focus:ring-outline-gray-3"
						/>
					</div>
					<p v-if="error" role="alert" class="text-sm text-ink-red-5">{{ error }}</p>
				</div>
			</template>
			<template #actions>
				<div class="flex justify-end gap-2 p-4 pt-0">
					<Button variant="subtle" :disabled="saving" @click="open = false">{{ __("Cancel") }}</Button>
					<Button variant="subtle" :loading="saving" @click="save()">{{ __("Save draft") }}</Button>
					<Button v-if="!isSelfAppraisal" variant="solid" :loading="saving" @click="save(true)">{{ __("Submit feedback") }}</Button>
				</div>
			</template>
		</Dialog>
	</div>
</template>
