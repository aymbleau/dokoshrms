<script setup>
// Bespoke "New employee" dialog — a curated set of the essential onboarding fields
// (the full Employee form lives on the detail page / desk). Create-only: HR opens
// existing employees via the Directory detail page (the Employees tab routes there
// on row click), so this dialog only handles creation. Same area-dialog contract:
//   v-model:open, :doctype (ignored), :name (unused), @submitted.
import { reactive, ref, computed, watch } from "vue";
import { Dialog, FormControl, ErrorMessage, createResource, toast } from "frappe-ui";
import { BFrappeLink } from "dokos-ui";

const open = defineModel({ type: Boolean, default: false });
defineProps({
	doctype: { type: String, default: "Employee" },
	name: { type: String, default: null },
});
const emit = defineEmits(["submitted"]);

const blank = () => ({
	first_name: "",
	last_name: "",
	gender: "",
	date_of_birth: "",
	date_of_joining: "",
	company: "",
	department: "",
	designation: "",
	reports_to: "",
	user_id: "",
	status: "Active",
});
const form = reactive(blank());
const error = ref("");

const insertDoc = createResource({ url: "frappe.client.insert" });

watch(open, (isOpen) => {
	if (isOpen) {
		Object.assign(form, blank());
		error.value = "";
	}
});

async function submit() {
	error.value = "";
	try {
		await insertDoc.submit({ doc: { doctype: "Employee", ...form } });
		toast.success(__("Employee created"));
		open.value = false;
		emit("submitted");
	} catch (e) {
		error.value =
			insertDoc.error?.messages?.[0] || insertDoc.error?.message || __("Could not save");
	}
}
</script>

<template>
	<Dialog v-model="open" :options="{ title: __('New employee'), size: '2xl' }">
		<template #body-content>
			<div class="space-y-4">
				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<FormControl :label="__('First name')" v-model="form.first_name" />
					<FormControl :label="__('Last name')" v-model="form.last_name" />
					<FormControl
						type="select"
						:label="__('Gender')"
						:options="[
							{ label: '', value: '' },
							{ label: __('Male'), value: 'Male' },
							{ label: __('Female'), value: 'Female' },
							{ label: __('Other'), value: 'Other' },
						]"
						v-model="form.gender"
					/>
					<FormControl
						type="date"
						:label="__('Date of birth')"
						v-model="form.date_of_birth"
					/>
					<FormControl
						type="date"
						:label="__('Date of joining')"
						v-model="form.date_of_joining"
					/>
					<BFrappeLink :label="__('Company')" doctype="Company" v-model="form.company" />
					<BFrappeLink
						:label="__('Department')"
						doctype="Department"
						v-model="form.department"
					/>
					<BFrappeLink
						:label="__('Designation')"
						doctype="Designation"
						v-model="form.designation"
					/>
					<BFrappeLink
						:label="__('Reports to')"
						doctype="Employee"
						v-model="form.reports_to"
					/>
					<BFrappeLink
						:label="__('User account')"
						doctype="User"
						v-model="form.user_id"
					/>
				</div>
				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button @click="open = false">{{ __("Cancel") }}</Button>
				<Button
					variant="solid"
					:loading="insertDoc.loading"
					:disabled="!form.first_name || !form.company || !form.date_of_joining"
					@click="submit"
				>
					{{ __("Create") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
