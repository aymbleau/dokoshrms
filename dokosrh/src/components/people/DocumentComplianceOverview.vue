<script setup>
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { createResource, FormControl, toast } from "frappe-ui";
import {
	AlertCircle,
	CheckCircle2,
	ChevronDown,
	ExternalLink,
	FileWarning,
	FileText,
	FilePlus2,
	Send,
	Users,
	X,
} from "lucide-vue-next";

import AppErrorState from "@/components/AppErrorState.vue";
import ResourceFormDialog from "@/components/area/ResourceFormDialog.vue";
import { recordRoute } from "@/utils/recordRoute";

const props = defineProps({
	dashboard: {
		type: Object,
		required: true,
	},
});

const router = useRouter();

/* -------------------------------------------------------------------------- */
/* Resources                                                                  */
/* -------------------------------------------------------------------------- */

const overviewResource = createResource({
	url:
		props.dashboard.widgets?.find(
			(widget) => widget.type === "compliance",
		)?.resource || "hrms.api.documents.get_hr_documents_overview",
	auto: true,
});

const overview = computed(() => overviewResource.data || {});

const groups = computed(() => overview.value.groups || []);

/* -------------------------------------------------------------------------- */
/* Department filter                                                          */
/* -------------------------------------------------------------------------- */

/*
 * The overview groups are built from Employee records, each carrying a
 * department, so the department list and the scoped-down groups can be derived
 * client-side without another round-trip to the server.
 */
const selectedDepartment = ref(null);

const departments = computed(() => {
	const list = new Set();

	for (const group of groups.value) {
		for (const employee of group.employees || []) {
			if (employee.department) list.add(employee.department);
		}
	}

	return [...list].sort((a, b) => a.localeCompare(b));
});

const departmentGroups = computed(() => {
	const department = selectedDepartment.value?.value;

	if (!department) {
		return groups.value;
	}

	const scoped = [];

	for (const group of groups.value) {
		const employees = (group.employees || []).filter(
			(employee) => employee.department === department,
		);

		if (employees.length) {
			scoped.push({ ...group, employees });
		}
	}

	return scoped;
});

const employeesTotal = computed(() => {
	const department = selectedDepartment.value?.value;

	if (!department) {
		return overview.value.employees_total || 0;
	}

	const names = new Set();

	for (const group of departmentGroups.value) {
		for (const employee of group.employees || []) {
			if (employee.employee_name) {
				names.add(employee.employee_name);
			}
		}
	}

	return names.size;
});

function resetDepartment() {
	selectedDepartment.value = null;
	resetCollapsedGroups();
}

/* Closing the groups again once the scope changes keeps the view from looking
 * like a filter broke: an already-open group under the previous department. */
watch(selectedDepartment, () => resetCollapsedGroups());

const documentsResource = createResource({
	url: "hrms.api.documents.get_hr_documents",
	auto: false,
});

/* -------------------------------------------------------------------------- */
/* All documents                                                              */
/* -------------------------------------------------------------------------- */

const allDocuments = computed(
	() => documentsResource.data?.documents || [],
);

const allDocumentsSearch = ref("");
const allDocumentsSide = ref("All");
const allDocumentsSort = ref("modified");

const filteredAllDocuments = computed(() => {
	let documents = [...allDocuments.value];

	const search = allDocumentsSearch.value.trim().toLowerCase();

	if (search) {
		documents = documents.filter((document) =>
			[
				document.employee_name,
				document.employee,
				document.document_type,
			]
				.filter(Boolean)
				.some((value) =>
					String(value).toLowerCase().includes(search),
				),
		);
	}

	if (allDocumentsSide.value !== "All") {
		documents = documents.filter(
			(document) => document.side === allDocumentsSide.value,
		);
	}

	documents.sort((a, b) => {
		if (allDocumentsSort.value === "employee") {
			return String(a.employee_name || "").localeCompare(
				String(b.employee_name || ""),
			);
		}

		if (allDocumentsSort.value === "document_type") {
			return String(a.document_type || "").localeCompare(
				String(b.document_type || ""),
			);
		}

		return String(b.modified || "").localeCompare(
			String(a.modified || ""),
		);
	});

	return documents;
});

function refreshAllDocuments() {
	documentsResource.reload();
}

/* -------------------------------------------------------------------------- */
/* Missing documents                                                          */
/* -------------------------------------------------------------------------- */

const employeeGroups = computed(() =>
	departmentGroups.value.filter((group) => group.side === "Employee"),
);

const employerGroups = computed(() =>
	departmentGroups.value.filter((group) => group.side === "Employer"),
);

const totalGaps = computed(() =>
	departmentGroups.value.reduce(
		(total, group) => total + (group.employees?.length || 0),
		0,
	),
);

const employeeGaps = computed(() =>
	employeeGroups.value.reduce(
		(total, group) => total + (group.employees?.length || 0),
		0,
	),
);

const employerGaps = computed(() =>
	employerGroups.value.reduce(
		(total, group) => total + (group.employees?.length || 0),
		0,
	),
);

const documentTypesWithGaps = computed(
	() => departmentGroups.value.length,
);

/* -------------------------------------------------------------------------- */
/* KPI filter                                                                 */
/* -------------------------------------------------------------------------- */

/*
 * null       = all missing documents
 * Employee   = documents missing from employees
 * Employer   = documents missing from employer
 */
const activeKpiFilter = ref(null);

function selectKpiFilter(filter) {
	if (activeKpiFilter.value === filter) {
		activeKpiFilter.value = null;
		return;
	}

	activeKpiFilter.value = filter;
}

const filteredGroups = computed(() => {
	if (!activeKpiFilter.value) {
		return departmentGroups.value;
	}

	return departmentGroups.value.filter(
		(group) => group.side === activeKpiFilter.value,
	);
});

const filteredTotalGaps = computed(() =>
	filteredGroups.value.reduce(
		(total, group) => total + (group.employees?.length || 0),
		0,
	),
);

const filteredDocumentTypesWithGaps = computed(
	() => filteredGroups.value.length,
);

/* -------------------------------------------------------------------------- */
/* Tabs                                                                       */
/* -------------------------------------------------------------------------- */

const activeTab = ref("missing");

function selectTab(tab) {
	activeTab.value = tab;

	if (tab === "all" && !documentsResource.data) {
		loadAllDocuments();
	}
}

/* -------------------------------------------------------------------------- */
/* Collapsible groups                                                         */
/* -------------------------------------------------------------------------- */

/*
 * IMPORTANT:
 * The Set is intentionally initialized empty.
 *
 * Empty Set = no group is considered opened explicitly.
 *
 * We use `isGroupCollapsed()` below to make every group collapsed
 * when the component is first displayed.
 */
const collapsed = ref(new Set());

function groupKey(group) {
	return `${group.document_type}-${group.side}`;
}

function isGroupCollapsed(group) {
	return !collapsed.value.has(groupKey(group));
}

function toggle(group) {
	const key = groupKey(group);
	const next = new Set(collapsed.value);

	if (next.has(key)) {
		next.delete(key);
	} else {
		next.add(key);
	}

	collapsed.value = next;
}

/*
 * When the displayed filter changes, close all groups again.
 */
function resetCollapsedGroups() {
	collapsed.value = new Set();
}

function applyKpiFilter(filter) {
	selectKpiFilter(filter);
	resetCollapsedGroups();
}

/* -------------------------------------------------------------------------- */
/* Employee navigation                                                        */
/* -------------------------------------------------------------------------- */

function openEmployee(employee) {
	router.push(recordRoute("Employee", employee.name));
}

/* -------------------------------------------------------------------------- */
/* Refresh                                                                    */
/* -------------------------------------------------------------------------- */

function refresh() {
	overviewResource.reload();

	if (activeTab.value === "all") {
		refreshAllDocuments();
	}
}

function loadAllDocuments() {
	documentsResource.fetch();
}

/* -------------------------------------------------------------------------- */
/* Remind employee                                                            */
/* -------------------------------------------------------------------------- */

/*
 * One busy key per (document_type, employee) row so a reminder in flight never
 * blocks the other rows of the list.
 */
const remindResource = createResource({
	url:
		"hrms.hr.doctype.employee_document.employee_document.remind_missing_document",
});

const reminding = ref(new Set());

function remindKey(group, employee) {
	return `${group.document_type}|${employee.name}`;
}

async function remind(group, employee) {
	const key = remindKey(group, employee);
	reminding.value = new Set(reminding.value).add(key);

	try {
		const result = await remindResource.submit({
			employee: employee.name,
			document_type: group.document_type,
		});

		const status = result?.status;

		if (status === "sent") {
			toast.success(
				__("Reminder sent to {0}", [employee.employee_name]),
			);
		} else if (status === "already_filed") {
			toast.success(__("The document has already been filed"));
		} else if (status === "no_email") {
			toast.error(
				__("No email address is available for {0}", [
					employee.employee_name,
				]),
			);
		}
	} catch (e) {
		toast.error(
			remindResource.error?.messages?.[0] ||
				__("Could not send the reminder"),
		);
	} finally {
		const next = new Set(reminding.value);
		next.delete(key);
		reminding.value = next;
		overviewResource.reload();
	}
}

/* -------------------------------------------------------------------------- */
/* Add employer document                                                      */
/* -------------------------------------------------------------------------- */

const showAddDocument = ref(false);

const addDocumentDefaults = ref({
	employee: null,
	document_type: null,
	side: "Employer",
});

function openAddDocument(employee = null, documentType = null) {
	addDocumentDefaults.value = {
		employee: employee?.name || null,
		document_type: documentType || null,
		side: "Employer",
	};

	showAddDocument.value = true;
}

function onDocumentAdded() {
	showAddDocument.value = false;

	addDocumentDefaults.value = {
		employee: null,
		document_type: null,
		side: "Employer",
	};

	overviewResource.reload();
	documentsResource.reload();
}
</script>

<template>
	<div class="space-y-6">
		<!-- ---------------------------------------------------------------- -->
		<!-- Header                                                           -->
		<!-- ---------------------------------------------------------------- -->

		<div class="flex flex-col gap-4 rounded-xl border border-outline-gray-2 bg-white p-5">
			<div class="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
				<div>
					<div class="flex items-center gap-2">
						<div class="flex h-9 w-9 items-center justify-center rounded-lg bg-surface-gray-2">
							<Users class="h-5 w-5 text-ink-gray-7" />
						</div>

						<div>
							<h2 class="text-xl font-semibold text-ink-gray-9">
								{{ __("Document compliance") }}
							</h2>

							<p class="text-sm text-ink-gray-5">
								{{
									__("{0} active employees", [
										employeesTotal,
									])
								}}
							</p>
						</div>
					</div>
				</div>

				<div class="flex items-center gap-2">
					<Button variant="subtle" :loading="overviewResource.loading" @click="refresh">
						{{ __("Refresh") }}
					</Button>

					<Button variant="solid" @click="openAddDocument()">
						<template #prefix>
							<FilePlus2 class="h-4 w-4" />
						</template>

						{{ __("Add a document") }}
					</Button>
				</div>
			</div>
		</div>

		<!-- ---------------------------------------------------------------- -->
		<!-- Tabs                                                             -->
		<!-- ---------------------------------------------------------------- -->

		<div
			class="grid grid-cols-1 gap-2 rounded-xl border border-outline-gray-2 bg-surface-gray-1 p-2 sm:grid-cols-2">
			<button type="button"
				class="flex min-h-[58px] items-center justify-center gap-2 rounded-lg px-5 py-3 text-sm font-semibold transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
				:class="activeTab === 'missing'
					? 'bg-white text-ink-gray-9 shadow-sm'
					: 'text-ink-gray-6 hover:bg-white/70 hover:text-ink-gray-9'
					" @click="selectTab('missing')">
				<AlertCircle class="h-4 w-4" />

				{{ __("Missing documents") }}

				<BBadge :theme="activeTab === 'missing'
					? 'orange'
					: 'gray'
					">
					{{ totalGaps }}
				</BBadge>
			</button>

			<button type="button"
				class="flex min-h-[58px] items-center justify-center gap-2 rounded-lg px-5 py-3 text-sm font-semibold transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
				:class="activeTab === 'all'
					? 'bg-white text-ink-gray-9 shadow-sm'
					: 'text-ink-gray-6 hover:bg-white/70 hover:text-ink-gray-9'
					" @click="selectTab('all')">
				<FileText class="h-4 w-4" />

				{{ __("All documents") }}
			</button>

		</div>

		<!-- ================================================================= -->
		<!-- MISSING DOCUMENTS TAB                                             -->
		<!-- ================================================================= -->

		<div v-if="activeTab === 'missing'" class="space-y-6">
			<!-- Department filter -->

			<div
				class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
				<div class="w-full sm:w-72">
					<FormControl
						type="autocomplete"
						:label="__('Department')"
						:placeholder="__('All departments')"
						:options="departments"
						v-model="selectedDepartment"
						:disabled="!departments.length"
					/>
				</div>

				<Button
					v-if="selectedDepartment"
					variant="ghost"
					:aria-label="__('Clear department filter')"
					@click="resetDepartment()"
				>
					<template #prefix>
						<X class="h-4 w-4" />
					</template>

					{{ __("Clear filter") }}
				</Button>
			</div>

			<!-- KPI filters -->

			<div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
				<button type="button"
					class="rounded-lg border p-4 text-left transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					:class="activeKpiFilter === null
						? 'border-outline-gray-4 bg-white shadow-sm'
						: 'border-outline-gray-2 bg-surface-gray-1 hover:bg-white'
						" @click="applyKpiFilter(null)">
					<div class="flex items-center gap-2">
						<FileWarning class="h-4 w-4 text-ink-gray-6" />

						<span class="text-sm font-medium text-ink-gray-6">
							{{ __("Missing documents") }}
						</span>
					</div>

					<div class="mt-2 text-2xl font-semibold text-ink-gray-9">
						{{ totalGaps }}
					</div>

					<p class="mt-1 text-xs text-ink-gray-5">
						{{ __("All outstanding mandatory requirements") }}
					</p>
				</button>

				<button type="button"
					class="rounded-lg border p-4 text-left transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					:class="activeKpiFilter === 'Employee'
						? 'border-outline-orange-3 bg-surface-orange-1 shadow-sm'
						: 'border-outline-gray-2 bg-surface-gray-1 hover:bg-white'
						" @click="applyKpiFilter('Employee')">
					<div class="flex items-center gap-2">
						<AlertCircle class="h-4 w-4 text-ink-gray-6" />

						<span class="text-sm font-medium text-ink-gray-6">
							{{ __("From employees") }}
						</span>
					</div>

					<div class="mt-2 text-2xl font-semibold text-ink-gray-9">
						{{ employeeGaps }}
					</div>

					<p class="mt-1 text-xs text-ink-gray-5">
						{{
							__(
								"Documents employees still need to provide",
							)
						}}
					</p>
				</button>

				<button type="button"
					class="rounded-lg border p-4 text-left transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					:class="activeKpiFilter === 'Employer'
						? 'border-outline-blue-3 bg-surface-blue-1 shadow-sm'
						: 'border-outline-gray-2 bg-surface-gray-1 hover:bg-white'
						" @click="applyKpiFilter('Employer')">
					<div class="flex items-center gap-2">
						<FilePlus2 class="h-4 w-4 text-ink-gray-6" />

						<span class="text-sm font-medium text-ink-gray-6">
							{{ __("From employer") }}
						</span>
					</div>

					<div class="mt-2 text-2xl font-semibold text-ink-gray-9">
						{{ employerGaps }}
					</div>

					<p class="mt-1 text-xs text-ink-gray-5">
						{{
							__(
								"Documents HR still needs to provide",
							)
						}}
					</p>
				</button>
			</div>

			<!-- Loading -->

			<div v-if="
				overviewResource.loading &&
				!groups.length
			" class="rounded-xl border border-outline-gray-2 bg-white p-12 text-center text-sm text-ink-gray-5">
				{{ __("Loading document compliance…") }}
			</div>

			<!-- Error -->

			<AppErrorState
				v-else-if="overviewResource.error"
				:error="overviewResource.error"
				:retry="refresh"
			/>

			<!-- Everything compliant -->

			<div v-else-if="!filteredGroups.length"
				class="rounded-xl border border-dashed border-outline-gray-3 bg-white p-10 text-center">
				<div class="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-surface-gray-2">
					<CheckCircle2 class="h-6 w-6 text-ink-gray-7" />
				</div>

				<h3 class="mt-4 text-base font-semibold text-ink-gray-9">
					{{ __("All documents are up to date") }}
				</h3>

				<p class="mx-auto mt-1 max-w-md text-sm text-ink-gray-5">
					{{
						selectedDepartment
							? __(
									"No mandatory documents are currently missing from active employees in this department.",
								)
							: __(
									"No mandatory documents are currently missing from active employees.",
								)
					}}
				</p>
			</div>

			<!-- Missing documents -->

			<div v-else class="space-y-3">
				<div class="flex items-center justify-between">
					<div>
						<h3 class="text-base font-semibold text-ink-gray-9">
							{{ __("Action required") }}
						</h3>

						<p class="text-sm text-ink-gray-5">
							{{
								__(
									"{0} document types require attention",
									[
										filteredDocumentTypesWithGaps,
									],
								)
							}}
						</p>
					</div>

					<BBadge v-if="activeKpiFilter" :theme="activeKpiFilter === 'Employee'
						? 'orange'
						: 'blue'
						">
						{{
							activeKpiFilter === "Employee"
								? __("From employees")
								: __("From employer")
						}}
					</BBadge>
				</div>

				<div v-for="group in filteredGroups" :key="groupKey(group)"
					class="overflow-hidden rounded-xl border border-outline-gray-2 bg-white">
					<button type="button"
						class="flex w-full items-center justify-between gap-4 px-4 py-3 text-left transition-colors hover:bg-surface-gray-1 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						@click="toggle(group)">
						<div class="flex min-w-0 items-center gap-3">
							<div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-surface-gray-2">
								<AlertCircle class="h-4 w-4 text-ink-gray-6" aria-hidden="true" />
							</div>

							<div class="min-w-0">
								<div class="flex flex-wrap items-center gap-2">
									<span class="font-medium text-ink-gray-9">
										{{ group.document_type }}
									</span>

									<BBadge :theme="group.side ===
										'Employee'
										? 'orange'
										: 'blue'
										">
										{{
											group.side ===
												"Employee"
												? __("Employee")
												: __("Employer")
										}}
									</BBadge>
								</div>

								<p class="mt-0.5 text-xs text-ink-gray-5">
									{{
										group.side === "Employee"
											? __(
												"Employees still need to provide this document",
											)
											: __(
												"Employer still needs to provide this document",
											)
									}}
								</p>
							</div>
						</div>

						<div class="flex shrink-0 items-center gap-2">
							<span
								class="rounded-full bg-surface-gray-2 px-2.5 py-1 text-xs font-medium text-ink-gray-7">
								{{ group.employees?.length || 0 }}
							</span>

							<ChevronDown class="h-4 w-4 text-ink-gray-5 transition-transform" :class="{
								'-rotate-90':
									isGroupCollapsed(group),
							}" aria-hidden="true" />
						</div>
					</button>

					<ul v-if="!isGroupCollapsed(group)"
						class="divide-y divide-outline-gray-1 border-t border-outline-gray-1">
						<li v-for="employee in group.employees" :key="employee.name"
							class="group flex items-center justify-between gap-4 px-4 py-3 transition-colors hover:bg-surface-gray-1">
							<button type="button"
								class="flex min-w-0 flex-1 items-center gap-3 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
								@click="openEmployee(employee)">
								<Avatar :label="employee.employee_name" size="sm" />

								<div class="min-w-0">
									<p class="truncate text-sm font-medium text-ink-gray-8">
										{{ employee.employee_name }}
									</p>

									<p class="truncate text-xs text-ink-gray-5">
										{{
											employee.designation ||
											__("Employee")
										}}

										<span v-if="
											employee.department
										">
											·
											{{
												employee.department
											}}
										</span>
									</p>
								</div>
							</button>

							<div class="flex shrink-0 items-center gap-2">
								<Button v-if="
									group.side ===
									'Employer'
								" variant="subtle" @click.stop="
									openAddDocument(
										employee,
										group.document_type,
									)
									">
									<template #prefix>
										<FilePlus2 class="h-3.5 w-3.5" />
									</template>

									{{ __("Add") }}
								</Button>

								<Button v-else variant="subtle"
									:loading="reminding.has(
										remindKey(
											group,
											employee,
										),
									)" :aria-label="__(
										'Remind {0} to provide {1}',
										[
											employee.employee_name,
											group.document_type,
										],
									)" @click.stop="remind(
										group,
										employee,
									)">
									<template #prefix>
										<Send class="h-3.5 w-3.5" />
									</template>

									{{ __("Remind") }}
								</Button>

								<button type="button"
									class="flex shrink-0 items-center gap-1 rounded-md px-2 py-1.5 text-xs font-medium text-ink-gray-6 opacity-70 transition-opacity hover:text-ink-gray-9 hover:opacity-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
									@click="openEmployee(employee)">
									{{ __("View") }}

									<ExternalLink class="h-3.5 w-3.5" />
								</button>
							</div>
						</li>
					</ul>
				</div>
			</div>
		</div>

		<!-- ================================================================= -->
		<!-- ALL DOCUMENTS TAB                                                 -->
		<!-- ================================================================= -->

		<div v-else class="space-y-4">
			<div class="rounded-xl border border-outline-gray-2 bg-white">
				<div
					class="flex flex-col gap-3 border-b border-outline-gray-1 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
					<div class="flex items-center gap-3">
						<div class="flex h-9 w-9 items-center justify-center rounded-lg bg-surface-gray-2">
							<FileText class="h-5 w-5 text-ink-gray-7" />
						</div>

						<div>
							<h3 class="text-base font-semibold text-ink-gray-9">
								{{ __("All documents") }}
							</h3>

							<p class="text-sm text-ink-gray-5">
								{{
									__("{0} documents", [
										allDocuments.length,
									])
								}}
							</p>
						</div>
					</div>

					<Button variant="subtle" :loading="documentsResource.loading" @click="loadAllDocuments">
						{{ __("Refresh") }}
					</Button>
				</div>

				<!-- Loading -->

				<div v-if="
					documentsResource.loading &&
					!documentsResource.data
				" class="p-10 text-center text-sm text-ink-gray-5">
					{{ __("Loading documents…") }}
				</div>

				<!-- Error -->

				<AppErrorState
					v-else-if="documentsResource.error"
					:error="documentsResource.error"
					:retry="loadAllDocuments"
				/>

				<!-- Empty -->

				<div v-else-if="!allDocuments.length" class="p-10 text-center">
					<FileText class="mx-auto h-8 w-8 text-ink-gray-5" />

					<p class="mt-3 text-sm font-medium text-ink-gray-8">
						{{ __("No documents found") }}
					</p>

					<p class="mt-1 text-xs text-ink-gray-5">
						{{
							__(
								"No employee documents are currently available.",
							)
						}}
					</p>
				</div>

				<!-- Documents -->

				<ul v-else class="divide-y divide-outline-gray-1">
					<li v-for="document in filteredAllDocuments" :key="document.name"
						class="flex items-center justify-between gap-4 px-5 py-3 transition-colors hover:bg-surface-gray-1">
						<div class="flex min-w-0 items-center gap-3">
							<Avatar :label="document.employee_name ||
								document.employee ||
								__('Employee')
								" size="sm" />

							<div class="min-w-0">
								<p class="truncate text-sm font-medium text-ink-gray-9">
									{{ document.document_type }}
								</p>

								<p class="truncate text-xs text-ink-gray-5">
									{{
										document.employee_name ||
										document.employee
									}}
								</p>
							</div>
						</div>

						<div class="flex shrink-0 items-center gap-2">
							<BBadge :theme="document.side ===
								'Employee'
								? 'orange'
								: 'blue'
								">
								{{
									document.side === "Employee"
										? __("Employee")
										: __("Employer")
								}}
							</BBadge>

							<BBadge v-if="document.is_confidential" theme="violet">
								{{ __("Confidential") }}
							</BBadge>

							<span v-if="document.valid_until" class="hidden text-xs text-ink-gray-5 sm:inline">
								{{ __("Valid until") }}
								{{ document.valid_until }}
							</span>

							<a v-if="document.file" :href="document.file" target="_blank" rel="noopener"
								class="flex items-center gap-1 rounded-md px-2 py-1.5 text-xs font-medium text-ink-gray-6 hover:bg-surface-gray-2 hover:text-ink-gray-9 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3">
								{{ __("Open") }}

								<ExternalLink class="h-3.5 w-3.5" />
							</a>
						</div>
					</li>
				</ul>
			</div>
		</div>

		<!-- ---------------------------------------------------------------- -->
		<!-- Add document dialog                                              -->
		<!-- ---------------------------------------------------------------- -->

		<ResourceFormDialog v-model="showAddDocument" doctype="Employee Document" :defaults="addDocumentDefaults"
			:fieldVisibility="{
				naming_series: false,
				is_confidential: false,
				uploaded_by: false,
				employee_name: false,
				file: false,
			}" :fieldReadOnly="{
				employee: Boolean(
					addDocumentDefaults.employee,
				),
				document_type: Boolean(
					addDocumentDefaults.document_type,
				),
				side: true,
				employee_name: true,
			}" @submitted="onDocumentAdded" />
	</div>
</template>
