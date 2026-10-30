import { createResource } from "frappe-ui";

// Shared request-lifecycle mutations used across Leave, Expense, Shift,
// Attendance and the Approvals inbox.
export const withdrawRequest = createResource({ url: "hrms.api.approvals.withdraw_request" });
export const approveRequest = createResource({ url: "hrms.api.approvals.approve_request" });
export const rejectRequest = createResource({ url: "hrms.api.approvals.reject_request" });
