<script setup>
// Request-leave dialog. Creates a draft Leave Application (pending the
// approver) via hrms.api.dokosrh.apply_leave.
import { reactive, computed, watch } from "vue";
import { Dialog, FormControl, ErrorMessage, toast } from "frappe-ui";
import { leaveTypes, leaveApprovalDetails, applyLeave } from "@/data/leave";
import { formatDate } from "@/utils/format";

const open = defineModel({ type: Boolean, default: false });
const props = defineProps({
	// Optional { from_date, to_date } to pre-seed the form (e.g. from a calendar day).
	defaults: { type: Object, default: null },
});
const emit = defineEmits(["submitted"]);

const blank = () => ({
	leave_type: "",
	from_date: "",
	to_date: "",
	half_day: false,
	half_day_date: "",
	half_day_type: "",
	description: "",
	leave_approver: "",
});
const form = reactive(blank());

// Seed the date fields from `defaults` each time the dialog opens.
watch(open, (isOpen) => {
	if (isOpen && props.defaults) {
		if (props.defaults.from_date) form.from_date = props.defaults.from_date;
		if (props.defaults.to_date) form.to_date = props.defaults.to_date;
	}
});
const error = computed(() => applyLeave.error?.messages?.[0] || applyLeave.error?.message);

const leaveTypeOptions = computed(() =>
	(leaveTypes.data || []).map((t) => ({ label: __(t), value: t })),
);
const approverOptions = computed(() => {
	const details = leaveApprovalDetails.data || {};
	return (details.department_approvers || []).map((a) => ({
		label: a.full_name ? `${a.full_name}` : a.name,
		value: a.name,
	}));
});

// Default the approver from the resolved approval details.
watch(
	() => leaveApprovalDetails.data,
	(d) => {
		if (d?.leave_approver && !form.leave_approver) form.leave_approver = d.leave_approver;
	},
	{ immediate: true },
);

// Most requests are a single day: start the end date on the start date.
watch(
	() => form.from_date,
	(from) => {
		if (from && (!form.to_date || form.to_date < from)) form.to_date = from;
	},
);

const hasDates = computed(() => Boolean(form.from_date && form.to_date));
const isSingleDay = computed(() => hasDates.value && form.from_date === form.to_date);

// On a multi-day request the half day is the first day (leaving at noon) or
// the last day (back at noon).
const halfDayDateOptions = computed(() => [
	{ label: __("First day ({0})", [formatDate(form.from_date)]), value: form.from_date },
	{ label: __("Last day ({0})", [formatDate(form.to_date)]), value: form.to_date },
]);
watch(
	() => [form.from_date, form.to_date, form.half_day],
	() => {
		if (!form.half_day || isSingleDay.value) {
			form.half_day_date = form.half_day ? form.from_date : "";
		} else if (![form.from_date, form.to_date].includes(form.half_day_date)) {
			form.half_day_date = form.to_date;
		}
		if (!form.half_day) form.half_day_type = "";
	},
);

async function submit() {
	try {
		await applyLeave.submit({
			leave_type: form.leave_type,
			from_date: form.from_date,
			to_date: form.to_date,
			half_day: form.half_day ? 1 : 0,
			half_day_date: form.half_day ? form.half_day_date || form.from_date : null,
			half_day_type: form.half_day ? form.half_day_type : null,
			description: form.description,
			leave_approver: form.leave_approver || null,
		});
		toast.success(__("Leave request submitted"));
		Object.assign(form, blank());
		open.value = false;
		emit("submitted");
	} catch (e) {
		// error surfaced inline via applyLeave.error
	}
}
</script>

<template>
	<Dialog v-model="open" :title="__('Request leave')">
		<template #default>
			<div class="space-y-4">
				<FormControl
					type="select"
					:label="__('Leave type')"
					:options="leaveTypeOptions"
					v-model="form.leave_type"
				/>
				<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 sm:gap-4">
					<FormControl type="date" :label="__('From')" v-model="form.from_date" />
					<FormControl type="date" :label="__('To')" v-model="form.to_date" />
				</div>
				<FormControl
					v-if="hasDates"
					type="checkbox"
					:label="__('Half day')"
					v-model="form.half_day"
				/>
				<FormControl
					v-if="hasDates && form.half_day"
					type="select"
					:label="__('Half Day Type')"
					:options="[
						{ label: __('Late Arrival'), value: 'Late Arrival' },
						{ label: __('Early Departure'), value: 'Early Departure' },
					]"
					v-model="form.half_day_type"
				/>
				<FormControl
					v-if="hasDates && form.half_day && !isSingleDay"
					type="select"
					:label="__('Half day on')"
					:options="halfDayDateOptions"
					v-model="form.half_day_date"
				/>
				<FormControl
					type="select"
					:label="__('Approver')"
					:options="approverOptions"
					v-model="form.leave_approver"
				/>
				<FormControl type="textarea" :label="__('Reason')" v-model="form.description" />
				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button @click="open = false">{{ __("Cancel") }}</Button>
				<Button
					variant="solid"
					:loading="applyLeave.loading"
					:disabled="!form.leave_type || !form.from_date || !form.to_date || (form.half_day && !form.half_day_type)"
					@click="submit"
				>
					{{ __("Submit request") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
