<script setup>
import RatingInput from "@/components/interview/RatingInput.vue";

const props = defineProps({
	visible: { type: Boolean, default: false },
	editing: { type: Boolean, default: false },
	skillSetLoading: { type: Boolean, default: false },
	skills: { type: Array, default: () => [] },
	result: { type: String, default: "" },
	feedbackText: { type: String, default: "" },
	submitting: { type: Boolean, default: false },
	canSubmit: { type: Boolean, default: false },
});

const emit = defineEmits(["update:result", "update:feedbackText", "submit"]);
</script>

<template>
	<section v-if="visible" id="feedback-form" class="mt-4 rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-4" aria-labelledby="interview-feedback-form-title">
		<h5 id="interview-feedback-form-title" class="mb-3 text-sm font-medium text-ink-gray-8">
			{{ editing ? __("Edit your feedback") : __("Submit your feedback") }}
		</h5>
		<div v-if="skillSetLoading" class="text-sm text-ink-gray-5" role="status">{{ __("Loading…") }}</div>
		<div v-else class="space-y-3">
			<div v-for="row in skills" :key="row.skill" class="flex items-center justify-between gap-3">
				<span class="text-sm text-ink-gray-8">{{ row.skill }}</span>
				<RatingInput v-model="row.rating" />
			</div>
			<FormControl
				:model-value="result"
				type="select"
				:label="__('Result')"
				:options="[
					{ label: '', value: '' },
					{ label: __('Cleared'), value: 'Cleared' },
					{ label: __('Rejected'), value: 'Rejected' },
				]"
				required
				@update:model-value="emit('update:result', $event)"
			/>
			<FormControl
				:model-value="feedbackText"
				type="textarea"
				:label="__('Feedback')"
				@update:model-value="emit('update:feedbackText', $event)"
			/>
			<Button variant="solid" :loading="submitting" :disabled="!canSubmit" @click="emit('submit')">
				{{ editing ? __("Update feedback") : __("Submit feedback") }}
			</Button>
		</div>
	</section>
</template>
