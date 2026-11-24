<script setup>
import { computed, ref } from "vue";
import { BAlert } from "dokos-ui";
import { createResource, frappeRequest, FileUploader, FormControl } from "frappe-ui";
import { ExternalLink, FilePlus2, FileText, Upload } from "lucide-vue-next";

const props = defineProps({
	applicantName: { type: String, required: true },
	resumeAttachment: { type: String, default: "" },
	showOfferAction: { type: Boolean, default: false },
});

const emit = defineEmits(["resume-updated"]);
const _ = (text) => text;

const documentsResource = createResource({
	url: "frappe.client.get_list",
	params: {
		doctype: "File",
		fields: ["name", "file_name", "file_url", "is_private", "document_type", "creation", "modified"],
		filters: { attached_to_doctype: "Job Applicant", attached_to_name: props.applicantName },
		order_by: "modified desc",
		limit_page_length: 100,
	},
	auto: true,
});

const showDocumentUpload = ref(false);
const selectedDocumentType = ref("Other");
const uploadError = ref("");
const documentTypes = [
	{ value: "Resume", label: _("CV") },
	{ value: "Offer", label: _("Proposition d'embauche") },
	{ value: "Contract", label: _("Contrat") },
	{ value: "Other", label: _("Autre document") },
];

const resumeDocument = computed(() => {
	if (!props.resumeAttachment) return null;
	return {
		name: "resume_attachment",
		file_name: props.resumeAttachment.split("/").pop() || _("Resume"),
		file_url: props.resumeAttachment,
		document_type: "Resume",
		is_resume: true,
	};
});

const displayedDocuments = computed(() => {
	const result = [];
	const seen = new Set();
	const addDocument = (document) => {
		if (!document) return;
		const key = String(document.file_url || document.file_name || "").trim().toLowerCase();
		if (!key || seen.has(key)) return;
		seen.add(key);
		result.push(document);
	};
	(documentsResource.data || []).forEach(addDocument);
	addDocument(resumeDocument.value);
	return result;
});

function openDocumentUpload(type = "Other") {
	selectedDocumentType.value = type;
	uploadError.value = "";
	showDocumentUpload.value = true;
}

function closeDocumentUpload() {
	showDocumentUpload.value = false;
	uploadError.value = "";
}

async function onDocumentUploaded(file) {
	uploadError.value = "";
	try {
		if (file?.name) {
			await frappeRequest({
				url: "frappe.client.set_value",
				params: { doctype: "File", name: file.name, fieldname: "document_type", value: selectedDocumentType.value },
			});
		}
		if (selectedDocumentType.value === "Resume" && file?.file_url) {
			await frappeRequest({
				url: "frappe.client.set_value",
				params: {
					doctype: "Job Applicant",
					name: props.applicantName,
					fieldname: "resume_attachment",
					value: file.file_url,
				},
			});
			emit("resume-updated");
		}
		await documentsResource.reload();
		showDocumentUpload.value = false;
	} catch (error) {
		console.error("Candidate document upload failed:", error);
		uploadError.value = error?.message || _("Unable to upload document");
	}
}

function onDocumentUploadError(error) {
	console.error("Candidate document upload failed:", error);
	uploadError.value = error?.message || _("Unable to upload document");
}

const documentTypeLabels = {
	Resume: _("CV"),
	Offer: _("Proposition d'embauche"),
	Contract: _("Contrat"),
	Other: _("Document"),
};

function formatDocumentType(document) {
	if (document.document_type && documentTypeLabels[document.document_type]) return documentTypeLabels[document.document_type];
	if (document.is_resume) return _("CV");
	const name = String(document.file_name || "").toLowerCase();
	if (name.includes("offre") || name.includes("offer") || name.includes("proposition")) return _("Proposition d'embauche");
	if (name.includes("contrat") || name.includes("contract")) return _("Contrat");
	if (name.includes("cv") || name.includes("resume")) return _("CV");
	return _("Document");
}

function documentBadgeTheme(document) {
	const type = document.document_type || (document.is_resume ? "Resume" : null);
	return ({ Resume: "blue", Offer: "orange", Contract: "green" })[type] || "gray";
}
</script>

<template>
	<section class="mt-5 rounded-xl border border-outline-gray-2 bg-[var(--surface-white)]" aria-labelledby="applicant-documents-title">
		<header class="flex flex-col gap-3 border-b border-outline-gray-1 px-4 py-4 sm:flex-row sm:items-center sm:justify-between">
			<div class="flex items-center gap-3">
				<div class="flex h-9 w-9 items-center justify-center rounded-lg bg-surface-gray-2"><FileText class="h-5 w-5 text-ink-gray-7" /></div>
				<div>
					<h2 id="applicant-documents-title" class="text-sm font-semibold text-ink-gray-9">{{ _("Documents") }}</h2>
					<p class="text-xs text-ink-gray-5">{{ _("CV, offer documents and other candidate files") }}</p>
				</div>
			</div>
			<div class="flex flex-wrap gap-2">
				<Button v-if="showOfferAction" variant="subtle" @click="openDocumentUpload('Offer')"><template #prefix><FilePlus2 class="h-4 w-4" /></template>{{ _("Add offer") }}</Button>
				<Button variant="solid" @click="openDocumentUpload('Other')"><template #prefix><Upload class="h-4 w-4" /></template>{{ _("Add document") }}</Button>
			</div>
		</header>
		<div v-if="documentsResource.loading && !displayedDocuments.length" class="p-8 text-center text-sm text-ink-gray-5">{{ _("Loading documents…") }}</div>
		<div v-else-if="displayedDocuments.length" class="divide-y divide-outline-gray-1">
			<div v-for="document in displayedDocuments" :key="document.name" class="flex items-center justify-between gap-4 px-4 py-3 transition-colors hover:bg-surface-gray-1">
				<div class="flex min-w-0 items-center gap-3">
					<div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-gray-2"><FileText class="h-4 w-4 text-ink-gray-6" /></div>
					<div class="min-w-0"><div class="flex flex-wrap items-center gap-2"><p class="truncate text-sm font-medium text-ink-gray-9">{{ document.file_name || _("Document") }}</p><BBadge :theme="documentBadgeTheme(document)">{{ formatDocumentType(document) }}</BBadge></div></div>
				</div>
				<a v-if="document.file_url" :href="document.file_url" target="_blank" rel="noopener" class="flex shrink-0 items-center gap-1 rounded-md px-2 py-1.5 text-xs font-medium text-ink-gray-6 hover:bg-surface-gray-2 hover:text-ink-gray-9">{{ _("Open") }}<ExternalLink class="h-3.5 w-3.5" /></a>
			</div>
		</div>
		<div v-else class="p-8 text-center"><FileText class="mx-auto h-8 w-8 text-ink-gray-5" /><p class="mt-3 text-sm font-medium text-ink-gray-8">{{ _("No documents") }}</p><p class="mt-1 text-xs text-ink-gray-5">{{ _("No documents are attached to this candidate yet.") }}</p></div>
	</section>

	<Dialog v-model="showDocumentUpload" :title="_('Add candidate document')" size="md">
		<template #default>
			<div class="space-y-5">
				<FormControl type="select" :label="_('Document type')" v-model="selectedDocumentType" :options="documentTypes" />
				<div><label class="mb-2 block text-sm font-medium text-ink-gray-8">{{ _("File") }}</label>
					<FileUploader :upload-args="{ doctype: 'Job Applicant', docname: applicantName, private: true }" @success="onDocumentUploaded" @failure="onDocumentUploadError">
						<template #default="{ progress, uploading, openFileSelector }"><Button variant="subtle" :loading="uploading" @click="openFileSelector"><template #prefix><Upload class="h-4 w-4" /></template>{{ uploading ? `${_("Uploading…")} ${progress}%` : _("Choose a file") }}</Button></template>
					</FileUploader>
				</div>
				<BAlert v-if="uploadError" theme="red" variant="soft" size="sm">{{ uploadError }}</BAlert>
			</div>
		</template>
		<template #actions><div class="flex justify-end gap-2"><Button variant="subtle" @click="closeDocumentUpload">{{ _("Close") }}</Button></div></template>
	</Dialog>
</template>
