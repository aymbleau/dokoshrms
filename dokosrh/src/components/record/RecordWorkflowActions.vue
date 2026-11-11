<script setup>
import { ref, computed } from "vue";
import { toast } from "frappe-ui";
import { session } from "@/data/session";
import ExpensePaymentButton from "@/components/expenses/ExpensePaymentButton.vue";
import { approvalsInbox } from "@/data/approvals";
import { withdrawRequest } from "@/data/requests";

const props = defineProps({
	record: { type: Object, required: true },
	values: { type: Object, default: () => ({}) },
	reload: { type: Function, default: null },
});

const emit = defineEmits(["edit-expense-claim"]);

const loading = ref(false);
const error = ref("");

const isOwner = computed(() => {
	if (!props.record || !props.values.employee) return false;
	return props.values.employee === session.employee?.name;
});

const isDraft = computed(() => props.record.docstatus === 0 && props.values.approval_status === "Draft");
const isExpenseClaim = computed(() => props.record?.doctype === "Expense Claim");
const isHRManager = computed(
	() => session.roles.includes("HR Manager"),
);
const isActionableDraft = computed(
	() =>
		isExpenseClaim.value &&
		props.record.docstatus === 0 &&
		!!props.values.expense_approver &&
		["Draft", "Approved"].includes(props.values.approval_status),
);
const isPendingForUser = computed(() =>
	(approvalsInbox.data || []).some(
		(row) =>
			row.doctype === props.record?.doctype &&
			row.name === props.record?.name &&
			row.pending === true,
	),
);
const canDecideExpenseClaim = computed(
	() => isPendingForUser.value || (isHRManager.value && isActionableDraft.value),
);

async function callDecisionEndpoint(approve) {
	if (!props.record?.name) return;

	loading.value = true;
	error.value = "";

	try {
		const endpoint = approve
			? "hrms.api.dokosrh.approve_request"
			: "hrms.api.dokosrh.reject_request";

		const response = await fetch(`/api/method/${endpoint}`, {
			method: "POST",
			headers: {
				"Content-Type": "application/json",
				"X-Frappe-CSRF-Token": window.csrf_token,
			},
			body: JSON.stringify({
				doctype: props.record.doctype,
				name: props.record.name,
			}),
			credentials: "same-origin",
		});

		const data = await response.json();

		if (data.exc) {
			const messages = data._server_messages ? JSON.parse(data._server_messages) : [];
			const meaningful = messages.find((m) => m && m !== "Internal Server Error");
			const message = meaningful || data.message || data.exception || data.exc_type;
			error.value = message ? message.replace(/<[^>]*>/g, "").trim() : __("Action failed");
			toast.error(error.value);
		} else {
			toast.success(approve ? __("Approved") : __("Rejected"));
			await approvalsInbox.reload();
			await props.reload?.();
		}
	} catch (e) {
		error.value = e.message || String(e);
		toast.error(error.value);
	} finally {
		loading.value = false;
	}
}

async function submitForApproval() {
	if (!props.record?.name) return;

	loading.value = true;
	error.value = "";

	try {
		const response = await fetch(`/api/method/hrms.api.dokosrh.submit_expense_claim_for_approval`, {
			method: "POST",
			headers: {
				"Content-Type": "application/json",
				"X-Frappe-CSRF-Token": window.csrf_token,
			},
			body: JSON.stringify({
				name: props.record.name,
			}),
			credentials: "same-origin",
		});

		const data = await response.json();

		if (data.exc) {
			const messages = data._server_messages ? JSON.parse(data._server_messages) : [];
			const meaningful = messages.find((m) => m && m !== "Internal Server Error");
			const message = meaningful || data.message || data.exception || data.exc_type;
			error.value = message ? message.replace(/<[^>]*>/g, "").trim() : __("Action failed");
			toast.error(error.value);
		} else {
			toast.success(__("Expense claim submitted for approval"));
			await approvalsInbox.reload();
			await props.reload?.();
		}
	} catch (e) {
		error.value = e.message || String(e);
		toast.error(error.value);
	} finally {
		loading.value = false;
	}
}

async function withdrawOwnRequest() {
	if (!props.record?.name) return;
	loading.value = true;
	error.value = "";
	try {
		await withdrawRequest.submit({ doctype: "Expense Claim", name: props.record.name });
		toast.success(__("Expense claim withdrawn"));
		await approvalsInbox.reload();
		await props.reload?.();
	} catch (e) {
		error.value = withdrawRequest.error?.messages?.[0] || e.message || String(e);
		toast.error(error.value);
	} finally {
		loading.value = false;
	}
}
</script>

<template>
	<ExpensePaymentButton
		v-if="isExpenseClaim"
		:name="record.name"
		:status="values.status"
		:docstatus="record.docstatus"
		:approval-status="values.approval_status"
		@paid="props.reload?.()"
	/>
	<div
		v-if="isExpenseClaim && (isDraft || isActionableDraft) && (isOwner || canDecideExpenseClaim)"
		class="rounded-lg border border-[color:var(--area-line,#e5e7eb)] bg-[color:var(--area-tint,#fff)] p-4 space-y-3"
	>
		<p class="text-xs text-ink-gray-5">
			{{ isActionableDraft ? __("This expense claim is awaiting approval.") : __("This expense claim is a draft.") }}
		</p>

		<div class="flex flex-wrap gap-2">
			<!-- Employee/owner actions -->
			<Button
				v-if="isOwner && isDraft && !props.values.expense_approver"
				variant="solid"
				:loading="loading"
				:disabled="loading"
				@click="submitForApproval"
			>
				{{ __("Submit for approval") }}
			</Button>

			<!-- Edit action for owner -->
			<Button
				v-if="isOwner && !props.values.expense_approver"
				variant="outline"
				:disabled="loading"
				@click="() => emit('edit-expense-claim', props.record.name)"
			>
				{{ __("Modifier") }}
			</Button>

			<!-- Approver/HR actions -->
			<template v-if="canDecideExpenseClaim">
				<Button
					variant="solid"
					theme="green"
					:loading="loading"
					:disabled="loading"
					@click="() => callDecisionEndpoint(true)"
				>
					{{ props.values.approval_status === "Approved" ? __("Finalize approval") : __("Approve") }}
				</Button>
				<Button
					variant="outline"
					theme="red"
					:loading="loading"
					:disabled="loading"
					@click="() => callDecisionEndpoint(false)"
				>
					{{ __("Reject") }}
				</Button>
			</template>

			<!-- Withdraw for owner -->
			<Button
				v-if="isOwner && isDraft && props.values.expense_approver"
				variant="ghost"
				theme="red"
				:loading="loading"
				:disabled="loading"
				@click="withdrawOwnRequest"
			>
				{{ __("Withdraw") }}
			</Button>
		</div>

		<div v-if="error" class="text-sm text-ink-red-7">
			{{ error }}
		</div>
	</div>
	<div
		v-if="props.record && !isExpenseClaim && isPendingForUser"
		class="rounded-lg border border-outline-gray-2 bg-surface-white p-4 space-y-3"
	>
		<p class="text-sm text-ink-gray-6">{{ __("This request is awaiting your decision.") }}</p>
		<div class="flex flex-wrap gap-2">
			<Button
				variant="solid"
				theme="green"
				:loading="loading"
				:disabled="loading"
				@click="callDecisionEndpoint(true)"
			>
				{{ __("Approve") }}
			</Button>
			<Button
				variant="outline"
				theme="red"
				:loading="loading"
				:disabled="loading"
				@click="callDecisionEndpoint(false)"
			>
				{{ __("Reject") }}
			</Button>
		</div>
		<div v-if="error" class="text-sm text-ink-red-7">{{ error }}</div>
	</div>
</template>
