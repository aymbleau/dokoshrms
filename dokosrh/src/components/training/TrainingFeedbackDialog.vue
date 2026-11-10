<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, Dialog, ErrorMessage, FormControl, createResource, toast } from "frappe-ui";
import { errorMessage } from "@/utils/errors";
import { formatDate } from "@/utils/format";

const open = defineModel({ type: Boolean, default: false });
const props = defineProps({
	event: { type: Object, default: null },
});
const emit = defineEmits(["submitted"]);

const submitFeedback = createResource({
	url: "hrms.api.dokosrh.submit_training_feedback",
});
const form = reactive({ feedback: "" });
const error = ref("");
const canSubmit = computed(() => !!form.feedback.trim() && !submitFeedback.loading);

watch(open, (isOpen) => {
	if (isOpen) {
		form.feedback = "";
		error.value = "";
	}
});

async function submit() {
	if (!canSubmit.value || !props.event?.name) return;
	error.value = "";
	try {
		await submitFeedback.submit({
			training_event: props.event.name,
			feedback: form.feedback.trim(),
		});
		toast.success(__("Feedback submitted"));
		open.value = false;
		emit("submitted");
	} catch {
		error.value = errorMessage(submitFeedback.error) || __("Could not submit feedback");
	}
}
</script>

<template>
	<Dialog
		v-model="open"
		:title="__('Evaluate {0}', [event?.event_name || __('training')])"
	>
		<template #default>
			<div class="space-y-4">
				<div class="rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-3">
					<p class="text-sm font-medium text-ink-gray-8">{{ event?.event_name }}</p>
					<p class="mt-1 text-xs text-ink-gray-5">
						<span v-if="event?.start_time">{{ formatDate(event.start_time) }}</span>
						<span v-if="event?.training_program"> · {{ event.training_program }}</span>
					</p>
				</div>
				<FormControl
					v-model="form.feedback"
					type="textarea"
					:label="__('Your feedback')"
					:placeholder="__('Share your feedback about this training…')"
					:rows="5"
					required
				/>
				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button @click="open = false">{{ __("Cancel") }}</Button>
				<Button variant="solid" :disabled="!canSubmit" :loading="submitFeedback.loading" @click="submit">
					{{ __("Submit feedback") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
