import { createResource } from "frappe-ui";

// Roles of the User linked to an Employee, for the Roles section of the
// Employee file. HR Managers (non-privileged roles) and Administrators only —
// access control is enforced server-side; this layer only calls the endpoints.
export function makeEmployeeUserRoles() {
	return createResource({ url: "hrms.api.user_roles.get_employee_user_roles" });
}

export const setEmployeeUserRoles = createResource({
	url: "hrms.api.user_roles.set_employee_user_roles",
});
