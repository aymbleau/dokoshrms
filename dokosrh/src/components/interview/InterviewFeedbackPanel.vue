<script setup>
// "Submit your feedback" — the one thing missing from the generic record page:
// Interview.average_rating/expected_average_rating are read-only rollups by
// design (recomputed from submitted Interview Feedback on submit/cancel), so the
// actual editable rating lives here, on Skill Assessment.rating, via the same
// whitelisted flow desk's own "Submit Feedback" button already uses
// (hrms.hr.doctype.interview.interview.js). No new backend endpoints.
import { computed, ref, watch } from "vue";
import { createListResource, createResource, toast } from "frappe-ui";
import RatingInput from "@/components/interview/RatingInput.vue";
import { session } from "@/data/session";
import { errorMessage } from "@/utils/errors";

const props = defineProps({
	record: { type: Object, required: true },
	values: { type: Object, required: true },
});
const emit = defineEmits(["refresh"]);

const interviewName = computed(() => props.record?.name);
const interviewType = computed(() => props.values?.interview_type);
const jobApplicant = computed(() => props.values?.job_applicant);

const skills = ref([]); // [{ skill, rating }], rating as a 0-1 fraction (Frappe Rating).
const result = ref("");
const feedback = ref("");

const applicableInterviewers = createResource({
	url: "hrms.hr.doctype.interview_feedback.interview_feedback.get_applicable_interviewers",
});

const skillSet = createResource({
	url: "hrms.hr.doctype.interview.interview.get_expected_skill_set",
	onSuccess: (rows) => {
		skills.value = (rows || []).map((row) => ({ skill: row.skill, rating: 0 }));
	},
});

// Duplicate-submission guard mirrors interview_feedback.py's own validate_duplicate,
// so the panel does not offer a form the server would reject anyway.
const existingFeedback = createListResource({
	doctype: "Interview Feedback",
	fields: ["name"],
	filters: {},
	pageLength: 1,
	auto: false,
});

function loadAll() {
	if (!interviewName.value || !interviewType.value) return;
	applicableInterviewers.fetch({ interview: interviewName.value });
	skillSet.fetch({ interview_type: interviewType.value });
	existingFeedback.filters = {
		interviewer: session.user?.name,
		interview: interviewName.value,
		docstatus: ["!=", 2],
	};
	existingFeedback.reload();
}

watch(interviewName, loadAll, { immediate: true });

const isApplicable = computed(() =>
	(applicableInterviewers.data || []).includes(session.user?.name),
);
const alreadySubmitted = computed(() => (existingFeedback.data || []).length > 0);
const loadingInitial = computed(
	() => applicableInterviewers.loading || skillSet.loading || existingFeedback.loading,
);
// Cancelled interviews cannot take new feedback; anyone not an applicable
// interviewer should not even see this panel.
const showSection = computed(
	() => props.record?.docstatus !== 2 && (loadingInitial.value || isApplicable.value),
);

const canSubmit = computed(
	() => !!result.value && skills.value.length > 0 && skills.value.every((row) => row.rating > 0),
);

const submitFeedback = createResource({
	url: "hrms.hr.doctype.interview.interview.create_interview_feedback",
});

async function submit() {
	try {
		await submitFeedback.submit({
			data: {
				skill_set: skills.value.map(({ skill, rating }) => ({ skill, rating })),
				feedback: feedback.value,
				result: result.value,
			},
			interview_name: interviewName.value,
			interviewer: session.user?.name,
			job_applicant: jobApplicant.value,
		});
		toast.success(__("Feedback submitted"));
		result.value = "";
		feedback.value = "";
		existingFeedback.reload();
		emit("refresh");
	} catch {
		toast.error(errorMessage(submitFeedback.error) || __("Could not submit feedback"));
	}
}
</script>

<template>
	<section
		v-if="showSection"
		class="rounded-lg border border-outline-gray-2 bg-surface-white p-4"
	>
		<h3 class="text-sm font-semibold uppercase tracking-wide text-ink-gray-7">
			{{ __("Submit your feedback") }}
		</h3>

		<div v-if="loadingInitial" class="mt-3 text-sm text-ink-gray-5">{{ __("Loading…") }}</div>

		<p v-else-if="alreadySubmitted" class="mt-3 text-sm text-ink-gray-5">
			{{ __("You already submitted feedback for this interview.") }}
		</p>

		<div v-else class="mt-3 space-y-3">
			<div
				v-for="row in skills"
				:key="row.skill"
				class="flex items-center justify-between gap-3"
			>
				<span class="text-sm text-ink-gray-8">{{ row.skill }}</span>
				<RatingInput v-model="row.rating" />
			</div>

			<FormControl
				v-model="result"
				type="select"
				:label="__('Result')"
				:options="[
					{ label: '', value: '' },
					{ label: __('Cleared'), value: 'Cleared' },
					{ label: __('Rejected'), value: 'Rejected' },
				]"
				required
			/>
			<FormControl v-model="feedback" type="textarea" :label="__('Feedback')" />

			<Button
				variant="solid"
				:loading="submitFeedback.loading"
				:disabled="!canSubmit"
				@click="submit"
			>
				{{ __("Submit feedback") }}
			</Button>
		</div>
	</section>
</template>
