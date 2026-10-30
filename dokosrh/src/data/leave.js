import { createResource } from "frappe-ui";
import dayjs from "@/utils/dayjs";
import { session } from "@/data/session";

// Balance per leave type for the current employee (resolved server-side).
export const leaveBalance = createResource({
	url: "hrms.api.leave.get_leave_balance_map",
	cache: "dokosrh-leave-balance",
	auto: true,
});

// The current employee's own leave history.
export const myLeaves = createResource({
	url: "hrms.api.leave.get_leave_applications",
	makeParams: () => ({ employee: session.employee?.name, limit: 50 }),
});

// Approver + department approvers, used to populate the request dialog.
export const leaveApprovalDetails = createResource({
	url: "hrms.api.leave.get_leave_approval_details",
	makeParams: () => ({ employee: session.employee?.name }),
});

// Leave types the employee may apply for (as of today).
export const leaveTypes = createResource({
	url: "hrms.api.leave.get_leave_types",
	makeParams: () => ({
		employee: session.employee?.name,
		date: dayjs().format("YYYY-MM-DD"),
	}),
});

export function fetchLeaveData() {
	if (!session.employee?.name) return;
	myLeaves.fetch();
	leaveApprovalDetails.fetch();
	leaveTypes.fetch();
}

// Mutations
export const applyLeave = createResource({ url: "hrms.api.leave.apply_leave" });
export { withdrawRequest } from "@/data/requests";
