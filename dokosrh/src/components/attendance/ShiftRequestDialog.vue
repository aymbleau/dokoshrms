<script setup>
import { reactive, ref, watch } from "vue";
import { Button, Dialog, ErrorMessage, FormControl, createResource, toast } from "frappe-ui";
import { BFrappeLink } from "dokos-ui";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";

const open = defineModel({ type: Boolean, default: false });
defineProps({
	doctype: { type: String, default: "Shift Request" },
	name: { type: String, default: null },
	readonly: { type: Boolean, default: false },
});
const emit = defineEmits(["submitted"]);

const blank = () => ({
	employee: "",
	shift_type: "",
	company: "",
	from_date: "",
	to_date: "",
	approver: "",
});
const form = reactive(blank());
const error = ref("");
const shiftTypeField = {
	fieldname: "shift_type",
	label: __("Shift Type"),
	fieldtype: "Link",
	options: "Shift Type",
	reqd: true,
};

const employeeDetails = createResource({
	url: "frappe.client.get_value",
	makeParams: () => ({
		doctype: "Employee",
		fieldname: ["company", "shift_request_approver"],
		filters: { name: form.employee },
	}),
	auto: false,
	onError(response) {
		error.value =
			response?.messages?.[0] || response?.message || __("Could not load employee details");
	},
	onSuccess(data) {
		form.company = data.company || "";
		form.approver = data.shift_request_approver || "";
	},
});

const saveRequest = createResource({ url: "hrms.api.dokosrh.save_area_doc" });

watch(open, (isOpen) => {
	if (!isOpen) return;
	Object.assign(form, blank());
	error.value = "";
});

watch(
	() => form.employee,
	(employee) => {
		form.company = "";
		form.approver = "";
		error.value = "";
		if (employee) employeeDetails.fetch();
	},
);

async function submit() {
	error.value = "";
	if (!form.employee || !form.shift_type || !form.company || !form.from_date) {
		error.value = __("Employee, shift type, company and start date are required");
		return;
	}
	if (form.to_date && form.to_date < form.from_date) {
		error.value = __("End date must be on or after the start date");
		return;
	}
	if (!form.approver) {
		error.value = __("Please select an approver for this shift request");
		return;
	}

	try {
		await saveRequest.submit({
			doctype: "Shift Request",
			values: {
				employee: form.employee,
				shift_type: form.shift_type,
				company: form.company,
				from_date: form.from_date,
				to_date: form.to_date || null,
				approver: form.approver,
				status: "Draft",
			},
		});
		toast.success(__("Shift request submitted"));
		open.value = false;
		emit("submitted");
	} catch {
		error.value =
			saveRequest.error?.messages?.[0] ||
			saveRequest.error?.message ||
			__("Could not submit shift request");
	}
}
</script>

<template>
	<Dialog v-model="open" :title="__('New shift request')" size="2xl">
		<template #default>
			<div class="space-y-4">
				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<BFrappeLink
						:label="__('Employee')"
						doctype="Employee"
						v-model="form.employee"
					/>
					<ProfileFieldControl :field="shiftTypeField" v-model="form.shift_type" />
					<FormControl
						type="date"
						:label="__('From Date')"
						v-model="form.from_date"
					/>
					<FormControl
						type="date"
						:label="__('To Date')"
						v-model="form.to_date"
					/>
					<BFrappeLink
						:label="__('Approver')"
						doctype="User"
						v-model="form.approver"
						:disabled="employeeDetails.loading"
					/>
				</div>
				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
			<Button :disabled="saveRequest.loading" @click="open = false">
					{{ __("Cancel") }}
				</Button>
				<Button
					variant="solid"
				:loading="saveRequest.loading"
					:disabled="employeeDetails.loading"
					@click="submit"
				>
					{{ __("Submit request") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
