<script setup>
import { computed, reactive, ref, watch } from "vue";
import { createResource, Dialog, ErrorMessage, FormControl, toast } from "frappe-ui";
import { errorMessage } from "@/utils/errors";

const open = defineModel({ type: Boolean, default: false });
const props = defineProps({
	programs: { type: Array, default: () => [] },
});
const emit = defineEmits(["submitted"]);

const request = createResource({ url: "hrms.api.dokosrh.request_training" });
const error = ref("");
const form = reactive({ training_program: "", training_need: "", justification: "" });

const programOptions = computed(() => [
	{ label: __("No specific programme"), value: "" },
	...props.programs.map((program) => ({
		label: program.training_program,
		value: program.name,
	})),
]);

const canSubmit = computed(
	() => !!form.training_program || !!form.training_need.trim(),
);

function reset() {
	form.training_program = "";
	form.training_need = "";
	form.justification = "";
	error.value = "";
}

watch(open, (isOpen) => {
	if (isOpen) reset();
});

async function submit() {
	error.value = "";
	try {
		await request.submit({
			training_program: form.training_program || null,
			training_need: form.training_need.trim() || null,
			justification: form.justification.trim() || null,
		});
		toast.success(__("Training request submitted"));
		open.value = false;
		emit("submitted");
	} catch {
		error.value = errorMessage(request.error) || __("Could not submit training request");
	}
}
</script>

<template>
	<Dialog v-model="open" :options="{ title: __('Request training') }">
		<template #body-content>
			<div class="space-y-4">
				<FormControl
					type="select"
					:label="__('Training programme')"
					:options="programOptions"
					v-model="form.training_program"
				/>
				<FormControl
					type="textarea"
					:label="__('Training need')"
					:placeholder="__('Describe the training you need')"
					v-model="form.training_need"
				/>
				<FormControl
					type="textarea"
					:label="__('Justification')"
					v-model="form.justification"
				/>
				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button @click="open = false">{{ __("Cancel") }}</Button>
				<Button
					variant="solid"
					:loading="request.loading"
					:disabled="!canSubmit"
					@click="submit"
				>
					{{ __("Submit request") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
