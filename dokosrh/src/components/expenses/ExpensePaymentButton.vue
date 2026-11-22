<script setup>
import { computed, reactive, ref } from "vue";
import { createResource, toast } from "frappe-ui";
import { CircleDollarSign } from "lucide-vue-next";
import { session } from "@/data/session";
import { errorMessage } from "@/utils/errors";

const props = defineProps({
	name: String,
	status: String,
	docstatus: Number,
	approvalStatus: String,
	emphasized: { type: Boolean, default: false },
});
const emit = defineEmits(["paid"]);
const open = ref(false);
const error = ref("");
const form = reactive({ payment_date: "", mode_of_payment: "", reference: "", amount: "" });
const details = createResource({ url: "hrms.api.dokosrh.get_expense_payment_details" });
const payment = createResource({ url: "hrms.api.dokosrh.pay_expense_claim" });
const modeOptions = computed(() => [
	{ label: __("Select a payment method"), value: "" },
	...(details.data?.modes || []).map((mode) => ({ label: mode, value: mode })),
]);
const valid = computed(() => form.payment_date && form.mode_of_payment && form.reference.trim() &&
	Number(form.amount) > 0 && Number(form.amount) <= Number(details.data?.outstanding));

async function showDialog() {
	error.value = "";
	details.data = null;
	const now = new Date();
	Object.assign(form, { payment_date: new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10), mode_of_payment: "", reference: "", amount: "" });
	open.value = true;
	try {
		const result = await details.fetch({ name: props.name });
		form.amount = result.outstanding;
	} catch (e) {
		error.value = errorMessage(e) || __("Could not load payment details");
	}
}

async function pay() {
	error.value = "";
	try {
		await payment.submit({ name: props.name, ...form, reference: form.reference.trim() });
		open.value = false;
		toast.success(__("Expense claim payment recorded"));
		emit("paid");
	} catch (e) {
		error.value = errorMessage(e) || __("Could not record payment");
	}
}
</script>

<template>
	<Button v-if="session.isHR && docstatus === 1 && approvalStatus === 'Approved' && ['Unpaid', 'Partially Paid'].includes(status)"
		:variant="emphasized ? 'solid' : 'outline'"
		:theme="emphasized ? 'green' : undefined"
		:size="emphasized ? 'lg' : undefined"
		@click.stop="showDialog" @keydown.stop>
		<template v-if="emphasized" #prefix>
			<CircleDollarSign class="h-4 w-4" />
		</template>
		{{ __("Mark as paid") }}
	</Button>
	<Dialog v-model="open" :title="__('Record expense claim payment')">
		<template #default>
			<div class="space-y-4">
				<p v-if="details.loading" class="text-sm text-ink-gray-5">{{ __('Loading…') }}</p>
				<template v-else-if="details.data">
					<FormControl v-model="form.payment_date" type="date" :label="__('Payment date')" />
					<FormControl v-model="form.mode_of_payment" type="select" :label="__('Mode of Payment')" :options="modeOptions" />
					<p v-if="!details.data.modes.length" class="text-sm text-ink-gray-5">{{ __('No payment method has an account configured for this company.') }}</p>
					<FormControl v-model="form.reference" type="text" :label="__('Payment reference')" />
					<FormControl v-model="form.amount" type="number" min="0" step="any" :label="__('Reimbursed amount')" />
					<p class="text-sm text-ink-gray-5">{{ __('Outstanding balance') }}: {{ details.data.outstanding }} {{ details.data.currency }}</p>
				</template>
				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button @click="open = false">{{ __('Cancel') }}</Button>
				<Button variant="solid" :loading="payment.loading" :disabled="!valid || details.loading || payment.loading" @click="pay">{{ __('Record payment') }}</Button>
			</div>
		</template>
	</Dialog>
</template>
