<script setup>
// Attendance request dialog (Work From Home / On Duty).
import { reactive, computed, ref, watch } from "vue";
import { createResource, Dialog, FormControl, ErrorMessage, toast } from "frappe-ui";
import { errorMessage } from "@/utils/errors";

const open = defineModel({ type: Boolean, default: false });
const props = defineProps({
	// Optional { from_date, to_date } to pre-seed the form (e.g. from a calendar day).
	defaults: { type: Object, default: null },
});
const emit = defineEmits(["submitted"]);

const blank = () => ({ from_date: "", to_date: "", reason: "Work From Home", explanation: "" });
const form = reactive(blank());
const request = createResource({ url: "hrms.api.dokosrh.create_attendance_request" });
const error = ref("");
const canSubmit = computed(
	() =>
		!!form.from_date &&
		!!form.to_date &&
		form.from_date <= form.to_date &&
		!!form.reason &&
		!request.loading,
);

watch(open, (isOpen) => {
	if (!isOpen) return;
	Object.assign(form, blank(), {
		from_date: props.defaults?.from_date || "",
		to_date: props.defaults?.to_date || "",
	});
	error.value = "";
});

const reasonOptions = [
	{ label: __("Work From Home"), value: "Work From Home" },
	{ label: __("On Duty"), value: "On Duty" },
];

async function submit() {
	if (!canSubmit.value) return;
	error.value = "";
	try {
		await request.submit({
			from_date: form.from_date,
			to_date: form.to_date,
			reason: form.reason,
			explanation: form.explanation,
		});
		toast.success(__("Attendance request submitted"));
		Object.assign(form, blank());
		open.value = false;
		emit("submitted");
	} catch {
		error.value = errorMessage(request.error) || __("Could not submit attendance request");
	}
}
</script>

<template>
	<Dialog v-model="open" :title="__('Attendance request')">
		<template #default>
			<div class="space-y-4">
				<FormControl
					type="select"
					:label="__('Reason')"
					:options="reasonOptions"
					v-model="form.reason"
				/>
				<div class="grid grid-cols-2 gap-4">
					<FormControl type="date" :label="__('From')" v-model="form.from_date" />
					<FormControl type="date" :label="__('To')" v-model="form.to_date" />
				</div>
				<FormControl
					type="textarea"
					:label="__('Explanation')"
					v-model="form.explanation"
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
