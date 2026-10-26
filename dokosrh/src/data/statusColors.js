// Single source of truth for what a status LOOKS like across /dokosrh.
//
// This used to live in five places that disagreed: "On Leave" was orange in the
// badge and blue in the attendance calendar, and whole vocabularies (Job
// Applicant's Shortlisted/Hold, Attendance's Half Day/Work From Home, Expense
// Claim's Unpaid/Partly Paid) fell through to a silent gray.
//
// Status colour is semantic and global: it means the same thing in every area and
// is NEVER tinted by the area hue (see palette.js). Colour is also never the only
// carrier of meaning — every consumer pairs it with the status text, an icon or a
// border style.

// Semantic buckets. `theme` feeds dokos-ui BBadge; `dot` is the solid swatch the
// calendars paint a day with; `soft` is the pastel fill for larger surfaces.
const BUCKETS = {
	positive: { theme: "green", dot: "bg-green-500", soft: "bg-[var(--surface-white)] text-green-700" },
	pending: { theme: "orange", dot: "bg-amber-400", soft: "bg-[var(--surface-white)] text-amber-700" },
	negative: { theme: "red", dot: "bg-red-400", soft: "bg-[var(--surface-white)] text-red-700" },
	info: { theme: "blue", dot: "bg-blue-400", soft: "bg-[var(--surface-white)] text-blue-700" },
	neutral: {
		theme: "gray",
		dot: "bg-surface-gray-5",
		soft: "bg-[var(--surface-white)] text-ink-gray-6",
	},
};

const BUCKET_OF_STATUS = {
	// Settled favourably
	Approved: "positive",
	Accepted: "positive",
	Submitted: "positive",
	Active: "positive",
	Present: "positive",
	"Work From Home": "positive",
	Paid: "positive",
	Completed: "positive",
	Resolved: "positive",
	// Awaiting a decision or in flight
	Open: "pending",
	Draft: "pending",
	"Pending Approval": "pending",
	Pending: "pending",
	Applied: "pending",
	Replied: "pending",
	Shortlisted: "pending",
	Hold: "pending",
	"In Process": "pending",
	"In Progress": "pending",
	Scheduled: "pending",
	Planned: "pending",
	"Awaiting Response": "pending",
	"Half Day": "pending",
	Unpaid: "pending",
	"Partly Paid": "pending",
	// @dokos: Expense Claim / Employee Advance say "Partially Paid"; ERPNext invoices
	// say "Partly Paid". Both spellings must map, or the badge falls back to gray.
	"Partially Paid": "pending",
	// Settled unfavourably
	Rejected: "negative",
	Cancelled: "negative",
	Absent: "negative",
	Invalid: "negative",
	Expired: "negative",
	// Settled favourably — review/evaluation context
	Cleared: "positive",
	// Under review — in flight, awaiting outcome
	"Under Review": "info",
	// Neither good nor bad — a state, not an outcome
	"On Leave": "info",
	Holiday: "neutral",
	Inactive: "neutral",
	Closed: "neutral",
	Left: "neutral",
	Suspended: "neutral",
};

// Statuses whose meaning depends on the doctype they belong to. Checked first.
const BUCKET_BY_DOCTYPE = {
	// A closed opening is a job done, not a dead end.
	"Job Opening": { Closed: "positive" },
	// An employee separation reaching "Completed" is neutral housekeeping.
	"Employee Separation": { Completed: "neutral" },
	// Expense Claim carries its accounting cascade in `status`: a Submitted
	// claim is still awaiting validation (pending, not positive), and the
	// post-approval states read as payment progress.
	"Expense Claim": {
		Draft: "pending",
		Submitted: "pending",
		Approved: "positive",
		Unpaid: "pending",
		"Partially Paid": "pending",
		Paid: "positive",
		Rejected: "negative",
		Cancelled: "negative",
	},
};

function bucketFor(status, doctype) {
	if (!status) return BUCKETS.neutral;
	const override = doctype && BUCKET_BY_DOCTYPE[doctype]?.[status];
	return BUCKETS[override || BUCKET_OF_STATUS[status]] || BUCKETS.neutral;
}

/** dokos-ui BBadge theme for a status. */
export function statusTheme(status, doctype) {
	return bucketFor(status, doctype).theme;
}

/** Solid swatch class, for calendar day markers. */
export function statusDot(status, doctype) {
	return bucketFor(status, doctype).dot;
}

/** Pastel fill + ink, for larger status-coloured surfaces. */
export function statusSoft(status, doctype) {
	return bucketFor(status, doctype).soft;
}
