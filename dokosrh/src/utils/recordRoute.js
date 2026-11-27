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
//   - Employee            -> uses a bespoke page rendered by RecordPage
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
	"Employee Checkin Correction Request",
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
	"Employee Vault Document",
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
	// HR tasks
	"Task",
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

// Doctypes with a dedicated page of their own rather than the generic one.
const DETAIL_ROUTES = {
	// Keep richer recruitment workflows on one detail route from every link.
	"Job Applicant": (name) => ({ name: "ApplicantDetail", params: { name } }),
	"Employee Onboarding": (name) => ({ name: "OnboardingDetail", params: { name } }),
	// Employee now uses the BESPOKE_PAGE in RecordPage.vue (/r/employee/:name).
	// The old /directory URL redirects there for backwards compatibility.
	// Employee: handled by hasRecordPage below via RECORD_DOCTYPES.
	// Training Program is NOT in RECORD_DOCTYPES: it has no generic record page.
	// It routes to the employee-facing catalogue page instead, so every Link
	// field pointing at a programme (plan items, requests, events) navigates.
	"Training Program": (name) => ({ name: "TrainingProgramDetail", params: { name } }),
};

export function recordRoute(doctype, name) {
	const bespoke = DETAIL_ROUTES[doctype];
	return bespoke ? bespoke(name) : { name: "Record", params: { slug: slugOf(doctype), name } };
}

/** True when this doctype can be opened at all — bespoke page or generic. */
export function hasDetailPage(doctype) {
	return !!doctype && (Object.hasOwn(DETAIL_ROUTES, doctype) || hasRecordPage(doctype));
}

/** Where to send the user for one document, whichever kind of page it has. */
export function detailRoute(doctype, name) {
	return recordRoute(doctype, name);
}
