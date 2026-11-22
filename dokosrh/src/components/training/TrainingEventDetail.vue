<script setup>
// Bespoke record page for Training Event: one session, its participants and
// what came out of it (results, feedback). Replaces the generic layout because
// the child table IS the page: enrolment, attendance and per-participant
// outcomes need row-level actions the generic grid cannot offer, and the
// document is submittable so Draft → Submitted → Cancelled lives here too.
import { computed, ref, watch } from "vue";
import { createListResource, createResource, Dialog, Dropdown, call, toast } from "frappe-ui";
import { Award, ExternalLink, MoreVertical } from "lucide-vue-next";
import { BAvatar, BBadge } from "dokos-ui";
import dayjs from "@/utils/dayjs";

import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import { recordRoute } from "@/utils/recordRoute";
import { formatAmount } from "@/utils/format";
import { errorMessage } from "@/utils/errors";

const props = defineProps({
	record: { type: Object, required: true },
	values: { type: Object, required: true },
	deskUrl: { type: String, default: "" },
});
const emit = defineEmits(["refresh"]);

const eventName = computed(() => props.record?.name);

const canWrite = computed(() => !!props.record?.permissions?.write);
const canSubmit = computed(() => !!props.record?.permissions?.submit);
const canCancel = computed(() => !!props.record?.permissions?.cancel);
const isDraft = computed(() => props.record?.docstatus === 0);
const isCancelled = computed(() => props.record?.docstatus === 2);
// Enrolment and logistics freeze once submitted; outcomes stay visible.
const canManageRows = computed(() => canWrite.value && isDraft.value);

const DOCSTATUS_LABELS = { 0: __("Draft"), 1: __("Submitted"), 2: __("Cancelled") };
const DOCSTATUS_THEMES = { 0: "orange", 1: "green", 2: "red" };

const contextLine = computed(() => {
	const parts = [];
	if (props.values.training_program) parts.push(props.values.training_program);
	if (props.values.location) parts.push(props.values.location);
	if (props.values.delivery_mode) parts.push(__(props.values.delivery_mode));
	return parts.join(" · ");
});

function initialsOf(name) {
	if (!name) return "";
	return name
		.split(" ")
		.map((p) => p[0])
		.join("")
		.toUpperCase()
		.slice(0, 2);
}

// --- Participants -----------------------------------------------------------

// get_record's child_tables payload carries no row id and no fetched display
// fields, so enrolment is read through a permission-checked list instead; the
// row `name` it returns is what the row-level mutations below address.
const participantResource = createListResource({
	doctype: "Training Event Employee",
	// `parent` is required for child-table lists: without it, frappe's
	// field-level read permissions strip every requested column but `name`.
	parent: "Training Event",
	fields: ["name", "employee", "employee_name", "department", "status", "attendance", "is_mandatory"],
	filters: {},
	orderBy: "idx asc",
	auto: false,
});

const employeeImages = createListResource({
	doctype: "Employee",
	fields: ["name", "image"],
	filters: [["name", "in", []]],
	pageLength: 0,
	auto: false,
});

watch(
	eventName,
	(name) => {
		participantResource.filters = name ? { parent: name, parenttype: "Training Event" } : {};
		participantResource.reload();
	},
	{ immediate: true },
);

function loadParticipants() {
	if (!eventName.value) return;
	participantResource.filters = { parent: eventName.value, parenttype: "Training Event" };
	participantResource.reload();
}

const resultsResource = createListResource({
	doctype: "Training Result",
	fields: ["name", "docstatus", "creation"],
	filters: {},
	orderBy: "creation desc",
	pageLength: 10,
	auto: false,
});

const feedbacksResource = createListResource({
	doctype: "Training Feedback",
	fields: ["name", "employee", "employee_name", "creation"],
	filters: {},
	orderBy: "creation desc",
	pageLength: 50,
	auto: false,
});

function loadRelated() {
	if (!eventName.value) return;
	resultsResource.filters = { training_event: eventName.value };
	resultsResource.reload();
	feedbacksResource.filters = { training_event: eventName.value };
	feedbacksResource.reload();
}

watch(eventName, loadRelated, { immediate: true });

const feedbackMap = computed(() => {
	const map = new Map();
	for (const fb of feedbacksResource.data || []) {
		if (!map.has(fb.employee)) map.set(fb.employee, fb);
	}
	return map;
});

function feedbackOf(participant) {
	return feedbackMap.value.get(participant.employee) || null;
}

const imageMap = computed(() => {
	const map = new Map();
	for (const row of employeeImages.data || []) map.set(row.name, row.image || "");
	return map;
});

const participants = computed(() =>
	(participantResource.data || []).map((row) => ({
		id: row.name,
		employee: row.employee,
		employee_name: row.employee_name,
		department: row.department || "",
		status: row.status || "",
		attendance: row.attendance || "",
		is_mandatory: !!row.is_mandatory,
		image: imageMap.value.get(row.employee) || "",
	})),
);

// Keyed on the joined employee ids so avatars fetch once per roster change,
// not on every unrelated recompute.
const participantEmployeeKey = computed(() =>
	participants.value
		.map((p) => p.employee)
		.filter(Boolean)
		.join(","),
);

watch(participantEmployeeKey, (key) => {
	if (!key) return;
	employeeImages.filters = [["name", "in", key.split(",")]];
	employeeImages.reload();
});

const participantCount = computed(() => participants.value.length);
const presentCount = computed(
	() => participants.value.filter((p) => p.attendance === "Present").length,
);
const resultCount = computed(() => (resultsResource.data || []).length);
const feedbackCount = computed(() => (feedbacksResource.data || []).length);

// --- Row actions ------------------------------------------------------------

const setAttendanceResource = createResource({ url: "frappe.client.set_value" });

async function setAttendance(participant, attendance) {
	try {
		await setAttendanceResource.submit({
			doctype: "Training Event Employee",
			name: participant.id,
			fieldname: { attendance },
		});
		emit("refresh");
		loadParticipants();
	} catch {
		toast.error(errorMessage(setAttendanceResource.error) || __("Could not update attendance"));
	}
}

async function removeParticipant(participant) {
	if (!window.confirm(__("Remove {0} from this session?", [participant.employee_name]))) return;
	try {
		await call("frappe.client.delete", {
			doctype: "Training Event Employee",
			name: participant.id,
		});
		toast.success(__("Participant removed"));
		emit("refresh");
		loadParticipants();
	} catch (e) {
		toast.error(errorMessage(e) || __("Could not remove participant"));
	}
}

// --- Add participant --------------------------------------------------------

const showAddDialog = ref(false);
const newEmployee = ref("");
const newMandatory = ref(false);
const addParticipantResource = createResource({ url: "frappe.client.insert" });

async function addParticipant() {
	if (!newEmployee.value) return;
	if (participants.value.some((p) => p.employee === newEmployee.value)) {
		toast.error(__("This employee is already enrolled"));
		return;
	}
	try {
		await addParticipantResource.submit({
			doc: {
				doctype: "Training Event Employee",
				parent: eventName.value,
				parenttype: "Training Event",
				parentfield: "employees",
				employee: newEmployee.value,
				is_mandatory: newMandatory.value ? 1 : 0,
			},
		});
		toast.success(__("Participant added"));
		newEmployee.value = "";
		newMandatory.value = false;
		showAddDialog.value = false;
		emit("refresh");
		loadParticipants();
	} catch {
		toast.error(errorMessage(addParticipantResource.error) || __("Could not add participant"));
	}
}

// --- Document lifecycle -----------------------------------------------------

const submitResource = createResource({ url: "frappe.client.submit" });

const submitting = ref(false);

async function submitEvent() {
	if (!window.confirm(__("Submit this training event? It will become read-only."))) return;
	submitting.value = true;
	try {
		// frappe.client.submit rebuilds the doc from the payload and compares its
		// `modified` against the database, so the COMPLETE document must be sent:
		// a bare {doctype, name} payload yields modified=None and always trips
		// TimestampMismatchError. Fetching right before submitting keeps Frappe's
		// optimistic-concurrency check meaningful (a real concurrent write still fails).
		const fullDoc = await call("frappe.client.get", {
			doctype: "Training Event",
			name: eventName.value,
		});
		await submitResource.submit({ doc: fullDoc });
		toast.success(__("Event submitted"));
		emit("refresh");
	} catch {
		toast.error(errorMessage(submitResource.error) || __("Could not submit event"));
	} finally {
		submitting.value = false;
	}
}

const cancelResource = createResource({ url: "frappe.client.cancel" });

async function cancelEvent() {
	if (!window.confirm(__("Are you sure you want to cancel this training event?"))) return;
	try {
		await cancelResource.submit({
			doctype: "Training Event",
			name: eventName.value,
		});
		toast.success(__("Event cancelled"));
		emit("refresh");
	} catch {
		toast.error(errorMessage(cancelResource.error) || __("Could not cancel event"));
	}
}

// --- Edit details -----------------------------------------------------------

const EVENT_STATUS_OPTIONS = ["Scheduled", "Completed", "Cancelled"].map((s) => ({
	label: __(s),
	value: s,
}));

const showEditDialog = ref(false);
const editForm = ref({ event_status: "", location: "", start_time: "", end_time: "" });
const saveEditResource = createResource({ url: "frappe.client.set_value" });

function openEditDialog() {
	editForm.value = {
		event_status: props.values.event_status || "",
		location: props.values.location || "",
		start_time: props.values.start_time ? dayjs(props.values.start_time).format("YYYY-MM-DDTHH:mm") : "",
		end_time: props.values.end_time ? dayjs(props.values.end_time).format("YYYY-MM-DDTHH:mm") : "",
	};
	showEditDialog.value = true;
}

async function saveEdit() {
	if (!editForm.value.event_status) {
		toast.error(__("Status is required"));
		return;
	}
	if (
		editForm.value.start_time &&
		editForm.value.end_time &&
		dayjs(editForm.value.end_time).isBefore(dayjs(editForm.value.start_time))
	) {
		toast.error(__("The end must be after the start"));
		return;
	}
	try {
		const fieldname = {};
		for (const key of ["event_status", "location"]) {
			fieldname[key] = editForm.value[key];
		}
		if (editForm.value.start_time) fieldname.start_time = dayjs(editForm.value.start_time).format("YYYY-MM-DD HH:mm:ss");
		if (editForm.value.end_time) fieldname.end_time = dayjs(editForm.value.end_time).format("YYYY-MM-DD HH:mm:ss");
		await saveEditResource.submit({
			doctype: "Training Event",
			name: eventName.value,
			fieldname,
		});
		toast.success(__("Event updated"));
		showEditDialog.value = false;
		emit("refresh");
	} catch {
		toast.error(errorMessage(saveEditResource.error) || __("Could not update event"));
	}
}

const headerActions = computed(() => {
	const actions = [];
	if (isDraft.value && canWrite.value) {
		actions.push({
			label: __("Edit details"),
			icon: "lucide-pencil",
			onClick: openEditDialog,
		});
		actions.push({
			label: __("Add participant"),
			icon: "lucide-user-plus",
			onClick: () => (showAddDialog.value = true),
		});
	}
	if (isDraft.value && canSubmit.value) {
		actions.push({
			label: __("Submit event"),
			icon: "lucide-check-circle",
			onClick: submitEvent,
		});
	}
	if (!isCancelled.value && canCancel.value) {
		actions.push({
			label: __("Cancel event"),
			icon: "lucide-x",
			onClick: cancelEvent,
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

function scheduleLabel() {
	const start = props.values.start_time;
	const end = props.values.end_time;
	if (!start) return "";
	const days = `${dayjs(start).format("DD MMM YYYY")} · ${dayjs(start).format("HH:mm")}`;
	return end ? `${days} → ${dayjs(end).format("DD MMM YYYY HH:mm")}` : days;
}

// Presentation-only derivation of the schedule already shown above it.
function durationLabel() {
	const start = props.values.start_time;
	const end = props.values.end_time;
	if (!start || !end) return "";
	const minutes = dayjs(end).diff(dayjs(start), "minute");
	if (minutes <= 0) return "";
	const hours = Math.floor(minutes / 60);
	const rest = minutes % 60;
	return rest ? `${hours}h${String(rest).padStart(2, "0")}` : `${hours}h`;
}
</script>

<template>
	<div class="space-y-4">
		<!-- Breadcrumb navigation -->
		<div class="flex min-w-0 items-center gap-2">
			<AppBackButton />
			<AppBreadcrumbs :items="[{ label: __('HR'), route: { name: 'HR' } }, { label: __('Training'), route: { name: 'Training', params: { tab: 'events' } } }, { label: values.event_name || __('Training Event') }]" />
		</div>

		<!-- Main card -->
		<div class="overflow-hidden rounded-lg border border-outline-gray-2 bg-[var(--surface-white)]">
			<!-- Card header -->
			<div class="flex items-start justify-between gap-4 border-b border-outline-gray-2 p-4 sm:p-5">
				<div class="flex items-start gap-3">
					<div
						v-if="values.start_time"
						class="flex h-12 w-12 shrink-0 flex-col items-center justify-center rounded-xl bg-surface-blue-1"
					>
						<span class="text-[10px] font-semibold uppercase text-ink-blue-5">
							{{ dayjs(values.start_time).format("MMM") }}
						</span>
						<span class="text-lg font-bold leading-none text-ink-blue-6">
							{{ dayjs(values.start_time).format("DD") }}
						</span>
					</div>
					<div class="min-w-0">
						<div class="flex flex-wrap items-center gap-2">
							<h2 class="text-lg font-medium text-ink-gray-9">
								{{ values.event_name || __("Training session") }}
							</h2>
							<span v-if="values.type" class="text-xs text-ink-gray-4">{{ __(values.type) }}</span>
						</div>
						<p v-if="contextLine" class="mt-1 text-sm text-ink-gray-5">
							{{ contextLine }}
						</p>
						<div class="mt-2 flex flex-wrap items-center gap-2">
							<StatusBadge :status="values.event_status" doctype="Training Event" />
							<BBadge :theme="DOCSTATUS_THEMES[record.docstatus]" variant="subtle">
								{{ DOCSTATUS_LABELS[record.docstatus] }}
							</BBadge>
							<span
								v-if="values.has_certificate"
								class="inline-flex items-center gap-1 text-xs font-medium text-ink-green-7"
							>
								<Award class="h-3.5 w-3.5" aria-hidden="true" />
								{{ __("Certificate") }}
							</span>
						</div>
					</div>
				</div>
				<div class="flex shrink-0 items-center gap-2">
					<Button
						v-if="isDraft && canSubmit"
						variant="solid"
						size="sm"
						:loading="submitting"
						@click="submitEvent"
					>
						{{ __("Submit") }}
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
					<!-- Participants -->
					<div class="border-b border-outline-gray-2 p-4 sm:p-5">
						<div class="mb-3 flex flex-wrap items-center justify-between gap-2">
							<h4 class="text-xs font-medium uppercase tracking-wide text-ink-gray-5">
								{{
									__("Participants ({0})", [participantCount])
								}}
							</h4>
							<Button
								v-if="canManageRows"
								variant="ghost"
								size="xs"
								@click="showAddDialog = true"
							>
								+ {{ __("Add participant") }}
							</Button>
						</div>

						<div v-if="!participants.length" class="text-sm text-ink-gray-5">
							{{ __("No participants yet.") }}
						</div>

						<div v-else class="space-y-0 divide-y divide-outline-gray-2">
							<div
								v-for="participant in participants"
								:key="participant.id"
								class="flex items-start gap-3 py-3 first:pt-0 last:pb-0"
							>
								<BAvatar :label="initialsOf(participant.employee_name)" :image="participant.image" size="md" />
								<div class="min-w-0 flex-1">
									<div class="flex flex-wrap items-center justify-between gap-2">
										<div class="min-w-0">
											<router-link
												v-if="participant.employee"
												:to="recordRoute('Employee', participant.employee)"
												class="text-sm font-medium text-ink-gray-9 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
											>
												{{ participant.employee_name }}
											</router-link>
											<span v-else class="text-sm font-medium text-ink-gray-9">
												{{ participant.employee_name }}
											</span>
											<span v-if="participant.is_mandatory" class="ml-1.5 text-xs font-medium text-ink-orange-7">
												{{ __("Mandatory") }}
											</span>
											<p v-if="participant.department" class="truncate text-xs text-ink-gray-5">
												{{ participant.department }}
											</p>
										</div>
										<div class="flex shrink-0 items-center gap-2">
											<router-link
												v-if="feedbackOf(participant)"
												:to="recordRoute('Training Feedback', feedbackOf(participant).name)"
												class="text-xs text-ink-blue-5 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
											>
												{{ __("Feedback") }}
											</router-link>
											<StatusBadge
												v-if="participant.status"
												:status="participant.status"
												doctype="Training Event Employee"
											/>
											<select
												v-if="canManageRows"
												:value="participant.attendance"
												class="h-7 rounded border border-outline-gray-2 bg-[var(--surface-white)] px-1.5 text-xs text-ink-gray-7 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
												:aria-label="__('Attendance')"
												@change="setAttendance(participant, $event.target.value)"
											>
												<option value=""></option>
												<option value="Present">{{ __("Present") }}</option>
												<option value="Absent">{{ __("Absent") }}</option>
											</select>
											<StatusBadge
												v-else-if="participant.attendance"
												:status="participant.attendance"
												doctype="Training Event Employee"
											/>
											<button
												v-if="canManageRows"
												type="button"
												class="rounded p-0.5 text-ink-gray-4 hover:bg-surface-red-2 hover:text-ink-red-7"
												:aria-label="__('Remove participant')"
												@click="removeParticipant(participant)"
											>
												&times;
											</button>
										</div>
									</div>
								</div>
							</div>
						</div>

						<!-- Outcomes -->
						<p v-if="participantCount" class="mt-3 text-xs text-ink-gray-5">
							{{
								__("{0} present · {1} results · {2} feedbacks", [
									presentCount,
									resultCount,
									feedbackCount,
								])
							}}
						</p>
						<router-link
							v-if="resultCount"
							:to="recordRoute('Training Result', resultsResource.data[0].name)"
							class="mt-2 inline-flex items-center gap-1 text-xs text-ink-blue-5 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						>
							{{ __("Open latest result sheet") }}
							<ExternalLink class="h-3 w-3" aria-hidden="true" />
						</router-link>
					</div>

					<!-- Introduction -->
					<div v-if="values.introduction" class="border-b border-outline-gray-2 p-4 sm:p-5">
						<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
							{{ __("Introduction") }}
						</h4>
						<p class="whitespace-pre-wrap text-sm text-ink-gray-8">{{ values.introduction }}</p>
					</div>

					<!-- Logistics -->
					<div class="p-4 sm:p-5">
						<h4 class="mb-3 text-xs font-medium uppercase tracking-wide text-ink-gray-5">
							{{ __("Logistics") }}
						</h4>

						<div class="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
							<div v-if="values.trainer_name">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Trainer") }}</p>
								<p class="text-sm text-ink-gray-8">{{ values.trainer_name }}</p>
							</div>
							<div v-if="values.supplier">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Supplier") }}</p>
								<p class="text-sm text-ink-gray-8">{{ values.supplier }}</p>
							</div>
							<div v-if="values.contact_number">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Contact") }}</p>
								<p class="text-sm text-ink-gray-8">{{ values.contact_number }}</p>
							</div>
							<div v-if="values.course">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Course") }}</p>
								<p class="text-sm text-ink-gray-8">{{ values.course }}</p>
							</div>
							<div v-if="values.level">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Level") }}</p>
								<p class="text-sm text-ink-gray-8">{{ __(values.level) }}</p>
							</div>
							<div v-if="values.cost != null">
								<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Cost") }}</p>
								<p class="text-sm font-medium tabular-nums text-ink-gray-8">
									{{ formatAmount(values.cost, values.currency) }}
								</p>
							</div>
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
								<div v-if="scheduleLabel()">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("When") }}</p>
									<p class="text-sm text-ink-gray-8">{{ scheduleLabel() }}</p>
								</div>
								<div v-if="durationLabel()">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Duration") }}</p>
									<p class="text-sm text-ink-gray-8">{{ durationLabel() }}</p>
								</div>
								<div v-if="values.location">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Where") }}</p>
									<p class="text-sm text-ink-gray-8">{{ values.location }}</p>
								</div>
								<div v-if="values.delivery_mode">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Delivery") }}</p>
									<p class="text-sm text-ink-gray-8">{{ __(values.delivery_mode) }}</p>
								</div>
								<div v-if="values.training_program">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Programme") }}</p>
									<router-link
										:to="{ name: 'TrainingProgramDetail', params: { name: values.training_program } }"
										class="inline-flex items-center gap-1 text-sm text-ink-blue-5 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
									>
										{{ values.training_program }}
										<ExternalLink class="h-3 w-3" aria-hidden="true" />
									</router-link>
								</div>
								<div v-if="values.training_plan">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Training plan") }}</p>
									<router-link
										:to="recordRoute('Training Plan', values.training_plan)"
										class="inline-flex items-center gap-1 text-sm text-ink-blue-5 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
									>
										{{ values.training_plan }}
										<ExternalLink class="h-3 w-3" aria-hidden="true" />
									</router-link>
								</div>
								<div v-if="values.company">
									<p class="text-[10px] uppercase text-ink-gray-4">{{ __("Company") }}</p>
									<p class="text-sm text-ink-gray-8">{{ values.company }}</p>
								</div>
							</div>
						</div>
					</div>
				</div>
			</div>
		</div>

		<!-- Add Participant Dialog -->
		<Dialog v-model="showAddDialog" :title="__('Add participant')">
			<template #default>
				<div class="space-y-4">
					<BFrappeLink
						v-model="newEmployee"
						doctype="Employee"
						:label="__('Employee')"
					/>
					<FormControl
						v-model="newMandatory"
						type="checkbox"
						:label="__('Mandatory attendance')"
					/>
				</div>
			</template>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button @click="showAddDialog = false">
						{{ __("Cancel") }}
					</Button>
					<Button
						variant="solid"
						:loading="addParticipantResource.loading"
						:disabled="!newEmployee"
						@click="addParticipant"
					>
						{{ __("Add") }}
					</Button>
				</div>
			</template>
		</Dialog>

		<!-- Edit Details Dialog -->
		<Dialog v-model="showEditDialog" :title="__('Edit session')">
			<template #default>
				<div class="space-y-4">
					<FormControl
						v-model="editForm.event_status"
						type="select"
						:label="__('Status')"
						:options="EVENT_STATUS_OPTIONS"
					/>
					<FormControl
						v-model="editForm.location"
						type="text"
						:label="__('Location')"
					/>
					<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
						<FormControl
							v-model="editForm.start_time"
							type="datetime-local"
							:label="__('Starts')"
						/>
						<FormControl
							v-model="editForm.end_time"
							type="datetime-local"
							:label="__('Ends')"
						/>
					</div>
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
	</div>
</template>
