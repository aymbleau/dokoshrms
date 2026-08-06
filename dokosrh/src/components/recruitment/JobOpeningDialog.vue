<script setup>
// Bespoke create/edit dialog for a Job Opening — the showcase of a hand-crafted
// area dialog (richer than the generic ResourceFormDialog: curated field order,
// Link pickers, sensible defaults). Same contract as every area dialog:
//   v-model:open, :doctype (ignored, fixed here), :name (null = create), @submitted.
import { reactive, ref, computed, watch } from "vue";
import { Dialog, FormControl, ErrorMessage, createResource, toast } from "frappe-ui";
import { BFrappeLink } from "dokos-ui";

const open = defineModel({ type: Boolean, default: false });
const props = defineProps({
	doctype: { type: String, default: "Job Opening" },
	name: { type: String, default: null },
});
const emit = defineEmits(["submitted"]);

const isEdit = computed(() => !!props.name);

const blank = () => ({
	job_title: "",
	designation: "",
	company: "",
	department: "",
	employment_type: "",
	location: "",
	status: "Open",
	vacancies: null,
	description: "",
});
const form = reactive(blank());
const error = ref("");

const FETCH_FIELDS = Object.keys(blank());

const getValue = createResource({ url: "frappe.client.get_value" });
const insertDoc = createResource({ url: "frappe.client.insert" });
const setValue = createResource({ url: "frappe.client.set_value" });
const saving = computed(() => insertDoc.loading || setValue.loading);

// Seed the form on open: blank for create, current values for edit.
watch(open, async (isOpen) => {
	if (!isOpen) return;
	error.value = "";
	Object.assign(form, blank());
	if (isEdit.value) {
		await getValue.fetch({
        doctype: "Job Opening",
        filters: {
                name: props.name,
        },
        fieldname: FETCH_FIELDS,
});
		Object.assign(form, getValue.data || {});
	}
});

async function submit() {
	error.value = "";
	try {
		if (isEdit.value) {
			await setValue.submit({
				doctype: "Job Opening",
				name: props.name,
				fieldname: { ...form },
			});
		} else {
			await insertDoc.submit({ doc: { doctype: "Job Opening", ...form } });
		}
		toast.success(isEdit.value ? __("Job opening updated") : __("Job opening created"));
		open.value = false;
		emit("submitted");
	} catch (e) {
		const res = isEdit.value ? setValue : insertDoc;
		error.value = res.error?.messages?.[0] || res.error?.message || __("Could not save");
	}
}
</script>

<template>
	<Dialog
		v-model="open"
		:options="{ title: isEdit ? __('Edit job opening') : __('New job opening'), size: '2xl' }"
	>
		<template #body-content>
			<div class="space-y-4">
				<FormControl :label="__('Job title')" v-model="form.job_title" />
				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<BFrappeLink
						:label="__('Designation')"
						doctype="Designation"
						v-model="form.designation"
					/>
					<BFrappeLink :label="__('Company')" doctype="Company" v-model="form.company" />
					<BFrappeLink
						:label="__('Department')"
						doctype="Department"
						v-model="form.department"
					/>
					<BFrappeLink
						:label="__('Employment type')"
						doctype="Employment Type"
						v-model="form.employment_type"
					/>
					<BFrappeLink
						:label="__('Location')"
						doctype="Branch"
						v-model="form.location"
					/>
					<FormControl
						type="select"
						:label="__('Status')"
						:options="[
							{ label: __('Open'), value: 'Open' },
							{ label: __('Closed'), value: 'Closed' },
						]"
						v-model="form.status"
					/>
					<FormControl type="number" :label="__('Vacancies')" v-model="form.vacancies" />
				</div>
				<FormControl
					type="textarea"
					:label="__('Description')"
					v-model="form.description"
				/>
				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button @click="open = false">{{ __("Cancel") }}</Button>
				<Button
					variant="solid"
					:loading="saving"
					:disabled="!form.job_title || !form.designation || !form.company"
					@click="submit"
				>
					{{ isEdit ? __("Save") : __("Create") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
