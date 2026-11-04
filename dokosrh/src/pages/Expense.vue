<script setup>
// My Expenses — summary, claim history, and a new-claim dialog. Self-service.
import { ref, computed, watch, onMounted } from "vue";
import { toast } from "frappe-ui";
import { useRouter } from "vue-router";
import { Plus, Search, Filter } from "lucide-vue-next";
import { session } from "@/data/session";
import { myClaims, claimSummary, fetchExpenseData, withdrawRequest, expenseClaimFilters, submitExpenseClaim } from "@/data/expense";
import { formatAmount, formatDate } from "@/utils/format";
import AppEmptyState from "@/components/AppEmptyState.vue";
import AppBackButton from "@/components/AppBackButton.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import ExpenseClaimDialog from "@/components/expense/ExpenseClaimDialog.vue";
import { detailRoute } from "@/utils/recordRoute";

const showDialog = ref(false);
const claimDialog = ref(null);
const router = useRouter();

const claims = computed(() => myClaims.data || []);
const summary = computed(() => claimSummary.data || {});
const currency = computed(() => summary.value.currency);
const hasEmployee = computed(() => !!session.employee?.name);

// Filter state
const searchQuery = ref("");
const statusFilter = ref("all");
const receiptFilter = ref("all");
const sortBy = ref("posting_date");
const sortOrder = ref("desc");
const currentPage = ref(1);
const pageSize = 50;

// Track if there are more pages
const hasMorePages = ref(true);

// Status filter options
const statusOptions = computed(() => [
	{ label: __("All"), value: "all" },
	{ label: __("Draft"), value: "Draft" },
	{ label: __("Submitted"), value: "Submitted" },
	{ label: __("Paid"), value: "Paid" },
	{ label: __("Partially Paid"), value: "Partially Paid" },
	{ label: __("Unpaid"), value: "Unpaid" },
	{ label: __("Rejected"), value: "Rejected" },
	{ label: __("Cancelled"), value: "Cancelled" },
]);

// Receipt filter options
const receiptFilterOptions = computed(() => [
	{ label: __("All"), value: "all" },
	{ label: __("Missing receipts"), value: "missing" },
	{ label: __("Complete receipts"), value: "complete" },
]);

// Sort by options
const sortByOptions = computed(() => [
	{ label: __("Date"), value: "posting_date" },
	{ label: __("Amount"), value: "total_claimed_amount" },
	{ label: __("Number"), value: "name" },
	{ label: __("Status"), value: "status" },
]);

// Sort order options
const sortOrderOptions = computed(() => [
	{ label: __("Descending"), value: "desc" },
	{ label: __("Ascending"), value: "asc" },
]);

// Watch filter/sort/page changes and reload claims
watch([searchQuery, statusFilter, receiptFilter, sortBy, sortOrder, currentPage], () => {
	expenseClaimFilters.page = currentPage.value;
	fetchExpenseData({
		search: searchQuery.value,
		status_filter: statusFilter.value,
		receipt_filter: receiptFilter.value,
		sort_by: sortBy.value,
		sort_order: sortOrder.value,
		page: currentPage.value,
	});
});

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
	return claim.docstatus === 0 && claim.approval_status === "Draft";
}

// Only a docstatus-0 claim can be edited: the server's update endpoint refuses
// anything else, and its Expenses are editable precisely while they are drafts.
function canEdit(claim) {
	return claim.docstatus === 0 && claim.approval_status === "Draft" && !claim.expense_approver;
}

// A claim is "pending approval" when it's a draft with an approver assigned,
// meaning it has been sent to the manager and awaits their decision.
function isPendingApproval(claim) {
	return claim.approval_status === "Draft" && claim.expense_approver;
}

function editClaim(claim) {
	claimDialog.value?.openDraft(claim.name);
}

function openClaim(claim) {
	router.push(detailRoute("Expense Claim", claim.name));
}

async function submitClaim(claim) {
	try {
		await submitExpenseClaim.submit({ name: claim.name });
		toast.success(__("Expense claim submitted for approval"));
		onSubmitted();
	} catch (e) {
		toast.error(submitExpenseClaim.error?.messages?.[0] || __("Could not submit expense claim"));
	}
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
	</template>

	<Button variant="solid" :disabled="!hasEmployee" @click="showDialog = true">
		<template #prefix>
			<Plus class="h-4 w-4" />
		</template>
		{{ __("New claim") }}
	</Button>
</BHeader>

		<template v-if="hasEmployee">
			<!-- Summary -->
			<section class="grid grid-cols-2 gap-3 sm:grid-cols-3 px-4 py-4">
				<div class="rounded-lg border border-outline-gray-2 bg-[var(--surface-white)] p-4">
					<div class="text-xs font-medium text-ink-gray-5">
						{{ __("Pending") }}
					</div>
					<div class="mt-1 text-xl font-semibold text-ink-gray-9">
						{{ formatAmount(summary.total_pending_amount, currency) }}
					</div>
				</div>

				<div class="rounded-lg border border-outline-gray-2 bg-[var(--surface-white)] p-4">
					<div class="text-xs font-medium text-ink-gray-5">
						{{ __("Approved") }}
					</div>
					<div class="mt-1 text-xl font-semibold text-ink-gray-9">
						{{ formatAmount(summary.total_approved_amount, currency) }}
					</div>
				</div>

				<div class="rounded-lg border border-outline-gray-2 bg-[var(--surface-white)] p-4">
					<div class="text-xs font-medium text-ink-gray-5">
						{{ __("Rejected") }}
					</div>
					<div class="mt-1 text-xl font-semibold text-ink-gray-9">
						{{ formatAmount(summary.total_rejected_amount, currency) }}
					</div>
				</div>
			</section>

			<!-- Filters bar -->
			<div class="flex items-center gap-2 flex-wrap px-4 py-3 border-b border-outline-gray-2 bg-surface-gray-1">
				<div class="w-48">
					<label for="expense-search" class="sr-only">
						{{ __("Search...") }}
					</label>
					<input
						id="expense-search"
						v-model="searchQuery"
						type="search"
						:placeholder="__('Search...')"
						class="w-full text-sm text-ink-gray-9 placeholder:text-ink-gray-4 bg-[var(--surface-white)] border border-outline-gray-3 rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-theme-primary focus:border-theme-primary transition-colors"
					/>
				</div>

				<div class="w-36">
					<label for="expense-status-filter" class="sr-only">
						{{ __("Status") }}
					</label>
					<select
						id="expense-status-filter"
						v-model="statusFilter"
						:options="statusOptions"
						class="w-full text-sm text-ink-gray-9 bg-[var(--surface-white)] border border-outline-gray-3 rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-theme-primary focus:border-theme-primary transition-colors"
					>
						<option
							v-for="opt in statusOptions"
							:key="opt.value"
							:value="opt.value"
						>
							{{ opt.label }}
						</option>
					</select>
				</div>

				<div class="w-40">
					<label for="expense-receipt-filter" class="sr-only">
						{{ __("Receipts") }}
					</label>
					<select
						id="expense-receipt-filter"
						v-model="receiptFilter"
						:options="receiptFilterOptions"
						class="w-full text-sm text-ink-gray-9 bg-[var(--surface-white)] border border-outline-gray-3 rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-theme-primary focus:border-theme-primary transition-colors"
					>
						<option
							v-for="opt in receiptFilterOptions"
							:key="opt.value"
							:value="opt.value"
						>
							{{ opt.label }}
						</option>
					</select>
				</div>

				<div class="w-36">
					<label for="expense-sort-by" class="sr-only">
						{{ __("Sort by") }}
					</label>
					<select
						id="expense-sort-by"
						v-model="sortBy"
						:options="sortByOptions"
						class="w-full text-sm text-ink-gray-9 bg-[var(--surface-white)] border border-outline-gray-3 rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-theme-primary focus:border-theme-primary transition-colors"
					>
						<option
							v-for="opt in sortByOptions"
							:key="opt.value"
							:value="opt.value"
						>
							{{ opt.label }}
						</option>
					</select>
				</div>

				<div class="w-28">
					<label for="expense-sort-order" class="sr-only">
						{{ __("Order") }}
					</label>
					<select
						id="expense-sort-order"
						v-model="sortOrder"
						:options="sortOrderOptions"
						class="w-full text-sm text-ink-gray-9 bg-[var(--surface-white)] border border-outline-gray-3 rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-theme-primary focus:border-theme-primary transition-colors"
					>
						<option
							v-for="opt in sortOrderOptions"
							:key="opt.value"
							:value="opt.value"
						>
							{{ opt.label }}
						</option>
					</select>
				</div>
			</div>

			<!-- Claims -->
			<section>
				<h3 class="mb-2 text-sm font-semibold uppercase tracking-wide text-ink-gray-7 px-4">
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

				<ul v-else class="space-y-2 px-4">
					<li
						v-for="claim in claims"
						:key="claim.name"
						class="flex items-center justify-between gap-3 rounded-lg border border-outline-gray-2 bg-[var(--surface-white)] px-3 py-2.5"
					>
						<div class="min-w-0 flex flex-col">
							<div class="truncate text-sm font-medium text-ink-gray-9 flex items-center gap-2">
								<button class="font-mono text-xs text-theme-primary hover:underline" @click="openClaim(claim)">
									{{ claim.name }}
								</button>

								<span class="text-sm font-medium text-ink-gray-9">
									{{ formatAmount(claim.total_claimed_amount, claim.currency) }}
									<span class="font-normal text-ink-gray-5">
										· {{ claim.total_expenses }} {{ __("item(s)") }}
									</span>
								</span>
							</div>

							<div class="flex items-center gap-2 text-xs text-ink-gray-5">
								<span>{{ formatDate(claim.posting_date) }}</span>

								<StatusBadge
									:status="isPendingApproval(claim) ? 'Pending Approval' : (claim.approval_status || claim.status)"
									size="sm"
									:class="claim.has_missing_receipts ? 'text-red-600' : ''"
								/>
								<StatusBadge
									v-if="['Paid', 'Partially Paid', 'Unpaid'].includes(claim.status)"
									:status="claim.status"
								/>

								<span
									v-if="claim.has_missing_receipts"
									class="flex items-center gap-1 text-red-600 font-medium"
								>
									<svg
										class="h-3 w-3"
										fill="none"
										stroke="currentColor"
										viewBox="0 0 24 24"
										aria-hidden="true"
									>
										<path
											stroke-linecap="round"
											stroke-linejoin="round"
											stroke-width="2"
											d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"
										></path>
									</svg>
									<span>{{ __("Missing receipt") }}</span>
								</span>
							</div>
						</div>

						<div class="flex items-center gap-2">
							<Button
								v-if="canEdit(claim) && !isPendingApproval(claim)"
								variant="solid"
								:loading="submitExpenseClaim.loading"
								@click="submitClaim(claim)"
							>
								{{ __("Submit for approval") }}
							</Button>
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

				<!-- Pagination -->
				<div
					v-if="claims.length >= pageSize"
					class="flex items-center justify-between px-4 pt-4 border-t border-outline-gray-2"
				>
					<div class="text-sm text-ink-gray-5">
						{{ __("Page") }} {{ currentPage }} /
						{{ Math.ceil(claims.length / pageSize) }}
					</div>

					<div class="flex items-center gap-2">
						<Button
							variant="ghost"
							size="sm"
							:disabled="currentPage <= 1"
							@click="currentPage--"
						>
							{{ __("Previous") }}
						</Button>

						<Button
							variant="ghost"
							size="sm"
							:disabled="claims.length < pageSize"
							@click="currentPage++"
						>
							{{ __("Next") }}
						</Button>
					</div>
				</div>
			</section>
		</template>

		<ExpenseClaimDialog
			ref="claimDialog"
			v-model="showDialog"
			@submitted="onSubmitted"
		/>
	</BPage>
</template>
