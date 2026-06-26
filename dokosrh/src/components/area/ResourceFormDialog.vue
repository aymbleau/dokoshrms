<script setup>
// Generic create/edit dialog for the long tail of simple area doctypes/masters.
// Fetches the editable field schema from hrms.api.dokosrh.get_doctype_form_fields
// (an allow-listed, permission-checked endpoint) and renders it with the same
// ProfileFieldControl used by the My Profile dialog. Rich transactions use a
// bespoke dialog instead (passed via the tab config); both share this contract:
// v-model:open, :doctype, :name (null = create), :defaults, @submitted.
import { reactive, ref, computed, watch } from "vue";
import { Dialog, ErrorMessage, createResource, toast } from "frappe-ui";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";

const open = defineModel({ type: Boolean, default: false });
const props = defineProps({
	doctype: { type: String, required: true },
	name: { type: String, default: null }, // null/empty => create
	title: { type: String, default: "" },
	defaults: { type: Object, default: () => ({}) },
});
const emit = defineEmits(["submitted"]);

const form = reactive({});
const error = ref("");
const isEdit = computed(() => !!props.name);

const schema = createResource({ url: "hrms.api.dokosrh.get_doctype_form_fields" });
const fields = computed(() => schema.data?.fields || []);
const editableFields = computed(() => fields.value.filter((f) => !f.read_only || isEdit.value));

const insertDoc = createResource({ url: "frappe.client.insert" });
const setValue = createResource({ url: "frappe.client.set_value" });
const saving = computed(() => insertDoc.loading || setValue.loading);

const dialogTitle = computed(
	() =>
		props.title ||
		(isEdit.value ? __("Edit {0}", [props.name]) : __("New {0}", [props.doctype])),
);

// (Re)load schema + seed the form each time the dialog opens.
watch(open, async (isOpen) => {
	if (!isOpen) return;
	error.value = "";
	await schema.fetch({ doctype: props.doctype, name: props.name || undefined });
	for (const k of Object.keys(form)) delete form[k];
	for (const f of fields.value) {
		form[f.fieldname] = f.value ?? props.defaults[f.fieldname] ?? null;
	}
});

async function save() {
	error.value = "";
	try {
		// Only send writable fields; the backend ignores the rest, this trims payload.
		const writable = {};
		for (const f of fields.value) {
			if (!f.read_only) writable[f.fieldname] = form[f.fieldname];
		}
		if (isEdit.value) {
			await setValue.submit({
				doctype: props.doctype,
				name: props.name,
				fieldname: writable,
			});
		} else {
			await insertDoc.submit({ doc: { doctype: props.doctype, ...writable } });
		}
		toast.success(isEdit.value ? __("Saved") : __("Created"));
		open.value = false;
		emit("submitted");
	} catch (e) {
		const res = isEdit.value ? setValue : insertDoc;
		error.value = res.error?.messages?.[0] || res.error?.message || __("Could not save");
	}
}
</script>

<template>
	<Dialog v-model="open" :options="{ title: dialogTitle, size: '2xl' }">
		<template #body-content>
			<div v-if="schema.loading" class="py-8 text-center text-gray-500">
				{{ __("Loading…") }}
			</div>
			<div v-else class="grid grid-cols-1 gap-4 sm:grid-cols-2">
				<ProfileFieldControl
					v-for="field in editableFields"
					:key="field.fieldname"
					:field="field"
					v-model="form[field.fieldname]"
				/>
			</div>
			<ErrorMessage class="mt-3" :message="error" />
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button @click="open = false">{{ __("Cancel") }}</Button>
				<Button variant="solid" :loading="saving" @click="save">
					{{ isEdit ? __("Save") : __("Create") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
