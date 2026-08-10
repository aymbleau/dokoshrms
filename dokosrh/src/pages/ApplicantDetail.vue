<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { createResource, frappeRequest } from "frappe-ui";
import {
	Mail,
	Briefcase,
	CalendarClock,
	CheckCircle2,
	Circle,
	FileText,
	FilePlus2,
	ExternalLink,
	Upload,
} from "lucide-vue-next";

import StatusBadge from "@/components/StatusBadge.vue";

const route = useRoute();
const router = useRouter();

/* -------------------------------------------------------------------------- */
/* Applicant                                                                  */
/* -------------------------------------------------------------------------- */

const applicant = createResource({
	url: "frappe.client.get",
	params: {
		doctype: "Job Applicant",
		name: route.params.name,
	},
	auto: true,
});

/* -------------------------------------------------------------------------- */
/* Interviews                                                                 */
/* -------------------------------------------------------------------------- */

const interviews = createResource({
	url: "frappe.client.get_list",
	params: {
		doctype: "Interview",
		fields: [
			"name",
			"interview_type",
			"designation",
			"scheduled_on",
			"status",
		],
		filters: {
			job_applicant: route.params.name,
		},
		order_by: "scheduled_on asc",
	},
	auto: true,
});

/* -------------------------------------------------------------------------- */
/* Offer                                                                      */
/* -------------------------------------------------------------------------- */

const offer = createResource({
	url: "frappe.client.get_list",
	params: {
		doctype: "Job Offer",
		fields: [
			"name",
			"status",
			"offer_date",
		],
		filters: {
			job_applicant: route.params.name,
		},
		order_by: "offer_date desc",
		limit_page_length: 1,
	},
	auto: true,
});

const latestOffer = computed(() => {
	return offer.data?.[0] || null;
});

/* -------------------------------------------------------------------------- */
/* Onboarding                                                                 */
/* -------------------------------------------------------------------------- */

const onboarding = createResource({
	url: "frappe.client.get_list",
	params: {
		doctype: "Employee Onboarding",
		fields: [
			"name",
			"employee",
			"employee_name",
			"boarding_status",
			"date_of_joining",
			"boarding_begins_on",
		],
		filters: {
			job_applicant: route.params.name,
			docstatus: ["!=", 2],
		},
		limit_page_length: 1,
	},
	auto: true,
});

const onboardingDetail = createResource({
	url: "hrms.api.dokosrh.get_applicant_onboarding",
	params: {
		name: null,
	},
});

watch(
	() => onboarding.data,
	(data) => {
		const name = data?.[0]?.name;

		if (!name) {
			return;
		}

		onboardingDetail.update({
			params: {
				name,
			},
		});

		onboardingDetail.reload();
	},
	{
		immediate: true,
	},
);

const currentOnboarding = computed(() => {
	return onboardingDetail.data || null;
});

const onboardingTasks = computed(() => {
	return onboardingDetail.data?.activities || [];
});

const completedTasks = computed(() => {
	return onboardingTasks.value.filter(
		(task) => task.status === "Completed",
	).length;
});

const totalTasks = computed(() => {
	return onboardingTasks.value.length;
});

const onboardingProgress = computed(() => {
	if (!totalTasks.value) {
		return 0;
	}

	return Math.round(
		(completedTasks.value / totalTasks.value) * 100,
	);
});

/* -------------------------------------------------------------------------- */
/* Interviews                                                                 */
/* -------------------------------------------------------------------------- */

const nextInterview = computed(() => {
	const now = new Date();

	return (
		interviews.data?.find(
			(i) =>
				i.scheduled_on &&
				new Date(i.scheduled_on) >= now &&
				i.status !== "Cleared",
		) || null
	);
});

/* -------------------------------------------------------------------------- */
/* Applicant documents                                                        */
/* -------------------------------------------------------------------------- */

const documentsResource = createResource({
	url: "frappe.client.get_list",
	params: {
		doctype: "File",
		fields: [
			"name",
			"file_name",
			"file_url",
			"is_private",
			"document_type",
			"creation",
			"modified",
		],
		filters: {
			attached_to_doctype: "Job Applicant",
			attached_to_name: route.params.name,
		},
		order_by: "modified desc",
		limit_page_length: 100,
	},
	auto: true,
});

const documents = computed(() => {
	return documentsResource.data || [];
});

const resumeAttachment = computed(() => {
	return applicant.data?.resume_attachment || null;
});

const resumeDocument = computed(() => {
	if (!resumeAttachment.value) {
		return null;
	}

	return {
		name: "resume_attachment",
		file_name:
			resumeAttachment.value.split("/").pop() ||
			__("Resume"),
		file_url: resumeAttachment.value,
		document_type: "Resume",
		is_resume: true,
	};
});

const displayedDocuments = computed(() => {
	const result = [...documents.value];

	if (
		resumeDocument.value &&
		!result.some(
			(document) =>
				document.file_url === resumeDocument.value.file_url,
		)
	) {
		result.unshift(resumeDocument.value);
	}

	return result;
});

/* -------------------------------------------------------------------------- */
/* Document upload                                                            */
/* -------------------------------------------------------------------------- */

const showDocumentUpload = ref(false);
const selectedDocumentType = ref("Other");
const selectedFile = ref(null);
const uploadingDocument = ref(false);
const uploadError = ref("");
const fileInputRef = ref(null);

const documentTypes = [
	{
		value: "Resume",
		label: "CV",
	},
	{
		value: "Offer",
		label: "Proposition d'embauche",
	},
	{
		value: "Contract",
		label: "Contrat",
	},
	{
		value: "Other",
		label: "Autre document",
	},
];

function openDocumentUpload(type = "Other") {
	selectedDocumentType.value = type;
	selectedFile.value = null;
	uploadError.value = "";
	showDocumentUpload.value = true;
}

function closeDocumentUpload() {
	if (uploadingDocument.value) {
		return;
	}

	showDocumentUpload.value = false;
	selectedFile.value = null;
	uploadError.value = "";

	if (fileInputRef.value) {
		fileInputRef.value.value = "";
	}
}

function onFileSelected(event) {
	const file = event.target.files?.[0];

	selectedFile.value = file || null;
	uploadError.value = "";
}

async function uploadDocument() {
	if (!selectedFile.value) {
		return;
	}

	uploadingDocument.value = true;
	uploadError.value = "";

	try {
		const formData = new FormData();

		formData.append("file", selectedFile.value);
		formData.append("doctype", "Job Applicant");
		formData.append("docname", applicant.data.name);
		formData.append("is_private", "1");

		const response = await fetch("/api/method/upload_file", {
			method: "POST",
			headers: {
				"X-Frappe-CSRF-Token": window.csrf_token,
			},
			body: formData,
		});

		const result = await response.json();

		if (!response.ok || result.exc) {
			throw new Error(
				result.message ||
					result.exc ||
					__("Unable to upload document"),
			);
		}

		const fileUrl = result.message?.file_url;
		const fileName = result.message?.name;

		if (!fileUrl) {
			throw new Error(__("The uploaded file URL is missing"));
		}

		// Enregistre le type choisi sur le File nouvellement créé
		if (fileName) {
			await frappeRequest({
				url: "frappe.client.set_value",
				params: {
					doctype: "File",
					name: fileName,
					fieldname: "document_type",
					value: selectedDocumentType.value,
				},
			});
		}

		// Ne toucher au champ resume_attachment que si on vient
		// d'ajouter le CV. Les autres types de documents restent
		// simplement rattachés au Job Applicant via le File ci-dessus,
		// et remonteront automatiquement dans documentsResource.
		if (selectedDocumentType.value === "Resume") {
			await frappeRequest({
				url: "frappe.client.set_value",
				params: {
					doctype: "Job Applicant",
					name: applicant.data.name,
					fieldname: "resume_attachment",
					value: fileUrl,
				},
			});

			await applicant.reload();
		}

		// Rafraîchir la liste des documents
		await documentsResource.reload();

		// Reset du formulaire
		selectedFile.value = null;
		selectedDocumentType.value = "Other";

		if (fileInputRef.value) {
			fileInputRef.value.value = "";
		}

		// Fermer le dialog
		showDocumentUpload.value = false;
	} catch (error) {
		console.error("Candidate document upload failed:", error);

		uploadError.value =
			error?.message || __("Unable to upload document");
	} finally {
		uploadingDocument.value = false;
	}
}

/* -------------------------------------------------------------------------- */
/* Helpers                                                                    */
/* -------------------------------------------------------------------------- */

function initials(name) {
	if (!name) {
		return "?";
	}

	return name
		.split(" ")
		.map((part) => part[0])
		.slice(0, 2)
		.join("")
		.toUpperCase();
}

function formatWhen(value) {
	if (!value) {
		return "";
	}

	return new Date(value).toLocaleString(undefined, {
		day: "numeric",
		month: "short",
		hour: "2-digit",
		minute: "2-digit",
	});
}

const documentTypeLabels = {
	Resume: __("CV"),
	Offer: __("Offer"),
	Contract: __("Contract"),
	Other: __("Document"),
};

function formatDocumentType(document) {
	// Source de vérité : le champ document_type stocké sur le File.
	if (document.document_type && documentTypeLabels[document.document_type]) {
		return documentTypeLabels[document.document_type];
	}

	// Filet de sécurité pour les anciens fichiers uploadés avant
	// l'introduction du champ document_type (devinette sur le nom).
	if (document.is_resume) {
		return __("CV");
	}

	const name = String(document.file_name || "").toLowerCase();

	if (
		name.includes("offre") ||
		name.includes("offer") ||
		name.includes("proposition")
	) {
		return __("Offer");
	}

	if (
		name.includes("contrat") ||
		name.includes("contract")
	) {
		return __("Contract");
	}

	return __("Document");
}

function documentBadgeTheme(document) {
	const type = document.document_type || (document.is_resume ? "Resume" : null);

	switch (type) {
		case "Resume":
			return "blue";
		case "Offer":
			return "orange";
		case "Contract":
			return "green";
		default:
			return "gray";
	}
}

/* -------------------------------------------------------------------------- */
/* Navigation                                                                 */
/* -------------------------------------------------------------------------- */

function openOnboarding() {
	if (!currentOnboarding.value) {
		return;
	}

	router.push({
		name: "OnboardingDetail",
		params: {
			name: currentOnboarding.value.name,
		},
	});
}

function backToRecruitment() {
	router.push({
		name: "Recruitment",
		params: {
			tab: "applicants",
		},
	});
}
</script>

<template>
	<BPage>
		<BHeader :title="__('Applicant')">
			<template #actions>
				<Button variant="subtle" @click="backToRecruitment">
					{{ __("Back to Applicants") }}
				</Button>
			</template>
		</BHeader>

		<div
			v-if="applicant.loading && !applicant.data"
			class="py-12 text-center text-ink-gray-5"
		>
			{{ __("Loading…") }}
		</div>

		<div
			v-else-if="applicant.data"
			data-area="recruitment"
			class="space-y-4 p-4"
		>
			<!-- ================================================================= -->
			<!-- Candidate header                                                   -->
			<!-- ================================================================= -->

			<div class="rounded-xl border border-outline-gray-2 bg-white p-5">
				<div class="flex flex-wrap items-start justify-between gap-4">
					<div class="flex items-center gap-4">
						<div
							class="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-surface-gray-2 text-lg font-semibold text-ink-gray-8"
						>
							{{ initials(applicant.data.applicant_name) }}
						</div>

						<div>
							<h1 class="text-xl font-semibold text-ink-gray-9">
								{{ applicant.data.applicant_name }}
							</h1>

							<p class="mt-1 flex items-center gap-1 text-sm text-ink-gray-5">
								<Mail class="h-3.5 w-3.5" />
								{{ applicant.data.email_id }}
							</p>

							<p class="mt-1 flex items-center gap-1 text-sm text-ink-gray-5">
								<Briefcase class="h-3.5 w-3.5" />
								{{ applicant.data.job_title }}
							</p>
						</div>
					</div>

					<StatusBadge :status="applicant.data.status" />
				</div>

				<!-- Next interview -->
				<div
					v-if="nextInterview && !currentOnboarding"
					class="mt-4 flex items-center gap-3 rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-3"
				>
					<CalendarClock class="h-5 w-5" />

					<div class="text-sm">
						<span class="font-medium text-ink-gray-9">
							{{ __("Next up") }}:
						</span>

						{{ nextInterview.interview_type }}

						—

						{{ formatWhen(nextInterview.scheduled_on) }}
					</div>
				</div>

				<!-- Offer -->
				<div
					v-if="latestOffer"
					class="mt-3 flex items-center gap-2 text-sm text-ink-gray-6"
				>
					{{ __("Offer") }}

					<StatusBadge :status="latestOffer.status" />

					<span>
						{{ formatWhen(latestOffer.offer_date) }}
					</span>
				</div>

				<!-- ============================================================= -->
				<!-- Documents                                                       -->
				<!-- ============================================================= -->

				<div class="mt-5 rounded-xl border border-outline-gray-2 bg-white">
					<div
						class="flex flex-col gap-3 border-b border-outline-gray-1 px-4 py-4 sm:flex-row sm:items-center sm:justify-between"
					>
						<div class="flex items-center gap-3">
							<div
								class="flex h-9 w-9 items-center justify-center rounded-lg bg-surface-gray-2"
							>
								<FileText class="h-5 w-5 text-ink-gray-7" />
							</div>

							<div>
								<h2 class="text-sm font-semibold text-ink-gray-9">
									{{ __("Documents") }}
								</h2>

								<p class="text-xs text-ink-gray-5">
									{{ __("CV, offer documents and other candidate files") }}
								</p>
							</div>
						</div>

						<div class="flex flex-wrap gap-2">
							<Button
								v-if="latestOffer"
								variant="subtle"
								@click="openDocumentUpload('Offer')"
							>
								<template #prefix>
									<FilePlus2 class="h-4 w-4" />
								</template>

								{{ __("Add offer") }}
							</Button>

							<Button
								variant="solid"
								@click="openDocumentUpload('Other')"
							>
								<template #prefix>
									<Upload class="h-4 w-4" />
								</template>

								{{ __("Add document") }}
							</Button>
						</div>
					</div>

					<!-- Documents loading -->
					<div
						v-if="documentsResource.loading && !displayedDocuments.length"
						class="p-8 text-center text-sm text-ink-gray-5"
					>
						{{ __("Loading documents…") }}
					</div>

					<!-- Documents -->
					<div
						v-else-if="displayedDocuments.length"
						class="divide-y divide-outline-gray-1"
					>
						<div
							v-for="document in displayedDocuments"
							:key="document.name"
							class="flex flex-col gap-3 px-4 py-4 sm:flex-row sm:items-center sm:justify-between"
						>
							<div class="flex min-w-0 items-center gap-3">
								<div
									class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-gray-2"
								>
									<FileText class="h-4 w-4 text-ink-gray-6" />
								</div>

								<div class="min-w-0">
									<div class="flex flex-wrap items-center gap-2">
										<p class="truncate text-sm font-medium text-ink-gray-9">
											{{ document.file_name }}
										</p>

										<BBadge :theme="documentBadgeTheme(document)">
											{{ formatDocumentType(document) }}
										</BBadge>
									</div>

									<p class="mt-0.5 text-xs text-ink-gray-5">
										{{
											document.is_resume
												? __("Candidate resume")
												: __("Attached document")
										}}
									</p>
								</div>
							</div>

							<a
								:href="document.file_url"
								target="_blank"
								rel="noopener"
								class="flex shrink-0 items-center justify-center gap-1.5 rounded-md px-3 py-2 text-xs font-medium text-ink-gray-7 hover:bg-surface-gray-2 hover:text-ink-gray-9"
							>
								{{ __("Open") }}

								<ExternalLink class="h-3.5 w-3.5" />
							</a>
						</div>
					</div>

					<!-- Empty -->
					<div
						v-else
						class="p-8 text-center"
					>
						<FileText class="mx-auto h-8 w-8 text-ink-gray-5" />

						<p class="mt-3 text-sm font-medium text-ink-gray-8">
							{{ __("No documents yet") }}
						</p>

						<p class="mt-1 text-xs text-ink-gray-5">
							{{ __("Add the candidate's CV, offer or other documents.") }}
						</p>
					</div>
				</div>

				<!-- ============================================================= -->
				<!-- Onboarding                                                      -->
				<!-- ============================================================= -->

				<div
					v-if="currentOnboarding"
					class="mt-5 rounded-lg border border-outline-gray-2 bg-white p-4"
				>
					<div class="flex items-center justify-between">
						<h2 class="text-sm font-semibold uppercase tracking-wide text-ink-gray-6">
							{{ __("Onboarding") }}
						</h2>

						<StatusBadge :status="currentOnboarding.boarding_status" />
					</div>

					<div class="mt-3 space-y-1 text-sm text-ink-gray-7">
						<p>
							{{ __("Employee") }}:

							<strong>
								{{ currentOnboarding.employee_name }}
							</strong>
						</p>

						<p v-if="currentOnboarding.date_of_joining">
							{{ __("Joining date") }}:

							{{ currentOnboarding.date_of_joining }}
						</p>
					</div>

					<!-- Progress -->
					<div v-if="totalTasks" class="mt-4">
						<div class="mb-2 flex justify-between text-sm">
							<span>
								{{ __("Progress") }}
							</span>

							<span>
								{{ completedTasks }} / {{ totalTasks }}
							</span>
						</div>

						<div class="h-2 overflow-hidden rounded bg-gray-200">
							<div
								class="h-full rounded bg-green-500 transition-all"
								:style="{
									width: `${onboardingProgress}%`,
								}"
							/>
						</div>
					</div>

					<!-- Tasks -->
					<div
						v-if="onboardingTasks.length"
						class="mt-5 space-y-2"
					>
						<h3 class="text-xs font-semibold uppercase tracking-wide text-ink-gray-6">
							{{ __("Tasks") }}
						</h3>

						<div
							v-for="task in onboardingTasks"
							:key="task.task"
							class="flex items-start gap-3 rounded-lg border border-outline-gray-2 p-3"
						>
							<CheckCircle2
								v-if="task.status === 'Completed'"
								class="mt-0.5 h-5 w-5 text-green-600"
							/>

							<Circle
								v-else
								class="mt-0.5 h-5 w-5 text-gray-400"
							/>

							<div>
								<p class="text-sm font-medium text-ink-gray-9">
									{{ task.name }}
								</p>

								<p class="text-xs text-ink-gray-5">
									{{ task.status || __("Pending") }}
								</p>
							</div>
						</div>

						<Button
							variant="solid"
							@click="openOnboarding"
						>
							{{ __("Open onboarding") }}
						</Button>
					</div>
				</div>
			</div>

			<!-- ================================================================= -->
			<!-- Interview timeline                                                 -->
			<!-- ================================================================= -->

			<div class="rounded-xl border border-outline-gray-2 bg-white p-5">
				<h2 class="mb-4 text-sm font-semibold uppercase tracking-wide text-ink-gray-6">
					{{ __("Interview timeline") }}
				</h2>

				<div
					v-if="interviews.loading"
					class="py-6 text-center text-sm text-ink-gray-5"
				>
					{{ __("Loading…") }}
				</div>

				<ol
					v-else-if="interviews.data?.length"
					class="space-y-5"
				>
					<li
						v-for="interview in interviews.data"
						:key="interview.name"
						class="flex items-center justify-between gap-4"
					>
						<div>
							<p class="font-medium text-ink-gray-9">
								{{ interview.interview_type }}
							</p>

							<p class="text-xs text-ink-gray-5">
								{{ interview.designation }}
							</p>
						</div>

						<div class="flex items-center gap-2">
							<span class="text-xs text-ink-gray-5">
								{{ formatWhen(interview.scheduled_on) }}
							</span>

							<StatusBadge :status="interview.status" />
						</div>
					</li>
				</ol>

				<p
					v-else
					class="py-6 text-center text-sm text-ink-gray-5"
				>
					{{ __("No interviews scheduled yet.") }}
				</p>
			</div>
		</div>

		<!-- =================================================================== -->
		<!-- Document upload dialog                                                -->
		<!-- =================================================================== -->

		<Dialog
			v-model="showDocumentUpload"
			:options="{
				title: __('Add candidate document'),
				size: 'md',
			}"
		>
			<template #body-content>
				<div class="space-y-5">
					<div>
						<label class="mb-2 block text-sm font-medium text-ink-gray-8">
							{{ __("Document type") }}
						</label>

						<select
							v-model="selectedDocumentType"
							class="w-full rounded-lg border border-outline-gray-2 bg-white px-3 py-2.5 text-sm text-ink-gray-9 outline-none focus:border-outline-gray-4"
						>
							<option
								v-for="type in documentTypes"
								:key="type.value"
								:value="type.value"
							>
								{{ __(type.label) }}
							</option>
						</select>
					</div>

					<div>
						<label class="mb-2 block text-sm font-medium text-ink-gray-8">
							{{ __("File") }}
						</label>

						<input
							ref="fileInputRef"
							type="file"
							class="block w-full rounded-lg border border-outline-gray-2 bg-white p-2 text-sm"
							@change="onFileSelected"
						/>

						<p
							v-if="selectedFile"
							class="mt-2 text-xs text-ink-gray-5"
						>
							{{ selectedFile.name }}
						</p>
					</div>

					<div
						v-if="uploadError"
						class="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"
					>
						{{ uploadError }}
					</div>
				</div>
			</template>

			<template #actions>
				<div class="flex justify-end gap-2">
					<Button
						variant="subtle"
						:disabled="uploadingDocument"
						@click="closeDocumentUpload"
					>
						{{ __("Cancel") }}
					</Button>

					<Button
						variant="solid"
						:loading="uploadingDocument"
						:disabled="!selectedFile"
						@click="uploadDocument"
					>
						<template #prefix>
							<Upload class="h-4 w-4" />
						</template>

						{{ __("Upload document") }}
					</Button>
				</div>
			</template>
		</Dialog>
	</BPage>
</template>