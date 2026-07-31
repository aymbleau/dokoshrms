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
	// Phase 2 appends Recruitment / Lifecycle / Performance / Skills / Talent / Training.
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
