import { createResource } from "frappe-ui";

// Unified list of items pending the current user's approval (Leave, Expense,
// Shift, Attendance), assembled server-side.
export const approvalsInbox = createResource({
	url: "hrms.api.dokosrh.get_approvals_inbox",
	cache: "dokosrh-approvals",
	auto: true,
});

export { approveRequest, rejectRequest } from "@/data/requests";
