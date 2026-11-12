<script setup>
import { reactive, ref, watch } from "vue";
import { Button, Dialog, ErrorMessage, FormControl, createResource, toast } from "frappe-ui";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";

const open = defineModel({ type: Boolean, default: false });
defineProps({
	doctype: { type: String, default: "Shift Assignment" },
	name: { type: String, default: null },
	readonly: { type: Boolean, default: false },
});
const emit = defineEmits(["submitted"]);

const blank = () => ({
	employee: "",
	company: "",
	shift_type: "",
	start_date: "",
	end_date: "",
	shift_location: "",
});
const form = reactive(blank());
const error = ref("");

const employeeField = {
	fieldname: "employee",
	label: __("Employee"),
	fieldtype: "Link",
	options: "Employee",
	reqd: true,
};
const shiftTypeField = {
	fieldname: "shift_type",
	label: __("Shift Type"),
	fieldtype: "Link",
	options: "Shift Type",
	reqd: true,
};
const shiftLocationField = {
	fieldname: "shift_location",
	label: __("Shift Location"),
	fieldtype: "Link",
	options: "Shift Location",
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

const saveAssignment = createResource({
	url: "hrms.api.roster.insert_shift",
	makeParams: () => ({
		employee: form.employee,
		company: form.company,
		shift_type: form.shift_type,
		start_date: form.start_date,
		end_date: form.end_date || null,
		status: "Active",
		shift_location: form.shift_location || null,
	}),
});

watch(open, (isOpen) => {
	if (!isOpen) return;
	Object.assign(form, blank());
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
	if (!form.employee || !form.shift_type || !form.start_date || !form.company) {
		error.value = __("Employee, shift type, company and start date are required");
		return;
	}
	if (form.end_date && form.end_date < form.start_date) {
		error.value = __("End date must be on or after the start date");
		return;
	}
	try {
		await saveAssignment.submit();
		toast.success(__("Shift Assignment created successfully!"));
		open.value = false;
		emit("submitted");
	} catch {
		error.value =
			saveAssignment.error?.messages?.[0] ||
			saveAssignment.error?.message ||
			__("Could not create shift assignment");
	}
}
</script>

<template>
	<Dialog v-model="open" :title="__('Assign shift')" size="2xl">
		<template #default>
			<div class="space-y-4">
				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<ProfileFieldControl :field="employeeField" v-model="form.employee" />
					<ProfileFieldControl :field="shiftTypeField" v-model="form.shift_type" />
					<FormControl type="date" :label="__('Start Date')" v-model="form.start_date" />
					<FormControl type="date" :label="__('End Date')" v-model="form.end_date" />
					<ProfileFieldControl :field="shiftLocationField" v-model="form.shift_location" />
				</div>
				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button :disabled="saveAssignment.loading" @click="open = false">
					{{ __("Cancel") }}
				</Button>
				<Button
					variant="solid"
					:loading="saveAssignment.loading"
					:disabled="employeeDetails.loading"
					@click="submit"
				>
					{{ __("Assign shift") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
