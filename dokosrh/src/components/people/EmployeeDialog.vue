<script setup>
// Bespoke "New employee" dialog — a curated set of the essential onboarding fields
// (the full Employee form lives on the detail page / desk). Create-only: HR opens
// existing employees via the Directory detail page (the Employees tab routes there
// on row click), so this dialog only handles creation. Same area-dialog contract:
//   v-model:open, :doctype (ignored), :name (unused), @submitted.
import { reactive, ref, computed, watch } from "vue";
import { Dialog, FormControl, ErrorMessage, createResource, debounce, toast } from "frappe-ui";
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
const companyQuery = ref("");
const companyOpen = ref(false);
const companySearch = createResource({
	url: "frappe.desk.search.search_link",
	method: "POST",
	makeParams: (params) => ({
		doctype: "Company",
		txt: params?.txt || "",
		page_length: 50,
	}),
	transform: (data) =>
		(data || []).map((company) => {
			const title = company?.description?.split(",")?.[0]?.trim();
			return {
				label: title && title !== company.value ? `${title} (${company.value})` : company.value,
				value: company.value,
			};
		}),
});
const companyOptions = computed(() => companySearch.data || []);
const companyValue = computed({
	get: () => form.company,
	set: (value) => {
		form.company = value?.value || value || "";
	},
});
const searchCompanies = debounce((txt) => companySearch.submit({ txt: txt ?? "" }), 300);
const canCreate = computed(() =>
	Boolean(
		form.first_name.trim() &&
			form.gender &&
			form.date_of_birth &&
			form.date_of_joining &&
			form.company,
	),
);

const insertDoc = createResource({ url: "frappe.client.insert" });

watch(open, (isOpen) => {
	if (isOpen) {
		Object.assign(form, blank());
		error.value = "";
		companyQuery.value = "";
		companySearch.submit({ txt: "" });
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
	<Dialog v-model="open" :title="__('New employee')" size="2xl">
		<template #default>
			<div class="space-y-4">
				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<FormControl :label="__('First name')" v-model="form.first_name" required />
					<FormControl :label="__('Last name')" v-model="form.last_name" />
					<FormControl
						type="select"
						:label="__('Gender')"
						required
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
						required
						v-model="form.date_of_birth"
					/>
					<FormControl
						type="date"
						:label="__('Date of joining')"
						required
						v-model="form.date_of_joining"
					/>
					<FormControl
						v-model="companyValue"
						v-model:query="companyQuery"
						v-model:open="companyOpen"
						type="combobox"
						:label="__('Company')"
						:options="companyOptions"
						:placeholder="__('Search for a company')"
						:loading="companySearch.loading"
						:filterable="false"
						required
						@update:query="searchCompanies"
					/>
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
					:disabled="!canCreate"
					@click="submit"
				>
					{{ __("Create") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
