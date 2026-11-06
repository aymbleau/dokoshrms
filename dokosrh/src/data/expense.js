import { createResource } from "frappe-ui";
import { reactive } from "vue";
import { session } from "@/data/session";

// The current employee's own expense claims.
// Filters are reactive; call myClaims.fetch() after changing them to refresh.
export const expenseClaimFilters = reactive({
	search: "",
	status_filter: "all",
	receipt_filter: "all",
	sort_by: "posting_date",
	sort_order: "desc",
	page: 1,
	page_size: 50,
});

export const myClaims = createResource({
	url: "hrms.api.get_expense_claims",
	makeParams: () => ({
		employee: session.employee?.name,
		limit: 50,
		search: expenseClaimFilters.search,
		status_filter: expenseClaimFilters.status_filter,
		receipt_filter: expenseClaimFilters.receipt_filter,
		sort_by: expenseClaimFilters.sort_by,
		sort_order: expenseClaimFilters.sort_order,
		page: expenseClaimFilters.page,
		page_size: expenseClaimFilters.page_size,
	}),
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

// VAT rates for the current employee's company and each expense type's default.
export const expenseTaxOptions = createResource({
	url: "hrms.api.dokosrh.get_expense_tax_options",
	auto: false,
});

// Approver + department approvers for the request dialog.
export const expenseApprovalDetails = createResource({
	url: "hrms.api.get_expense_approval_details",
	makeParams: () => ({ employee: session.employee?.name }),
});

export function fetchExpenseData(filters = {}) {
	if (!session.employee?.name) return;
	Object.assign(expenseClaimFilters, filters);
	myClaims.fetch();
	claimSummary.fetch();
	expenseApprovalDetails.fetch();
}

// Draft Expense Claim being edited: its lines, their Expenses and receipt URLs.
export const claimLines = createResource({
	url: "hrms.api.dokosrh.get_expense_claim_lines",
	makeParams: (name) => ({ name }),
	auto: false,
});

export const submitExpenseClaim = createResource({
	url: "hrms.api.dokosrh.submit_expense_claim_for_approval",
});

/*
 * FE-12 create/update, sent as multipart.
 *
 * `createResource` cannot be used here: frappe-ui's request() JSON.stringify()s
 * its params (node_modules/frappe-ui/src/utils/request.js:26), which would
 * destroy the File objects. So these two calls go through fetch directly, the
 * same way ResourceFormDialog talks to the API.
 *
 * The receipts MUST travel inside the create/update request. FE-12 holds every
 * Expense in DRAFT for the life of the draft claim and the server writes the
 * receipt with save_file() in the same transaction; uploading first through
 * /api/method/upload_file would leave an orphan File and blob behind whenever
 * the transaction failed, which is precisely what the design rules out.
 */
async function postClaim(method, params, originalExpenses) {
	const body = new FormData();
	body.append("expenses", JSON.stringify(params.expenses));

	if (params.name) body.append("name", params.name);
	if (params.expense_approver) {
		body.append("expense_approver", params.expense_approver);
	}
	if (params.cost_center) body.append("cost_center", params.cost_center);
	if (params.save_draft) body.append("save_draft", "1");

	// Use originalExpenses (with receipt_file) for multipart upload
	originalExpenses.forEach((row, idx) => {
		if (row.receipt_file) {
			body.append(`receipt_${idx}`, row.receipt_file, row.receipt_file.name);
		}
	});

	const response = await fetch(`/api/method/${method}`, {
		method: "POST",
		body,
		headers: { "X-Frappe-CSRF-Token": window.csrf_token },
		credentials: "same-origin",
	});

	const data = await response.json();
	if (!response.ok || data.exc) {
		throw new Error(claimErrorMessage(data));
	}
	return data.message;
}

// A bare `raise frappe.PermissionError` carries no message; reporting
// "Internal Server Error" for it would misread a permission problem as a crash.
// Frappe messages carry markup, which is rendered as text here.
function claimErrorMessage(data) {
	const messages = data._server_messages ? JSON.parse(data._server_messages) : [];
	const meaningful = messages.find((m) => m && m !== "Internal Server Error");
	const message = meaningful || data.message || data.exception || data.exc_type;
	return message ? message.replace(/<[^>]*>/g, "").trim() : __("Could not save");
}

// row.receipt_file is a browser File picked in the dialog and never sent as
// JSON; remove_receipt asks the server to drop the current receipt.
function serialisableLines(expenses) {
	return expenses.map(({ receipt_file, ...line }) => ({
		...line,
		remove_receipt: !!line.remove_receipt,
	}));
}

export function createClaim({ expenses, expense_approver, cost_center }) {
	return postClaim("hrms.api.dokosrh.create_expense_claim_ex", {
		expenses: serialisableLines(expenses),
		expense_approver,
		cost_center,
	}, expenses);
}

export function createDraftClaim({ expenses, expense_approver, cost_center }) {
	return postClaim("hrms.api.dokosrh.create_expense_claim_ex", {
		expenses: serialisableLines(expenses),
		expense_approver,
		cost_center,
		save_draft: true,
	}, expenses);
}

export function updateClaim({ name, expenses, expense_approver }) {
	return postClaim("hrms.api.dokosrh.update_expense_claim_ex", {
		name,
		expenses: serialisableLines(expenses),
		expense_approver,
	}, expenses);
}

export function refreshClaimLines(name) {
	return claimLines.fetch(name);
}

export { withdrawRequest } from "@/data/requests";
