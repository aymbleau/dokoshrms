<script setup>
// My Expenses — summary, claim history, and a new-claim dialog. Self-service.
import { ref, computed, watch, onMounted } from "vue";
import { toast } from "frappe-ui";
import { Plus } from "lucide-vue-next";
import { session } from "@/data/session";
import { myClaims, claimSummary, fetchExpenseData, withdrawRequest } from "@/data/expense";
import { formatAmount, formatDate } from "@/utils/format";
import AppEmptyState from "@/components/AppEmptyState.vue";
import AppBackButton from "@/components/AppBackButton.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import ExpenseClaimDialog from "@/components/expense/ExpenseClaimDialog.vue";

const showDialog = ref(false);
const claimDialog = ref(null);

const claims = computed(() => myClaims.data || []);
const summary = computed(() => claimSummary.data || {});
const currency = computed(() => summary.value.currency);
const hasEmployee = computed(() => !!session.employee?.name);

function loadAll() {
	if (!hasEmployee.value) return;
	fetchExpenseData();
}
onMounted(loadAll);
watch(() => session.employee?.name, loadAll);

function onSubmitted() {
	myClaims.reload();
	claimSummary.reload();
}

function canWithdraw(claim) {
	return claim.approval_status === "Draft";
}

// Only a docstatus-0 claim can be edited: the server's update endpoint refuses
// anything else, and its Expenses are editable precisely while they are drafts.
function canEdit(claim) {
	return claim.approval_status === "Draft" && !claim.status?.includes("Cancel");
}

// A claim is "pending approval" when it's a draft with an approver assigned,
// meaning it has been sent to the manager and awaits their decision.
function isPendingApproval(claim) {
	return claim.approval_status === "Draft" && claim.expense_approver;
}

function editClaim(claim) {
	claimDialog.value?.openDraft(claim.name);
}

async function withdraw(claim) {
	try {
		await withdrawRequest.submit({ doctype: "Expense Claim", name: claim.name });
		toast.success(__("Expense claim withdrawn"));
		onSubmitted();
	} catch (e) {
		toast.error(withdrawRequest.error?.messages?.[0] || __("Could not withdraw"));
	}
}
</script>

<template>
	<BPage>
		<BHeader :title="__('Expenses')">
			<template #title>
				<AppBackButton to="{ name: 'Home' }" class="mr-2" />
				<Button variant="solid" :disabled="!hasEmployee" @click="showDialog = true">
					<template #prefix><Plus class="h-4 w-4" /></template>
					{{ __("Nouvelle demande") }}
				</Button>
			</template>
		</BHeader>

		<AppEmptyState
			v-if="!hasEmployee"
			icon="lucide-user"
			:title="__('No employee profile')"
			:description="__('Your user is not linked to an employee record yet.')"
		/>

		<template v-else>
			<!-- Summary -->
			<section class="grid grid-cols-2 gap-3 sm:grid-cols-3">
				<div class="rounded-lg border border-outline-gray-2 bg-white p-4">
					<div class="text-xs font-medium text-ink-gray-5">{{ __("Pending") }}</div>
					<div class="mt-1 text-xl font-semibold text-ink-gray-9">
						{{ formatAmount(summary.total_pending_amount, currency) }}
					</div>
				</div>
				<div class="rounded-lg border border-outline-gray-2 bg-white p-4">
					<div class="text-xs font-medium text-ink-gray-5">{{ __("Approved") }}</div>
					<div class="mt-1 text-xl font-semibold text-ink-gray-9">
						{{ formatAmount(summary.total_approved_amount, currency) }}
					</div>
				</div>
				<div class="rounded-lg border border-outline-gray-2 bg-white p-4">
					<div class="text-xs font-medium text-ink-gray-5">{{ __("Rejected") }}</div>
					<div class="mt-1 text-xl font-semibold text-ink-gray-9">
						{{ formatAmount(summary.total_rejected_amount, currency) }}
					</div>
				</div>
			</section>

			<!-- Claims -->
			<section>
				<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-ink-gray-7">
					{{ __("My claims") }}
				</h3>
				<div
					v-if="myClaims.loading && !claims.length"
					class="py-6 text-center text-ink-gray-5"
				>
					{{ __("Loading…") }}
				</div>
				<AppEmptyState
					v-else-if="!claims.length"
					icon="lucide-credit-card"
					:title="__('No expense claims')"
					:description="__('Create a claim to see it here.')"
				/>
				<ul v-else class="space-y-2">
					<li
						v-for="claim in claims"
						:key="claim.name"
						class="flex items-center justify-between gap-3 rounded-lg border border-outline-gray-2 bg-white px-3 py-2.5"
					>
						<div class="min-w-0">
							<div class="truncate text-sm font-medium text-ink-gray-9">
								{{ formatAmount(claim.total_claimed_amount, claim.currency) }}
								<span class="font-normal text-ink-gray-5">
									· {{ claim.total_expenses }} {{ __("item(s)") }}
								</span>
							</div>
							<div class="text-xs text-ink-gray-5">
								{{ formatDate(claim.posting_date) }}
							</div>
						</div>
						<div class="flex items-center gap-2">
							<StatusBadge
								:status="isPendingApproval(claim) ? __('En attente de validation') : (claim.approval_status || claim.status)"
							/>
							<!-- Editing a draft reuses the same dialog: the server keeps
							     every Expense in DRAFT until the claim is submitted, which
							     is what makes the lines still editable. -->
							<Button
								v-if="canEdit(claim)"
								variant="ghost"
								@click="editClaim(claim)"
							>
								{{ __("Edit") }}
							</Button>
							<Button
								v-if="canWithdraw(claim)"
								theme="red"
								variant="ghost"
								:loading="withdrawRequest.loading"
								@click="withdraw(claim)"
							>
								{{ __("Withdraw") }}
							</Button>
						</div>
					</li>
				</ul>
			</section>
		</template>

		<ExpenseClaimDialog ref="claimDialog" v-model="showDialog" @submitted="onSubmitted" />
	</BPage>
</template>