<script setup>
import { reactive, ref, watch } from "vue";
import { Button, Dialog, ErrorMessage, FormControl, createResource, toast } from "frappe-ui";
import { Plus, Trash2 } from "lucide-vue-next";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";

const open = defineModel({ type: Boolean, default: false });
defineProps({
	doctype: { type: String, default: "Overtime Slip" },
	name: { type: String, default: null },
	readonly: { type: Boolean, default: false },
});
const emit = defineEmits(["submitted"]);

const blankForm = () => ({
	employee: "",
	company: "",
	posting_date: localToday(),
	start_date: "",
	end_date: "",
});
const form = reactive(blankForm());
const details = ref([]);
const error = ref("");

function localToday() {
	const date = new Date();
	return [
		date.getFullYear(),
		String(date.getMonth() + 1).padStart(2, "0"),
		String(date.getDate()).padStart(2, "0"),
	].join("-");
}

const employeeField = {
	fieldname: "employee",
	label: __("Employee"),
	fieldtype: "Link",
	options: "Employee",
	reqd: true,
};
const overtimeTypeField = {
	fieldname: "overtime_type",
	label: __("Overtime Type"),
	fieldtype: "Link",
	options: "Overtime Type",
	reqd: true,
};

const employeeDetails = createResource({
	url: "frappe.client.get_value",
	makeParams: () => ({
		doctype: "Employee",
		fieldname: "company",
		filters: { name: form.employee },
	}),
	auto: false,
	onError(response) {
		error.value = response?.messages?.[0] || response?.message || __("Could not load employee details");
	},
	onSuccess(data) {
		form.company = data.company || "";
	},
});

const saveSlip = createResource({ url: "hrms.api.dokosrh.save_area_doc" });

function addDetail() {
	details.value.push({
		date: "",
		start_time: "",
		end_time: "",
		overtime_type: "",
		overtime_duration: null,
		standard_working_hours: null,
	});
}

function durationFor(row) {
	if (!row.start_time || !row.end_time) return 0;
	const toMinutes = (value) => {
		const [hours, minutes] = value.split(":").map(Number);
		return hours * 60 + minutes;
	};
	let minutes = toMinutes(row.end_time) - toMinutes(row.start_time);
	if (minutes < 0) minutes += 24 * 60;
	return minutes / 60;
}

watch(open, (isOpen) => {
	if (!isOpen) return;
	Object.assign(form, blankForm());
	details.value = [];
	error.value = "";
});

watch(
	() => form.employee,
	(employee) => {
		form.company = "";
		error.value = "";
		if (employee) employeeDetails.fetch();
	},
);

async function submit() {
	error.value = "";
	if (!form.employee || !form.company || !form.posting_date || !form.start_date || !form.end_date) {
		error.value = __("Employee, company, posting date and date range are required");
		return;
	}
	if (form.start_date > form.end_date) {
		error.value = __("Start date cannot be greater than end date");
		return;
	}
	if (!details.value.length) {
		error.value = __("Add at least one overtime detail");
		return;
	}
	const invalidDetail = details.value.some(
		(row) =>
			!row.date ||
			!row.start_time ||
			!row.end_time ||
			!row.overtime_type ||
			durationFor(row) <= 0 ||
			Number(row.standard_working_hours) <= 0,
	);
	if (invalidDetail) {
		error.value = __(
			"Complete the date, start time, end time, overtime type and standard hours for each row",
		);
		return;
	}
	if (details.value.some((row) => row.date < form.start_date || row.date > form.end_date)) {
		error.value = __("Overtime detail dates must be within the selected date range");
		return;
	}

	try {
		await saveSlip.submit({
			doctype: "Overtime Slip",
			values: {
				employee: form.employee,
				company: form.company,
				posting_date: form.posting_date,
				start_date: form.start_date,
				end_date: form.end_date,
			},
			children: {
				overtime_details: details.value.map((row) => ({
					...row,
					overtime_duration: durationFor(row),
				})),
			},
		});
		toast.success(__("Overtime Slip created successfully"));
		open.value = false;
		emit("submitted");
	} catch {
		error.value =
			saveSlip.error?.messages?.[0] ||
			saveSlip.error?.message ||
			__("Could not create overtime slip");
	}
}
</script>

<template>
	<Dialog v-model="open" :title="__('New overtime slip')" size="3xl">
		<template #default>
			<div class="space-y-5">
				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<ProfileFieldControl :field="employeeField" v-model="form.employee" />
					<FormControl type="date" :label="__('Posting Date')" v-model="form.posting_date" />
					<FormControl type="date" :label="__('Start Date')" v-model="form.start_date" />
					<FormControl type="date" :label="__('End Date')" v-model="form.end_date" />
				</div>

				<section class="space-y-3">
					<h3 class="text-sm font-semibold text-ink-gray-8">{{ __("Overtime Details") }}</h3>
					<div
						v-for="(row, index) in details"
						:key="index"
						class="grid grid-cols-1 items-end gap-3 rounded-lg border border-outline-gray-1 p-3 sm:grid-cols-2"
					>
						<FormControl type="date" :label="__('Date')" v-model="row.date" />
						<FormControl type="time" :label="__('Start Time')" v-model="row.start_time" />
						<FormControl type="time" :label="__('End Time')" v-model="row.end_time" />
						<ProfileFieldControl :field="overtimeTypeField" v-model="row.overtime_type" />
						<FormControl
							type="number"
							:label="__('Overtime Duration')"
							:model-value="durationFor(row).toFixed(2)"
							:disabled="true"
						/>
						<div class="flex items-end gap-2">
							<FormControl
								type="number"
								:min="0"
								:step="0.25"
								:label="__('Standard Working Hours')"
								v-model="row.standard_working_hours"
							/>
							<Button variant="ghost" theme="red" :aria-label="__('Remove row')" @click="details.splice(index, 1)">
								<Trash2 class="h-4 w-4" />
							</Button>
						</div>
					</div>
					<Button variant="subtle" @click="addDetail">
						<template #prefix><Plus class="h-4 w-4" /></template>
						{{ __("Add row") }}
					</Button>
				</section>
				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button :disabled="saveSlip.loading" @click="open = false">{{ __("Cancel") }}</Button>
				<Button variant="solid" :loading="saveSlip.loading" :disabled="employeeDetails.loading" @click="submit">
					{{ __("Create draft") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
