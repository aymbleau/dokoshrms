<script setup>
// Create / edit dialog for a DRAFT Expense Claim (pending the approver).
//
// Server: hrms.api.dokosrh.create_expense_claim_ex | update_expense_claim_ex.
// Under FE-12 the server owns the Expense documents — the dialog never sends an
// Expense name, and every Expense it creates stays a DRAFT until the claim is
// submitted (which cascades into the Expenses server-side). That is what lets a
// draft line be edited or removed at all.
//
// The "create" action technically creates a Draft Expense Claim, which is
// immediately visible to the approver as "En attente de validation".
// Receipts are now validated at creation time (server-side).
import { reactive, computed, ref, watch } from "vue";
import { Dialog, FormControl, ErrorMessage, toast } from "frappe-ui";
import { Plus, Trash2, Paperclip, X } from "lucide-vue-next";
import dayjs from "@/utils/dayjs";
import {
	expenseTypes,
	expenseTaxOptions,
	expenseApprovalDetails,
	claimLines,
	createClaim,
	createDraftClaim,
	updateClaim,
	refreshClaimLines,
} from "@/data/expense";
import { formatNumber } from "@/utils/format";
import { session } from "@/data/session";

const open = defineModel({ type: Boolean, default: false });
const emit = defineEmits(["submitted"]);

// Name of the draft claim being edited; null means "create".
const editing = ref(null);
const saving = ref(false);
const error = ref("");
const DEFAULT_TAX_RATE = 20;

const blankRow = () => ({
	expense_date: dayjs().format("YYYY-MM-DD"),
	expense_type: "",
	tax_rate: DEFAULT_TAX_RATE,
	description: "",
	amount: 0,
	receipt_file: null,
	// Existing receipt URL on the backing Expense, for display only.
	receipt: null,
	receipt_name: "",
	remove_receipt: false,
});
const form = reactive({ expense_approver: "", expenses: [blankRow()] });

const typeOptions = computed(() =>
	(expenseTypes.data || []).map((t) => ({ label: __(t.name), value: t.name })),
);
const approverOptions = computed(() =>
	(expenseApprovalDetails.data?.department_approvers || []).map((a) => ({
		label: a.full_name || a.name,
		value: a.name,
	})),
);
const taxRateOptions = computed(() =>
	(expenseTaxOptions.data?.rates || [0, 0.9, 1.05, 1.75, 2.1, 5.5, 8.5, 10, 13, 20]).map((rate) => ({
		label: `${Number(rate).toLocaleString(undefined, { maximumFractionDigits: 2 })} %`,
		value: Number(rate),
	})),
);

function onExpenseTypeChange(idx) {
	form.expenses[idx].tax_rate = DEFAULT_TAX_RATE;
}
const total = computed(() => form.expenses.reduce((sum, r) => sum + Number(r.amount || 0), 0));
const hasAllReceipts = computed(() =>
	form.expenses.every((r) => r.receipt || r.receipt_file),
);

// Validation for saving a draft: requires expense_type and amount > 0 only.
// Receipts are NOT required for drafts.
const canSaveDraft = computed(
	() =>
		form.expenses.length &&
		form.expenses.every((r) => r.expense_type && Number(r.amount) > 0),
);
// Validation for submitting: requires expense_type, amount > 0, AND receipt.
const canSubmit = computed(
	() =>
		canSaveDraft.value &&
		form.expenses.every((r) => r.receipt || r.receipt_file),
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
	// Dropping the row is enough: the server unlinks the Expense Claim Detail
	// and deletes the draft Expense (and its receipt) with it.
	form.expenses.splice(idx, 1);
	if (!form.expenses.length) addRow();
}

// Keep the picked file separate from the displayed receipt so the two can be
// swapped before saving.
function onFileChange(idx, event) {
	const file = event.target.files?.[0];
	form.expenses[idx].receipt_file = file || null;
	if (file) form.expenses[idx].remove_receipt = false;
	event.target.value = "";
}

function clearReceipt(idx) {
	form.expenses[idx].receipt_file = null;
	form.expenses[idx].receipt = null;
	form.expenses[idx].receipt_name = "";
	form.expenses[idx].remove_receipt = true;
}

function reset() {
	editing.value = null;
	form.expense_approver = expenseApprovalDetails.data?.expense_approver || "";
	form.expenses = [blankRow()];
	error.value = "";
}

// Loading the draft is explicit (not the dialog's job on every open), so the
// caller passes the claim name it wants edited.
function openDraft(name = null) {
	error.value = "";
	if (session.employee?.name) expenseTaxOptions.fetch();
	if (name) {
		editing.value = name;
		claimLines
			.fetch(name)
			.then((data) => {
				editing.value = name;
				form.expense_approver = data.expense_approver || "";
				form.expenses = (data.expenses || []).map((l) => ({
					name: l.name,
					expense_date: l.expense_date,
					expense_type: l.expense_type,
					tax_rate: l.tax_rate == null ? DEFAULT_TAX_RATE : Number(l.tax_rate),
					description: l.description || "",
					amount: Number(l.amount || 0),
					receipt: l.receipt || null,
					receipt_name: l.receipt_file?.file_name || "",
					receipt_file: null,
					remove_receipt: false,
				}));
				if (!form.expenses.length) form.expenses = [blankRow()];
			})
			.catch((e) => {
				error.value = e.message || String(e);
			});
	} else {
		reset();
	}
	open.value = true;
}

watch(open, (v) => {
	if (v && !editing.value) reset();
});

async function saveDraft() {
	saving.value = true;
	error.value = "";
	try {
		if (editing.value) {
			await updateClaim({
				name: editing.value,
				expenses: form.expenses,
			});
			toast.success(__("Draft saved"));
		} else {
			const result = await createDraftClaim({
				expenses: form.expenses,
				expense_approver: form.expense_approver || null,
			});
			toast.success(__("Draft created"));
			// Set editing to the new claim name so subsequent saves use updateClaim
			if (result && result.name) {
				editing.value = result.name;
			}
		}
		// Refresh lines from backend to get updated receipt URLs
		const data = await refreshClaimLines(editing.value);
		form.expenses = (data.expenses || []).map((l) => ({
			name: l.name,
			expense_date: l.expense_date,
			expense_type: l.expense_type,
			tax_rate: l.tax_rate == null ? DEFAULT_TAX_RATE : Number(l.tax_rate),
			description: l.description || "",
			amount: Number(l.amount || 0),
			receipt: l.receipt || null,
			receipt_name: l.receipt_file?.file_name || "",
			receipt_file: null,
			remove_receipt: false,
		}));
		form.expense_approver = data.expense_approver || "";
		emit("submitted");
	} catch (e) {
		error.value = e.message || String(e);
	} finally {
		saving.value = false;
	}
}

async function submit() {
	saving.value = true;
	error.value = "";
	try {
		if (editing.value) {
			await updateClaim({
				name: editing.value,
				expenses: form.expenses,
				expense_approver: form.expense_approver || null,
			});
			toast.success(__("Note de frais envoyée pour validation"));
		} else {
			await createClaim({
				expenses: form.expenses,
				expense_approver: form.expense_approver || null,
			});
			toast.success(__("La note de frais a été envoyée à votre manager pour validation"));
		}
		reset();
		open.value = false;
		emit("submitted");
	} catch (e) {
		error.value = e.message || String(e);
	} finally {
		saving.value = false;
	}
}

defineExpose({ openDraft });
</script>

<template>
	<Dialog
		v-model="open"
		:options="{
			title: editing ? __('Modifier la note de frais') : __('Nouvelle demande'),
			size: '4xl',
		}"
	>
		<template #body-content>
			<div class="max-h-[70dvh] space-y-4 overflow-y-auto px-1">
				<FormControl
					type="select"
					:label="__('Approbateur')"
					:options="approverOptions"
					v-model="form.expense_approver"
				/>

				<BAlert
					v-if="!hasAllReceipts && form.expenses.length"
					theme="orange"
					variant="soft"
					icon="lucide-alert-triangle"
					class="flex items-center gap-2"
				>
					<span class="flex-1">
						<p class="font-medium">{{ __("Justificatif manquant") }}</p>
						<p class="text-sm opacity-80">{{ __("Un justificatif est requis pour envoyer cette note de frais en validation.") }}</p>
					</span>
				</BAlert>

				<div class="space-y-2">
					<div class="text-xs font-medium text-ink-gray-6">{{ __("Dépenses") }}</div>
					<div
						v-for="(row, idx) in form.expenses"
						:key="idx"
						class="grid min-w-0 grid-cols-1 items-end gap-3 rounded-lg border border-outline-gray-2 p-3 sm:grid-cols-2 lg:grid-cols-12"
					>
						<div class="col-span-1 min-w-0 sm:col-span-1 lg:col-span-2">
							<FormControl
								type="date"
								:label="__('Date')"
								v-model="row.expense_date"
							/>
						</div>
						<div class="col-span-1 min-w-0 sm:col-span-1 lg:col-span-2">
							<FormControl
								type="select"
								:label="__('Type de frais')"
								:options="typeOptions"
								v-model="row.expense_type"
								@update:model-value="onExpenseTypeChange(idx)"
							/>
						</div>
						<div class="col-span-1 min-w-0 sm:col-span-1 lg:col-span-2">
							<FormControl
								type="text"
								:label="__('Description')"
								v-model="row.description"
							/>
						</div>
						<div class="col-span-1 min-w-0 sm:col-span-1 lg:col-span-2">
							<FormControl
								type="number"
								:label="__('Montant TTC')"
								v-model="row.amount"
							/>
						</div>
						<div class="col-span-1 min-w-0 sm:col-span-1 lg:col-span-2">
							<FormControl
								type="select"
								:label="__('TVA (%)')"
								:options="taxRateOptions"
								:model-value="row.tax_rate"
								@update:model-value="row.tax_rate = Number($event)"
							/>
						</div>
						<div class="col-span-1 flex justify-end pb-1 sm:col-span-2 lg:col-span-2 lg:justify-center">
							<Button variant="ghost" theme="red" @click="removeRow(idx)">
								<Trash2 class="h-4 w-4" />
							</Button>
						</div>
						<div class="col-span-1 flex min-w-0 items-center gap-1 pb-1 sm:col-span-2 lg:col-span-10">
							<label class="flex min-w-0 flex-1 cursor-pointer items-center gap-1 overflow-hidden text-xs text-ink-gray-6">
								<Paperclip class="h-3 w-3 shrink-0" />
								<span class="min-w-0 flex-1 truncate">
									{{
										row.receipt_file
											? row.receipt_file.name
											: row.receipt
												? row.receipt_name || __("Justificatif joint")
												: __("Justificatif")
									}}
								</span>
								<span
									v-if="!row.receipt && !row.receipt_file"
									class="text-xs text-red-600 font-medium"
									:title="__('Un justificatif est requis pour envoyer la note')"
								>
									*
								</span>
								<input
									type="file"
									class="hidden"
									accept="image/*,application/pdf"
									@change="onFileChange(idx, $event)"
								/>
							</label>
							<Button
								v-if="row.receipt || row.receipt_file"
								class="shrink-0"
								variant="ghost"
								theme="red"
								:title="__('Retirer le justificatif')"
								@click="clearReceipt(idx)"
							>
								<X class="h-3 w-3" />
							</Button>
						</div>
						<div class="hidden lg:col-span-2 lg:block" />
					</div>

					<Button variant="subtle" @click="addRow">
						<template #prefix><Plus class="h-4 w-4" /></template>
						{{ __("Ajouter une ligne") }}
					</Button>
				</div>

				<div class="flex items-center justify-end gap-2 border-t pt-3 text-sm">
					<span class="text-ink-gray-5">{{ __("Total déclaré") }}</span>
					<span class="text-base font-semibold text-ink-gray-9">
						{{ formatNumber(total) }}
					</span>
				</div>

				<ErrorMessage :message="error" />
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button @click="open = false">{{ __("Quitter") }}</Button>
				<Button
					variant="subtle"
					:loading="saving"
					:disabled="!canSaveDraft"
					@click="saveDraft"
				>
					{{ __("Sauvegarder") }}
				</Button>
				<Button
					variant="solid"
					:loading="saving"
					:disabled="!canSubmit"
					@click="submit"
					:title="!canSubmit && form.expenses.some((r) => !r.receipt && !r.receipt_file) ? __('Les justificatifs sont requis pour envoyer la note') : ''"
				>
					{{ __("Envoyer pour validation") }}
				</Button>
			</div>
		</template>
	</Dialog>
</template>
