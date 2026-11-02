import { createResource } from "frappe-ui";

// One payload for the home screen (leave balances, today's shift, recent
// leaves/expenses, pending-approvals count). Assembled server-side.
export const dashboard = createResource({
	url: "hrms.api.dashboard.get_dashboard",
	cache: "dokosrh-dashboard",
	auto: true,
});
