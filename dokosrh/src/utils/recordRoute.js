// Which doctypes have a dedicated record page, and how to route to one.
//
 // The rule across /dokosrh is: creation happens in a dialog, navigation goes to a
 // page. This list is what flips a list row (and a Link field value) from "open the
 // edit dialog" to "go to /r/<slug>/<name>". Growing it is how a phase ships more
 // record pages — ResourceListTab reads it, so no per-tab config change is needed.
 //
 // The URL carries a SLUG, not the raw doctype: "/r/Leave Application/HR-LAP-0001"
 // percent-encodes to something chat clients mangle, and the slug is stable anyway.
 //
 // Deliberately absent:
 //   - Employee            -> has its own richer page at /directory/:employee
 //   - config masters      -> edited inline in the area Setup gear, never a page
 //   - Payroll doctypes    -> out of scope for /dokosrh (not used in France)

export const RECORD_DOCTYPES = [
	// People
	"Employee",
	// Leaves
	"Leave Application",
	"Leave Allocation",
	"Leave Policy Assignment",
	"Compensatory Leave Request",
	"Leave Encashment",
	"Holiday List",
	// Shift & Attendance
	"Attendance",
	"Attendance Request",
	"Employee Checkin",
	"Shift Assignment",
	"Shift Request",
	"Timesheet",
	"Overtime Slip",
	// Expenses
	"Expense Claim",
	"Employee Advance",
	"Travel Request",
	"Vehicle Log",
	// People
	"Department",
	"Designation",
	"Employee Document",
	"Employment Contract",
	// Recruitment
	"Job Requisition",
	"Job Opening",
	"Job Applicant",
	"Interview",
	"Interview Feedback",
	"Job Offer",
	"Employee Referral",
	"Staffing Plan",
	"Appointment Letter",
	// Lifecycle
	"Employee Onboarding",
	"Employee Transfer",
	"Employee Promotion",
	"Employee Separation",
	"Exit Interview",
	"Employee Grievance",
	// Performance
	"Appraisal",
	"Goal",
	"Employee Performance Feedback",
	"Feedback Campaign",
	// Skills
	"Job Profile",
	"Employee Skill Map",
	// Talent
	"Succession Plan",
	"Talent Review",
	"Talent Pool",
	// Training
	"Training Request",
	"Training Plan",
	"Training Event",
	"Training Result",
	"Training Feedback",
];

const slugOf = (doctype) => doctype.toLowerCase().split(" ").join("-");

const BY_SLUG = Object.fromEntries(RECORD_DOCTYPES.map((dt) => [slugOf(dt), dt]));

export function doctypeFromSlug(slug) {
	return BY_SLUG[slug] || null;
}

export function hasRecordPage(doctype) {
	return !!doctype && Object.hasOwn(BY_SLUG, slugOf(doctype));
}

export function recordRoute(doctype, name) {
	return { name: "Record", params: { slug: slugOf(doctype), name } };
}

// Doctypes with a dedicated page of their own rather than the generic one.
// Employee is the whole reason this exists: it is the single most-linked field in
// HR, so every `employee` Link on every record page should reach the Employee
// file. Routing it through the generic page instead would be a worse screen and a
// second URL for the same thing.
const DETAIL_ROUTES = {
	// Employee now uses the BESPOKE_PAGE in RecordPage.vue (/r/employee/:name).
	// Keep the old /directory route for backwards compatibility.
	// Employee: handled by hasRecordPage below via RECORD_DOCTYPES.
	// Training Program is NOT in RECORD_DOCTYPES: it has no generic record page.
	// It routes to the employee-facing catalogue page instead, so every Link
	// field pointing at a programme (plan items, requests, events) navigates.
	"Training Program": (name) => ({ name: "TrainingProgramDetail", params: { name } }),
};

/** True when this doctype can be opened at all — bespoke page or generic. */
export function hasDetailPage(doctype) {
	return !!doctype && (Object.hasOwn(DETAIL_ROUTES, doctype) || hasRecordPage(doctype));
}

/** Where to send the user for one document, whichever kind of page it has. */
export function detailRoute(doctype, name) {
	const bespoke = DETAIL_ROUTES[doctype];
	return bespoke ? bespoke(name) : recordRoute(doctype, name);
}

/**
 * Explicit list of DocTypes that are HR-only (restricted to HR User / HR Manager / Administrator).
 *
 * This list is MAINTAINED EXPLICITLY to avoid regressions when new DocTypes are added to
 * RECORD_DOCTYPES. A DocType is HR-only if it has no legitimate Employee self-service
 * access path (no dedicated route, no link from Employee-facing pages, no activity feed entry).
 *
 * DO NOT infer HR-only status from absence in a self-service list — use this explicit set.
 */
const HR_ONLY_DOCTYPES = new Set([
	// Recruitment
	"Job Requisition",
	"Job Opening",
	"Job Applicant",
	"Interview",
	"Interview Feedback",
	"Job Offer",
	"Employee Referral",
	"Staffing Plan",
	"Appointment Letter",
	// Lifecycle (HR/admin only)
	"Employee Grievance",
	// Performance
	"Appraisal",
	"Goal",
	"Employee Performance Feedback",
	"Feedback Campaign",
	// Skills
	"Job Profile",
	// Talent
	"Succession Plan",
	"Talent Pool",
	// Leaves (configuration)
	"Holiday List",
	"Leave Policy Assignment",
	// Shift & Attendance (admin)
	"Shift Assignment",
	"Vehicle Log",
	// People (configuration)
	// Note: Department, Designation, Employment Contract are accessible to Employee
	// via their own Employee record (EmployeeDetail/EmployeeActivitySidebar).
]);

/**
 * Returns true if the doctype is HR-only (explicitly listed in HR_ONLY_DOCTYPES).
 * These doctypes should be protected by the HR guard on the generic RecordPage.
 */
export function isHROnlyDoctype(doctype) {
	if (!doctype) return false;
	if (!hasRecordPage(doctype)) return false;
	return HR_ONLY_DOCTYPES.has(doctype);
}

/**
 * DocTypes that are accessible to Employees via self-service routes.
 * Kept for reference and backwards compatibility.
 * The authoritative HR-only list is HR_ONLY_DOCTYPES.
 */
const SELF_SERVICE_DOCTYPES = new Set([
	// Leaves (self-service: /leave)
	"Leave Application",
	"Leave Allocation",
	"Compensatory Leave Request",
	"Leave Encashment",
	// Attendance (self-service: /attendance)
	"Attendance",
	"Attendance Request",
	"Employee Checkin",
	"Shift Request",
	"Timesheet",
	"Overtime Slip",
	// Expenses (self-service: /expenses)
	"Expense Claim",
	"Employee Advance",
	"Travel Request",
	// Documents (self-service: /documents)
	"Employee Document",
	// Training (self-service: /my-training)
	"Training Request",
	"Training Plan",
	"Training Event",
	"Training Result",
	"Training Feedback",
	// Employee (self-service: /directory/:employee)
	"Employee",
	"Employee Skill Map",
]);