// Curated presentation for record pages. A doctype absent from this map still
// gets a real page — RecordPage renders the server's sections, in meta order,
// with no figure row and no related panels. An entry here adds the things meta
// alone cannot know: which numbers matter, and what OTHER doctypes give this
// record its context.
//
// Entry shape (every key optional):
//   hero      { title, subtitle: [fieldname], status: fieldname }
//   figures   [{ key, label, from: "field" | "server", type }]
//               "field"  reads the value out of the loaded document
//               "server" reads it from get_record_figures (aggregations only)
//   sections  { order: [key], hide: [key], rename: { key: label }, collapsed: [key] }
//               keys are Section Break fieldnames; "_main" is the pre-break group
//   related   [{ key, label, doctype, link, fields, columns, statusField,
//                orderBy, limit, filters }]
//               `link` = the fieldname ON THE RELATED DOCTYPE pointing back here.
//               `filters(record)` is the escape hatch for panels that are not a
//               simple back-link; it replaces `link` when given.
//
// Every `link` below was checked against the doctype's JSON. A typo yields a
// silently empty panel, so verify when adding entries.

export const recordViews = {
	"Leave Application": {
		hero: { subtitle: ["employee_name", "leave_type"], status: "status" },
		figures: [
			{ key: "total_leave_days", label: __("Days"), from: "field", type: "number" },
			{ key: "leave_balance", label: __("Balance before"), from: "field", type: "number" },
			{
				key: "taken_this_year",
				label: __("Taken this year"),
				from: "server",
				type: "number",
			},
			{ key: "others_away", label: __("Others away"), from: "server" },
		],
		sections: { rename: { _main: __("Request") }, collapsed: ["sb_other_details"] },
		related: [
			{
				key: "allocations",
				label: __("Allocations for this leave type"),
				doctype: "Leave Allocation",
				filters: (rec) => ({
					employee: rec.employee,
					leave_type: rec.leave_type,
					docstatus: 1,
				}),
				fields: ["name", "from_date", "to_date", "total_leaves_allocated"],
				columns: [
					{ key: "from_date", label: __("From"), type: "date" },
					{ key: "to_date", label: __("To"), type: "date" },
					{ key: "total_leaves_allocated", label: __("Allocated"), type: "number" },
				],
				orderBy: "from_date desc",
				limit: 5,
			},
			{
				key: "same_period",
				label: __("Others away in this period"),
				doctype: "Leave Application",
				filters: (rec) => [
					["status", "=", "Approved"],
					["from_date", "<=", rec.to_date],
					["to_date", ">=", rec.from_date],
					["name", "!=", rec.name],
				],
				fields: ["name", "employee_name", "leave_type", "from_date", "to_date"],
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "leave_type", label: __("Type") },
					{ key: "from_date", label: __("From"), type: "date" },
					{ key: "to_date", label: __("To"), type: "date" },
				],
				limit: 8,
			},
		],
	},

	"Leave Allocation": {
		hero: { subtitle: ["employee_name", "leave_type"] },
		figures: [
			{
				key: "total_leaves_allocated",
				label: __("Allocated"),
				from: "field",
				type: "number",
			},
			{ key: "new_leaves_allocated", label: __("New"), from: "field", type: "number" },
			{
				key: "carry_forwarded_leaves_count",
				label: __("Carried over"),
				from: "field",
				type: "number",
			},
			{ key: "unused_leaves", label: __("Unused"), from: "field", type: "number" },
		],
		sections: { rename: { _main: __("Allocation") } },
		related: [
			{
				key: "consumption",
				label: __("Leave taken against this type"),
				doctype: "Leave Application",
				filters: (rec) => ({ employee: rec.employee, leave_type: rec.leave_type }),
				fields: ["name", "from_date", "to_date", "total_leave_days", "status"],
				columns: [
					{ key: "from_date", label: __("From"), type: "date" },
					{ key: "to_date", label: __("To"), type: "date" },
					{ key: "total_leave_days", label: __("Days"), type: "number" },
					{ key: "status", label: __("Status") },
				],
				statusField: "status",
				orderBy: "from_date desc",
				limit: 10,
			},
		],
	},

	"Expense Claim": {
		hero: { subtitle: ["employee_name", "department"], status: "approval_status" },
		figures: [
			{ key: "total_claimed_amount", label: __("Claimed"), from: "field", type: "currency" },
			{
				key: "total_sanctioned_amount",
				label: __("Sanctioned"),
				from: "field",
				type: "currency",
			},
			{
				key: "total_amount_reimbursed",
				label: __("Reimbursed"),
				from: "field",
				type: "currency",
			},
			{
				key: "claimed_this_year",
				label: __("Claimed this year"),
				from: "server",
				type: "currency",
			},
		],
		sections: { rename: { _main: __("Claim") } },
		related: [
			{
				key: "advances",
				label: __("Advances held by this employee"),
				doctype: "Employee Advance",
				filters: (rec) => ({ employee: rec.employee, docstatus: 1 }),
				fields: ["name", "posting_date", "purpose", "advance_amount", "status"],
				columns: [
					{ key: "posting_date", label: __("Date"), type: "date" },
					{ key: "purpose", label: __("Purpose") },
					{ key: "advance_amount", label: __("Amount"), type: "currency" },
					{ key: "status", label: __("Status") },
				],
				statusField: "status",
				orderBy: "posting_date desc",
				limit: 5,
			},
			{
				key: "other_claims",
				label: __("Other claims by this employee"),
				doctype: "Expense Claim",
				filters: (rec) => [
					["employee", "=", rec.employee],
					["name", "!=", rec.name],
				],
				fields: ["name", "posting_date", "total_claimed_amount", "approval_status"],
				columns: [
					{ key: "posting_date", label: __("Date"), type: "date" },
					{ key: "total_claimed_amount", label: __("Claimed"), type: "currency" },
					{ key: "approval_status", label: __("Status") },
				],
				statusField: "approval_status",
				orderBy: "posting_date desc",
				limit: 8,
			},
		],
	},

	"Employee Advance": {
		hero: { subtitle: ["employee_name", "purpose"], status: "status" },
		figures: [
			{ key: "advance_amount", label: __("Advance"), from: "field", type: "currency" },
			{ key: "paid_amount", label: __("Paid"), from: "field", type: "currency" },
			{ key: "claimed_amount", label: __("Claimed"), from: "field", type: "currency" },
			{ key: "return_amount", label: __("Returned"), from: "field", type: "currency" },
		],
		sections: { rename: { _main: __("Advance") } },
		related: [
			{
				key: "claims",
				label: __("Claims settled against advances"),
				doctype: "Expense Claim",
				filters: (rec) => ({ employee: rec.employee, docstatus: 1 }),
				fields: ["name", "posting_date", "total_claimed_amount", "approval_status"],
				columns: [
					{ key: "posting_date", label: __("Date"), type: "date" },
					{ key: "total_claimed_amount", label: __("Claimed"), type: "currency" },
					{ key: "approval_status", label: __("Status") },
				],
				statusField: "approval_status",
				orderBy: "posting_date desc",
				limit: 8,
			},
		],
	},

	Attendance: {
		hero: { subtitle: ["employee_name", "department"], status: "status" },
		figures: [
			{ key: "attendance_date", label: __("Date"), from: "field", type: "date" },
			{ key: "working_hours", label: __("Hours"), from: "field", type: "number" },
			{ key: "shift", label: __("Shift"), from: "field" },
			{ key: "late_entry", label: __("Late entry"), from: "field", type: "check" },
		],
		sections: { rename: { _main: __("Attendance") } },
		related: [
			{
				key: "checkins",
				label: __("Check-ins on this day"),
				doctype: "Employee Checkin",
				filters: (rec) => ({ attendance: rec.name }),
				fields: ["name", "log_type", "time", "shift"],
				columns: [
					{ key: "log_type", label: __("Type") },
					{ key: "time", label: __("Time"), type: "datetime" },
					{ key: "shift", label: __("Shift") },
				],
				orderBy: "time asc",
				limit: 20,
			},
		],
	},

	"Attendance Request": {
		hero: { subtitle: ["employee_name", "reason"] },
		figures: [
			{ key: "from_date", label: __("From"), from: "field", type: "date" },
			{ key: "to_date", label: __("To"), from: "field", type: "date" },
			{ key: "half_day", label: __("Half day"), from: "field", type: "check" },
			{ key: "shift", label: __("Shift"), from: "field" },
		],
		sections: { rename: { _main: __("Request") } },
		related: [
			{
				key: "attendance",
				label: __("Attendance created"),
				doctype: "Attendance",
				filters: (rec) => ({ attendance_request: rec.name }),
				fields: ["name", "attendance_date", "status", "shift"],
				columns: [
					{ key: "attendance_date", label: __("Date"), type: "date" },
					{ key: "shift", label: __("Shift") },
					{ key: "status", label: __("Status") },
				],
				statusField: "status",
				orderBy: "attendance_date asc",
				limit: 31,
			},
		],
	},

	"Shift Assignment": {
		hero: { subtitle: ["employee_name", "shift_type"], status: "status" },
		figures: [
			{ key: "start_date", label: __("From"), from: "field", type: "date" },
			{ key: "end_date", label: __("To"), from: "field", type: "date" },
			{ key: "shift_type", label: __("Shift"), from: "field" },
			{ key: "shift_location", label: __("Location"), from: "field" },
		],
		sections: { rename: { _main: __("Assignment") } },
		related: [
			{
				key: "attendance",
				label: __("Attendance on this shift"),
				doctype: "Attendance",
				filters: (rec) => ({ employee: rec.employee, shift: rec.shift_type }),
				fields: ["name", "attendance_date", "status", "working_hours"],
				columns: [
					{ key: "attendance_date", label: __("Date"), type: "date" },
					{ key: "working_hours", label: __("Hours"), type: "number" },
					{ key: "status", label: __("Status") },
				],
				statusField: "status",
				orderBy: "attendance_date desc",
				limit: 10,
			},
		],
	},

	"Employee Document": {
		hero: { subtitle: ["employee_name", "document_type"] },
		figures: [
			{ key: "side", label: __("Side"), from: "field" },
			{ key: "valid_from", label: __("Valid from"), from: "field", type: "date" },
			{ key: "valid_until", label: __("Valid until"), from: "field", type: "date" },
			{ key: "is_confidential", label: __("Confidential"), from: "field", type: "check" },
		],
		sections: { rename: { _main: __("Document") } },
		related: [
			{
				key: "same_employee",
				label: __("Other documents for this employee"),
				doctype: "Employee Document",
				filters: (rec) => [
					["employee", "=", rec.employee],
					["name", "!=", rec.name],
				],
				fields: ["name", "document_type", "side", "valid_until"],
				columns: [
					{ key: "document_type", label: __("Document") },
					{ key: "side", label: __("Side") },
					{ key: "valid_until", label: __("Valid until"), type: "date" },
				],
				orderBy: "creation desc",
				limit: 10,
			},
		],
	},
};

export function recordView(doctype) {
	return recordViews[doctype] || {};
}
