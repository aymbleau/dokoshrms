<script setup>
// Bespoke Employee page — rendered inside RecordPage.vue when the doctype is
// "Employee".  Follows the same prop contract as InterviewDetail: receives
// record + values from the parent and emits "refresh" after mutations.
//
// One scrolling profile of curated sections (employment, skills, trainings,
// leave, documents) plus a business activity sidebar — not a generic form and
// not a tabbed file.  Deep dives happen through the linked records themselves;
// every row below that points at another doctype routes to its record page.
//
// Data comes from the employee-file endpoints already in place: the manifest
// (manager, direct reports, can_edit) and per-tab payloads fetched in parallel
// and cached by data/employeeFile.js.  No new backend.
import { computed, reactive, ref, watch } from "vue";
import { Button, createListResource, createResource, Dialog, Dropdown, toast } from "frappe-ui";
import { ExternalLink, MoreVertical } from "lucide-vue-next";
import { BAvatar, BBadge, BButton } from "dokos-ui";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";
import EmployeeActivitySidebar from "@/components/employee/EmployeeActivitySidebar.vue";
import LeaveRequestDialog from "@/components/leave/LeaveRequestDialog.vue";
import { employeeFile, cachedTab, fetchEmployeeFile, fetchEmployeeTab } from "@/data/employeeFile";
import { makeEmployeeUserRoles, setEmployeeUserRoles } from "@/data/employeeRoles";
import { openProfileSettings } from "@/data/profileSettings";
import { session } from "@/data/session";
import { detailRoute, hasDetailPage, recordRoute } from "@/utils/recordRoute";
import { formatDate, formatDateRange, formatNumber } from "@/utils/format";
import { errorMessage } from "@/utils/errors";
import dayjs from "@/utils/dayjs";

const props = defineProps({
	record: { type: Object, required: true },
	values: { type: Object, required: true },
	deskUrl: { type: String, default: "" },
});
const emit = defineEmits(["refresh"]);

// ── Derived identity ────────────────────────────────────────────────────────
const employeeName = computed(() => props.values?.employee_name || "");
const employeeId = computed(() => props.record?.name || "");
const status = computed(() => props.values?.status || "");
const designation = computed(() => props.values?.designation || "");
const department = computed(() => props.values?.department || "");
const company = computed(() => props.values?.company || "");
const image = computed(() => props.values?.image || "");
const employmentType = computed(() => props.values?.employment_type || "");
const grade = computed(() => props.values?.grade || "");
const dateOfJoining = computed(() => props.values?.date_of_joining || "");
const relievingDate = computed(() => props.values?.relieving_date || "");
const branch = computed(() => props.values?.branch || "");
const employeeNumber = computed(() => props.values?.employee_number || "");
const companyEmail = computed(() => props.values?.company_email || "");
const personalEmail = computed(() => props.values?.personal_email || "");
const cellNumber = computed(() => props.values?.cell_number || "");

const initials = computed(() => {
	const name = employeeName.value;
	if (!name) return "";
	return name
		.split(" ")
		.map((p) => p[0])
		.join("")
		.toUpperCase()
		.slice(0, 2);
});

const isHR = computed(() => session.isHR);
// apply_leave files for the SESSION user only, so self-service actions are
// offered exclusively on one's own record.
const isSelf = computed(() => !!session.employee && session.employee.name === employeeId.value);

const tenure = computed(() => {
	if (!dateOfJoining.value) return null;
	const months = dayjs().diff(dayjs(dateOfJoining.value), "month");
	const years = Math.floor(months / 12);
	if (years < 1) return __("{0} mo", [months]);
	return __("{0} y {1} mo", [years, months % 12]);
});

const contextLine = computed(() => {
	const parts = [];
	if (designation.value) parts.push(designation.value);
	if (department.value) parts.push(department.value);
	return parts.join(" \u00b7 ");
});

// ── Employee file (manifest + tab payloads) ────────────────────────────────
const fileData = computed(() => employeeFile.data || null);
const manager = computed(() => fileData.value?.manager || null);
const directReports = computed(() => fileData.value?.direct_reports || []);

// Per-tab load state, tracked locally so each section renders its own
// loading/empty/error independently instead of blocking the whole profile.
const TAB_KEYS = ["skills", "leave", "documents", "training", "talent", "contract"];
const tabState = reactive({});

async function ensureTab(key, { force = false } = {}) {
	const emp = employeeId.value;
	if (!emp) return;
	if (!force && cachedTab(emp, key)) {
		tabState[key] = "ready";
		return;
	}
	tabState[key] = "loading";
	const payload = await fetchEmployeeTab(emp, key, { force });
	// A slow response for a previous employee must not mark this one ready.
	if (employeeId.value === emp) {
		tabState[key] = payload ? "ready" : "error";
	}
}

watch(
	employeeId,
	(emp) => {
		if (!emp) return;
		fetchEmployeeFile(emp);
		for (const key of TAB_KEYS) ensureTab(key);
	},
	{ immediate: true },
);

function retryTab(key) {
	ensureTab(key, { force: true });
}

function tabPending(key) {
	return tabState[key] === "loading" && !cachedTab(employeeId.value, key);
}

function tabFailed(key) {
	return tabState[key] === "error" && !cachedTab(employeeId.value, key);
}

const skillsPayload = computed(() => cachedTab(employeeId.value, "skills"));
const leavePayload = computed(() => cachedTab(employeeId.value, "leave"));
const docsPayload = computed(() => cachedTab(employeeId.value, "documents"));
const trainingPayload = computed(() => cachedTab(employeeId.value, "training"));
const talentPayload = computed(() => cachedTab(employeeId.value, "talent"));
const contractPayload = computed(() => cachedTab(employeeId.value, "contract"));

const activityLoading = computed(() =>
	["skills", "leave", "training", "talent", "contract"].some(
		(key) => tabState[key] === "loading",
	),
);

// ── Skills ──────────────────────────────────────────────────────────────────
const RATING_SCALE = 5;
const skills = computed(() => skillsPayload.value?.skills || []);
const skillMapName = computed(() => skillsPayload.value?.name || "");
const topSkills = computed(() =>
	[...skills.value]
		.sort((a, b) => Number(b.proficiency || 0) - Number(a.proficiency || 0))
		.slice(0, 6),
);

// ── Trainings (linked on the skill map) ─────────────────────────────────────
const trainingLinks = computed(() =>
	(skillsPayload.value?.trainings || []).filter((t) => t.training),
);

const trainingEvents = createListResource({
	doctype: "Training Event",
	fields: ["name", "event_name", "event_status"],
	filters: {},
	auto: false,
	pageLength: 50,
});

watch(
	trainingLinks,
	(links) => {
		const names = links.map((l) => l.training);
		if (!names.length) {
			trainingEvents.data = [];
			return;
		}
		trainingEvents.filters = { name: ["in", names] };
		trainingEvents.reload();
	},
	{ immediate: true },
);

const eventMap = computed(() =>
	Object.fromEntries((trainingEvents.data || []).map((event) => [event.name, event])),
);

const trainings = computed(() =>
	trainingLinks.value
		.map((link) => ({ ...link, ...(eventMap.value[link.training] || {}) }))
		.slice(0, 5),
);

// ── Leave ───────────────────────────────────────────────────────────────────
const balances = computed(() => Object.entries(leavePayload.value?.balances || {}));
const recentLeaves = computed(() => {
	const panel = (leavePayload.value?.panels || []).find(
		(p) => p.doctype === "Leave Application",
	);
	return (panel?.rows || []).slice(0, 5);
});

// ── Documents ───────────────────────────────────────────────────────────────
const documents = computed(() => docsPayload.value?.documents || []);
const missingDocs = computed(() => docsPayload.value?.missing || []);

const bySide = (side) => documents.value.filter((d) => d.side === side);

const documentRoute = (doc) =>
	hasDetailPage("Employee Vault Document") ? detailRoute("Employee Vault Document", doc.name) : null;

const EXPIRY_WARNING_DAYS = 60;
function expiryState(doc) {
	if (!doc.valid_until) return null;
	const days = dayjs(doc.valid_until).diff(dayjs(), "day");
	if (days < 0) return { theme: "red", label: __("Expired") };
	if (days <= EXPIRY_WARNING_DAYS) return { theme: "orange", label: __("Expires soon") };
	return null;
}

// ── Header actions ──────────────────────────────────────────────────────────
const headerActions = computed(() => {
	const actions = [];
	if (isHR.value) {
		actions.push({
			label: __("Edit profile"),
			icon: "lucide-pencil",
			onClick: openEditDialog,
		});
		actions.push({
			label: __("Change status"),
			icon: "lucide-repeat",
			onClick: openStatusDialog,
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

// ── Request leave (self-service) ────────────────────────────────────────────
const showLeaveDialog = ref(false);

function onLeaveSubmitted() {
	ensureTab("leave", { force: true });
}

// ── Edit dialog ─────────────────────────────────────────────────────────────
const showEditDialog = ref(false);
const editForm = ref({
	designation: "",
	department: "",
	reports_to: "",
	branch: "",
});
const editFields = computed(() => [
	{
		fieldname: "designation",
		label: __("Designation"),
		fieldtype: "Link",
		options: "Designation",
	},
	{
		fieldname: "department",
		label: __("Department"),
		fieldtype: "Link",
		options: "Department",
	},
	{
		fieldname: "reports_to",
		label: __("Reports to"),
		fieldtype: "Link",
		options: "Employee",
		filters: { status: "Active", name: ["!=", employeeId.value] },
	},
	{
		fieldname: "branch",
		label: __("Branch"),
		fieldtype: "Link",
		options: "Branch",
	},
]);

function openEditDialog() {
	editForm.value = {
		designation: props.values?.designation || "",
		department: props.values?.department || "",
		reports_to: props.values?.reports_to || "",
		branch: props.values?.branch || "",
	};
	showEditDialog.value = true;
}

const saveEditResource = createResource({ url: "frappe.client.set_value" });
const saveReportsToResource = createResource({ url: "hrms.api.dokosrh.set_reports_to" });

async function saveEdit() {
	try {
		const reportsTo = editForm.value.reports_to || null;
		if (reportsTo !== (props.values?.reports_to || null)) {
			await saveReportsToResource.submit({
				employee: employeeId.value,
				reports_to: reportsTo,
			});
		}
		await saveEditResource.submit({
			doctype: "Employee",
			name: employeeId.value,
			fieldname: {
				designation: editForm.value.designation || null,
				department: editForm.value.department || null,
				branch: editForm.value.branch || null,
			},
		});
		toast.success(__("Employee updated"));
		showEditDialog.value = false;
		emit("refresh");
	} catch {
		toast.error(
			errorMessage(saveReportsToResource.error || saveEditResource.error) ||
				__("Could not update employee"),
		);
	}
}

// ── Status dialog ───────────────────────────────────────────────────────────
const showStatusDialog = ref(false);
const newStatus = ref("");
const statusOptions = computed(() => [
	{ label: __("Active"), value: "Active" },
	{ label: __("Inactive"), value: "Inactive" },
	{ label: __("Suspended"), value: "Suspended" },
	{ label: __("Left"), value: "Left" },
]);

function openStatusDialog() {
	newStatus.value = props.values?.status || "";
	showStatusDialog.value = true;
}

const saveStatusResource = createResource({ url: "frappe.client.set_value" });

async function saveStatus() {
	try {
		await saveStatusResource.submit({
			doctype: "Employee",
			name: employeeId.value,
			fieldname: { status: newStatus.value },
		});
		toast.success(__("Status updated"));
		showStatusDialog.value = false;
		emit("refresh");
	} catch {
		toast.error(errorMessage(saveStatusResource.error) || __("Could not update status"));
	}
}

// ── Roles (HR Managers + Administrator) ─────────────────────────────────────
// Visibility mirrors the backend gate — HR Manager or Administrator, NOT a
// mere HR User. The backend remains the source of truth and refuses the rest.
const canManageRoles = computed(
	() =>
		session.user?.name === "Administrator" ||
		session.roles.includes("HR Manager"),
);

const rolesResource = makeEmployeeUserRoles();
const linkedUser = computed(() => rolesResource.data?.user_id || null);
const hasLinkedUser = computed(() => rolesResource.data?.has_user ?? false);
const currentRoles = computed(() => rolesResource.data?.roles || []);
const manageableRoles = computed(() => rolesResource.data?.manageable_roles || []);
const readonlyRoles = computed(() =>
	currentRoles.value.filter((role) => !manageableRoles.value.includes(role)),
);
const roleLabel = (role) =>
	role === "Manager" ? __("Manager (access role)") : __(role);
const rolesLoading = computed(() => !!rolesResource.loading && !rolesResource.data);
const rolesError = computed(() => rolesResource.error || null);

const selectedRoles = ref([]);
const savingRoles = ref(false);

function syncSelectedRoles() {
	selectedRoles.value = [...currentRoles.value];
}

function toggleRole(role, checked) {
	const next = new Set(selectedRoles.value);
	if (checked) next.add(role);
	else next.delete(role);
	selectedRoles.value = [...next];
}

const rolesDirty = computed(
	() =>
		selectedRoles.value.length !== currentRoles.value.length ||
		selectedRoles.value.some((role) => !currentRoles.value.includes(role)),
);

// Roles are fetched only for users who may manage them, and refetched when
// navigating between employees.
watch(
	() => [employeeId.value, canManageRoles.value],
	([emp, can]) => {
		if (emp && can) rolesResource.fetch({ employee: emp });
	},
	{ immediate: true },
);

watch(currentRoles, syncSelectedRoles);

async function saveRoles() {
	if (!rolesDirty.value || savingRoles.value) return;
	// eslint-disable-next-line no-alert -- a native confirm is the only blocking
	// prompt available; frappe-ui's Dialog cannot gate an async save.
	if (!window.confirm(__("Update roles for {0}?", [linkedUser.value]))) return;
	savingRoles.value = true;
	try {
		await setEmployeeUserRoles.submit({
			employee: employeeId.value,
			roles: [...selectedRoles.value],
		});
		await rolesResource.fetch({ employee: employeeId.value });
		toast.success(__("Roles updated"));
	} catch {
		toast.error(errorMessage(setEmployeeUserRoles.error) || __("Could not update roles"));
	} finally {
		savingRoles.value = false;
	}
}
</script>

<template>
	<div class="space-y-4">
		<!-- Breadcrumb navigation -->
		<div class="flex min-w-0 items-center gap-2">
			<AppBackButton />
			<AppBreadcrumbs :items="[{ label: __('HR'), route: { name: 'HR' } }, { label: __('People'), route: { name: 'People', params: { tab: 'employees' } } }, { label: employeeName || __('Employee') }]" />
		</div>

		<!-- Main card -->
		<div class="overflow-hidden rounded-5 border border-outline-gray-1 bg-surface-white">
			<!-- Card header -->
			<div
				class="flex items-start justify-between gap-4 border-b border-outline-gray-1 p-4 sm:p-5"
			>
				<div class="flex items-start gap-3">
					<BAvatar :label="initials || '?'" :image="image" size="lg" />
					<div class="min-w-0">
						<h2 class="text-lg font-medium text-ink-gray-9">
							{{ employeeName || __("Employee") }}
						</h2>
						<p v-if="contextLine" class="mt-1 text-sm text-ink-gray-5">
							{{ contextLine }}
						</p>
						<div class="mt-2 flex flex-wrap items-center gap-2">
							<span v-if="employeeNumber" class="text-xs text-ink-gray-5">
								{{ employeeNumber }}
							</span>
							<StatusBadge v-if="status" :status="status" doctype="Employee" />
						</div>
					</div>
				</div>
				<div class="flex shrink-0 items-center gap-2">
					<BButton
						v-if="isSelf"
						variant="subtle"
						leading-icon="lucide-pencil"
						@click="openProfileSettings"
					>
						{{ __("Edit my details") }}
					</BButton>
					<Button
						v-if="isSelf"
						variant="solid"
						size="sm"
						@click="showLeaveDialog = true"
					>
						{{ __("Request leave") }}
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

			<!-- Two-column body: profile sections + activity/context sidebar -->
			<div class="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_280px]">
				<!-- Main content -->
				<div>
					<!-- Employment -->
					<section class="border-b border-outline-gray-1 p-4 sm:p-5">
						<h4
							class="mb-3 text-sm font-medium text-ink-gray-7"
						>
							{{ __("Employment") }}
						</h4>
						<dl class="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
							<div v-if="designation">
								<dt class="text-xs text-ink-gray-5">{{ __("Designation") }}</dt>
								<dd class="mt-0.5 text-sm text-ink-gray-8">{{ designation }}</dd>
							</div>
							<div v-if="department">
								<dt class="text-xs text-ink-gray-5">{{ __("Department") }}</dt>
								<dd class="mt-0.5 text-sm text-ink-gray-8">{{ department }}</dd>
							</div>
							<div v-if="manager">
								<dt class="text-xs text-ink-gray-5">{{ __("Reports to") }}</dt>
								<dd class="mt-0.5 text-sm">
									<router-link
										:to="recordRoute('Employee', manager.name)"
										class="text-ink-blue-5 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
									>
										{{ manager.employee_name }}
									</router-link>
								</dd>
							</div>
							<div v-if="company">
								<dt class="text-xs text-ink-gray-5">{{ __("Company") }}</dt>
								<dd class="mt-0.5 text-sm text-ink-gray-8">{{ company }}</dd>
							</div>
							<div v-if="employmentType">
								<dt class="text-xs text-ink-gray-5">
									{{ __("Employment Type") }}
								</dt>
								<dd class="mt-0.5 text-sm text-ink-gray-8">
									{{ employmentType }}
								</dd>
							</div>
							<div v-if="grade">
								<dt class="text-xs text-ink-gray-5">{{ __("Grade") }}</dt>
								<dd class="mt-0.5 text-sm text-ink-gray-8">{{ grade }}</dd>
							</div>
							<div v-if="branch">
								<dt class="text-xs text-ink-gray-5">{{ __("Branch") }}</dt>
								<dd class="mt-0.5 text-sm text-ink-gray-8">{{ branch }}</dd>
							</div>
							<div v-if="dateOfJoining">
								<dt class="text-xs text-ink-gray-5">
									{{ __("Date of Joining") }}
								</dt>
								<dd class="mt-0.5 text-sm text-ink-gray-8">
									{{ formatDate(dateOfJoining) }}
									<span v-if="tenure" class="text-ink-gray-4"
										>&middot; {{ tenure }}</span
									>
								</dd>
							</div>
							<div v-if="relievingDate">
								<dt class="text-xs text-ink-gray-5">{{ __("Relieving Date") }}</dt>
								<dd class="mt-0.5 text-sm text-ink-gray-8">
									{{ formatDate(relievingDate) }}
								</dd>
							</div>
						</dl>
					</section>

					<!-- Roles (HR Managers + Administrator only) -->
					<section
						v-if="canManageRoles"
						class="border-b border-outline-gray-1 p-4 sm:p-5"
					>
						<h4
							class="mb-3 text-sm font-medium text-ink-gray-7"
						>
							{{ __("Roles") }}
						</h4>
						<div v-if="rolesLoading" class="py-2 text-sm text-ink-gray-5">
							{{ __("Loading…") }}
						</div>
						<div v-else-if="rolesError" class="py-2 text-sm text-ink-gray-5">
							{{
								errorMessage(rolesError) ||
								__("You are not permitted to manage these roles.")
							}}
						</div>
						<div v-else-if="!hasLinkedUser" class="py-2 text-sm text-ink-gray-5">
							{{ __("No user account is linked to this employee.") }}
						</div>
						<div v-else class="space-y-3">
							<p class="truncate text-sm text-ink-gray-5">{{ linkedUser }}</p>
							<div class="flex flex-col gap-1.5">
								<FormControl
									v-for="role in manageableRoles"
									:key="role"
									type="checkbox"
									:label="roleLabel(role)"
									:model-value="selectedRoles.includes(role)"
									@update:model-value="(checked) => toggleRole(role, checked)"
								/>
							</div>
							<div v-if="readonlyRoles.length" class="flex flex-wrap gap-1.5">
								<BBadge
									v-for="role in readonlyRoles"
									:key="role"
									theme="gray"
									variant="subtle"
								>
									{{ __(role) }}
								</BBadge>
							</div>
							<Button
								:disabled="!rolesDirty || savingRoles"
								:loading="savingRoles"
								@click="saveRoles"
							>
								{{ __("Save roles") }}
							</Button>
						</div>
					</section>

					<!-- Skills -->
					<section class="border-b border-outline-gray-1 p-4 sm:p-5">
						<h4
							class="mb-3 text-sm font-medium text-ink-gray-7"
						>
							{{ __("Skills") }}
						</h4>
						<p v-if="tabPending('skills')" class="text-sm text-ink-gray-5">
							{{ __("Loading…") }}
						</p>
						<div v-else-if="tabFailed('skills')" class="text-sm text-ink-gray-5">
							{{ __("Could not load tab data") }}
							<button
								type="button"
								class="ml-2 underline hover:text-ink-gray-7"
								@click="retryTab('skills')"
							>
								{{ __("Retry") }}
							</button>
						</div>
						<template v-else>
							<p v-if="!skills.length" class="text-sm text-ink-gray-5">
								{{ __("No skills recorded") }}
							</p>
							<div v-else class="space-y-2.5">
								<div
									v-for="skill in topSkills"
									:key="skill.skill"
									class="grid grid-cols-[minmax(0,140px)_minmax(0,1fr)_36px] items-center gap-2"
								>
									<span
										class="truncate text-sm text-ink-gray-6"
										:title="skill.skill"
									>
										{{ skill.skill }}
									</span>
									<div class="h-1.5 min-w-0 rounded-full bg-surface-gray-3">
										<div
											class="h-1.5 rounded-full bg-surface-blue-7"
											:style="{
												width: `${Number(skill.proficiency || 0) * 100}%`,
											}"
										/>
									</div>
									<span class="text-right text-xs tabular-nums text-ink-gray-5">
										{{
											(
												Number(skill.proficiency || 0) * RATING_SCALE
											).toFixed(1)
										}}
									</span>
								</div>
							</div>
							<router-link
								v-if="skillMapName"
								:to="recordRoute('Employee Skill Map', skillMapName)"
								class="mt-3 inline-flex items-center gap-1 text-xs text-ink-blue-5 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
							>
								{{ __("View skill map") }}
								<ExternalLink class="h-3 w-3" aria-hidden="true" />
							</router-link>
						</template>
					</section>

					<!-- Trainings -->
					<section class="border-b border-outline-gray-1 p-4 sm:p-5">
						<h4
							class="mb-3 text-sm font-medium text-ink-gray-7"
						>
							{{ __("Trainings") }}
						</h4>
						<p v-if="tabPending('skills')" class="text-sm text-ink-gray-5">
							{{ __("Loading…") }}
						</p>
						<template v-else>
							<p v-if="!trainings.length" class="text-sm text-ink-gray-5">
								{{ __("No trainings yet") }}
							</p>
							<ul v-else class="divide-y divide-outline-gray-1">
								<li
									v-for="row in trainings"
									:key="`${row.training}-${row.training_date}`"
								>
									<router-link
										:to="recordRoute('Training Event', row.training)"
										class="-mx-2 flex items-center justify-between gap-3 rounded-lg px-2 py-2 hover:bg-surface-gray-1 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
									>
										<div class="min-w-0">
											<p class="truncate text-sm text-ink-gray-8">
												{{ row.event_name || row.training }}
											</p>
											<p
												v-if="row.training_date"
												class="text-xs text-ink-gray-5"
											>
												{{ formatDate(row.training_date) }}
											</p>
										</div>
										<StatusBadge
											v-if="row.event_status"
											:status="row.event_status"
											doctype="Training Event"
											class="shrink-0"
										/>
									</router-link>
								</li>
							</ul>
						</template>
					</section>

					<!-- Leave -->
					<section class="border-b border-outline-gray-1 p-4 sm:p-5">
						<h4
							class="mb-3 text-sm font-medium text-ink-gray-7"
						>
							{{ __("Leave") }}
						</h4>
						<p v-if="tabPending('leave')" class="text-sm text-ink-gray-5">
							{{ __("Loading…") }}
						</p>
						<div v-else-if="tabFailed('leave')" class="text-sm text-ink-gray-5">
							{{ __("Could not load tab data") }}
							<button
								type="button"
								class="ml-2 underline hover:text-ink-gray-7"
								@click="retryTab('leave')"
							>
								{{ __("Retry") }}
							</button>
						</div>
						<template v-else>
							<template v-if="balances.length">
								<div class="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
									<div
										v-for="[type, balance] in balances"
										:key="type"
										class="rounded-lg border border-outline-gray-2 bg-surface-white p-2.5"
									>
										<p
											class="truncate text-xs text-ink-gray-5"
											:title="String(type)"
										>
											{{ __(type) }}
										</p>
										<p
											class="mt-0.5 text-base font-semibold tabular-nums text-ink-gray-9"
										>
											{{ formatNumber(balance.balance_leaves, 1) }}
											<span class="text-xs font-normal text-ink-gray-4">
												/ {{ formatNumber(balance.allocated_leaves, 1) }}
											</span>
										</p>
									</div>
								</div>
							</template>
							<ul
								v-if="recentLeaves.length"
								class="mt-3 divide-y divide-outline-gray-1"
							>
								<li v-for="row in recentLeaves" :key="row.name">
									<router-link
										:to="recordRoute('Leave Application', row.name)"
										class="-mx-2 flex items-center justify-between gap-3 rounded-lg px-2 py-2 hover:bg-surface-gray-1 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
									>
										<div class="min-w-0">
											<p class="truncate text-sm text-ink-gray-8">
												{{ __(row.leave_type) }}
											</p>
											<p class="text-xs text-ink-gray-5">
												{{ formatDateRange(row.from_date, row.to_date) }}
											</p>
										</div>
										<StatusBadge
											:status="row.status"
											doctype="Leave Application"
											class="shrink-0"
										/>
									</router-link>
								</li>
							</ul>
							<p
								v-if="!balances.length && !recentLeaves.length"
								class="text-sm text-ink-gray-5"
							>
								{{ __("No leave requests") }}
							</p>
						</template>
					</section>

					<!-- Documents -->
					<section class="p-4 sm:p-5">
						<h4
							class="mb-3 text-sm font-medium text-ink-gray-7"
						>
							{{ __("Documents") }}
						</h4>
						<p v-if="tabPending('documents')" class="text-sm text-ink-gray-5">
							{{ __("Loading…") }}
						</p>
						<div v-else-if="tabFailed('documents')" class="text-sm text-ink-gray-5">
							{{ __("Could not load tab data") }}
							<button
								type="button"
								class="ml-2 underline hover:text-ink-gray-7"
								@click="retryTab('documents')"
							>
								{{ __("Retry") }}
							</button>
						</div>
						<template v-else>
							<div
								v-if="missingDocs.length"
								class="mb-3 flex flex-wrap items-center gap-2 rounded-lg border border-outline-amber-2 bg-surface-amber-1 px-3 py-2"
							>
								<span class="text-xs font-medium text-ink-amber-6">
									{{ __("Still to provide") }}
								</span>
								<BBadge
									v-for="item in missingDocs"
									:key="item.name || item.document_type || item"
									theme="orange"
									variant="subtle"
								>
									{{ item.document_type || item.name || item }}
								</BBadge>
							</div>

							<p v-if="!documents.length" class="text-sm text-ink-gray-5">
								{{ __("No documents") }}
							</p>
							<div v-else class="grid grid-cols-1 gap-x-6 gap-y-1 lg:grid-cols-2">
								<div v-for="side in ['Employee', 'Employer']" :key="side">
									<p
										v-if="bySide(side).length"
										class="mb-1 mt-2 text-[10px] font-medium uppercase tracking-wide text-ink-gray-4 lg:mt-0"
									>
										{{
											side === "Employee"
												? __("Provided by the employee")
												: __("Issued by the employer")
										}}
									</p>
									<ul class="divide-y divide-outline-gray-1">
										<li
											v-for="doc in bySide(side)"
											:key="doc.name"
											class="flex items-center justify-between gap-2 py-2"
										>
											<div class="min-w-0">
												<component
													:is="documentRoute(doc) ? 'router-link' : 'p'"
													:to="documentRoute(doc) || undefined"
													class="block truncate text-sm text-ink-gray-8"
													:class="
														documentRoute(doc)
															? 'hover:text-ink-blue-5 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3'
															: ''
													"
												>
													{{ doc.document_type }}
												</component>
												<p class="text-xs text-ink-gray-5">
													{{
														doc.valid_until
															? __("Valid until {0}", [
																	formatDate(doc.valid_until),
															  ])
															: __("No expiry")
													}}
												</p>
											</div>
											<div class="flex shrink-0 items-center gap-1.5">
												<BBadge
													v-if="expiryState(doc)"
													:theme="expiryState(doc).theme"
													variant="subtle"
												>
													{{ expiryState(doc).label }}
												</BBadge>
												<a
													v-if="doc.file"
													:href="doc.file"
													target="_blank"
													rel="noopener"
													class="rounded p-1 text-ink-gray-5 hover:bg-surface-gray-2 hover:text-ink-gray-7 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
													:aria-label="
														__('Open {0}', [doc.document_type])
													"
												>
													<ExternalLink
														class="h-3.5 w-3.5"
														aria-hidden="true"
													/>
												</a>
											</div>
										</li>
									</ul>
								</div>
							</div>
						</template>
					</section>
				</div>

				<!-- Sidebar: activity first, then context -->
				<div
					class="border-t border-outline-gray-1 bg-surface-white p-4 sm:border-l sm:border-t-0 sm:p-5"
				>
					<div class="space-y-5">
						<EmployeeActivitySidebar
							:leave="leavePayload"
							:skills="skillsPayload"
							:training="trainingPayload"
							:talent="talentPayload"
							:contract="contractPayload"
							:event-map="eventMap"
							:loading="activityLoading"
						/>

						<!-- Contact -->
						<div v-if="companyEmail || personalEmail || cellNumber">
							<h4
								class="mb-3 text-sm font-medium text-ink-gray-7"
							>
								{{ __("Contact") }}
							</h4>
							<div class="space-y-3">
								<div v-if="companyEmail">
									<p class="text-[10px] uppercase text-ink-gray-4">
										{{ __("Email") }}
									</p>
									<p class="truncate text-sm text-ink-gray-8">
										{{ companyEmail }}
									</p>
								</div>
								<div v-if="personalEmail">
									<p class="text-[10px] uppercase text-ink-gray-4">
										{{ __("Personal email") }}
									</p>
									<p class="truncate text-sm text-ink-gray-8">
										{{ personalEmail }}
									</p>
								</div>
								<div v-if="cellNumber">
									<p class="text-[10px] uppercase text-ink-gray-4">
										{{ __("Phone") }}
									</p>
									<p class="text-sm text-ink-gray-8">{{ cellNumber }}</p>
								</div>
							</div>
						</div>

						<!-- Manager -->
						<div v-if="manager">
							<h4
								class="mb-3 text-sm font-medium text-ink-gray-7"
							>
								{{ __("Reports to") }}
							</h4>
							<router-link
								:to="recordRoute('Employee', manager.name)"
								class="flex items-center gap-2 rounded-lg bg-surface-white p-2 text-sm text-ink-gray-8 hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
							>
								<BAvatar
									:label="manager.employee_name"
									:image="manager.image"
									size="sm"
								/>
								<div class="min-w-0">
									<p class="truncate font-medium">{{ manager.employee_name }}</p>
									<p
										v-if="manager.designation"
										class="truncate text-xs text-ink-gray-5"
									>
										{{ manager.designation }}
									</p>
								</div>
							</router-link>
						</div>

						<!-- Direct reports -->
						<div v-if="directReports.length">
							<h4
								class="mb-3 text-sm font-medium text-ink-gray-7"
							>
								{{ __("Direct reports") }} ({{ directReports.length }})
							</h4>
							<ul class="space-y-1">
								<li v-for="report in directReports" :key="report.name">
									<router-link
										:to="recordRoute('Employee', report.name)"
										class="flex items-center gap-2 rounded-lg p-2 text-sm text-ink-gray-8 hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
									>
										<BAvatar
											:label="report.employee_name"
											:image="report.image"
											size="sm"
										/>
										<span class="truncate">{{ report.employee_name }}</span>
									</router-link>
								</li>
							</ul>
						</div>
					</div>
				</div>
			</div>
		</div>

		<!-- Request leave (self-service) -->
		<LeaveRequestDialog v-model="showLeaveDialog" @submitted="onLeaveSubmitted" />

		<!-- Edit Profile Dialog -->
		<Dialog v-model="showEditDialog" :title="__('Edit profile')">
			<template #default>
				<div class="space-y-4">
					<ProfileFieldControl
						v-for="field in editFields"
						:key="field.fieldname"
						:field="field"
						:filters="field.filters"
						trigger="button"
						v-model="editForm[field.fieldname]"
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
						:loading="saveEditResource.loading || saveReportsToResource.loading"
						@click="saveEdit"
					>
						{{ __("Save changes") }}
					</Button>
				</div>
			</template>
		</Dialog>

		<!-- Change Status Dialog -->
		<Dialog v-model="showStatusDialog" :title="__('Change employee status')">
			<template #default>
				<div class="space-y-4">
					<div>
						<p class="mb-1 text-sm text-ink-gray-5">{{ __("Current status") }}</p>
						<StatusBadge :status="status" doctype="Employee" />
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
