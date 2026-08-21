<script setup>
import { computed, watch } from "vue";
import { createListResource } from "frappe-ui";
import { BAvatar } from "dokos-ui";
import { recordRoute } from "@/utils/recordRoute";

const props = defineProps({
	// EmployeeDetail path: payload from the employee-file tab + employee ID.
	payload: { type: Object, default: () => ({}) },
	employee: { type: String, default: "" },
	// RecordPage path: the full record + flattened field values.
	record: { type: Object, default: null },
	values: { type: Object, default: () => ({}) },
});

const RATING_SCALE = 5;

// ── Normalised data source ───────────────────────────────────────────────────
// The component works in two contexts: as a tab inside EmployeeDetail (receiving
// `payload` + `employee`) and as a bespoke RecordPage (receiving `record` +
// `values`).  The helpers below extract the same shape from either source.

const isRecordPage = computed(() => !!props.record);

const employeeId = computed(() =>
	isRecordPage.value ? props.values.employee || "" : props.employee,
);

// Employee identity — always fetched from the Employee DocType regardless of
// whether the component is rendered inside EmployeeDetail or as a bespoke
// RecordPage.  `employeeId` is derived from props.employee (EmployeeDetail) or
// props.values.employee (RecordPage, the Link field on Employee Skill Map).
const employeeInfo = createListResource({
	doctype: "Employee",
	fields: ["employee_name", "designation", "department", "image", "job_profile"],
	filters: { name: employeeId.value },
	auto: !!employeeId.value,
	pageLength: 1,
});

const employeeName = computed(() => employeeInfo.data?.[0]?.employee_name || "");
const empDesignation = computed(() => employeeInfo.data?.[0]?.designation || "");
const empDepartment = computed(() => employeeInfo.data?.[0]?.department || "");
const empImage = computed(() => employeeInfo.data?.[0]?.image || "");
const jobProfile = computed(() => employeeInfo.data?.[0]?.job_profile || "");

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

// ── Skills ───────────────────────────────────────────────────────────────────
// RecordPage: rows come from the `employee_skills` child table descriptor.
// EmployeeDetail: rows come from `payload.skills`.
const skills = computed(() => {
	if (isRecordPage.value) {
		const table = (props.record.child_tables || []).find(
			(t) => t.fieldname === "employee_skills",
		);
		return (table?.rows || []).map((row) => ({
			...row,
			stars: Math.round(Number(row.proficiency || 0) * RATING_SCALE),
		}));
	}
	return (props.payload.skills || []).map((row) => ({
		...row,
		stars: Math.round(Number(row.proficiency || 0) * RATING_SCALE),
	}));
});

// ── Trainings ────────────────────────────────────────────────────────────────
const trainings = computed(() => {
	if (isRecordPage.value) {
		const table = (props.record.child_tables || []).find(
			(t) => t.fieldname === "trainings",
		);
		return table?.rows || [];
	}
	return props.payload.trainings || [];
});

// Training event statuses are not included in either data source, so we
// fetch them in a single batch query keyed on the event names.
const trainingNames = computed(() =>
	trainings.value.filter((t) => t.training).map((t) => t.training),
);

const trainingEvents = createListResource({
	doctype: "Training Event",
	fields: ["name", "event_status"],
	filters: { name: ["in", trainingNames.value] },
	auto: trainingNames.value.length > 0,
	pageLength: 50,
});

const trainingStatusMap = computed(() => {
	const map = {};
	for (const ev of trainingEvents.data || []) {
		map[ev.name] = ev.event_status;
	}
	return map;
});

function trainingStatusLabel(name) {
	const s = trainingStatusMap.value[name];
	return s ? __(s) : "";
}

function trainingStatusClass(name) {
	const s = trainingStatusMap.value[name];
	if (s === "Completed") return "text-ink-green-7";
	if (s === "Cancelled") return "text-ink-red-6";
	return "text-ink-gray-5";
}

// ── Refetch on employee change ────────────────────────────────────────────────
watch(
	employeeId,
	(emp) => {
		if (!emp) return;
		employeeInfo.filters = { name: emp };
		employeeInfo.reload();
	},
	{ immediate: true },
);

watch(
	trainingNames,
	(names) => {
		if (!names.length) {
			trainingEvents.data = [];
			return;
		}
		trainingEvents.filters = { name: ["in", names] };
		trainingEvents.reload();
	},
	{ immediate: true },
);
</script>

<template>
	<div class="rounded-lg border border-outline-gray-2 bg-surface-white p-4">
		<!-- 1. Identity -->
		<div class="flex items-start gap-3">
			<BAvatar :label="initials" :image="empImage" size="lg" />
			<div class="min-w-0 flex-1">
				<p class="text-sm font-semibold text-ink-gray-9">
					{{ employeeName || employeeId || __("Employee") }}
				</p>
				<p class="text-xs text-ink-gray-6">
					{{ empDesignation || "—" }}
				</p>
				<p v-if="empDepartment" class="mt-0.5 text-xs text-ink-gray-5">
					· {{ empDepartment }}
				</p>
			</div>
		</div>

		<hr class="my-3 border-outline-gray-1" />

		<!-- 2. Job profile -->
		<p class="text-sm text-ink-gray-7">
			<span class="font-medium">{{ __("Job profile") }}:</span>
			{{ jobProfile || "—" }}
		</p>

		<!-- 3. Skills -->
		<div class="mt-3">
			<h4
				class="mb-1.5 text-xs font-semibold uppercase tracking-wide text-ink-gray-5"
			>
				{{ __("Skills") }}
			</h4>
			<p v-if="!skills.length" class="text-xs text-ink-gray-4">
				{{ __("No skills recorded") }}
			</p>
			<ul v-else class="space-y-1">
				<li
					v-for="row in skills"
					:key="row.skill"
					class="flex items-center justify-between text-sm"
				>
					<span class="truncate text-ink-gray-9">{{ row.skill }}</span>
					<span class="shrink-0 pl-3 tabular-nums text-ink-gray-5">
						{{ row.stars }}/{{ RATING_SCALE }}
					</span>
				</li>
			</ul>
		</div>

		<hr class="my-3 border-outline-gray-1" />

		<!-- 4. Trainings -->
		<div>
			<h4
				class="mb-1.5 text-xs font-semibold uppercase tracking-wide text-ink-gray-5"
			>
				{{ __("Trainings") }}
			</h4>
			<p v-if="!trainings.length" class="text-xs text-ink-gray-4">
				{{ __("No trainings linked") }}
			</p>
			<ul v-else class="space-y-1">
				<li
					v-for="row in trainings"
					:key="`${row.training}-${row.training_date}`"
					class="flex items-center justify-between text-sm"
				>
					<span class="min-w-0 truncate text-ink-gray-9">
						<router-link
							v-if="row.training"
							:to="recordRoute('Training Event', row.training)"
							class="hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						>
							{{ row.training }}
						</router-link>
						<span v-else class="text-ink-gray-5">
							{{ __("Unknown training") }}
						</span>
					</span>
					<span
						v-if="row.training && trainingStatusMap[row.training]"
						class="shrink-0 pl-3 text-xs"
						:class="trainingStatusClass(row.training)"
					>
						<span
							v-if="trainingStatusMap[row.training] === 'Completed'"
						>✓ </span>
						{{ trainingStatusLabel(row.training) }}
					</span>
				</li>
			</ul>
		</div>
	</div>
</template>
