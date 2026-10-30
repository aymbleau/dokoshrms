import { createResource } from "frappe-ui";

// Employees visible to the current user. Scoped server-side: a manager sees
// themselves plus the people they manage (their reports_to subtree); HR/Admin
// see everyone.
export const allEmployees = createResource({
	url: "hrms.api.employees.get_employees",
	cache: "dokosrh-employees",
	auto: true,
});

// Org-chart roots (called with no parent): HR/Admin get the org tops, a manager
// gets just themselves. Each node's direct reports are lazy-loaded via
// makeOrgChildren().
export const orgRoots = createResource({
	url: "hrms.api.employees.get_org_children",
	cache: "dokosrh-org-roots",
});

// A fresh resource for lazily loading one node's direct reports on expand.
export function makeOrgChildren() {
	return createResource({ url: "hrms.api.employees.get_org_children" });
}

// Reassign an employee's manager (reports_to) — used by the org-chart
// drag-and-drop. HR/Admin only; access control is enforced server-side.
export const setReportsTo = createResource({ url: "hrms.api.employees.set_reports_to" });
