<script setup>
import { computed, ref, watch } from "vue";
import {
	createListResource,
	createResource,
	Dialog,
	Dropdown,
	call,
	toast,
} from "frappe-ui";
import {
	Check,
	Circle,
	ExternalLink,
	MoreVertical,
	Pencil,
	Star,
} from "lucide-vue-next";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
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

const RATING_SCALE = 5;

const interviewName = computed(() => props.record?.name);
const isCancelled = computed(
	() =>
		props.record?.docstatus === 2 ||
		props.values?.status === "Cancelled",
);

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
	return name
		.split(" ")
		.map((p) => p[0])
		.join("")
		.toUpperCase()
		.slice(0, 2);
});

const isHR = computed(() => session.isHR);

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
	() => !isCancelled.value && isApplicable.value && (!alreadySubmitted.value || editMode.value),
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
	return `${sign}${d.toFixed(1)} ${__("above expected")}`;
});
const deltaTheme = computed(() => {
	const d = delta.value;
	if (d === null) return "gray";
	return d >= 0 ? "green" : "red";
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
			id: row.name,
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

const assignedUsers = computed(() => interviewers.value.map((iv) => iv.user));

const showAddDialog = ref(false);
const newInterviewer = ref("");
const editMode = ref(false);
const addInterviewerResource = createResource({ url: "frappe.client.insert" });

async function addInterviewer() {
	if (!newInterviewer.value) return;
	if (assignedUsers.value.includes(newInterviewer.value)) {
		toast.error(__("This user is already assigned as an interviewer"));
		return;
	}
	try {
		await addInterviewerResource.submit({
			doc: {
				doctype: "Interview Detail",
				parent: interviewName.value,
				parenttype: "Interview",
				parentfield: "interview_details",
				interviewer: newInterviewer.value,
			},
		});
		toast.success(__("Interviewer added"));
		newInterviewer.value = "";
		showAddDialog.value = false;
		loadAll();
		emit("refresh");
	} catch {
		toast.error(errorMessage(addInterviewerResource.error) || __("Could not add interviewer"));
	}
}

async function removeInterviewer(iv) {
	if (iv.submitted) {
		if (!window.confirm(__("This interviewer has already submitted feedback. Removing them will not delete the feedback. Continue?"))) return;
	} else {
		if (!window.confirm(__("Remove this interviewer?"))) return;
	}
	try {
		await call("frappe.client.delete", {
			doctype: "Interview Detail",
			name: iv.id,
		});
		toast.success(__("Interviewer removed"));
		loadAll();
		emit("refresh");
	} catch (e) {
		toast.error(errorMessage(e) || __("Could not remove interviewer"));
	}
}

const cancelResource = createResource({ url: "frappe.client.cancel" });

async function cancelInterview() {
	if (!window.confirm(__("Are you sure you want to cancel this interview?"))) return;
	try {
		await cancelResource.submit({
			doctype: "Interview",
			name: interviewName.value,
		});
		toast.success(__("Interview cancelled"));
		loadAll();
		emit("refresh");
	} catch {
		toast.error(errorMessage(cancelResource.error) || __("Could not cancel interview"));
	}
}

// --- Edit Interview ---
const showEditDialog = ref(false);
const editForm = ref({ interview_type: "", interview_summary: "" });
const saveEditResource = createResource({ url: "frappe.client.set_value" });

function openEditDialog() {
	editForm.value = {
		interview_type: props.values?.interview_type || "",
		interview_summary: props.values?.interview_summary || "",
	};
	showEditDialog.value = true;
}

async function saveEdit() {
	if (!editForm.value.interview_type) {
		toast.error(__("Interview type is required"));
		return;
	}
	try {
		await saveEditResource.submit({
			doctype: "Interview",
			name: interviewName.value,
			fieldname: {
				interview_type: editForm.value.interview_type,
				interview_summary: editForm.value.interview_summary,
			},
		});
		toast.success(__("Interview updated"));
		showEditDialog.value = false;
		emit("refresh");
	} catch {
		toast.error(errorMessage(saveEditResource.error) || __("Could not update interview"));
	}
}

// --- Reschedule ---
const showRescheduleDialog = ref(false);
const rescheduleForm = ref({ scheduled_on: "", from_time: "", to_time: "" });
const rescheduleResource = createResource({ url: "frappe.client.run_doc_method" });

function openRescheduleDialog() {
	rescheduleForm.value = {
		scheduled_on: props.values?.scheduled_on || "",
		from_time: props.values?.from_time?.slice(0, 5) || "09:00",
		to_time: props.values?.to_time?.slice(0, 5) || "10:00",
	};
	showRescheduleDialog.value = true;
}

async function saveReschedule() {
	try {
		await rescheduleResource.submit({
			dt: "Interview",
			dn: interviewName.value,
			method: "reschedule_interview",
			args: {
				scheduled_on: rescheduleForm.value.scheduled_on,
				from_time: `${rescheduleForm.value.from_time}:00`,
				to_time: `${rescheduleForm.value.to_time}:00`,
			},
		});
		toast.success(__("Interview rescheduled"));
		showRescheduleDialog.value = false;
		loadAll();
		emit("refresh");
	} catch {
		toast.error(errorMessage(rescheduleResource.error) || __("Could not reschedule interview"));
	}
}

// --- Change Status ---
const showStatusDialog = ref(false);
const newStatus = ref("");
const statusOptions = computed(() => [
	{ label: __("Pending"), value: "Pending" },
	{ label: __("Under Review"), value: "Under Review" },
	{ label: __("Cleared"), value: "Cleared" },
	{ label: __("Rejected"), value: "Rejected" },
	{ label: __("Cancelled"), value: "Cancelled" },
]);
const saveStatusResource = createResource({ url: "frappe.client.set_value" });

function openStatusDialog() {
	newStatus.value = props.values?.status || "";
	showStatusDialog.value = true;
}

async function saveStatus() {
	try {
		await saveStatusResource.submit({
			doctype: "Interview",
			name: interviewName.value,
			fieldname: { status: newStatus.value },
		});
		toast.success(__("Status updated"));
		showStatusDialog.value = false;
		loadAll();
		emit("refresh");
	} catch {
		toast.error(errorMessage(saveStatusResource.error) || __("Could not update status"));
	}
}

async function startEditFeedback() {
	const fb = myFeedbackResource.data?.[0];
	if (!fb) return;

	if (!window.confirm(__("This will cancel your current feedback so you can submit a revised version. Continue?"))) return;

	try {
		const doc = await call("frappe.client.get", {
			doctype: "Interview Feedback",
			name: fb.name,
		});

		await call("frappe.client.cancel", {
			doctype: "Interview Feedback",
			name: fb.name,
		});
		toast.success(__("Previous feedback cancelled"));

		result.value = doc.result || "";
		feedbackText.value = doc.feedback || "";

		const skillMap = new Map();
		for (const sa of doc.skill_assessment || []) {
			skillMap.set(sa.skill, sa.rating);
		}
		skills.value = skills.value.map((s) => ({
			...s,
			rating: skillMap.get(s.skill) || 0,
		}));

		editMode.value = true;
		scrollToFeedback();
		emit("refresh");
	} catch (e) {
		toast.error(errorMessage(e) || __("Could not edit feedback"));
	}
}

const headerActions = computed(() => {
	const actions = [];
	if (isHR.value && !isCancelled.value) {
		actions.push({
			label: __("Edit interview"),
			icon: "lucide-pencil",
			onClick: openEditDialog,
		});
		actions.push({
			label: __("Reschedule interview"),
			icon: "lucide-calendar",
			onClick: openRescheduleDialog,
		});
		actions.push({
			label: __("Change status"),
			icon: "lucide-repeat",
			onClick: openStatusDialog,
		});
		actions.push({
			label: __("Cancel interview"),
			icon: "lucide-x",
			onClick: cancelInterview,
		});
	}
	if (props.deskUrl) {
		actions.push({
			label: __("Open in Desk"),
			icon: "lucide-external-link",
			onClick: () => window.open(props.deskUrl, "_blank"),
		});
	}
	return actions;
});

const contextLine = computed(() => {
	const parts = [];
	if (props.values.designation) parts.push(props.values.designation);
	if (props.values.interview_type) parts.push(props.values.interview_type);
	return parts.join(" \u00b7 ");
});

const allRounds = computed(() => {
	const seen = new Set();
	const rounds = [];
	const currentName = interviewName.value;

	for (const r of otherRoundsResource.data || []) {
		if (r.name === currentName || seen.has(r.name)) continue;
		seen.add(r.name);
		rounds.push({ ...r, isCurrent: false });
	}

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
			data: JSON.stringify({
				skill_set: skills.value.map(({ skill, rating }) => ({ skill, rating })),
				feedback: feedbackText.value,
				result: result.value,
			}),
			interview_name: interviewName.value,
			interviewer: session.user?.name,
			job_applicant: props.values?.job_applicant,
		});
		toast.success(editMode.value ? __("Feedback updated") : __("Feedback submitted"));
		editMode.value = false;
		result.value = "";
		feedbackText.value = "";
		loadAll();
		emit("refresh");
	} catch {
		toast.error(errorMessage(submitFeedback.error) || __("Could not submit feedback"));
	}
}

function scrollToFeedback() {
	document.getElementById("feedback-form")?.scrollIntoView({ behavior: "smooth", block: "start" });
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
	return name
		.split(" ")
		.map((p) => p[0])
		.join("")
		.toUpperCase()
		.slice(0, 2);
}
</script>

<template>
	<div class="space-y-4">
		<!-- Breadcrumb navigation -->
		<div class="flex min-w-0 items-center gap-2">
			<AppBackButton />
			<AppBreadcrumbs :items="[{ label: __('HR'), route: { name: 'HR' } }, { label: __('Recruitment'), route: { name: 'Recruitment', params: { tab: 'applicants' } } }, { label: __('Interview') }]" />
		</div>

		<!-- Main card -->
		<div class="overflow-hidden rounded-lg border border-outline-gray-2 bg-[var(--surface-white)]">
			<!-- Card header -->
			<div class="flex items-start justify-between gap-4 border-b border-outline-gray-2 p-4 sm:p-5">
				<div class="flex items-start gap-3">
					<BAvatar :label="initials || '?'" size="lg" />
					<div>
						<div class="flex flex-wrap items-center gap-2">
							<router-link
								v-if="values.job_applicant"
								:to="recordRoute('Job Applicant', values.job_applicant)"
								class="text-lg font-medium text-ink-gray-9 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
							>
								{{ candidateName || __("Candidate") }}
							</router-link>
							<h2 v-else class="text-lg font-medium text-ink-gray-9">
								{{ candidateName || __("Candidate") }}
							</h2>
						</div>
						<p v-if="contextLine" class="mt-1 text-sm text-ink-gray-5">
							{{ contextLine }}
						</p>
						<div class="mt-2">
							<StatusBadge :status="values.status" doctype="Interview" />
						</div>
					</div>
				</div>
				<div class="flex shrink-0 items-center gap-2">
					<Button
						v-if="showFeedbackForm"
						variant="solid"
						size="sm"
						@click="scrollToFeedback"
					>
						{{ editMode ? __("Edit feedback") : __("Submit feedback") }}
					</Button>
					<Dropdown v-if="headerActions.length" :options="headerActions">
						<button
							type="button"
							class="flex h-8 w-8 items-center justify-center rounded-lg text-ink-gray-5 hover:bg-surface-gray-2"
							:aria-label="__('More actions')"
						>
							<MoreVertical class="h-4 w-4" />
						</button>
					</Dropdown>
				</div>
			</div>

			<!-- Two-column body -->
			<div class="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_240px]">
				<!-- Main content -->
				<div>
					<!-- Evaluation -->
					<div class="border-b border-outline-gray-2 p-4 sm:p-5">
						<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
							{{ __("Evaluation") }}
						</h4>

						<div
							v-if="!hasFeedbacks && !feedbacksResource.loading"
							class="text-sm text-ink-gray-5"
						>
							{{ __("Evaluation available after the first feedback") }}
						</div>
						<div v-else-if="feedbacksResource.loading" class="text-sm text-ink-gray-5">
								{{ __("Loading…") }}
						</div>
						<template v-else>
							<div class="flex flex-wrap items-end gap-4">
								<div>
									<span class="text-3xl font-medium tabular-nums text-ink-gray-9">
										{{ avgRating.toFixed(1) }}
									</span>
									<span class="text-base text-ink-gray-4"> / {{ RATING_SCALE }}</span>
								</div>
								<p v-if="expectedAvg" class="text-sm text-ink-gray-5">
									{{ __("Expected {0} / {1}", [expectedAvg.toFixed(1), RATING_SCALE]) }}
								</p>
								<BBadge v-if="delta !== null" :theme="deltaTheme" variant="subtle">
									{{ deltaText }}
								</BBadge>
							</div>

							<p v-if="feedbacks.length" class="mt-2 text-xs text-ink-gray-5">
								{{
									feedbacks.length === 1
										? __("1 feedback submitted")
										: __("({0}) feedbacks submitted", [feedbacks.length])
								}}
							</p>

							<div v-if="skillRatings.length" class="mt-4 space-y-2.5">
								<div
									v-for="sr in skillRatings"
									:key="sr.skill"
									class="grid grid-cols-[100px_minmax(0,1fr)_36px] items-center gap-2"
								>
									<span class="truncate text-sm text-ink-gray-6">
										{{ sr.skill }}
									</span>
									<div class="h-1.5 min-w-0 rounded-full bg-surface-gray-3">
										<div
											class="h-1.5 rounded-full bg-surface-blue-7"
											:style="{ width: `${sr.rating * 100}%` }"
										/>
									</div>
									<span class="text-right text-xs tabular-nums text-ink-gray-5">
										{{ (sr.rating * RATING_SCALE).toFixed(1) }}
									</span>
								</div>
							</div>
						</template>
					</div>

					<!-- Summary -->
					<div v-if="values.interview_summary" class="border-b border-outline-gray-2 p-4 sm:p-5">
						<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
							{{ __("Summary") }}
						</h4>
						<p class="whitespace-pre-wrap text-sm text-ink-gray-8">{{ values.interview_summary }}</p>
					</div>

					<!-- Interviewers & Feedback -->
					<div class="border-b border-outline-gray-2 p-4 sm:p-5">
						<div class="mb-3 flex items-center justify-between">
							<h4 class="text-xs font-medium uppercase tracking-wide text-ink-gray-5">
								{{ __("Interviewers & Feedback") }}
							</h4>
							<Button
								v-if="isHR && !isCancelled"
								variant="ghost"
								size="xs"
								@click="showAddDialog = true"
							>
								+ {{ __("Add interviewer") }}
							</Button>
						</div>

						<div v-if="!interviewers.length" class="text-sm text-ink-gray-5">
							{{ __("No interviewers assigned") }}
						</div>

						<div v-else class="space-y-0 divide-y divide-outline-gray-2">
							<div
								v-for="iv in interviewers"
								:key="iv.user"
								class="flex items-start gap-3 py-3 first:pt-0 last:pb-0"
							>
								<BAvatar :label="initialsOf(iv.reviewer_name)" size="md" />
								<div class="min-w-0 flex-1">
									<div class="flex flex-wrap items-center justify-between gap-2">
										<div>
											<span class="text-sm font-medium text-ink-gray-9">
												{{ iv.reviewer_name }}
											</span>
											<span
												v-if="iv.reviewer_designation"
												class="ml-1.5 text-xs text-ink-gray-5"
											>
												{{ iv.reviewer_designation }}
											</span>
										</div>
										<div class="flex items-center gap-2">
											<span
												v-if="iv.submitted && iv.total_score"
												class="inline-flex items-center gap-1 text-sm tabular-nums"
											>
												<Star
													class="h-3.5 w-3.5 fill-amber-400 text-amber-400"
													aria-hidden="true"
												/>
												{{ iv.total_score.toFixed(1) }}
											</span>
											<BBadge v-if="iv.submitted" theme="green" variant="subtle">
												{{ iv.result || __("Submitted") }}
											</BBadge>
											<span v-else class="text-xs text-ink-gray-4">
												{{ __("Pending") }}
											</span>
											<button
												v-if="iv.submitted && iv.user === session.user?.name && !isCancelled && !editMode"
												type="button"
												class="rounded p-0.5 text-ink-gray-4 hover:bg-surface-gray-2 hover:text-ink-gray-7"
												:aria-label="__('Edit feedback')"
												@click="startEditFeedback"
											>
												<Pencil class="h-3.5 w-3.5" />
											</button>
											<button
												v-if="isHR && !isCancelled"
												type="button"
												class="rounded p-0.5 text-ink-gray-4 hover:bg-red-50 hover:text-ink-red-7"
												:aria-label="__('Remove interviewer')"
												@click="removeInterviewer(iv)"
											>
												&times;
											</button>
										</div>
									</div>
									<p v-if="iv.feedback" class="mt-1 text-sm text-ink-gray-6">
										"{{ iv.feedback }}"
									</p>
								</div>
							</div>
						</div>

						<!-- Feedback form -->
						<div
							v-if="showFeedbackForm"
							id="feedback-form"
							class="mt-4 rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-4"
						>
						<h5 class="mb-3 text-sm font-medium text-ink-gray-8">
							{{ editMode ? __("Edit your feedback") : __("Submit your feedback") }}
						</h5>
							<div v-if="skillSetResource.loading" class="text-sm text-ink-gray-5">
							{{ __("Loading…") }}
							</div>
							<div v-else class="space-y-3">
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
									{{ editMode ? __("Update feedback") : __("Submit feedback") }}
								</Button>
							</div>
						</div>
					</div>

					<!-- Stepper -->
					<div v-if="allRounds.length > 1" class="p-4 sm:p-5">
						<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
							{{ __("Interview rounds") }}
						</h4>
						<!-- Desktop -->
						<div class="hidden sm:flex sm:items-start sm:gap-0">
							<template v-for="(round, idx) in allRounds" :key="round.name">
								<router-link
									v-if="!round.isCurrent"
									:to="recordRoute('Interview', round.name)"
									class="flex flex-col items-center text-center focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
								>
									<div
										class="flex h-8 w-8 items-center justify-center rounded-full border-2 text-xs font-semibold transition-colors hover:opacity-80"
										:class="
											round.status === 'Cleared'
												? 'border-transparent bg-surface-green-7 text-ink-base'
												: round.status === 'Rejected'
													? 'border-transparent bg-surface-red-7 text-ink-base'
													: 'border-outline-gray-3 bg-[var(--surface-white)] text-ink-gray-5'
										"
									>
										<Check
											v-if="round.status === 'Cleared' || round.status === 'Rejected'"
											class="h-4 w-4"
										/>
										<span v-else>{{ idx + 1 }}</span>
									</div>
									<p class="mt-1.5 max-w-[100px] text-xs font-medium text-ink-blue-5 hover:underline">
										{{ round.interview_type || __("Round {0}", [idx + 1]) }}
									</p>
									<p
										v-if="round.average_rating && round.average_rating > 0"
										class="mt-0.5 text-xs tabular-nums text-ink-gray-5"
									>
										{{ (round.average_rating * RATING_SCALE).toFixed(1) }} / {{ RATING_SCALE }}
									</p>
									<p v-else class="mt-0.5 text-xs text-ink-gray-4">
										{{ round.status || __("Pending") }}
									</p>
								</router-link>
								<div v-else class="flex flex-col items-center text-center">
									<div
										class="flex h-8 w-8 items-center justify-center rounded-full border-2 border-transparent bg-surface-blue-7 text-ink-base text-xs font-semibold"
									>
										<Circle class="h-4 w-4" />
									</div>
									<p class="mt-1.5 max-w-[100px] text-xs font-medium text-ink-gray-8">
										{{ round.interview_type || __("Round {0}", [idx + 1]) }}
									</p>
									<p class="mt-0.5 text-xs font-medium text-ink-blue-5">
										{{ __("Current") }}
									</p>
								</div>
								<div
									v-if="idx < allRounds.length - 1"
									class="mx-1 mt-4 h-0.5 w-8 bg-surface-gray-3 sm:w-12"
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
												? 'border-transparent bg-surface-blue-7 text-ink-base'
												: round.status === 'Cleared'
													? 'border-transparent bg-surface-green-7 text-ink-base'
													: round.status === 'Rejected'
														? 'border-transparent bg-surface-red-7 text-ink-base'
														: 'border-outline-gray-3 bg-[var(--surface-white)] text-ink-gray-5'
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
										class="w-0.5 flex-1 bg-surface-gray-3"
									/>
								</div>
								<div class="min-w-0 flex-1 pb-2">
									<router-link
										v-if="!round.isCurrent"
										:to="recordRoute('Interview', round.name)"
										class="text-sm font-medium text-ink-blue-5 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
									>
										{{ round.interview_type || __("Round {0}", [idx + 1]) }}
									</router-link>
									<p v-else class="text-sm font-medium text-ink-gray-9">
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
					</div>
				</div>

				<!-- Sidebar -->
				<div class="border-l border-outline-gray-2 bg-surface-gray-1 p-4 sm:p-5">
					<div class="space-y-5">
						<!-- Details -->
						<div>
							<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
								{{ __("Details") }}
							</h4>
							<div class="space-y-3">
								<div v-if="values.scheduled_on">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Date") }}</p>
									<p class="text-sm text-ink-gray-8">{{ formatDate(values.scheduled_on) }}</p>
								</div>
								<div v-if="values.from_time && values.to_time">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Schedule") }}</p>
									<p class="text-sm text-ink-gray-8">
										{{ values.from_time }} &ndash; {{ values.to_time }}
										<span v-if="duration" class="text-ink-gray-4">({{ duration }})</span>
									</p>
								</div>
								<div v-if="values.job_opening">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Application") }}</p>
									<router-link
										:to="recordRoute('Job Opening', values.job_opening)"
										class="inline-flex items-center gap-1 text-sm text-ink-blue-5 hover:underline"
									>
										{{ values.job_opening }}
										<ExternalLink class="h-3 w-3" aria-hidden="true" />
									</router-link>
								</div>
								<div v-if="candidateEmail">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Email") }}</p>
									<p class="text-sm text-ink-gray-8">{{ candidateEmail }}</p>
								</div>
							</div>
						</div>

						<!-- Documents -->
						<div v-if="values.job_applicant">
							<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
								{{ __("Documents") }}
							</h4>
							<div class="space-y-2">
								<a
									v-if="values.resume_link"
									:href="values.resume_link"
									target="_blank"
									rel="noopener"
									class="inline-flex items-center gap-1 text-sm text-ink-blue-5 hover:underline"
								>
									{{ __("View CV") }}
									<ExternalLink class="h-3 w-3" aria-hidden="true" />
								</a>
								<router-link
									:to="{ name: 'ApplicantDetail', params: { name: values.job_applicant } }"
									class="inline-flex items-center gap-1 text-sm text-ink-blue-5 hover:underline"
								>
									{{ __("All documents") }}
									<ExternalLink class="h-3 w-3" aria-hidden="true" />
								</router-link>
							</div>
						</div>

						</div>
				</div>
			</div>
		</div>

		<!-- Add Interviewer Dialog -->
		<Dialog v-model="showAddDialog" :title="__('Add interviewer')">
			<template #default>
				<BFrappeLink
					v-model="newInterviewer"
					doctype="User"
					:label="__('Select interviewer')"
				/>
			</template>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button @click="showAddDialog = false">
						{{ __("Cancel") }}
					</Button>
					<Button
						variant="solid"
						:loading="addInterviewerResource.loading"
						:disabled="!newInterviewer"
						@click="addInterviewer"
					>
						{{ __("Add") }}
					</Button>
				</div>
			</template>
		</Dialog>

		<!-- Edit Interview Dialog -->
		<Dialog v-model="showEditDialog" :title="__('Edit interview')">
			<template #default>
				<div class="space-y-4">
					<BFrappeLink
						v-model="editForm.interview_type"
						doctype="Interview Type"
						:label="__('Interview type')"
					/>
					<FormControl
						v-model="editForm.interview_summary"
						type="textarea"
						:label="__('Summary')"
					/>
				</div>
			</template>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button @click="showEditDialog = false">
						{{ __("Cancel") }}
					</Button>
					<Button
						variant="solid"
						:loading="saveEditResource.loading"
						@click="saveEdit"
					>
						{{ __("Save changes") }}
					</Button>
				</div>
			</template>
		</Dialog>

		<!-- Reschedule Interview Dialog -->
		<Dialog v-model="showRescheduleDialog" :title="__('Reschedule interview')">
			<template #default>
				<div class="space-y-4">
					<FormControl
						v-model="rescheduleForm.scheduled_on"
						type="date"
						:label="__('Date')"
					/>
					<div class="grid grid-cols-2 gap-3">
						<FormControl
							v-model="rescheduleForm.from_time"
							type="time"
							:label="__('From')"
						/>
						<FormControl
							v-model="rescheduleForm.to_time"
							type="time"
							:label="__('To')"
						/>
					</div>
				</div>
			</template>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button @click="showRescheduleDialog = false">
						{{ __("Cancel") }}
					</Button>
					<Button
						variant="solid"
						:loading="rescheduleResource.loading"
						@click="saveReschedule"
					>
						{{ __("Save changes") }}
					</Button>
				</div>
			</template>
		</Dialog>

		<!-- Change Status Dialog -->
		<Dialog v-model="showStatusDialog" :title="__('Change interview status')">
			<template #default>
				<div class="space-y-4">
					<div>
						<p class="mb-1 text-sm text-ink-gray-5">{{ __("Current status") }}</p>
						<StatusBadge :status="values.status" doctype="Interview" />
					</div>
					<FormControl
						v-model="newStatus"
						type="select"
						:label="__('New status')"
						:options="statusOptions"
					/>
				</div>
			</template>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button @click="showStatusDialog = false">
						{{ __("Cancel") }}
					</Button>
					<Button
						variant="solid"
						:loading="saveStatusResource.loading"
						@click="saveStatus"
					>
						{{ __("Save") }}
					</Button>
				</div>
			</template>
		</Dialog>
	</div>
</template>
