// Helpers for reading the error objects frappe-ui rejects with.
//
// frappeRequest's transformResponse builds them: `exc_type` comes from Frappe's
// JSON body, `response` is the raw fetch Response, `messages` is the flattened
// _server_messages.

// frappe-ui sets `error.status` from `await response.text()` — a string, which has
// no `.status` — so it is always undefined. Read the status off the Response instead.
export function errorStatus(error) {
	return error?.response?.status ?? null;
}

// Session is gone: the request never reached the endpoint. Frappe answers 401 for
// all of these (see frappe/exceptions.py).
const AUTH_EXC_TYPES = [
	"AuthenticationError",
	"SessionExpired",
	"CSRFTokenError",
	"InvalidAuthorizationToken",
];

export function isAuthError(error) {
	return errorStatus(error) === 401 || AUTH_EXC_TYPES.includes(error?.exc_type);
}

export function isPermissionError(error) {
	return errorStatus(error) === 403 || error?.exc_type === "PermissionError";
}

// frappe-ui synthesises this when the response body carries no message at all,
// which is what a bare `raise frappe.PermissionError` produces. Showing it would
// misreport a permission problem as a server crash.
const PLACEHOLDER = "Internal Server Error";

// The first real message from the server, or null so callers can pick their own
// translated default. Frappe messages carry markup (<strong>, <br>, <a>); we render
// them as text, so strip the tags rather than print them.
export function errorMessage(error) {
	const message = (error?.messages || []).find((m) => m && m !== PLACEHOLDER);
	return message ? message.replace(/<[^>]*>/g, "").trim() || null : null;
}
