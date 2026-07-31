<script setup>
// The Employee document itself, section by section, editable in place — the same
// RecordSection the generic record page uses, so editing an employee feels
// identical to editing any other record. Payroll and bank fields are stripped
// server-side and never reach here.
import { ref } from "vue";
import { toast } from "frappe-ui";
import RecordSections from "@/components/record/RecordSections.vue";
import { saveEmployeeSection } from "@/data/employeeFile";
import { errorMessage } from "@/utils/errors";

const props = defineProps({
	employee: { type: String, required: true },
	payload: { type: Object, default: () => ({}) },
});
const emit = defineEmits(["saved"]);

const editing = ref(null);
const saving = ref(false);
const saveError = ref("");
const sectionsRef = ref(null);

const isDirty = () => !!sectionsRef.value?.isDirty();

function startEdit(key) {
	if (editing.value === key) return;
	// eslint-disable-next-line no-alert -- native confirm is the only blocking prompt
	if (isDirty() && !window.confirm(__("You have unsaved changes. Discard them?"))) return;
	saveError.value = "";
	editing.value = key;
}

async function onSave({ values }) {
	saveError.value = "";
	saving.value = true;
	try {
		await saveEmployeeSection.submit({
			doctype: "Employee",
			name: props.employee,
			values,
			modified: props.payload.modified,
		});
		editing.value = null;
		toast.success(__("Saved"));
		emit("saved");
	} catch {
		saveError.value = errorMessage(saveEmployeeSection.error) || __("Could not save");
	} finally {
		saving.value = false;
	}
}

defineExpose({ isDirty });
</script>

<template>
	<div>
		<RecordSections
			ref="sectionsRef"
			:sections="payload.sections || []"
			:record="{}"
			status-field="status"
			:editable="!!payload.can_edit"
			:editing="editing"
			:saving="saving"
			:error="saveError"
			:columns="2"
			@edit="startEdit"
			@cancel="editing = null"
			@save="onSave"
		/>
	</div>
</template>
