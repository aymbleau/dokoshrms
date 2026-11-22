<script setup>
// Bespoke record page for Training Request: an employee's training need, its
// approval state and the programme sessions that could answer it. Replaces the
// generic hero+sections layout because the document IS a small workflow — the
// status lifecycle (Open → Approved/Rejected → Planned → Completed) deserves
// one-tap actions, not a field edit dialog.
import { computed, ref, watch } from "vue";
import { createListResource, createResource, Dialog, Dropdown, toast } from "frappe-ui";
import { ClipboardCheck, ExternalLink, MoreVertical } from "lucide-vue-next";
import { BAvatar, BBadge } from "dokos-ui";
import dayjs from "@/utils/dayjs";

import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import { recordRoute } from "@/utils/recordRoute";
import { formatDate, formatAmount } from "@/utils/format";
import { errorMessage } from "@/utils/errors";

const props = defineProps({
	record: { type: Object, required: true },
	values: { type: Object, required: true },
	deskUrl: { type: String, default: "" },
});
const emit = defineEmits(["refresh"]);

const requestName = computed(() => props.record?.name);

const canWrite = computed(() => !!props.record?.permissions?.write);
const isOpen = computed(() => props.values?.status === "Open");

// Only the employee's manager (or HR) may approve or reject; the server decides.
const decisionRights = createResource({
	url: "hrms.hr.doctype.training_request.training_request.can_decide_request",
	params: { name: props.record?.name },
	auto: !!props.record?.name,
});
const canDecide = computed(() => isOpen.value && !!decisionRights.data);

const employeeResource = createListResource({
	doctype: "Employee",
	fields: ["employee_name", "image"],
	filters: { name: props.values.employee || "" },
	auto: !!props.values.employee,
	pageLength: 1,
});
watch(
	() => props.values.employee,
	(employee) => {
		if (!employee) return;
		employeeResource.filters = { name: employee };
		employeeResource.reload();
	},
);

const initials = computed(() =>
	(props.values.employee_name || "")
		.split(" ")
		.map((p) => p[0])
		.join("")
		.toUpperCase()
		.slice(0, 2),
);
const employeeImage = computed(() => employeeResource.data?.[0]?.image || "");

const contextLine = computed(() => {
	const parts = [];
	if (props.values.department) parts.push(props.values.department);
	if (props.values.company) parts.push(props.values.company);
	return parts.join(" · ");
});

const costLabel = computed(() =>
	props.values.estimated_cost == null
		? ""
		: formatAmount(props.values.estimated_cost, props.values.currency),
);

// --- Status lifecycle -------------------------------------------------------

const STATUS_OPTIONS = ["Open", "Approved", "Rejected", "Planned", "Completed"];

const showStatusDialog = ref(false);
const newStatus = ref("");
const statusOptions = STATUS_OPTIONS.map((status) => ({ label: __(status), value: status }));
const saveStatusResource = createResource({ url: "frappe.client.set_value" });

function openStatusDialog(status = "") {
	newStatus.value = status || props.values.status || "";
	showStatusDialog.value = true;
}

async function saveStatus() {
	try {
		await saveStatusResource.submit({
			doctype: "Training Request",
			name: requestName.value,
			fieldname: { status: newStatus.value },
		});
		toast.success(__("Status updated"));
		showStatusDialog.value = false;
		emit("refresh");
	} catch {
		toast.error(errorMessage(saveStatusResource.error) || __("Could not update status"));
	}
}

const setStatusResource = createResource({
	url: "hrms.hr.doctype.training_request.training_request.decide",
});

async function setStatus(status) {
	try {
		await setStatusResource.submit({
			name: requestName.value,
			approve: status === "Approved" ? 1 : 0,
		});
		toast.success(__("Request {0}", [__(status)]));
		emit("refresh");
	} catch {
		toast.error(errorMessage(setStatusResource.error) || __("Could not update status"));
	}
}

const headerActions = computed(() => {
	const actions = [];
	if (canWrite.value) {
		actions.push({
			label: __("Change status"),
			icon: "lucide-repeat",
			onClick: () => openStatusDialog(),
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

// --- Programme sessions -----------------------------------------------------

const sessionsResource = createListResource({
	doctype: "Training Event",
	fields: ["name", "event_name", "start_time", "end_time", "event_status", "location", "delivery_mode"],
	filters: {},
	orderBy: "start_time asc",
	pageLength: 5,
	auto: false,
});

watch(
	() => props.values.training_program,
	(programme) => {
		sessionsResource.filters = programme ? { training_program: programme } : { training_program: "__none__" };
		sessionsResource.reload();
	},
	{ immediate: true },
);

const sessions = computed(() => sessionsResource.data || []);

function eventDay(value) {
	return value ? dayjs(value).format("DD") : "";
}

function eventMonth(value) {
	return value ? dayjs(value).format("MMM") : "";
}

function eventTime(value) {
	return value ? dayjs(value).format("HH:mm") : "";
}
</script>

<template>
	<div class="space-y-4">
		<!-- Breadcrumb navigation -->
		<div class="flex min-w-0 items-center gap-2">
			<AppBackButton />
			<AppBreadcrumbs :items="[{ label: __('HR'), route: { name: 'HR' } }, { label: __('Training'), route: { name: 'Training', params: { tab: 'requests' } } }, { label: values.name || __('Training Request') }]" />
		</div>

		<!-- Main card -->
		<div class="overflow-hidden rounded-lg border border-outline-gray-2 bg-[var(--surface-white)]">
			<!-- Card header -->
			<div class="flex items-start justify-between gap-4 border-b border-outline-gray-2 p-4 sm:p-5">
				<div class="flex items-start gap-3">
					<BAvatar :label="initials || '?'" :image="employeeImage" size="lg" />
					<div class="min-w-0">
						<div class="flex flex-wrap items-center gap-2">
							<router-link
								v-if="values.employee"
								:to="recordRoute('Employee', values.employee)"
								class="text-lg font-medium text-ink-gray-9 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
							>
								{{ values.employee_name || __("Employee") }}
							</router-link>
							<h2 v-else class="text-lg font-medium text-ink-gray-9">
								{{ values.employee_name || __("Training request") }}
							</h2>
							<span v-if="requestName" class="text-xs text-ink-gray-4">{{ requestName }}</span>
						</div>
						<p v-if="contextLine" class="mt-1 text-sm text-ink-gray-5">
							{{ contextLine }}
						</p>
						<div class="mt-2 flex flex-wrap items-center gap-2">
							<StatusBadge :status="values.status" doctype="Training Request" />
							<BBadge v-if="values.priority" theme="gray" variant="subtle">
								{{ __("Priority: {0}", [__(values.priority)]) }}
							</BBadge>
							<!-- Adopted by a plan: makes the Approved → Planned transition legible. -->
							<router-link
								v-if="values.training_plan && ['Planned', 'Completed'].includes(values.status)"
								:to="recordRoute('Training Plan', values.training_plan)"
								class="inline-flex items-center gap-1 text-xs font-medium text-ink-blue-5 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
							>
								<ClipboardCheck class="h-3.5 w-3.5" aria-hidden="true" />
								{{ __("Adopted by training plan {0}", [values.training_plan]) }}
							</router-link>
						</div>
					</div>
				</div>
				<div class="flex shrink-0 items-center gap-2">
					<Button
						v-if="canDecide"
						variant="solid"
						size="sm"
						:loading="setStatusResource.loading"
						@click="setStatus('Approved')"
					>
						{{ __("Approve") }}
					</Button>
					<Button
						v-if="canDecide"
						size="sm"
						:loading="setStatusResource.loading"
						@click="setStatus('Rejected')"
					>
						{{ __("Reject") }}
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
					<!-- Details -->
					<div class="border-b border-outline-gray-2 p-4 sm:p-5">
						<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
							{{ __("Request details") }}
						</h4>

						<div class="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
							<div v-if="values.request_date">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Requested on") }}</p>
								<p class="text-sm text-ink-gray-8">{{ formatDate(values.request_date) }}</p>
							</div>
							<div v-if="values.source">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Source") }}</p>
								<p class="text-sm text-ink-gray-8">{{ __(values.source) }}</p>
							</div>
							<div v-if="values.training_program">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Programme") }}</p>
								<router-link
									:to="{ name: 'TrainingProgramDetail', params: { name: values.training_program } }"
									class="inline-flex items-center gap-1 text-sm text-ink-blue-5 hover:underline"
								>
									{{ values.training_program }}
									<ExternalLink class="h-3 w-3" aria-hidden="true" />
								</router-link>
							</div>
							<div v-if="values.training_event">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Requested session") }}</p>
								<router-link
									:to="recordRoute('Training Event', values.training_event)"
									class="inline-flex items-center gap-1 text-sm text-ink-blue-5 hover:underline"
								>
									{{ values.training_event }}
									<ExternalLink class="h-3 w-3" aria-hidden="true" />
								</router-link>
							</div>
							<div v-if="values.linked_skill">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Skill") }}</p>
								<p class="text-sm text-ink-gray-8">{{ values.linked_skill }}</p>
							</div>
							<div v-if="values.training_plan">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Training plan") }}</p>
								<router-link
									:to="recordRoute('Training Plan', values.training_plan)"
									class="inline-flex items-center gap-1 text-sm text-ink-blue-5 hover:underline"
								>
									{{ values.training_plan }}
									<ExternalLink class="h-3 w-3" aria-hidden="true" />
								</router-link>
							</div>
							<div v-if="costLabel">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Estimated cost") }}</p>
								<p class="text-sm font-medium tabular-nums text-ink-gray-8">{{ costLabel }}</p>
							</div>
						</div>
					</div>

					<!-- Need -->
					<div v-if="values.training_need" class="border-b border-outline-gray-2 p-4 sm:p-5">
						<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
							{{ __("Training need") }}
						</h4>
						<p class="whitespace-pre-wrap text-sm text-ink-gray-8">{{ values.training_need }}</p>
					</div>

					<!-- Justification -->
					<div v-if="values.justification" class="border-b border-outline-gray-2 p-4 sm:p-5">
						<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
							{{ __("Justification") }}
						</h4>
						<p class="whitespace-pre-wrap text-sm text-ink-gray-8">{{ values.justification }}</p>
					</div>

					<!-- Programme sessions -->
					<div class="p-4 sm:p-5">
						<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
							{{ __("Sessions for this programme") }}
						</h4>

						<div v-if="sessionsResource.loading && !sessions.length" class="text-sm text-ink-gray-5">
							{{ __("Loading…") }}
						</div>
						<div v-else-if="!sessions.length" class="text-sm text-ink-gray-5">
							{{ __("No sessions scheduled for this programme yet.") }}
						</div>

						<div v-else class="space-y-0 divide-y divide-outline-gray-2">
							<router-link
								v-for="session in sessions"
								:key="session.name"
								:to="recordRoute('Training Event', session.name)"
								class="-mx-2 flex items-center gap-3 rounded-lg px-2 py-3 transition-colors first:pt-0 last:pb-0 hover:bg-surface-gray-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
							>
								<div
									class="flex h-10 w-10 shrink-0 flex-col items-center justify-center rounded-lg bg-surface-blue-1"
								>
									<span class="text-[10px] font-semibold uppercase text-ink-blue-5">
										{{ eventMonth(session.start_time) }}
									</span>
									<span class="text-sm font-bold leading-none text-ink-blue-6">
										{{ eventDay(session.start_time) }}
									</span>
								</div>

								<div class="min-w-0 flex-1">
									<p class="truncate text-sm font-medium text-ink-gray-8">
										{{ session.event_name }}
									</p>
									<p class="mt-0.5 truncate text-xs text-ink-gray-5">
										{{ formatDate(session.start_time) }}
										<template v-if="session.start_time">· {{ eventTime(session.start_time) }}</template>
										<template v-if="session.location">· {{ session.location }}</template>
									</p>
								</div>

								<StatusBadge :status="session.event_status" doctype="Training Event" class="shrink-0" />
							</router-link>
						</div>
					</div>
				</div>

				<!-- Sidebar -->
				<div class="border-t border-outline-gray-2 bg-surface-gray-1 p-4 sm:p-5 lg:border-l lg:border-t-0">
					<div class="space-y-5">
						<div>
							<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
								{{ __("Details") }}
							</h4>
							<div class="space-y-3">
								<div v-if="values.company">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Company") }}</p>
									<p class="text-sm text-ink-gray-8">{{ values.company }}</p>
								</div>
								<div v-if="values.department">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Department") }}</p>
									<p class="text-sm text-ink-gray-8">{{ values.department }}</p>
								</div>
								<div v-if="values.requested_by">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Requested by") }}</p>
									<p class="truncate text-sm text-ink-gray-8">{{ values.requested_by }}</p>
								</div>
							</div>
						</div>
					</div>
				</div>
			</div>
		</div>

		<!-- Change Status Dialog -->
		<Dialog v-model="showStatusDialog" :title="__('Change request status')">
			<template #default>
				<div class="space-y-4">
					<div>
						<p class="mb-1 text-sm text-ink-gray-5">{{ __("Current status") }}</p>
						<StatusBadge :status="values.status" doctype="Training Request" />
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
