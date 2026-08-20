<script setup>
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { createListResource, createResource, toast } from "frappe-ui";
import { BAvatar } from "dokos-ui";
import { ArrowLeft, Check, Circle, ExternalLink } from "lucide-vue-next";
import SectionCard from "@/components/SectionCard.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import RatingInput from "@/components/interview/RatingInput.vue";
import { session } from "@/data/session";
import { recordRoute } from "@/utils/recordRoute";
import { formatDate } from "@/utils/format";
import { errorMessage } from "@/utils/errors";

const props = defineProps({
	record: { type: Object, required: true },
	values: { type: Object, required: true },
	deskUrl: { type: String, default: "" },
});
const emit = defineEmits(["refresh"]);

const router = useRouter();
const RATING_SCALE = 5;

const interviewName = computed(() => props.record?.name);
const isCancelled = computed(() => props.record?.docstatus === 2);

const candidateResource = createListResource({
	doctype: "Job Applicant",
	fields: ["applicant_name", "email_id"],
	filters: { name: props.values.job_applicant || "" },
	auto: !!props.values.job_applicant,
	pageLength: 1,
});
const candidate = computed(() => candidateResource.data?.[0] || null);
const candidateName = computed(() => candidate.value?.applicant_name || "");
const candidateEmail = computed(() => candidate.value?.email_id || "");
const initials = computed(() => {
	const name = candidateName.value;
	if (!name) return "";
	return name.split(" ").map((p) => p[0]).join("").toUpperCase().slice(0, 2);
});

const feedbacksResource = createResource({
	url: "hrms.hr.doctype.interview.interview.get_feedback",
});
const feedbacks = computed(() => feedbacksResource.data || []);

const skillRatingsResource = createResource({
	url: "hrms.hr.doctype.interview.interview.get_skill_wise_average_rating",
});
const skillRatings = computed(() => skillRatingsResource.data || []);

const applicableInterviewers = createResource({
	url: "hrms.hr.doctype.interview_feedback.interview_feedback.get_applicable_interviewers",
});

const myFeedbackResource = createListResource({
	doctype: "Interview Feedback",
	fields: ["name", "result", "average_rating", "feedback"],
	filters: {},
	pageLength: 1,
	auto: false,
});

const otherRoundsResource = createListResource({
	doctype: "Interview",
	fields: ["name", "interview_type", "status", "scheduled_on", "average_rating"],
	filters: {},
	orderBy: "scheduled_on asc",
	auto: false,
});

function loadAll() {
	const interview = interviewName.value;
	const jobApplicant = props.values?.job_applicant;
	if (!interview) return;

	feedbacksResource.fetch({ interview });
	skillRatingsResource.fetch({ interview });
	applicableInterviewers.fetch({ interview });

	myFeedbackResource.filters = {
		interviewer: session.user?.name,
		interview,
		docstatus: ["!=", 2],
	};
	myFeedbackResource.reload();

	if (jobApplicant) {
		otherRoundsResource.filters = [
			["job_applicant", "=", jobApplicant],
			["name", "!=", interview],
		];
		otherRoundsResource.reload();
	}
}

watch(interviewName, loadAll, { immediate: true });

const isApplicable = computed(() =>
	(applicableInterviewers.data || []).includes(session.user?.name),
);
const alreadySubmitted = computed(() => (myFeedbackResource.data || []).length > 0);
const showFeedbackForm = computed(
	() => !isCancelled.value && isApplicable.value && !alreadySubmitted.value,
);

const avgRatingRaw = computed(() => Number(props.values?.average_rating) || 0);
const avgRating = computed(() => avgRatingRaw.value * RATING_SCALE);
const expectedAvg = computed(() => Number(props.values?.expected_average_rating) * RATING_SCALE || 0);
const hasFeedbacks = computed(() => feedbacks.value.length > 0);

const delta = computed(() => {
	if (!expectedAvg.value || !hasFeedbacks.value) return null;
	return avgRating.value - expectedAvg.value;
});
const deltaText = computed(() => {
	const d = delta.value;
	if (d === null) return "";
	const sign = d >= 0 ? "+" : "";
	return `${sign}${d.toFixed(1)} ${__("vs expected")}`;
});
const deltaClass = computed(() => {
	const d = delta.value;
	if (d === null) return "text-ink-gray-5";
	return d >= 0 ? "text-ink-green-3" : "text-ink-red-4";
});

const interviewers = computed(() => {
	const detailRows = props.record?.child_tables?.[0]?.rows || [];
	const feedbackMap = new Map();
	for (const fb of feedbacks.value) {
		feedbackMap.set(fb.user, fb);
	}
	return detailRows.map((row) => {
		const fb = feedbackMap.get(row.interviewer);
		return {
			user: row.interviewer,
			reviewer_name: fb?.reviewer_name || row.interviewer,
			reviewer_designation: fb?.reviewer_designation || "",
			submitted: !!fb,
			total_score: fb?.total_score || 0,
			result: fb?.result || "",
			feedback: fb?.feedback || "",
		};
	});
});

const allRounds = computed(() => {
	const seen = new Set();
	const rounds = [];
	const currentName = interviewName.value;

	// Other rounds from the API — exclude the current interview by name
	for (const r of otherRoundsResource.data || []) {
		if (r.name === currentName || seen.has(r.name)) continue;
		seen.add(r.name);
		rounds.push({ ...r, isCurrent: false });
	}

	// Always include the current interview
	rounds.push({
		name: currentName,
		interview_type: props.values?.interview_type || "",
		status: props.values?.status || "",
		scheduled_on: props.values?.scheduled_on || "",
		average_rating: avgRatingRaw.value,
		isCurrent: true,
	});

	return rounds.sort((a, b) => new Date(a.scheduled_on) - new Date(b.scheduled_on));
});

const skills = ref([]);
const result = ref("");
const feedbackText = ref("");

const skillSetResource = createResource({
	url: "hrms.hr.doctype.interview.interview.get_expected_skill_set",
	onSuccess: (rows) => {
		skills.value = (rows || []).map((row) => ({ skill: row.skill, rating: 0 }));
	},
});

watch(
	() => props.values?.interview_type,
	(type) => {
		if (type) skillSetResource.fetch({ interview_type: type });
	},
	{ immediate: true },
);

const canSubmit = computed(
	() =>
		!!result.value &&
		skills.value.length > 0 &&
		skills.value.every((row) => row.rating > 0),
);

const submitFeedback = createResource({
	url: "hrms.hr.doctype.interview.interview.create_interview_feedback",
});

async function submit() {
	try {
		await submitFeedback.submit({
			data: {
				skill_set: skills.value.map(({ skill, rating }) => ({ skill, rating })),
				feedback: feedbackText.value,
				result: result.value,
			},
			interview_name: interviewName.value,
			interviewer: session.user?.name,
			job_applicant: props.values?.job_applicant,
		});
		toast.success(__("Feedback submitted"));
		result.value = "";
		feedbackText.value = "";
		loadAll();
		emit("refresh");
	} catch {
		toast.error(errorMessage(submitFeedback.error) || __("Could not submit feedback"));
	}
}


function computeDuration(from, to) {
	if (!from || !to) return "";
	const [fH, fM] = from.split(":").map(Number);
	const [tH, tM] = to.split(":").map(Number);
	const diffMin = tH * 60 + tM - (fH * 60 + fM);
	if (diffMin <= 0) return "";
	const h = Math.floor(diffMin / 60);
	const m = diffMin % 60;
	if (h && m) return `${h}h ${m < 10 ? "0" : ""}${m}m`;
	if (h) return `${h}h`;
	return `${m}m`;
}
const duration = computed(() =>
	computeDuration(props.values?.from_time, props.values?.to_time),
);

function initialsOf(name) {
	if (!name) return "";
	return name.split(" ").map((p) => p[0]).join("").toUpperCase().slice(0, 2);
}
</script>

<template>
	<div class="space-y-4">
		<!-- Header -->
		<div class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
			<div class="flex items-start gap-3">
				<Button variant="ghost" size="sm" class="mt-0.5 shrink-0" @click="router.back()">
					<template #prefix>
						<ArrowLeft class="h-4 w-4" />
					</template>
				</Button>
				<div>
					<div class="flex flex-wrap items-center gap-2">
						<router-link
							v-if="values.job_applicant"
							:to="recordRoute('Job Applicant', values.job_applicant)"
							class="text-lg font-semibold text-ink-gray-9 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						>
							{{ candidateName || __("Candidate") }}
						</router-link>
						<h2 v-else class="text-lg font-semibold text-ink-gray-9">
							{{ candidateName || __("Candidate") }}
						</h2>
						<StatusBadge :status="values.status" doctype="Interview" />
					</div>
					<div class="mt-1 flex flex-wrap items-center gap-2 text-sm text-ink-gray-6">
						<span v-if="values.designation">{{ values.designation }}</span>
						<span v-if="values.job_opening" class="text-ink-gray-4">&middot;</span>
						<router-link
							v-if="values.job_opening"
							:to="recordRoute('Job Opening', values.job_opening)"
							class="text-ink-blue-5 underline decoration-ink-gray-3 underline-offset-2 hover:decoration-ink-blue-5"
						>
							{{ values.job_opening }}
						</router-link>
						<span v-if="values.interview_type" class="text-ink-gray-4">&middot;</span>
						<span v-if="values.interview_type">{{ values.interview_type }}</span>
					</div>
				</div>
			</div>
			<Button
				v-if="deskUrl"
				:link="deskUrl"
				variant="solid"
				size="sm"
				class="shrink-0"
			>
				{{ __("Modifier") }}
			</Button>
		</div>

		<!-- Mobile CTA -->
		<div v-if="showFeedbackForm" class="lg:hidden">
			<Button variant="solid" class="w-full" @click="showFeedbackForm = true">
				{{ __("Submit feedback") }}
			</Button>
		</div>

		<!-- Main grid -->
		<div class="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_300px]">
			<!-- Left column -->
			<div class="space-y-4">
				<!-- Evaluation -->
				<SectionCard :title="__('Evaluation')">
					<div v-if="!hasFeedbacks && !feedbacksResource.loading" class="text-sm text-ink-gray-5">
						{{ __("Evaluation available after the first feedback") }}
					</div>
					<div v-else-if="feedbacksResource.loading" class="text-sm text-ink-gray-5">
						{{ __("Loading…") }}
					</div>
					<template v-else>
						<div class="flex items-baseline gap-3">
							<span class="text-3xl font-bold tabular-nums text-ink-gray-9">
								{{ avgRating.toFixed(1) }}
							</span>
							<span class="text-sm text-ink-gray-5">/ {{ RATING_SCALE }}</span>
							<span v-if="delta !== null" :class="['ml-2 text-sm font-medium', deltaClass]">
								{{ deltaText }}
							</span>
						</div>
						<p v-if="feedbacks.length" class="mt-1 text-xs text-ink-gray-5">
							{{
								feedbacks.length === 1
									? __("1 feedback submitted")
									: __("({0}) feedbacks submitted", [feedbacks.length])
							}}
						</p>

						<div v-if="skillRatings.length" class="mt-4 space-y-3">
							<div v-for="sr in skillRatings" :key="sr.skill" class="flex items-center gap-3">
								<span class="w-32 shrink-0 truncate text-sm text-ink-gray-7">
									{{ sr.skill }}
								</span>
								<div class="h-1.5 min-w-0 flex-1 rounded bg-surface-gray-3">
									<div
										class="h-1.5 rounded bg-ink-blue-4"
										:style="{ width: `${(sr.rating) * 100}%` }"
									/>
								</div>
								<span class="w-10 shrink-0 text-right text-sm tabular-nums text-ink-gray-6">
									{{ (sr.rating * RATING_SCALE).toFixed(1) }}
								</span>
							</div>
						</div>
					</template>
				</SectionCard>

				<!-- Feedbacks / Interviewers -->
				<SectionCard :title="__('Feedbacks / Interviewers')">
					<div v-if="!interviewers.length" class="text-sm text-ink-gray-5">
						{{ __("No interviewers assigned") }}
					</div>
					<div v-else class="divide-y divide-outline-gray-2">
						<div
							v-for="iv in interviewers"
							:key="iv.user"
							class="flex items-start gap-3 py-3 first:pt-0 last:pb-0"
						>
							<BAvatar :label="initialsOf(iv.reviewer_name)" size="md" />
							<div class="min-w-0 flex-1">
								<div class="flex flex-wrap items-center gap-2">
									<span class="text-sm font-medium text-ink-gray-9">
										{{ iv.reviewer_name }}
									</span>
									<span v-if="iv.reviewer_designation" class="text-xs text-ink-gray-5">
										{{ iv.reviewer_designation }}
									</span>
								</div>
								<div class="mt-1 flex flex-wrap items-center gap-2">
									<BBadge
										v-if="iv.submitted"
										theme="green"
										variant="subtle"
									>
										{{ __("Feedback submitted") }}
									</BBadge>
									<BBadge v-else theme="orange" variant="subtle">
										{{ __("Pending") }}
									</BBadge>
									<BBadge
										v-if="iv.result"
										:theme="iv.result === 'Cleared' ? 'green' : 'red'"
										variant="subtle"
									>
										{{ __(iv.result) }}
									</BBadge>
								</div>
								<p
									v-if="iv.submitted && iv.total_score"
									class="mt-1 text-sm font-medium tabular-nums text-ink-gray-8"
								>
									{{ iv.total_score.toFixed(1) }} / {{ RATING_SCALE }}
								</p>
								<p v-if="iv.feedback" class="mt-1 text-sm text-ink-gray-6">
									"{{ iv.feedback }}"
								</p>
							</div>
						</div>
					</div>
				</SectionCard>

				<!-- Feedback form -->
				<SectionCard v-if="showFeedbackForm" :title="__('Submit your feedback')">
					<div v-if="skillSetResource.loading" class="text-sm text-ink-gray-5">
						{{ __("Loading…") }}
					</div>
					<p v-else class="space-y-3">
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
						<FormControl v-model="feedbackText" type="textarea" :label="__('Feedback')" />
						<Button
							variant="solid"
							:loading="submitFeedback.loading"
							:disabled="!canSubmit"
							@click="submit"
						>
							{{ __("Submit feedback") }}
						</Button>
					</p>
				</SectionCard>

				<!-- Stepper -->
				<SectionCard v-if="allRounds.length > 1" :title="__('Interview rounds')">
					<!-- Desktop -->
					<div class="hidden sm:flex sm:items-start sm:gap-0">
						<template v-for="(round, idx) in allRounds" :key="round.name">
							<div class="flex flex-col items-center text-center">
								<div
									class="flex h-8 w-8 items-center justify-center rounded-full border-2 text-xs font-semibold"
									:class="
										round.isCurrent
											? 'border-ink-blue-5 bg-ink-blue-5 text-ink-blue-5'
											: round.status === 'Cleared'
												? 'border-ink-green-3 bg-ink-green-3 text-white'
												: round.status === 'Rejected'
													? 'border-ink-red-4 bg-ink-red-4 text-white'
													: 'border-ink-gray-3 bg-white text-ink-gray-5'
									"
								>
									<Check
										v-if="!round.isCurrent && (round.status === 'Cleared' || round.status === 'Rejected')"
										class="h-4 w-4"
									/>
									<Circle v-else-if="round.isCurrent" class="h-4 w-4" />
									<span v-else>{{ idx + 1 }}</span>
								</div>
								<p class="mt-1.5 max-w-[100px] text-xs font-medium text-ink-gray-8">
									{{ round.interview_type || __("Round {0}", [idx + 1]) }}
								</p>
								<p
									v-if="!round.isCurrent && round.average_rating && round.average_rating > 0"
									class="mt-0.5 text-xs tabular-nums text-ink-gray-5"
								>
									{{ (round.average_rating * RATING_SCALE).toFixed(1) }} / {{ RATING_SCALE }}
								</p>
								<p v-else-if="!round.isCurrent" class="mt-0.5 text-xs text-ink-gray-4">
									{{ round.status || __("Pending") }}
								</p>
							</div>
							<div
								v-if="idx < allRounds.length - 1"
								class="mx-1 mt-4 h-0.5 w-8 bg-ink-gray-3 sm:w-12"
							/>
						</template>
					</div>
					<!-- Mobile -->
					<div class="space-y-3 sm:hidden">
						<div
							v-for="(round, idx) in allRounds"
							:key="round.name"
							class="flex items-start gap-3"
						>
							<div class="flex flex-col items-center">
								<div
									class="flex h-7 w-7 items-center justify-center rounded-full border-2 text-xs font-semibold"
									:class="
										round.isCurrent
											? 'border-ink-blue-5 bg-ink-blue-5 text-ink-blue-5'
											: round.status === 'Cleared'
												? 'border-ink-green-3 bg-ink-green-3 text-white'
												: round.status === 'Rejected'
													? 'border-ink-red-4 bg-ink-red-4 text-white'
													: 'border-ink-gray-3 bg-white text-ink-gray-5'
									"
								>
									<Check
										v-if="!round.isCurrent && (round.status === 'Cleared' || round.status === 'Rejected')"
										class="h-3.5 w-3.5"
									/>
									<span v-else>{{ idx + 1 }}</span>
								</div>
								<div
									v-if="idx < allRounds.length - 1"
									class="w-0.5 flex-1 bg-ink-gray-3"
								/>
							</div>
							<div class="min-w-0 flex-1 pb-2">
								<p
									class="text-sm font-medium"
									:class="round.isCurrent ? 'text-ink-gray-9' : 'text-ink-gray-7'"
								>
									{{ round.interview_type || __("Round {0}", [idx + 1]) }}
								</p>
								<p
									v-if="!round.isCurrent && round.average_rating && round.average_rating > 0"
									class="text-xs tabular-nums text-ink-gray-5"
								>
									{{ (round.average_rating * RATING_SCALE).toFixed(1) }} / {{ RATING_SCALE }}
								</p>
								<p v-else-if="!round.isCurrent" class="text-xs text-ink-gray-4">
									{{ round.status || __("Pending") }}
								</p>
								<p v-if="round.isCurrent" class="text-xs text-ink-blue-5">
									{{ __("Current") }}
								</p>
							</div>
						</div>
					</div>
				</SectionCard>

				<!-- Summary -->
				<SectionCard
					v-if="values.interview_summary"
					:title="__('Summary')"
				>
					<p class="whitespace-pre-line text-sm text-ink-gray-6">
						{{ values.interview_summary }}
					</p>
				</SectionCard>
			</div>

			<!-- Right column: sidebar context -->
			<div class="space-y-4">
				<SectionCard :title="__('Logistics')">
					<div class="space-y-3 text-sm">
						<div v-if="values.scheduled_on" class="flex items-center gap-2">
							<span class="text-ink-gray-5">{{ __("Date") }}</span>
							<span class="text-ink-gray-8">{{ formatDate(values.scheduled_on) }}</span>
						</div>
						<div v-if="values.from_time && values.to_time" class="flex items-center gap-2">
							<span class="text-ink-gray-5">{{ __("Time") }}</span>
							<span class="text-ink-gray-8">{{ values.from_time }} &ndash; {{ values.to_time }}</span>
						</div>
						<div v-if="duration" class="flex items-center gap-2">
							<span class="text-ink-gray-5">{{ __("Duration") }}</span>
							<span class="text-ink-gray-8">{{ duration }}</span>
						</div>
						<div v-if="values.designation" class="flex items-center gap-2">
							<span class="text-ink-gray-5">{{ __("Position") }}</span>
							<span class="text-ink-gray-8">{{ values.designation }}</span>
						</div>
						<div v-if="candidateEmail" class="flex items-center gap-2">
							<span class="text-ink-gray-5">{{ __("Email") }}</span>
							<span class="text-ink-gray-8">{{ candidateEmail }}</span>
						</div>
						<a
							v-if="values.resume_link"
							:href="values.resume_link"
							target="_blank"
							rel="noopener"
							class="inline-flex items-center gap-1 text-sm text-ink-blue-5 underline decoration-ink-gray-3 underline-offset-2 hover:decoration-ink-blue-5"
						>
							<ExternalLink class="h-3.5 w-3.5" aria-hidden="true" />
							{{ __("View CV") }}
						</a>
					</div>
				</SectionCard>
			</div>
		</div>
	</div>
</template>
