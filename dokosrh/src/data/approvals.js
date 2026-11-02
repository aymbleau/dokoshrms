import { createResource } from "frappe-ui";

// Unified list of everything the current user may decide (Leave, Expense,
// Shift, Attendance) PLUS the decided history they were the designated
// approver of — the whole "Mes validations" dataset. The scoping (designated
// approver, own requests excluded, Frappe permissions) is applied server-side
// by get_approvals_inbox; nothing here can widen it.
//
// Separate cache key from the old pending-only resource: frappe-ui persists
// caches per-origin and never clears them, so the same key would keep serving
// the pre-history payload.
export const approvalsInbox = createResource({
	url: "hrms.api.approvals.get_approvals_inbox",
	params: { include_history: true },
	cache: "dokosrh-approvals-history",
	auto: true,
});

export { approveRequest, rejectRequest } from "@/data/requests";
