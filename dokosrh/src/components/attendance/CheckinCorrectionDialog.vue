<script setup>
import { computed, reactive, ref, watch } from "vue";
import { createResource, Dialog, ErrorMessage, FormControl, toast } from "frappe-ui";
import { errorMessage } from "@/utils/errors";
import { myCheckins } from "@/data/attendance";

const open = defineModel({ type: Boolean, default: false });
const emit = defineEmits(["submitted"]);
const form = reactive({
	correction_type: "Correct Existing Check-in",
	employee_checkin: "",
	requested_time: "",
	log_type: "IN",
	explanation: "",
});
const request = createResource({ url: "hrms.api.dokosrh.create_checkin_correction_request" });
const error = ref("");

const checkinOptions = computed(() =>
	(myCheckins.data || []).map((item) => ({
		label: `${item.user_time} · ${item.log_type || __("Unspecified type")}${item.shift ? ` · ${item.shift}` : ""}`,
		value: item.name,
	})),
);
const requestTypeOptions = [
	{ label: __("Correct an existing check-in"), value: "Correct Existing Check-in" },
	{ label: __("Report a missing check-in"), value: "Report Missing Check-in" },
];
const isExistingCorrection = computed(() => form.correction_type === "Correct Existing Check-in");

const canSubmit = computed(
	() =>
		!!form.requested_time &&
		!!form.explanation.trim() &&
		(!isExistingCorrection || (myCheckins.data && !!form.employee_checkin)) &&
		(isExistingCorrection || ["IN", "OUT"].includes(form.log_type)) &&
		!request.loading,
);

watch(open, (isOpen) => {
	if (!isOpen) return;
	Object.assign(form, {
		correction_type: checkinOptions.value.length ? "Correct Existing Check-in" : "Report Missing Check-in",
		employee_checkin: checkinOptions.value[0]?.value || "",
		requested_time: "",
		log_type: "IN",
		explanation: "",
	});
	if (checkinOptions.value.length) setSelectedTime();
	error.value = "";
});

watch(() => form.employee_checkin, setSelectedTime);
watch(() => form.correction_type, (type) => {
	if (type === "Report Missing Check-in") {
		form.employee_checkin = "";
		form.requested_time = "";
	}
});

function setSelectedTime() {
	if (!isExistingCorrection.value) return;
	const selected = (myCheckins.data || []).find((item) => item.name === form.employee_checkin);
	if (selected?.user_time) form.requested_time = selected.user_time.replace(" ", "T").slice(0, 16);
}

async function submit() {
	if (!canSubmit.value) return;
	error.value = "";
	try {
		await request.submit({
			correction_type: form.correction_type,
			requested_time: form.requested_time,
			explanation: form.explanation.trim(),
			...(isExistingCorrection.value
				? { employee_checkin: form.employee_checkin }
				: { log_type: form.log_type }),
		});
		toast.success(__("Check-in correction request sent"));
		open.value = false;
		emit("submitted");
	} catch (exception) {
		error.value = errorMessage(exception) || __("Could not send the correction request");
	}
}
</script>

<template>
	<Dialog v-model="open" :title="__('Check-in correction request')">
		<template #default>
			<div class="space-y-4">
				<FormControl
					type="select"
					:label="__('Request type')"
					:options="requestTypeOptions"
					v-model="form.correction_type"
				/>
				<p v-if="isExistingCorrection && myCheckins.loading" class="text-xs text-ink-gray-5">
					{{ __("Loading your recent check-ins…") }}
				</p>
				<ErrorMessage
					v-if="isExistingCorrection && myCheckins.error"
					:message="errorMessage(myCheckins.error) || __('Could not load your check-ins')"
				/>
				<FormControl
					v-if="isExistingCorrection"
					type="select"
					:label="__('Check-in to correct')"
					:options="checkinOptions"
					v-model="form.employee_checkin"
				/>
				<FormControl
					v-else
					type="select"
					:label="__('Check-in type')"
					:options="[{ label: 'IN', value: 'IN' }, { label: 'OUT', value: 'OUT' }]"
					v-model="form.log_type"
				/>
				<FormControl type="datetime-local" :label="__('Actual date and time')" v-model="form.requested_time" />
				<p class="text-xs text-ink-gray-5">
					{{ isExistingCorrection ? __('Enter the correct time for this check-in.') : __('Enter the date and time of the missing check-in.') }}
				</p>
				<FormControl type="textarea" :label="__('Explanation')" v-model="form.explanation" />
				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button @click="open = false">{{ __("Cancel") }}</Button>
				<Button variant="solid" :loading="request.loading" :disabled="!canSubmit" @click="submit">
					{{ __("Send request") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
