import { createResource } from "frappe-ui";

// Read-only profile + recent activity for a (visible) employee. The endpoint
// authorises the caller server-side, so a forged id raises a PermissionError.
export const employeeProfile = createResource({
	url: "hrms.api.dokosrh.get_employee_profile",
});

export function fetchEmployeeProfile(employee) {
	return employeeProfile.fetch({ employee });
}
