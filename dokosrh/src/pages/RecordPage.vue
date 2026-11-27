<script setup>
// The record page: one component that renders ANY allow-listed doctype.
//
// Layout comes from the server (sections grouped by the doctype's own Tab and
// Section Breaks); the curated registry in data/recordViews.js adds what meta
// cannot know — which figures matter, and which OTHER doctypes give this record
// its context. A doctype with no registry entry still gets a real page.
//
// Editing happens here, section by section, and only one section at a time. That
// single rule is what keeps dirty-tracking, discard prompts and the concurrency
// token simple. Creation is NOT here — it stays in a dialog on the list.
import { computed, defineAsyncComponent, ref, watch, onBeforeUnmount, onMounted } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import { createListResource, createResource, Dialog, toast } from "frappe-ui";
import { BButton, BIcon } from "dokos-ui";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import AppErrorState from "@/components/AppErrorState.vue";
import RecordChildTable from "@/components/record/RecordChildTable.vue";
import RecordActivitySidebar from "@/components/record/RecordActivitySidebar.vue";
import RecordComments from "@/components/record/RecordComments.vue";
import RecordFigures from "@/components/record/RecordFigures.vue";
import RecordHero from "@/components/record/RecordHero.vue";
import RecordRelatedPanel from "@/components/record/RecordRelatedPanel.vue";
import RecordSections from "@/components/record/RecordSections.vue";
import RecordSignature from "@/components/record/RecordSignature.vue";
import RecordWorkflowActions from "@/components/record/RecordWorkflowActions.vue";
import AppraisalWorkflowActions from "@/components/record/AppraisalWorkflowActions.vue";
import ResourceFormDialog from "@/components/area/ResourceFormDialog.vue";
import { fetchRecord, recordFigures, recordResource, saveRecord } from "@/data/record";
import { areaOfDoctype } from "@/data/palette";
import { recordView } from "@/data/recordViews";
import { doctypeFromSlug } from "@/utils/recordRoute";
import { session } from "@/data/session";
import OwnExpenseDetail from "@/components/expense/OwnExpenseDetail.vue";
import ExpenseClaimApprovalDetail from "@/components/expense/ExpenseClaimApprovalDetail.vue";
import ExpenseClaimAccountingDetails from "@/components/expense/ExpenseClaimAccountingDetails.vue";
import PerformanceTaskEditor from "@/components/performance/PerformanceTaskEditor.vue";
import { errorMessage } from "@/utils/errors";

const ExpenseClaimDialog = defineAsyncComponent(
	() => import("@/components/expense/ExpenseClaimDialog.vue"),
);

const route = useRoute();
const router = useRouter();

const doctype = computed(() => doctypeFromSlug(route.params.slug));
const name = computed(() => route.params.name);
const record = computed(() => recordResource.data || null);
const view = computed(() => (doctype.value ? recordView(doctype.value) : {}));
const areaKey = computed(() => (doctype.value ? areaOfDoctype[doctype.value] || null : null));
const approvalDoctypes = [
	"Leave Application",
	"Expense Claim",
	"Shift Request",
	"Attendance Request",
	"Employee Checkin Correction Request",
];
const isApprovalRecord = computed(() => approvalDoctypes.includes(doctype.value));
// Mirror of SIGNABLE_DOCTYPES in hrms/integrations/esignature.py: only these
// pages ask the server for a signature panel.
const SIGNABLE_DOCTYPES = ["Job Offer", "Employment Contract", "Appointment Letter"];
const isSignableRecord = computed(() => SIGNABLE_DOCTYPES.includes(doctype.value));
const isExpenseClaim = computed(() => doctype.value === "Expense Claim");

const editing = ref(null); // section key currently being edited, or null
const saving = ref(false);
const saveError = ref("");
const sectionsRef = ref(null);

// Doctypes whose right column needs something a generic field/related panel
// cannot render. One level up from per-tab customisation (per doctype).
// Interview now uses BESPOKE_PAGES instead.
const BESPOKE_PANELS = {};
const bespokePanel = computed(() => BESPOKE_PANELS[doctype.value] || null);

// Doctypes whose entire page is replaced by a bespoke component rather than
// the default hero + sections + child-tables + related layout.
const BESPOKE_PAGES = {
	Employee: defineAsyncComponent(() => import("@/components/employee/EmployeeDetail.vue")),
	"Employee Skill Map": defineAsyncComponent(
		() => import("@/components/employee/EmployeeSkillsTab.vue"),
	),
	Interview: defineAsyncComponent(() => import("@/components/interview/InterviewDetail.vue")),
	"Training Request": defineAsyncComponent(
		() => import("@/components/training/TrainingRequestDetail.vue"),
	),
	"Training Event": defineAsyncComponent(
		() => import("@/components/training/TrainingEventDetail.vue"),
	),
};
const bespokePage = computed(() =>
	record.value?.participant_view ? null : BESPOKE_PAGES[doctype.value] || null,
);

// Bespoke pages that render their own richer sidebar inside the page keep the
// generic comments+versions column out, along with the grid column it lives in.
const BESPOKE_WITH_OWN_SIDEBAR = ["Employee", "Interview", "Training Request", "Training Event"];
const usesGenericActivity = computed(() => !BESPOKE_WITH_OWN_SIDEBAR.includes(doctype.value));

// Bumped after a bespoke panel changes related data server-side (e.g. a new
// Interview Feedback), to force the "Feedback" related panel to refetch — it has
// no reload hook of its own, only a record.name watcher.
const relatedRefreshToken = ref(0);
function onBespokePanelRefresh() {
	recordResource.reload();
	relatedRefreshToken.value++;
}

// Interview doctype's title_field is `job_applicant` (a Link), which resolves to
// the email address used as the Job Applicant's name. We fetch the human name
// (applicant_name) to use as the hero title instead.
const interviewCandidate = createListResource({
	doctype: "Job Applicant",
	fields: ["applicant_name"],
	filters: { name: record.value?.job_applicant || "" },
	auto: !!record.value?.job_applicant,
	pageLength: 1,
});

// Every field across every section, flattened — the hero, the figures and the
// related-panel filters all address fields by name without caring about layout.
const values = computed(() => {
	const flat = {};
	for (const section of record.value?.sections || []) {
		for (const field of section.fields) flat[field.fieldname] = field.value;
	}
	return flat;
});

// The record as the registry's filters(record) callbacks expect it: field values
// plus `name`, so a panel can exclude the record it is displayed on.
// A claim is shown in its self-service layout whenever it is the session
// employee's own, HR users included: nobody pays out their own claim.
const isOwnExpense = computed(
	() =>
		doctype.value === "Expense Claim" &&
		!!session.user &&
		!!session.employee?.name &&
		values.value.employee === session.employee.name,
);
const isHROwnedExpenseView = computed(() => isExpenseClaim.value && session.isHR && !isOwnExpense.value);
const isOwnAppraisal = computed(
	() => doctype.value === "Appraisal" && !session.isHR && values.value.employee === session.employee?.name,
);
const isAssignedFeedbackRecord = computed(
	() => doctype.value === "Employee Performance Feedback" && !session.isHR && values.value.reviewer === session.employee?.name,
);
const isSelfAppraisal = computed(
	() => isOwnAppraisal.value && record.value?.docstatus === 0 && Number(values.value.self_score || 0) === 0,
);
const isAssignedFeedback = computed(() => isAssignedFeedbackRecord.value && record.value?.docstatus === 0);
const isOwnPerformanceRecord = computed(() => isOwnAppraisal.value || isAssignedFeedbackRecord.value);
const isPerformanceTask = computed(() => isSelfAppraisal.value || isAssignedFeedback.value);

const recordContext = computed(() => ({ ...values.value, name: record.value?.name }));

// The registry can override which field drives the record's display title (e.g.
// Training Plan uses plan_name, not the doctype's default title_field).
const heroTitle = computed(() => {
	const field = view.value.hero?.title;
	if (field && values.value[field]) return values.value[field];
	// For Interview: use the candidate's full name instead of the email
	if (doctype.value === "Interview" && interviewCandidate.data?.[0]?.applicant_name) {
		return interviewCandidate.data[0].applicant_name;
	}
	return record.value?.title || __("Record");
});
const pageTitle = computed(() => (isExpenseClaim.value ? __("Expense Claim") : heroTitle.value));

const sections = computed(() => {
	const all = record.value?.sections || [];
	const config = view.value.sections || {};
	const hidden = new Set(config.hide || []);
	const visible = all.filter((s) => !hidden.has(s.key));
	const renamed = visible.map((s) => ({
		...s,
		label: config.rename?.[s.key] ?? s.label,
	}));
	if (!config.order?.length) return renamed;
	// Explicit order first, then anything the registry did not mention — so a new
	// section added upstream shows up instead of silently vanishing.
	const rank = new Map(config.order.map((key, index) => [key, index]));
	return [...renamed].sort(
		(a, b) =>
			(rank.get(a.key) ?? Number.MAX_SAFE_INTEGER) -
			(rank.get(b.key) ?? Number.MAX_SAFE_INTEGER),
	);
});

// Shift Assignments allow status and end_date changes after submission.
const canEdit = computed(
	() =>
		!!record.value &&
		!isOwnPerformanceRecord.value &&
		record.value.permissions?.write &&
		(record.value.docstatus === 0 ||
			(doctype.value === "Shift Assignment" && record.value.docstatus === 1)),
);
const dialogEditableDoctypes = ["Appraisal", "Shift Assignment"];
const hasResourceEditor = computed(() => dialogEditableDoctypes.includes(doctype.value));

const deskUrl = computed(() => {
	if (!doctype.value || !record.value) return null;
	const slug = doctype.value.toLowerCase().split(" ").join("-");
	return `/app/${slug}/${encodeURIComponent(record.value.name)}`;
});

const expenseClaimDialog = ref(null);
const resourceEditorOpen = ref(false);

async function onResourceEditorSaved() {
	await recordResource.reload();
	toast.success(doctype.value === "Appraisal" ? __("Evaluation saved") : __("Saved"));
}

const campaignMethod = createResource({ url: "frappe.client.run_doc_method" });
const campaignResults = ref(null);
const showCampaignResults = ref(false);
const isFeedbackCampaign = computed(() => doctype.value === "Feedback Campaign");
const canManageFeedbackCampaign = computed(
	() => isFeedbackCampaign.value && !!record.value?.permissions?.write,
);

async function runFeedbackCampaignMethod(method) {
	try {
		const response = await campaignMethod.submit({
			dt: "Feedback Campaign",
			dn: name.value,
			method,
		});

		if (method === "get_results") {
			campaignResults.value =
				response?.message ?? response?.data?.message ?? response?.data ?? response;
			showCampaignResults.value = true;
			return;
		}

		toast.success(
			method === "launch"
				? __("Feedback campaign launched")
				: __("Feedback campaign cancelled"),
		);
		fetchRecord(doctype.value, name.value);
	} catch (error) {
		toast.error(errorMessage(error) || __("Could not update the feedback campaign"));
	}
}

function cancelFeedbackCampaign() {
	if (window.confirm(__("Cancel this campaign and remove pending feedback drafts?"))) {
		runFeedbackCampaignMethod("cancel_campaign");
	}
}

function onEditExpenseClaim(name) {
	if (expenseClaimDialog.value) {
		expenseClaimDialog.value.openDraft(name);
	}
}

async function onExpenseClaimSubmitted() {
	await refreshExpenseClaim();
	toast.success(__("Expense claim updated"));
}

async function refreshExpenseClaim() {
	await recordResource.reload();
	recordFigures.fetch({ doctype: doctype.value, name: record.value.name }).catch(() => {});
	relatedRefreshToken.value++;
}

const isDirty = () => {
	if (!editing.value) return false;
	return !!sectionsRef.value?.isDirty();
};

function confirmDiscard() {
	// eslint-disable-next-line no-alert -- a native confirm is the only blocking
	// prompt available; frappe-ui's Dialog cannot gate a synchronous navigation.
	return window.confirm(__("You have unsaved changes. Discard them?"));
}

function startEdit(key) {
	if (editing.value === key) return;
	if (isDirty() && !confirmDiscard()) return;
	saveError.value = "";
	editing.value = key;
}

function cancelEdit() {
	saveError.value = "";
	editing.value = null;
}

async function onSectionSave({ values: changed }) {
	saveError.value = "";
	saving.value = true;
	try {
		await saveRecord.submit({
			doctype: doctype.value,
			name: record.value.name,
			values: changed,
			// Optimistic concurrency: section-scoped edits send few fields, so
			// without this two people editing two sections would clobber silently.
			modified: record.value.modified,
		});
		// Full refetch rather than an optimistic patch: validate() may rewrite
		// fields the user never touched, and figures like total_leave_days or
		// leave_balance are computed server-side.
		await recordResource.reload();
		recordFigures.fetch({ doctype: doctype.value, name: record.value.name }).catch(() => {});
		editing.value = null;
		toast.success(__("Saved"));
	} catch {
		saveError.value = errorMessage(saveRecord.error) || __("Could not save");
	} finally {
		saving.value = false;
	}
}

function warnOnUnload(event) {
	if (!isDirty()) return;
	event.preventDefault();
	event.returnValue = "";
}

onMounted(() => window.addEventListener("beforeunload", warnOnUnload));
onBeforeUnmount(() => window.removeEventListener("beforeunload", warnOnUnload));

onBeforeRouteLeave(() => {
	if (!isDirty()) return true;
	return confirmDiscard();
});

watch(
	() => [route.params.slug, route.params.name],
	() => {
		editing.value = null;
		saveError.value = "";
		if (!doctype.value) return;
		fetchRecord(doctype.value, name.value);
	},
	{ immediate: true },
);
</script>

<template>
	<BPage>
		<BHeader v-if="isOwnExpense" :title="__('Expense claim')">
			<template #title>
				<div class="space-y-2">
					<AppBackButton
						:to="{ name: 'MyExpenses' }"
						:label="__('My expense claims')"
					/>
					<AppBreadcrumbs
						:items="[
							{ label: __('My Space'), route: { name: 'Home' } },
							{ label: __('Expenses'), route: { name: 'MyExpenses' } },
							{ label: record.name || __('Expense Claim') },
						]"
					/>
				</div>
			</template>
		</BHeader>
		<BHeader v-else-if="usesGenericActivity" :title="pageTitle">
			<template #title>
				<div class="flex items-center gap-2">
					<AppBackButton
						v-if="isHROwnedExpenseView"
						:to="{ name: 'ExpensesAdmin', params: { tab: 'claims' } }"
						:label="__('Expense claims')"
					/>
					<AppBackButton v-else />
					<AppBreadcrumbs
						:items="isHROwnedExpenseView
							? [
								{ label: __('HR'), route: { name: 'HR' } },
								{ label: __('Expense claims'), route: { name: 'ExpensesAdmin', params: { tab: 'claims' } } },
								{ label: record.name },
							]
							: [
								{ label: isApprovalRecord || isOwnPerformanceRecord ? __('My Space') : __('HR'), route: { name: isApprovalRecord || isOwnPerformanceRecord ? 'Home' : 'HR' } },
								...(isApprovalRecord ? [{ label: __('My Approvals'), route: { name: 'Approvals', params: { tab: 'pending' } } }] : []),
								{ label: heroTitle },
							]"
					/>
				</div>
			</template>
			<Button
				v-if="deskUrl && !isApprovalRecord && !hasResourceEditor && !isOwnPerformanceRecord"
				:link="deskUrl"
				variant="solid"
			>
				{{ __("Edit") }}
			</Button>
			<PerformanceTaskEditor
				v-if="record && isPerformanceTask"
				:doctype="doctype"
				:record="record"
				:values="values"
				@saved="recordResource.reload()"
			/>
			<Button
				v-if="hasResourceEditor && canEdit"
				variant="solid"
				@click="resourceEditorOpen = true"
			>
				{{ doctype === 'Appraisal' ? __("Edit evaluation") : __("Edit") }}
			</Button>
			<Button
				v-if="canManageFeedbackCampaign && values.status === 'Draft'"
				variant="solid"
				:loading="campaignMethod.loading"
				@click="runFeedbackCampaignMethod('launch')"
			>
				{{ __("Launch campaign") }}
			</Button>
			<Button
				v-if="canManageFeedbackCampaign && values.launched_on"
				variant="subtle"
				:loading="campaignMethod.loading"
				@click="runFeedbackCampaignMethod('get_results')"
			>
				{{ __("View results") }}
			</Button>
			<Button
				v-if="canManageFeedbackCampaign && values.status === 'In Progress'"
				variant="subtle"
				:disabled="campaignMethod.loading"
				@click="cancelFeedbackCampaign"
			>
				{{ __("Cancel campaign") }}
			</Button>
		</BHeader>

		<Dialog v-model="showCampaignResults" :title="__('360° Campaign Results')" size="3xl">
			<template #default>
				<div v-if="campaignResults" class="space-y-4">
					<p class="text-sm text-ink-gray-6">
						{{ __("Responses received") }}: {{ campaignResults.received }} /
						{{ campaignResults.expected }}
						<span v-if="campaignResults.is_anonymous" class="ml-2">{{
							__("Anonymous results")
						}}</span>
					</p>
					<div class="overflow-x-auto rounded-5 border border-outline-gray-1">
						<table class="w-full text-sm">
							<thead class="bg-surface-gray-1 text-left text-ink-gray-6">
								<tr>
									<th class="px-3 py-2">{{ __("Relationship") }}</th>
									<th class="px-3 py-2 text-right">{{ __("Responses") }}</th>
									<th class="px-3 py-2 text-right">{{ __("Average score") }}</th>
									<th v-if="!campaignResults.is_anonymous" class="px-3 py-2">
										{{ __("Reviewers") }}
									</th>
								</tr>
							</thead>
							<tbody class="divide-y divide-outline-gray-1">
								<tr
									v-for="result in campaignResults.results"
									:key="result.relationship"
								>
									<td class="px-3 py-2">{{ result.relationship }}</td>
									<td class="px-3 py-2 text-right tabular-nums">
										{{ result.responses }}
									</td>
									<td class="px-3 py-2 text-right tabular-nums">
										{{ result.average_score }}
									</td>
									<td v-if="!campaignResults.is_anonymous" class="px-3 py-2">
										{{
											result.reviewers
												.map(
													(reviewer) =>
														reviewer.reviewer_name ||
														reviewer.reviewer,
												)
												.join(", ")
										}}
									</td>
								</tr>
								<tr v-if="!campaignResults.results?.length">
									<td
										:colspan="campaignResults.is_anonymous ? 3 : 4"
										class="px-3 py-6 text-center text-ink-gray-5"
									>
										{{ __("No submitted feedback yet") }}
									</td>
								</tr>
							</tbody>
						</table>
					</div>
				</div>
			</template>
		</Dialog>

		<AppEmptyState
			v-if="!doctype"
			icon="lucide-file-question"
			:title="__('Unknown record type')"
			:description="__('This kind of record has no page here yet.')"
		/>
		<div
			v-else-if="recordResource.loading && !record"
			class="py-8 text-center text-ink-gray-5"
		>
			{{ __("Loading…") }}
		</div>
		<AppErrorState
			v-else-if="recordResource.error"
			:error="recordResource.error"
			@retry="fetchRecord(doctype, name)"
		/>
		<AppEmptyState
			v-else-if="!record"
			icon="lucide-file-x"
			:title="__('Record not found')"
			:description="__('This record could not be loaded.')"
		/>

		<div v-else-if="isOwnExpense" class="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_300px]">
			<div class="min-w-0 space-y-4">
				<OwnExpenseDetail
					:key="record.name"
					:record="record"
					:values="values"
					@edit="onEditExpenseClaim(record.name)"
				/>
				<RecordComments
					v-if="!record.participant_view"
					:doctype="doctype"
					:name="record.name"
				/>
			</div>
			<RecordActivitySidebar :doctype="doctype" :name="record.name" />
		</div>

		<div v-else :data-area="areaKey" class="space-y-4">
			<RecordHero
				v-if="!bespokePage"
				:record="record"
				:view="view"
				:values="values"
				:title="pageTitle"
			/>

			<RecordFigures
				v-if="!bespokePage"
				:figures="
					record.participant_view
						? (view.figures || []).filter((figure) => figure.key !== 'cost')
						: view.figures || []
				"
				:values="values"
				:server-figures="recordFigures.data || {}"
				:currency="values.currency"
				:loading="recordResource.loading"
			/>

			<RecordWorkflowActions
				v-if="!bespokePage && isApprovalRecord && !isExpenseClaim"
				:record="record"
				:values="values"
				:reload="refreshExpenseClaim"
				@edit-expense-claim="onEditExpenseClaim"
			/>
			<AppraisalWorkflowActions
				v-if="!bespokePage && doctype === 'Appraisal'"
				:record="record"
				:reload="() => recordResource.reload()"
			/>
			<ExpenseClaimApprovalDetail
				v-if="!bespokePage && doctype === 'Expense Claim' && !isOwnExpense"
				:key="record.name"
				:record="record"
				:values="values"
			/>
			<RecordWorkflowActions
				v-if="!bespokePage && isExpenseClaim && !isOwnExpense"
				:record="record"
				:values="values"
				:reload="refreshExpenseClaim"
				@edit-expense-claim="onEditExpenseClaim"
			/>

			<!-- Bespoke page: main content + activity sidebar -->
			<div
				v-if="bespokePage"
				class="grid grid-cols-1 gap-4"
				:class="usesGenericActivity ? 'lg:grid-cols-[1fr_300px]' : ''"
			>
				<div class="space-y-4">
					<component
						:is="bespokePage"
						:record="record"
						:values="values"
						:desk-url="deskUrl"
						@refresh="onBespokePanelRefresh"
					/>
					<RecordComments
						v-if="!record.participant_view"
						:doctype="doctype"
						:name="record.name"
					/>
				</div>
				<RecordActivitySidebar
					v-if="usesGenericActivity"
					:doctype="doctype"
					:name="record.name"
				/>
			</div>

			<template v-else>
				<div class="grid grid-cols-1 gap-4 xl:grid-cols-3">
					<!-- The document itself -->
					<div class="min-w-0 space-y-4 xl:col-span-2">
						<div v-if="isExpenseClaim" id="expense-claim-accounting-details" class="rounded-lg border border-outline-gray-2 bg-surface-white p-3 sm:p-4">
							<div class="mb-4 flex items-start gap-3 border-b border-outline-gray-1 pb-4">
								<BIcon name="lucide-calculator" class="mt-0.5 size-5 shrink-0 text-ink-gray-5" />
								<div>
									<h2 class="text-base font-semibold text-ink-gray-9">{{ __("Accounting and other details") }}</h2>
									<p class="mt-1 text-sm text-ink-gray-5">{{ __("Review payment setup, totals and supporting details.") }}</p>
								</div>
							</div>
								<ExpenseClaimAccountingDetails
									ref="sectionsRef"
									:record="record"
									:values="values"
									:sections="sections"
									:editable="canEdit"
									:editing="editing"
									:saving="saving"
									:error="saveError"
									@edit="startEdit"
									@cancel="cancelEdit"
									@save="onSectionSave"
								/>
						</div>
						<template v-else>
							<RecordSections
								ref="sectionsRef"
								:sections="sections"
								:record="values"
								:status-field="view.hero?.status || ''"
								:locked-fields="[]"
								:editable="canEdit"
								:editing="editing"
								:saving="saving"
								:error="saveError"
								:columns="1"
								@edit="startEdit"
								@cancel="cancelEdit"
								@save="onSectionSave"
							/>
							<RecordChildTable
								v-for="table in record.child_tables"
								:key="table.fieldname"
								:table="table"
								:record="values"
							/>
						</template>
					</div>

					<!-- Its context -->
					<div class="space-y-4">
						<RecordActivitySidebar
							v-if="doctype === 'Expense Claim'"
							:doctype="doctype"
							:name="record.name"
						/>

						<component
							:is="bespokePanel"
							v-if="bespokePanel"
							:record="record"
							:values="values"
							@refresh="onBespokePanelRefresh"
						/>

						<RecordSignature
							v-if="isSignableRecord && !record.participant_view"
							:doctype="doctype"
							:name="record.name"
						/>

						<RecordRelatedPanel
							v-for="panel in record.participant_view ? [] : view.related || []"
							:key="`${panel.key}-${relatedRefreshToken}`"
							:panel="panel"
							:record="recordContext"
						/>
					</div>
				</div>

				<RecordComments
					v-if="!record.participant_view"
					:doctype="doctype"
					:name="record.name"
				/>
			</template>
		</div>

		<ExpenseClaimDialog
			ref="expenseClaimDialog"
			v-if="doctype === 'Expense Claim'"
			@submitted="onExpenseClaimSubmitted"
		/>
		<ResourceFormDialog
			v-if="hasResourceEditor && record && resourceEditorOpen"
			v-model="resourceEditorOpen"
			:doctype="doctype"
			:name="record.name"
			@submitted="onResourceEditorSaved"
		/>
	</BPage>
</template>
