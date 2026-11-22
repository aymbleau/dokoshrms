<script setup>
// "My documents" — the employee's own side of the vault, plus the employer's side
// held about them. Read-only for the employer's side; the employee can file their
// own documents but not edit or remove what is already on record.
//
// Which documents appear at all is decided server-side by the row-level permissions
// on Employee Vault Document, so nothing confidential reaches this page.
import { computed, ref, watch } from "vue";
import { createResource } from "frappe-ui";
import SectionCard from "@/components/SectionCard.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import ResourceFormDialog from "@/components/area/ResourceFormDialog.vue";
import { formatDate } from "@/utils/format";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";

const myDocuments = createResource({ url: "hrms.api.dokosrh.get_my_documents", auto: true });
const showUpload = ref(false);
const documents = computed(() => myDocuments.data?.documents || []);
const missingEmployee = computed(() => myDocuments.data?.missing_employee || []);
const missingEmployer = computed(() => myDocuments.data?.missing_employer || []);
const employee = computed(() => myDocuments.data?.employee);
const mine = computed(() => documents.value.filter((doc) => doc.side === "Employee"));
const fromEmployer = computed(() => documents.value.filter((doc) => doc.side === "Employer"));
const selectedDocumentType = ref(null);
const documentTypeRules = ref(null);
const documentTypeRulesResource = createResource({
	url: "hrms.api.dokosrh.get_employee_document_type",
});

const documentFieldVisibility = computed(() => {
	if (!selectedDocumentType.value) return {};

	return {
		side: false,
		has_expiry: false,
		valid_until: Boolean(documentTypeRules.value?.has_expiry),
	};
});

watch(selectedDocumentType, async (documentType) => {
	documentTypeRules.value = null;

	if (!documentType) return;

	await documentTypeRulesResource.fetch({
		document_type: documentType,
	});

	documentTypeRules.value = documentTypeRulesResource.data;
});

function openUpload(documentType) {
	selectedDocumentType.value = documentType;
	showUpload.value = true;
}

function onFiled() {
	showUpload.value = false;
	selectedDocumentType.value = null;
	myDocuments.reload();
}
</script>

<template>
	<BPage>
		<BHeader :title="__('My Documents')">
			<template #title>
				<div class="flex items-center gap-2">
				<AppBackButton :to="{ name: 'Home' }" />
				<AppBreadcrumbs :items="[{ label: __('My Space'), route: { name: 'Home' } }, { label: __('My Documents') }]" />
				</div>
			</template>
			<template #actions>
				<Button v-if="employee" variant="solid" @click="showUpload = true">
					{{ __("Add a document") }}
				</Button>
			</template>
		</BHeader>

		<div class="space-y-4">
			<AppEmptyState
				v-if="!myDocuments.loading && !employee"
				icon="lucide-user-x"
				:title="__('No employee record')"
				:description="__('Your user account is not linked to an employee file yet.')"
			/>

			<template v-else>
				<!-- What the employee still owes. Only their own side is listed: employer
				     documents are the company's to produce, not theirs to supply. -->

				<!-- Documents que l'employé doit fournir -->
				<SectionCard v-if="missingEmployee.length" :title="__('Still to provide')">
					<ul class="divide-y divide-outline-gray-1">
						<li
							v-for="row in missingEmployee"
							:key="row.document_type"
							class="flex items-center justify-between gap-4 py-3"
						>
							<div class="min-w-0">
								<p class="text-sm font-medium text-ink-gray-8">
									{{ row.document_type }}
								</p>

								<p class="text-xs text-ink-gray-5">
									{{ __("Required document") }}
								</p>
							</div>

							<div class="flex items-center gap-3">
								<BBadge theme="orange">
									{{ __("Missing") }}
								</BBadge>

								<Button variant="subtle" @click="openUpload(row.document_type)">
									{{ __("Add") }}
								</Button>
							</div>
						</li>
					</ul>
				</SectionCard>

				<!-- Documents que l'employeur doit fournir -->
				<SectionCard v-if="missingEmployer.length" :title="__('Waiting for my employer')">
					<ul class="divide-y divide-outline-gray-1">
						<li
							v-for="row in missingEmployer"
							:key="row.document_type"
							class="flex items-center justify-between gap-4 py-3"
						>
							<div class="min-w-0">
								<p class="text-sm font-medium text-ink-gray-8">
									{{ row.document_type }}
								</p>

								<p class="text-xs text-ink-gray-5">
									{{ __("Required document") }}
								</p>
							</div>

							<BBadge theme="blue">
								{{ __("Waiting") }}
							</BBadge>
						</li>
					</ul>
				</SectionCard>

				<SectionCard :title="__('Documents I provided')">
					<AppEmptyState
						v-if="!mine.length"
						icon="lucide-file-text"
						:title="__('Nothing filed yet')"
						:description="
							__('Add your identity document, proof of address and bank details.')
						"
					/>
					<ul v-else class="divide-y divide-outline-gray-1">
						<li
							v-for="doc in mine"
							:key="doc.name"
							class="flex flex-wrap items-center justify-between gap-2 py-2"
						>
							<div class="min-w-0">
								<p class="truncate text-sm text-ink-gray-8">
									{{ doc.document_type }}
								</p>
								<p v-if="doc.valid_until" class="text-xs text-ink-gray-5">
									{{ __("Valid until") }} {{ formatDate(doc.valid_until) }}
								</p>
							</div>
							<a
								:href="doc.file"
								target="_blank"
								rel="noopener"
								class="rounded text-sm text-ink-gray-7 underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
								:aria-label="`${__('Open')} ${doc.document_type}`"
							>
								{{ __("Open") }}
							</a>
						</li>
					</ul>
				</SectionCard>

				<SectionCard :title="__('Documents from my employer')">
					<AppEmptyState
						v-if="!fromEmployer.length"
						icon="lucide-lock"
						:title="__('Nothing here yet')"
						:description="
							__('Your contract, certificates and payslips will appear here.')
						"
					/>
					<ul v-else class="divide-y divide-outline-gray-1">
						<li
							v-for="doc in fromEmployer"
							:key="doc.name"
							class="flex flex-wrap items-center justify-between gap-2 py-2"
						>
							<div class="min-w-0">
								<p class="truncate text-sm text-ink-gray-8">
									{{ doc.document_type }}
								</p>
								<p class="text-xs text-ink-gray-5">
									{{ formatDate(doc.creation) }}
								</p>
							</div>
							<a
								:href="doc.file"
								target="_blank"
								rel="noopener"
								class="rounded text-sm text-ink-gray-7 underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
								:aria-label="`${__('Open')} ${doc.document_type}`"
							>
								{{ __("Open") }}
							</a>
						</li>
					</ul>
				</SectionCard>
			</template>
		</div>

		<ResourceFormDialog
			v-model="showUpload"
			doctype="Employee Vault Document"
			:defaults="{
				employee: employee,
				document_type: selectedDocumentType,
			}"
			:fieldVisibility="{
				naming_series: false,
				side: false,
				has_expiry: false,
				is_confidential: false,
				uploaded_by: false,
				employee_name: false,
				file: false,
				valid_until: Boolean(documentTypeRules?.has_expiry),
			}"
			:fieldReadOnly="{
				employee: true,
				document_type: true,
				employee_name: true,
			}"
			@submitted="onFiled"
		/>
	</BPage>
</template>
