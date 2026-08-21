<script setup>
// New expense claim dialog. Creates a draft Expense Claim (pending the
// approver) via hrms.api.dokosrh.create_expense_claim.
import { reactive, computed, watch } from "vue";
import { Dialog, FormControl, ErrorMessage, toast } from "frappe-ui";
import { Plus, Trash2 } from "lucide-vue-next";
import dayjs from "@/utils/dayjs";
import { expenseTypes, expenseApprovalDetails, createClaim } from "@/data/expense";
import { formatNumber } from "@/utils/format";

const open = defineModel({ type: Boolean, default: false });
const emit = defineEmits(["submitted"]);

const blankRow = () => ({
	expense_date: dayjs().format("YYYY-MM-DD"),
	expense_type: "",
	description: "",
	amount: 0,
});
const form = reactive({ expense_approver: "", expenses: [blankRow()] });
const error = computed(() => createClaim.error?.messages?.[0] || createClaim.error?.message);

const typeOptions = computed(() =>
	(expenseTypes.data || []).map((t) => ({ label: __(t.name), value: t.name })),
);
const approverOptions = computed(() =>
	(expenseApprovalDetails.data?.department_approvers || []).map((a) => ({
		label: a.full_name || a.name,
		value: a.name,
	})),
);
const total = computed(() => form.expenses.reduce((sum, r) => sum + Number(r.amount || 0), 0));
const canSubmit = computed(
	() =>
		form.expenses.length && form.expenses.every((r) => r.expense_type && Number(r.amount) > 0),
);

watch(
	() => expenseApprovalDetails.data,
	(d) => {
		if (d?.expense_approver && !form.expense_approver)
			form.expense_approver = d.expense_approver;
	},
	{ immediate: true },
);

function addRow() {
	form.expenses.push(blankRow());
}
function removeRow(idx) {
	form.expenses.splice(idx, 1);
	if (!form.expenses.length) addRow();
}
function reset() {
	form.expense_approver = expenseApprovalDetails.data?.expense_approver || "";
	form.expenses = [blankRow()];
}

async function submit() {
	try {
		await createClaim.submit({
			expenses: form.expenses,
			expense_approver: form.expense_approver || null,
		});
		toast.success(__("Expense claim submitted"));
		reset();
		open.value = false;
		emit("submitted");
	} catch (e) {
		// error surfaced inline
	}
}
</script>

<template>
	<Dialog v-model="open" :options="{ title: __('New expense claim'), size: '3xl' }">
		<template #body-content>
			<div class="space-y-4">
				<FormControl
					type="select"
					:label="__('Approver')"
					:options="approverOptions"
					v-model="form.expense_approver"
				/>

				<div class="space-y-2">
					<div class="text-xs font-medium text-ink-gray-6">{{ __("Expenses") }}</div>
					<div
						v-for="(row, idx) in form.expenses"
						:key="idx"
						class="grid grid-cols-12 items-end gap-2 rounded-lg border border-outline-gray-2 p-2"
					>
						<div class="col-span-3">
							<FormControl
								type="date"
								:label="__('Date')"
								v-model="row.expense_date"
							/>
						</div>
						<div class="col-span-3">
							<FormControl
								type="select"
								:label="__('Type')"
								:options="typeOptions"
								v-model="row.expense_type"
							/>
						</div>
						<div class="col-span-3">
							<FormControl
								type="text"
								:label="__('Description')"
								v-model="row.description"
							/>
						</div>
						<div class="col-span-2">
							<FormControl
								type="number"
								:label="__('Amount')"
								v-model="row.amount"
							/>
						</div>
						<div class="col-span-1 flex justify-center pb-1">
							<Button variant="ghost" theme="red" @click="removeRow(idx)">
								<Trash2 class="h-4 w-4" />
							</Button>
						</div>
					</div>

					<Button variant="subtle" @click="addRow">
						<template #prefix><Plus class="h-4 w-4" /></template>
						{{ __("Add line") }}
					</Button>
				</div>

				<div class="flex items-center justify-end gap-2 border-t pt-3 text-sm">
					<span class="text-ink-gray-5">{{ __("Total claimed") }}</span>
					<span class="text-base font-semibold text-ink-gray-9">
						{{ formatNumber(total) }}
					</span>
				</div>

				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button @click="open = false">{{ __("Cancel") }}</Button>
				<Button
					variant="solid"
					:loading="createClaim.loading"
					:disabled="!canSubmit"
					@click="submit"
				>
					{{ __("Submit claim") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
