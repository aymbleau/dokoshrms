<script setup>
// Attendance request dialog (Work From Home / On Duty).
import { reactive, computed } from "vue";
import { Dialog, FormControl, ErrorMessage, toast } from "frappe-ui";
import { createAttendanceRequest } from "@/data/attendance";

const open = defineModel({ type: Boolean, default: false });
const emit = defineEmits(["submitted"]);

const blank = () => ({ from_date: "", to_date: "", reason: "Work From Home", explanation: "" });
const form = reactive(blank());
const error = computed(
	() => createAttendanceRequest.error?.messages?.[0] || createAttendanceRequest.error?.message,
);

const reasonOptions = [
	{ label: __("Work From Home"), value: "Work From Home" },
	{ label: __("On Duty"), value: "On Duty" },
];

async function submit() {
	try {
		await createAttendanceRequest.submit({
			from_date: form.from_date,
			to_date: form.to_date,
			reason: form.reason,
			explanation: form.explanation,
		});
		toast.success(__("Attendance request submitted"));
		Object.assign(form, blank());
		open.value = false;
		emit("submitted");
	} catch (e) {
		// surfaced inline
	}
}
</script>

<template>
	<Dialog v-model="open" :options="{ title: __('Attendance request') }">
		<template #body-content>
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
					:loading="createAttendanceRequest.loading"
					:disabled="!form.from_date || !form.to_date || !form.reason"
					@click="submit"
				>
					{{ __("Submit request") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
