import { computed, reactive } from "vue";
import { createResource } from "frappe-ui";

// Current logged-in user: name, full_name, user_image and roles.
// Reuses the endpoint already built for the mobile PWA.
//
// NB: no `cache` here on purpose. frappe-ui persists cached resources to
// IndexedDB under a static, per-origin (not per-user) key and never clears it
// on logout, so a shared/previous session's identity could be served stale.
// These resources gate the whole app, so they must always reflect the live
// session — they auto-fetch on load, which is cheap.
export const userResource = createResource({
	url: "/api/method/hrms.api.get_current_user_info",
	auto: true,
});

// Employee linked to the session user (empty object {} if none is linked).
export const employeeResource = createResource({
	url: "/api/method/hrms.api.get_current_employee_info",
	auto: true,
});

const HR_ROLES = ["HR Manager", "HR User"];

export const session = reactive({
	user: computed(() => userResource.data.message),
	employee: computed(() => employeeResource.data.message),
	roles: computed(() => userResource.data?.roles || []),
	// Anyone with an HR role — and Administrator — gets the admin/approval surfaces.
	// Mirrors the backend _sees_all_employees(), which special-cases Administrator;
	// without this an admin without an explicit HR role sees none of the HR areas.
	isHR: computed(() => {
		const data = userResource.data.message;
		if (!data) return false;
		if (data.name === "Administrator") return true;
		return (data.roles || []).some((r) => HR_ROLES.includes(r));
	}),
});

export function hasRole(role) {
	return (userResource.data?.roles || []).includes(role);
}

// Ends the Frappe session, then sends the user to the login page.
const logoutResource = createResource({
	url: "logout",
	onSuccess: () => {
		window.location.href = "/login";
	},
});

export function logout() {
	logoutResource.submit();
}
