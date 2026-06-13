import { computed, reactive } from "vue";
import { createResource } from "frappe-ui";

// Current logged-in user: name, full_name, user_image and roles.
// Reuses the endpoint already built for the mobile PWA.
export const userResource = createResource({
	url: "hrms.api.get_current_user_info",
	cache: "dokosrh-user",
	auto: true,
});

// Employee linked to the session user (may be empty if none is linked).
export const employeeResource = createResource({
	url: "hrms.api.get_current_employee_info",
	cache: "dokosrh-employee",
	auto: true,
});

const HR_ROLES = ["HR Manager", "HR User"];

export const session = reactive({
	user: computed(() => userResource.data),
	employee: computed(() => employeeResource.data),
	roles: computed(() => userResource.data?.roles || []),
	// Anyone with an HR role gets the admin/approval surfaces.
	isHR: computed(() => (userResource.data?.roles || []).some((r) => HR_ROLES.includes(r))),
});

export function hasRole(role) {
	return (userResource.data?.roles || []).includes(role);
}
