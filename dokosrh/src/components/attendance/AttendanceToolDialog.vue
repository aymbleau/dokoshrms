<script setup>
// Bulk "Mark attendance" tool — ports the desk Employee Attendance Tool into
// /dokosrh. Pick a date, status and (optional) shift, tick the employees, and it
// inserts+submits one Attendance per employee via the existing whitelisted
// hrms…employee_attendance_tool.mark_employee_attendance (permission-checked).
import { reactive, ref, computed, watch } from "vue";
import {
	Dialog,
	FormControl,
	ErrorMessage,
	createResource,
	createListResource,
	toast,
} from "frappe-ui";
import { BFrappeLink } from "dokos-ui";
import dayjs from "@/utils/dayjs";
import { resourceLoadState } from "@/utils/resourceLoadState";

const open = defineModel({ type: Boolean, default: false });
const emit = defineEmits(["submitted"]);

const form = reactive({ date: dayjs().format("YYYY-MM-DD"), status: "Present", shift: "" });
const selected = ref(new Set());
const query = ref("");
const error = ref("");
const employeeLoadError = ref("");
const employeesLoading = ref(false);
const employeesReady = ref(false);
const employeeState = computed(() => resourceLoadState({
	loading: employeesLoading.value,
	error: employeeLoadError.value,
	loaded: employeesReady.value,
	hasData: rows.value.length > 0,
}));

const employees = createListResource({
	doctype: "Employee",
	fields: ["name", "employee_name", "department"],
	filters: { status: "Active" },
	orderBy: "employee_name asc",
	pageLength: 99999,
});

const mark = createResource({
	url: "hrms.hr.doctype.employee_attendance_tool.employee_attendance_tool.mark_employee_attendance",
});

const rows = computed(() => employees.data || []);
const filtered = computed(() => {
	const q = query.value.trim().toLowerCase();
	if (!q) return rows.value;
	return rows.value.filter(
		(e) =>
			(e.employee_name || "").toLowerCase().includes(q) ||
			(e.department || "").toLowerCase().includes(q),
	);
});
const allFilteredSelected = computed(
	() => filtered.value.length > 0 && filtered.value.every((e) => selected.value.has(e.name)),
);

const STATUSES = ["Present", "Absent", "Half Day", "Work From Home"];

watch(open, (isOpen) => {
	if (!isOpen) return;
	error.value = "";
	employeeLoadError.value = "";
	employeesReady.value = false;
	query.value = "";
	selected.value = new Set();
	Object.assign(form, { date: dayjs().format("YYYY-MM-DD"), status: "Present", shift: "" });
	loadEmployees();
});

async function loadEmployees() {
	employeesLoading.value = true;
	employeesReady.value = false;
	employeeLoadError.value = "";
	try {
		await employees.fetch();
		employeesReady.value = true;
	} catch (e) {
		employeeLoadError.value =
			e?.messages?.[0] || e?.message || __("Could not load employees. Please try again.");
	}
	finally {
		employeesLoading.value = false;
	}
}

function toggle(name) {
	const next = new Set(selected.value);
	next.has(name) ? next.delete(name) : next.add(name);
	selected.value = next;
}
function toggleAll() {
	const next = new Set(selected.value);
	const select = !allFilteredSelected.value;
	for (const e of filtered.value) select ? next.add(e.name) : next.delete(e.name);
	selected.value = next;
}

async function submit() {
	error.value = "";
	if (!employeesReady.value || employeesLoading.value || employeeLoadError.value || !rows.value.length) return;
	try {
		await mark.submit({
			employee_list: [...selected.value],
			status: form.status,
			date: form.date,
			shift: form.shift || null,
		});
		toast.success(__("Attendance marked for {0} employee(s)", [selected.value.size]));
		open.value = false;
		emit("submitted");
	} catch (e) {
		error.value =
			mark.error?.messages?.[0] || mark.error?.message || __("Could not mark attendance");
	}
}
</script>

<template>
	<Dialog v-model="open" :title="__('Mark attendance')" size="2xl">
		<template #default>
			<div class="space-y-4">
				<div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
					<FormControl type="date" :label="__('Date')" v-model="form.date" />
					<FormControl
						type="select"
						:label="__('Status')"
						:options="STATUSES.map((s) => ({ label: __(s), value: s }))"
						v-model="form.status"
					/>
					<BFrappeLink :label="__('Shift')" doctype="Shift Type" v-model="form.shift" />
				</div>

				<div>
					<div class="mb-2 flex items-center justify-between gap-2">
						<FormControl
							type="text"
							:placeholder="__('Search employees…')"
							v-model="query"
							class="flex-1"
						/>
						<label class="flex shrink-0 items-center gap-2 text-sm text-ink-gray-6">
							<input
								type="checkbox"
								:checked="allFilteredSelected"
								@change="toggleAll"
							/>
							{{ __("Select all") }}
						</label>
					</div>
					<div v-if="employeeState === 'loading'" class="rounded-lg border border-outline-gray-2 px-3 py-6 text-center text-sm text-ink-gray-5">
						{{ __("Loading employees…") }}
					</div>
					<div v-else-if="employeeState === 'error'" class="space-y-3 rounded-lg border border-outline-red-2 p-4">
						<ErrorMessage :message="employeeLoadError" />
						<div class="flex justify-center">
							<Button :loading="employeesLoading" @click="loadEmployees">{{ __("Try again") }}</Button>
						</div>
					</div>
					<div v-else-if="employeeState === 'empty'" class="rounded-lg border border-outline-gray-2 px-3 py-6 text-center text-sm text-ink-gray-5">
						{{ __("No active employees found.") }}
					</div>
					<div v-else-if="employeesReady && !filtered.length" class="rounded-lg border border-outline-gray-2 px-3 py-6 text-center text-sm text-ink-gray-5">
						{{ __("No employees match this search.") }}
					</div>
					<ul v-else
						class="max-h-64 divide-y divide-outline-gray-1 overflow-y-auto rounded-lg border border-outline-gray-2"
					>
						<li v-for="e in filtered" :key="e.name">
							<label
								class="flex cursor-pointer items-center gap-3 px-3 py-2 hover:bg-surface-gray-2"
							>
								<input
									type="checkbox"
									:checked="selected.has(e.name)"
									@change="toggle(e.name)"
								/>
								<span class="text-sm text-ink-gray-8">{{ e.employee_name }}</span>
								<span
									v-if="e.department"
									class="ml-auto text-xs text-ink-gray-4"
									>{{ e.department }}</span
								>
							</label>
						</li>
					</ul>
				</div>

				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex items-center justify-between gap-2">
				<span class="text-sm text-ink-gray-5">{{
					__("{0} selected", [selected.size])
				}}</span>
				<div class="flex gap-2">
					<Button @click="open = false">{{ __("Cancel") }}</Button>
					<Button
						variant="solid"
						:loading="mark.loading"
						:disabled="!employeesReady || employeesLoading || !!employeeLoadError || !rows.length || !selected.size || !form.date || mark.loading"
						@click="submit"
					>
						{{ __("Mark attendance") }}
					</Button>
				</div>
			</div>
		</template>
	</Dialog>
</template>
