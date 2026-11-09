import { computed, reactive } from "vue";
import { createResource } from "frappe-ui";
import { isAuthError } from "@/utils/errors";

// Sends the browser to the Frappe login, coming back to `target` afterwards.
// `target` is a full browser path, i.e. already prefixed with /dokosrh.
//
// Guarded: a dead session fails every in-flight resource at once (user, employee
// and the page's own auto-fetch), and each would otherwise trigger its own
// navigation.
let redirecting = false;

export function redirectToLogin(target = window.location.pathname + window.location.search) {
	if (redirecting) return;
	redirecting = true;
	window.location.href = `/login?redirect-to=${encodeURIComponent(target)}`;
}

// `auto: true` fetches during createResource, i.e. while this module is being
// imported — before main.js installs the resourceFetcher that traps auth errors
// globally. The two resources below therefore run on frappe-ui's bare `request`
// (which is also why their `.data` is the raw `{ message: … }` envelope, unlike
// every other resource in the app) and must catch a dead session themselves.
const onError = (error) => {
	if (isAuthError(error)) redirectToLogin();
};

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
	onError,
});

// Employee linked to the session user (empty object {} if none is linked).
export const employeeResource = createResource({
	url: "/api/method/hrms.api.get_current_employee_info",
	auto: true,
	onError,
});

// Optional chaining throughout: when a fetch fails (dead session) `data` stays null,
// and a bare `.data.message` throws while rendering — blanking the page instead of
// letting the redirect or an error state show.
export const session = reactive({
	user: computed(() => userResource.data?.message),
	employee: computed(() => employeeResource.data?.message),
	employeeLoading: computed(() => employeeResource.loading),
	roles: computed(() => userResource.data?.message?.roles || []),
	// Anyone with an HR role — and Administrator — gets the admin/approval surfaces.
	// Mirrors the backend _sees_all_employees(), which special-cases Administrator;
	// without this an admin without an explicit HR role sees none of the HR areas.
	// HR roles are provided by the backend via get_current_user_info().hr_roles.
	isHR: computed(() => {
		const data = userResource.data?.message;
		if (!data) return false;
		if (data.name === "Administrator") return true;
		const hrRoles = data.hr_roles || ["HR Manager", "HR User"];
		return (data.roles || []).some((r) => hrRoles.includes(r));
	}),

	// Explicit Manager role is the SOLE authorization for Manager features.
	// Hierarchy (reports_to, subordinates) is NEVER used for authorization.
	// See security_utils.py module docstring for the architectural decision (Option A).
	isManager: computed(() => {
		const data = userResource.data?.message;
		if (!data) return false;
		if (data.name === "Administrator") return true;
		return (data.roles || []).includes("Manager");
	}),
});

export function hasRole(role) {
	return session.roles.includes(role);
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
