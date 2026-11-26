<script setup>
import { computed, ref, watch } from "vue";
import { createResource, toast } from "frappe-ui";
import { errorMessage } from "@/utils/errors";

const props = defineProps({
	record: { type: Object, required: true },
	reload: { type: Function, required: true },
});

const workflowActions = createResource({ url: "hrms.api.dokosrh.get_appraisal_workflow_actions" });
const apply = createResource({ url: "frappe.model.workflow.apply_workflow" });
const submit = createResource({ url: "frappe.client.submit" });
const error = ref("");
const workflowLoaded = ref(false);
const hasWorkflow = computed(() => !!workflowActions.data?.has_workflow);
const transitions = computed(() => workflowActions.data?.transitions || []);
const canSubmit = computed(
	() => workflowLoaded.value && props.record.docstatus === 0 && props.record.permissions?.submit && !hasWorkflow.value,
);

async function loadActions() {
	if (!props.record?.name) return;
	workflowLoaded.value = false;
	error.value = "";
	try {
		await workflowActions.fetch({ name: props.record.name });
		workflowLoaded.value = true;
	} catch (e) {
		error.value = errorMessage(e) || __("Could not load evaluation actions");
	}
}

async function run(action) {
	error.value = "";
	try {
		if (action) {
			await apply.submit({ doc: { doctype: props.record.doctype, name: props.record.name }, action });
		} else {
			await submit.submit({ doc: { doctype: props.record.doctype, name: props.record.name } });
		}
		await props.reload();
		await loadActions();
		toast.success(action ? __("Workflow action applied") : __("Evaluation submitted"));
	} catch (e) {
		error.value = errorMessage(e) || __("Could not update the evaluation");
	}
}

watch(() => [props.record?.doctype, props.record?.name, props.record?.modified], loadActions, { immediate: true });
</script>

<template>
	<div v-if="transitions.length || canSubmit || error || workflowActions.loading" class="rounded-lg border border-outline-gray-2 bg-surface-white p-4">
		<div class="flex flex-wrap items-center gap-2">
			<span v-if="workflowActions.loading" class="text-sm text-ink-gray-5">
				{{ __("Loading actions…") }}
			</span>
			<Button
				v-for="transition in transitions"
				:key="transition.action"
				variant="solid"
				:loading="apply.loading"
				:disabled="apply.loading"
				@click="run(transition.action)"
			>
				{{ __(transition.action) }}
			</Button>
			<Button v-if="canSubmit" variant="solid" :loading="submit.loading" :disabled="submit.loading" @click="run()">
				{{ __("Submit evaluation") }}
			</Button>
		</div>
		<ErrorMessage v-if="error" class="mt-3" :message="error" />
		<Button v-if="error" class="mt-3" variant="subtle" @click="loadActions">
			{{ __("Try again") }}
		</Button>
	</div>
</template>
