<script setup>
// Shared form for an allow-listed Single settings doctype (currently HR Settings).
// It can render its own Save button on a page or expose save() to a parent dialog.
// An optional `fields` array filters which settings are shown.
import { reactive, ref, computed, onMounted } from "vue";
import { createResource, toast, ErrorMessage } from "frappe-ui";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";

const props = defineProps({
	doctype: { type: String, required: true },
	fields: { type: Array, default: null },
	showSaveButton: { type: Boolean, default: true },
});

const schema = createResource({ url: "hrms.api.dokosrh.get_single_settings" });
const saveSingle = createResource({ url: "hrms.api.dokosrh.save_single_settings" });
const form = reactive({});
const error = ref("");

const allFields = computed(() => schema.data?.fields || []);
const visibleFields = computed(() => {
	if (!props.fields) return allFields.value;
	return allFields.value.filter((f) => props.fields.includes(f.fieldname));
});

async function load() {
	error.value = "";
	await schema.fetch({ doctype: props.doctype });
	for (const k of Object.keys(form)) delete form[k];
	for (const f of allFields.value) form[f.fieldname] = f.value;
}

async function save() {
	error.value = "";
	const writable = {};
	for (const f of visibleFields.value)
		if (!f.read_only) writable[f.fieldname] = form[f.fieldname];
	try {
		await saveSingle.submit({ doctype: props.doctype, values: writable });
		toast.success(__("Settings saved"));
	} catch (e) {
		error.value =
			saveSingle.error?.messages?.[0] || saveSingle.error?.message || __("Could not save");
	}
}

const saving = computed(() => saveSingle.loading);
defineExpose({ save, saving });

onMounted(load);
</script>

<template>
	<div v-if="schema.loading" class="py-8 text-center text-ink-gray-5">
		{{ __("Loading…") }}
	</div>
	<template v-else>
		<div class="grid max-w-3xl grid-cols-1 gap-4 sm:grid-cols-2">
			<ProfileFieldControl
				v-for="field in visibleFields"
				:key="field.fieldname"
				:field="field"
				v-model="form[field.fieldname]"
			/>
		</div>
		<ErrorMessage class="mt-3" :message="error" />
		<div v-if="showSaveButton" class="mt-4 flex justify-end">
			<Button variant="solid" :loading="saveSingle.loading" @click="save">
				{{ __("Save") }}
			</Button>
		</div>
	</template>
</template>
