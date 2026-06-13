import { createResource } from "frappe-ui";

// Shared request-lifecycle mutations used across Leave, Expense, Shift,
// Attendance and the Approvals inbox.
export const withdrawRequest = createResource({ url: "hrms.api.dokosrh.withdraw_request" });
export const approveRequest = createResource({ url: "hrms.api.dokosrh.approve_request" });
export const rejectRequest = createResource({ url: "hrms.api.dokosrh.reject_request" });
