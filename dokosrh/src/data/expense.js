import { createResource } from "frappe-ui";
import { session } from "@/data/session";

// The current employee's own expense claims.
export const myClaims = createResource({
	url: "hrms.api.get_expense_claims",
	makeParams: () => ({ employee: session.employee?.name, limit: 50 }),
});

// Pending / approved / total summary for the current employee.
export const claimSummary = createResource({
	url: "hrms.api.get_expense_claim_summary",
	cache: "dokosrh-expense-summary",
});

// Expense claim types available [{ name, description }].
export const expenseTypes = createResource({
	url: "hrms.api.get_expense_claim_types",
	cache: "dokosrh-expense-types",
	auto: true,
});

// Approver + department approvers for the request dialog.
export const expenseApprovalDetails = createResource({
	url: "hrms.api.get_expense_approval_details",
	makeParams: () => ({ employee: session.employee?.name }),
});

export function fetchExpenseData() {
	if (!session.employee?.name) return;
	myClaims.fetch();
	claimSummary.fetch();
	expenseApprovalDetails.fetch();
}

export const createClaim = createResource({ url: "hrms.api.dokosrh.create_expense_claim" });
export { withdrawRequest } from "@/data/requests";
