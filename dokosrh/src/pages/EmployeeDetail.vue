<script setup>
// The Employee file — the one screen that recaps everything HR holds about a
// person: who they are, their contract history, leave, time, expenses,
// documents, performance, skills, training and succession standing.
//
// Access is enforced server-side by get_employee_file / get_employee_file_tab
// (self + reports_to subtree, or everything for HR), which is also why the tabs
// are server-loaded rather than assembled from client-side list queries: the
// visibility rule is a dokosrh rule and Frappe's permission stack knows nothing
// about it. Tabs load lazily and cache — the file spans ~30 doctypes and most
// visits read one tab.
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import { BAvatar } from "dokos-ui";
import AppEmptyState from "@/components/AppEmptyState.vue";
import AppErrorState from "@/components/AppErrorState.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import EmployeeDocumentsTab from "@/components/employee/EmployeeDocumentsTab.vue";
import EmployeeLeaveTab from "@/components/employee/EmployeeLeaveTab.vue";
import EmployeeOverviewTab from "@/components/employee/EmployeeOverviewTab.vue";
import EmployeePanels from "@/components/employee/EmployeePanels.vue";
import EmployeeSkillsTab from "@/components/employee/EmployeeSkillsTab.vue";
import {
	cachedTab,
	employeeFile,
	fetchEmployeeFile,
	fetchEmployeeTab,
	invalidateTab,
	tabError,
	tabLoading,
} from "@/data/employeeFile";
import { formatDate } from "@/utils/format";
import dayjs from "@/utils/dayjs";

const route = useRoute();
const router = useRouter();

const employee = computed(() => route.params.employee);
const data = computed(() => employeeFile.data || null);
const emp = computed(() => data.value?.employee || null);
const tabs = computed(() => data.value?.tabs || []);

const activeTab = computed(() => {
	const requested = route.params.tab;
	if (requested && tabs.value.some((t) => t.key === requested)) return requested;
	return tabs.value[0]?.key || "overview";
});

const tabPayload = computed(() => cachedTab(employee.value, activeTab.value));

// Tabs that render something other than the default panel tables.
const BESPOKE_TABS = {
	overview: EmployeeOverviewTab,
	leave: EmployeeLeaveTab,
	documents: EmployeeDocumentsTab,
	skills: EmployeeSkillsTab,
};
const tabComponent = computed(() => BESPOKE_TABS[activeTab.value] || EmployeePanels);

const tenure = computed(() => {
	if (!emp.value?.date_of_joining) return null;
	const months = dayjs().diff(dayjs(emp.value.date_of_joining), "month");
	const years = Math.floor(months / 12);
	if (years < 1) return __("{0} mo", [months]);
	return __("{0} y {1} mo", [years, months % 12]);
});

const figures = computed(() => {
	if (!emp.value) return [];
	return [
		{ key: "tenure", label: __("Tenure"), value: tenure.value },
		{ key: "joined", label: __("Joined"), value: formatDate(emp.value.date_of_joining) },
		{ key: "contract", label: __("Contract"), value: emp.value.employment_type },
		{
			key: "reports",
			label: __("Direct reports"),
			value: String(data.value?.direct_reports?.length ?? 0),
		},
	];
});

// The Overview tab edits in place, so leaving the page (or switching tab) with an
// open edit would silently drop it. Only that tab reports dirtiness; the others
// are read-only, so `isDirty` is simply absent on them.
const tabRef = ref(null);
const isDirty = () => !!tabRef.value?.isDirty?.();

function confirmDiscard() {
	// eslint-disable-next-line no-alert -- a native confirm is the only blocking
	// prompt available; frappe-ui's Dialog cannot gate a synchronous navigation.
	return window.confirm(__("You have unsaved changes. Discard them?"));
}

function goToTab(key) {
	if (key === activeTab.value) return;
	if (isDirty() && !confirmDiscard()) return;
	router.push({ name: "EmployeeDetail", params: { employee: employee.value, tab: key } });
}

function warnOnUnload(event) {
	if (!isDirty()) return;
	event.preventDefault();
	event.returnValue = "";
}

onMounted(() => window.addEventListener("beforeunload", warnOnUnload));
onBeforeUnmount(() => window.removeEventListener("beforeunload", warnOnUnload));

onBeforeRouteLeave((to) => {
	// goToTab already asked; don't prompt twice for the same navigation.
	if (to.name === "EmployeeDetail" && to.params.employee === employee.value) return true;
	return isDirty() ? confirmDiscard() : true;
});

function reloadActiveTab() {
	invalidateTab(employee.value, activeTab.value);
	fetchEmployeeTab(employee.value, activeTab.value, { force: true });
}

watch(
	employee,
	(name) => {
		if (name) fetchEmployeeFile(name);
	},
	{ immediate: true },
);

// Load a tab the first time it becomes active (and once the manifest has told us
// which tabs exist at all).
watch(
	[employee, activeTab, () => employeeFile.data],
	() => {
		if (!employee.value || !data.value) return;
		fetchEmployeeTab(employee.value, activeTab.value);
	},
	{ immediate: true },
);
</script>

<template>
	<BPage>
		<BHeader :title="emp?.employee_name || __('Employee')" :back-to="true" />

		<div v-if="employeeFile.loading && !emp" class="py-8 text-center text-ink-gray-5">
			{{ __("Loading…") }}
		</div>
		<AppErrorState v-else-if="employeeFile.error" :error="employeeFile.error" />
		<AppEmptyState
			v-else-if="!emp"
			icon="lucide-user-x"
			:title="__('Employee not found')"
			:description="__('This employee could not be loaded.')"
		/>

		<div v-else data-area="people" class="space-y-4">
			<!-- Identity -->
			<div
				class="rounded-lg border border-[var(--area-line,theme(colors.outline.gray.2))] bg-[var(--area-tint,theme(colors.surface.white))] p-4"
			>
				<div class="flex flex-wrap items-start gap-4">
					<BAvatar :label="emp.employee_name" :image="emp.image" size="2xl" />
					<div class="min-w-0 flex-1">
						<div class="flex flex-wrap items-center gap-2">
							<h2 class="truncate text-lg font-semibold text-ink-gray-9">
								{{ emp.employee_name }}
							</h2>
							<StatusBadge
								v-if="emp.status"
								:status="emp.status"
								doctype="Employee"
							/>
						</div>
						<p class="truncate text-sm text-ink-gray-6">
							{{ emp.designation || __("—") }}
							<span v-if="emp.department"> · {{ emp.department }}</span>
							<span v-if="emp.company"> · {{ emp.company }}</span>
						</p>
						<dl class="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-xs text-ink-gray-5">
							<div class="flex gap-1">
								<dt>{{ __("ID") }}</dt>
								<dd class="font-medium text-ink-gray-7">{{ emp.name }}</dd>
							</div>
							<div v-if="data.manager" class="flex gap-1">
								<dt>{{ __("Reports to") }}</dt>
								<dd>
									<router-link
										:to="{
											name: 'EmployeeDetail',
											params: { employee: data.manager.name },
										}"
										class="font-medium text-ink-gray-7 underline decoration-ink-gray-5 underline-offset-2 hover:decoration-ink-gray-8 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
									>
										{{ data.manager.employee_name }}
									</router-link>
								</dd>
							</div>
							<div v-if="emp.branch" class="flex gap-1">
								<dt>{{ __("Branch") }}</dt>
								<dd class="font-medium text-ink-gray-7">{{ emp.branch }}</dd>
							</div>
						</dl>
					</div>
				</div>

				<!-- Direct reports -->
				<div
					v-if="data.direct_reports?.length"
					class="mt-4 border-t border-outline-gray-2 pt-3"
				>
					<p
						class="mb-2 text-xs font-medium uppercase tracking-wide text-[var(--area-ink)]"
					>
						{{ __("Direct reports") }}
					</p>
					<ul class="flex flex-wrap gap-2">
						<li v-for="report in data.direct_reports" :key="report.name">
							<router-link
								:to="{ name: 'EmployeeDetail', params: { employee: report.name } }"
								class="flex items-center gap-2 rounded-full bg-surface-white py-1 pl-1 pr-3 text-xs text-ink-gray-8 hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
							>
								<BAvatar
									:label="report.employee_name"
									:image="report.image"
									size="sm"
								/>
								{{ report.employee_name }}
							</router-link>
						</li>
					</ul>
				</div>
			</div>

			<!-- Key figures -->
			<div class="grid grid-cols-2 gap-3 sm:grid-cols-4">
				<div
					v-for="figure in figures"
					:key="figure.key"
					class="rounded-lg border border-[var(--area-line,theme(colors.outline.gray.2))] bg-[var(--area-tint,theme(colors.surface.white))] p-4"
				>
					<p
						class="text-xs font-medium uppercase tracking-wide text-[var(--area-ink,theme(colors.ink.gray.5))]"
					>
						{{ figure.label }}
					</p>
					<p class="mt-1 truncate text-xl font-semibold text-ink-gray-9">
						{{ figure.value || "—" }}
					</p>
				</div>
			</div>

			<!-- Tabs -->
			<nav
				class="flex gap-1 overflow-x-auto border-b border-outline-gray-2"
				:aria-label="__('Employee file')"
			>
				<button
					v-for="tab in tabs"
					:key="tab.key"
					type="button"
					:aria-current="tab.key === activeTab ? 'page' : undefined"
					class="whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3 motion-reduce:transition-none"
					:class="
						tab.key === activeTab
							? 'border-[var(--area-ink,theme(colors.ink.gray.9))] text-[var(--area-ink,theme(colors.ink.gray.9))]'
							: 'border-transparent text-ink-gray-5 hover:text-ink-gray-8'
					"
					@click="goToTab(tab.key)"
				>
					{{ tab.label }}
					<span v-if="tab.count" class="ml-1 tabular-nums text-ink-gray-4">{{
						tab.count
					}}</span>
				</button>
			</nav>

			<div v-if="tabLoading && !tabPayload" class="py-8 text-center text-ink-gray-5">
				{{ __("Loading…") }}
			</div>
			<AppErrorState v-else-if="tabError" :error="tabError" @retry="reloadActiveTab" />
			<component
				:is="tabComponent"
				v-else-if="tabPayload"
				ref="tabRef"
				:payload="tabPayload"
				:employee="employee"
				@saved="reloadActiveTab"
			/>
		</div>
	</BPage>
</template>
