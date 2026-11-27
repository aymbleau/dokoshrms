// Curated presentation for record pages. A doctype absent from this map still
// gets a real page — RecordPage renders the server's sections, in meta order,
// with no figure row and no related panels. An entry here adds the things meta
// alone cannot know: which numbers matter, and what OTHER doctypes give this
// record its context.
//
// Entry shape (every key optional):
//   hero      { title, subtitle: [fieldname], status: fieldname, hideModified: bool }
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
	Task: {
		hero: { subtitle: ["project"], status: "status" },
	},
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
		// `status` (not `approval_status`) is the primary state: it already
		// carries the accounting cascade, so an approved-but-unpaid claim
		// reads as "Unpaid" instead of looking settled.
		hero: { subtitle: ["employee_name", "department"], status: "status" },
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
				fields: ["name", "posting_date", "total_claimed_amount", "status"],
				columns: [
					{ key: "posting_date", label: __("Date"), type: "date" },
					{ key: "total_claimed_amount", label: __("Claimed"), type: "currency" },
					{ key: "status", label: __("Status") },
				],
				statusField: "status",
				orderBy: "posting_date desc",
				limit: 8,
			},
		],
	},

	"Employee Advance": {
		hero: { subtitle: ["employee_name", "purpose"], status: "status" },
		figures: [
			{
				key: "advance_amount",
				label: __("Advance", null, "Employee Advance"),
				from: "field",
				type: "currency",
			},
			{ key: "paid_amount", label: __("Paid"), from: "field", type: "currency" },
			{ key: "claimed_amount", label: __("Claimed"), from: "field", type: "currency" },
			{ key: "return_amount", label: __("Returned"), from: "field", type: "currency" },
		],
		sections: { rename: { _main: __("Advance", null, "Employee Advance") } },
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
				key: "checkins",
				label: __("Check-ins on this shift"),
				method: "hrms.api.dokosrh.get_shift_assignment_checkins",
				columns: [
					{ key: "log_type", label: __("Type") },
					{ key: "user_time", label: __("Time"), type: "user-datetime" },
				],
			},
		],
	},

	"Employee Vault Document": {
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
				doctype: "Employee Vault Document",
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

// ---------------------------------------------------------------------------
// Recruitment
// ---------------------------------------------------------------------------

recordViews["Job Opening"] = {
	hero: { subtitle: ["designation", "department"], status: "status" },
	figures: [
		{ key: "vacancies", label: __("Vacancies"), from: "field" },
		{ key: "applicants", label: __("Applicants"), from: "server" },
		{ key: "shortlisted", label: __("Shortlisted"), from: "server" },
		{ key: "days_open", label: __("Days open"), from: "server" },
	],
	sections: { rename: { _main: __("Opening") } },
	related: [
		{
			key: "applicants",
			label: __("Applicants"),
			doctype: "Job Applicant",
			link: "job_title",
			fields: ["name", "applicant_name", "status", "applicant_rating"],
			columns: [
				{ key: "applicant_name", label: __("Applicant") },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "creation desc",
			limit: 20,
		},
		{
			key: "interviews",
			label: __("Interviews"),
			doctype: "Interview",
			link: "job_opening",
			fields: ["name", "job_applicant", "interview_type", "scheduled_on", "status"],
			columns: [
				{ key: "job_applicant", label: __("Applicant") },
				{ key: "scheduled_on", label: __("Scheduled"), type: "date" },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "scheduled_on desc",
			limit: 10,
		},
	],
};

recordViews["Job Applicant"] = {
	hero: { subtitle: ["designation", "job_title"], status: "status" },
	figures: [
		{ key: "interviews", label: __("Interviews"), from: "server" },
		{ key: "average_rating", label: __("Average rating"), from: "server", type: "number" },
		{ key: "offers", label: __("Offers"), from: "server" },
		{ key: "days_in_pipeline", label: __("Days in pipeline"), from: "server" },
	],
	sections: { rename: { _main: __("Applicant") } },
	related: [
		{
			key: "interviews",
			label: __("Interviews"),
			doctype: "Interview",
			link: "job_applicant",
			fields: ["name", "interview_type", "scheduled_on", "status", "average_rating"],
			columns: [
				{ key: "interview_type", label: __("Type") },
				{ key: "scheduled_on", label: __("Scheduled"), type: "date" },
				{ key: "average_rating", label: __("Rating"), type: "number" },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "scheduled_on desc",
			limit: 10,
		},
		{
			key: "feedback",
			label: __("Interview feedback"),
			doctype: "Interview Feedback",
			link: "job_applicant",
			fields: ["name", "interviewer", "interview_type", "average_rating", "result"],
			columns: [
				{ key: "interviewer", label: __("Interviewer") },
				{ key: "average_rating", label: __("Rating"), type: "number" },
				{ key: "result", label: __("Result") },
			],
			orderBy: "creation desc",
			limit: 10,
		},
		{
			key: "offers",
			label: __("Job offers"),
			doctype: "Job Offer",
			link: "job_applicant",
			fields: ["name", "offer_date", "designation", "status"],
			columns: [
				{ key: "offer_date", label: __("Offered"), type: "date" },
				{ key: "designation", label: __("Designation") },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "offer_date desc",
			limit: 5,
		},
		{
			key: "onboarding",
			label: __("Onboarding"),
			doctype: "Employee Onboarding",
			link: "job_applicant",
			fields: ["name", "date_of_joining", "boarding_status", "employee"],
			columns: [
				{ key: "date_of_joining", label: __("Joins"), type: "date" },
				{ key: "boarding_status", label: __("Status") },
			],
			orderBy: "date_of_joining desc",
			limit: 5,
		},
	],
};

recordViews.Interview = {
	hero: { subtitle: ["job_applicant", "interview_type"], status: "status", hideModified: true },
	figures: [
		{ key: "scheduled_on", label: __("Scheduled"), from: "field", type: "date" },
		{ key: "from_time", label: __("From"), from: "field" },
		{ key: "average_rating", label: __("Rating"), from: "field", type: "number" },
		{ key: "expected_average_rating", label: __("Expected"), from: "field", type: "number" },
	],
	related: [
		{
			key: "feedback",
			label: __("Feedback"),
			doctype: "Interview Feedback",
			link: "interview",
			fields: ["name", "interviewer", "average_rating", "result"],
			columns: [
				{ key: "interviewer", label: __("Interviewer") },
				{ key: "average_rating", label: __("Rating"), type: "number" },
				{ key: "result", label: __("Result") },
			],
			orderBy: "creation desc",
			limit: 10,
		},
		{
			key: "other_rounds",
			label: __("Other rounds for this applicant"),
			doctype: "Interview",
			filters: (rec) => [
				["job_applicant", "=", rec.job_applicant],
				["name", "!=", rec.name],
			],
			fields: ["name", "interview_type", "scheduled_on", "status"],
			columns: [
				{ key: "interview_type", label: __("Type") },
				{ key: "scheduled_on", label: __("Scheduled"), type: "date" },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "scheduled_on desc",
			limit: 8,
		},
	],
};

recordViews["Job Offer"] = {
	hero: { subtitle: ["applicant_name", "designation"], status: "status" },
	figures: [
		{ key: "offer_date", label: __("Offered"), from: "field", type: "date" },
		{ key: "designation", label: __("Designation"), from: "field" },
		{ key: "company", label: __("Company"), from: "field" },
	],
	sections: { rename: { _main: __("Offer") } },
	related: [
		{
			key: "interviews",
			label: __("Interviews behind this offer"),
			doctype: "Interview",
			filters: (rec) => ({ job_applicant: rec.job_applicant }),
			fields: ["name", "interview_type", "scheduled_on", "average_rating", "status"],
			columns: [
				{ key: "interview_type", label: __("Type") },
				{ key: "average_rating", label: __("Rating"), type: "number" },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "scheduled_on desc",
			limit: 8,
		},
		{
			key: "onboarding",
			label: __("Onboarding"),
			doctype: "Employee Onboarding",
			link: "job_offer",
			fields: ["name", "date_of_joining", "boarding_status", "employee"],
			columns: [
				{ key: "date_of_joining", label: __("Joins"), type: "date" },
				{ key: "boarding_status", label: __("Status") },
			],
			orderBy: "date_of_joining desc",
			limit: 5,
		},
	],
};

// ---------------------------------------------------------------------------
// Lifecycle
// ---------------------------------------------------------------------------

recordViews["Employee Onboarding"] = {
	hero: { subtitle: ["employee_name", "designation"], status: "boarding_status" },
	figures: [
		{ key: "date_of_joining", label: __("Joins"), from: "field", type: "date" },
		{ key: "boarding_begins_on", label: __("Begins"), from: "field", type: "date" },
		{ key: "department", label: __("Department"), from: "field" },
		{ key: "employee_grade", label: __("Grade"), from: "field" },
	],
	sections: { rename: { _main: __("Onboarding") } },
	// `activities` is a child table, rendered by RecordChildTable from get_record.
	related: [
		{
			key: "documents",
			label: __("Documents on file"),
			doctype: "Employee Vault Document",
			filters: (rec) =>
				rec.employee ? { employee: rec.employee } : { employee: "__none__" },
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
};

recordViews["Employee Separation"] = {
	hero: { subtitle: ["employee_name", "designation"], status: "boarding_status" },
	figures: [
		{ key: "resignation_letter_date", label: __("Resigned"), from: "field", type: "date" },
		{ key: "boarding_begins_on", label: __("Begins"), from: "field", type: "date" },
		{ key: "department", label: __("Department"), from: "field" },
	],
	sections: { rename: { _main: __("Separation") } },
	related: [
		{
			key: "exit_interview",
			label: __("Exit interview"),
			doctype: "Exit Interview",
			filters: (rec) => ({ employee: rec.employee }),
			fields: ["name", "date", "status", "employee_status"],
			columns: [
				{ key: "date", label: __("Date"), type: "date" },
				{ key: "employee_status", label: __("Outcome") },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "date desc",
			limit: 5,
		},
		{
			key: "final_statement",
			label: __("Full & final"),
			doctype: "Full and Final Statement",
			filters: (rec) => ({ employee: rec.employee }),
			fields: ["name", "transaction_date", "status", "total_payable_amount"],
			columns: [
				{ key: "transaction_date", label: __("Date"), type: "date" },
				{ key: "total_payable_amount", label: __("Payable"), type: "currency" },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "transaction_date desc",
			limit: 5,
		},
	],
};

recordViews["Employee Grievance"] = {
	hero: { subtitle: ["subject", "grievance_type"], status: "status" },
	figures: [
		{ key: "date", label: __("Raised"), from: "field", type: "date" },
		{ key: "grievance_type", label: __("Type"), from: "field" },
		{ key: "resolution_date", label: __("Resolved"), from: "field", type: "date" },
	],
	sections: { rename: { _main: __("Grievance") } },
	related: [
		{
			key: "same_raiser",
			label: __("Other grievances from this person"),
			doctype: "Employee Grievance",
			filters: (rec) => [
				["raised_by", "=", rec.raised_by],
				["name", "!=", rec.name],
			],
			fields: ["name", "subject", "grievance_type", "date", "status"],
			columns: [
				{ key: "subject", label: __("Subject") },
				{ key: "date", label: __("Raised"), type: "date" },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "date desc",
			limit: 8,
		},
	],
};

// ---------------------------------------------------------------------------
// Performance
// ---------------------------------------------------------------------------

recordViews.Timesheet = {
	hero: { subtitle: ["employee_name", "start_date", "end_date"], status: "status" },
	figures: [
		{ key: "total_hours", label: __("Total hours"), from: "field", type: "number" },
		{ key: "start_date", label: __("Start"), from: "field", type: "date" },
		{ key: "end_date", label: __("End"), from: "field", type: "date" },
	],
	sections: { rename: { _main: __("Timesheet") } },
};

recordViews.Appraisal = {
	hero: { subtitle: ["employee_name", "appraisal_cycle"] },
	figures: [
		{ key: "final_score", label: __("Final score"), from: "field", type: "number" },
		{ key: "self_score", label: __("Self score"), from: "field", type: "number" },
		{ key: "avg_feedback_score", label: __("Feedback score"), from: "field", type: "number" },
		{ key: "feedback_received", label: __("Feedback received"), from: "server" },
	],
	sections: { rename: { _main: __("Appraisal") } },
	related: [
		{
			key: "goals",
			label: __("Goals in this cycle"),
			doctype: "Goal",
			filters: (rec) => ({ employee: rec.employee, appraisal_cycle: rec.appraisal_cycle }),
			fields: ["name", "goal_name", "progress", "status", "end_date"],
			columns: [
				{ key: "goal_name", label: __("Goal") },
				{ key: "progress", label: __("Progress"), type: "number" },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "end_date asc",
			limit: 20,
		},
		{
			key: "feedback",
			label: __("Feedback received"),
			doctype: "Employee Performance Feedback",
			link: "appraisal",
			fields: ["name", "reviewer_name", "reviewer_relationship", "total_score", "added_on"],
			columns: [
				{ key: "reviewer_name", label: __("Reviewer") },
				{ key: "reviewer_relationship", label: __("Relationship") },
				{ key: "total_score", label: __("Score"), type: "number" },
			],
			orderBy: "added_on desc",
			limit: 20,
		},
	],
};

recordViews.Goal = {
	hero: { subtitle: ["employee_name", "kra"], status: "status" },
	figures: [
		{ key: "progress", label: __("Progress"), from: "field", type: "percent" },
		{ key: "start_date", label: __("Start", null, "Start Date"), from: "field", type: "date" },
		{ key: "end_date", label: __("End"), from: "field", type: "date" },
		{ key: "appraisal_cycle", label: __("Cycle"), from: "field" },
	],
	sections: { rename: { _main: __("Goal") } },
	related: [
		{
			key: "sub_goals",
			label: __("Sub-goals"),
			doctype: "Goal",
			link: "parent_goal",
			fields: ["name", "goal_name", "progress", "status"],
			columns: [
				{ key: "goal_name", label: __("Goal") },
				{ key: "progress", label: __("Progress"), type: "number" },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "end_date asc",
			limit: 20,
		},
		{
			key: "siblings",
			label: __("Other goals in this cycle"),
			doctype: "Goal",
			filters: (rec) => [
				["employee", "=", rec.employee],
				["appraisal_cycle", "=", rec.appraisal_cycle],
				["name", "!=", rec.name],
			],
			fields: ["name", "goal_name", "progress", "status"],
			columns: [
				{ key: "goal_name", label: __("Goal") },
				{ key: "progress", label: __("Progress"), type: "number" },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "end_date asc",
			limit: 10,
		},
	],
};

recordViews["Feedback Campaign"] = {
	hero: { subtitle: ["employee_name", "appraisal_cycle"], status: "status" },
	figures: [
		{ key: "reviewers", label: __("Reviewers"), from: "server" },
		{ key: "submitted", label: __("Submitted"), from: "server" },
		{ key: "pending", label: __("Pending"), from: "server" },
		{ key: "due_date", label: __("Due"), from: "field", type: "date" },
	],
	sections: { rename: { _main: __("Campaign") } },
	// `reviewers` is a child table, rendered by RecordChildTable from get_record.
	related: [
		{
			key: "feedback",
			label: __("Feedback collected"),
			doctype: "Employee Performance Feedback",
			link: "feedback_campaign",
			fields: ["name", "reviewer_relationship", "total_score", "added_on"],
			columns: [
				// Reviewer identity is deliberately absent: a campaign may be
				// anonymous, and the server decides that — never the client.
				{ key: "reviewer_relationship", label: __("Relationship") },
				{ key: "total_score", label: __("Score"), type: "number" },
				{ key: "added_on", label: __("Added"), type: "date" },
			],
			orderBy: "added_on desc",
			limit: 20,
		},
	],
};

// ---------------------------------------------------------------------------
// Skills & talent
// ---------------------------------------------------------------------------

recordViews["Job Profile"] = {
	hero: { subtitle: ["designation", "job_family"] },
	figures: [
		{ key: "employees", label: __("People holding it"), from: "server" },
		{ key: "succession_plans", label: __("Succession plans"), from: "server" },
		{ key: "is_key_position", label: __("Key position"), from: "field", type: "check" },
		{ key: "department", label: __("Department"), from: "field" },
	],
	sections: { rename: { _main: __("Profile") } },
	// `required_skills` is a child table, rendered by RecordChildTable.
	related: [
		{
			key: "holders",
			label: __("Employees with this profile"),
			doctype: "Employee",
			filters: (rec) => ({ job_profile: rec.name, status: "Active" }),
			fields: ["name", "employee_name", "department", "designation"],
			columns: [
				{ key: "employee_name", label: __("Employee") },
				{ key: "department", label: __("Department") },
			],
			orderBy: "employee_name asc",
			limit: 20,
		},
		{
			key: "succession",
			label: __("Succession plans"),
			doctype: "Succession Plan",
			link: "job_profile",
			fields: ["name", "incumbent_name", "status", "risk_of_loss", "impact_of_loss"],
			columns: [
				{ key: "incumbent_name", label: __("Incumbent") },
				{ key: "risk_of_loss", label: __("Risk") },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "creation desc",
			limit: 10,
		},
	],
};

recordViews["Employee Skill Map"] = {
	hero: { subtitle: ["employee_name", "designation"] },
	sections: { rename: { _main: __("Skill map") } },
	// `employee_skills` / `trainings` are child tables, rendered by RecordChildTable.
	related: [
		{
			key: "training_requests",
			label: __("Training needs raised"),
			doctype: "Training Request",
			filters: (rec) => ({ employee: rec.employee }),
			fields: ["name", "linked_skill", "training_program", "priority", "status"],
			columns: [
				{ key: "linked_skill", label: __("Skill") },
				{ key: "training_program", label: __("Programme") },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "request_date desc",
			limit: 10,
		},
		{
			key: "talent_reviews",
			label: __("Talent reviews"),
			doctype: "Talent Review",
			filters: (rec) => ({ employee: rec.employee }),
			fields: ["name", "review_cycle", "review_date", "nine_box_cell", "is_high_potential"],
			columns: [
				{ key: "review_cycle", label: __("Cycle") },
				{ key: "nine_box_cell", label: __("Nine-box") },
				{ key: "review_date", label: __("Date"), type: "date" },
			],
			orderBy: "review_date desc",
			limit: 5,
		},
	],
};

recordViews["Succession Plan"] = {
	hero: { subtitle: ["job_profile", "incumbent_name"], status: "status" },
	figures: [
		{ key: "risk_of_loss", label: __("Risk of loss"), from: "field" },
		{ key: "impact_of_loss", label: __("Impact of loss"), from: "field" },
		{ key: "review_date", label: __("Review"), from: "field", type: "date" },
		{ key: "department", label: __("Department"), from: "field" },
	],
	sections: { rename: { _main: __("Plan") } },
	// `candidates` is a child table, rendered by RecordChildTable.
	related: [
		{
			key: "incumbent_reviews",
			label: __("Incumbent's talent reviews"),
			doctype: "Talent Review",
			filters: (rec) =>
				rec.incumbent ? { employee: rec.incumbent } : { employee: "__none__" },
			fields: ["name", "review_cycle", "review_date", "nine_box_cell", "is_high_potential"],
			columns: [
				{ key: "review_cycle", label: __("Cycle") },
				{ key: "nine_box_cell", label: __("Nine-box") },
				{ key: "review_date", label: __("Date"), type: "date" },
			],
			orderBy: "review_date desc",
			limit: 5,
		},
		{
			key: "same_profile",
			label: __("Other plans for this job profile"),
			doctype: "Succession Plan",
			filters: (rec) => [
				["job_profile", "=", rec.job_profile],
				["name", "!=", rec.name],
			],
			fields: ["name", "incumbent_name", "status", "risk_of_loss"],
			columns: [
				{ key: "incumbent_name", label: __("Incumbent") },
				{ key: "risk_of_loss", label: __("Risk") },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "creation desc",
			limit: 8,
		},
	],
};

recordViews["Talent Review"] = {
	hero: { subtitle: ["employee_name", "review_cycle"] },
	figures: [
		{ key: "nine_box_cell", label: __("Nine-box"), from: "field" },
		{ key: "performance_rating", label: __("Performance"), from: "field" },
		{ key: "potential_rating", label: __("Potential"), from: "field" },
		{ key: "is_high_potential", label: __("High potential"), from: "field", type: "check" },
	],
	sections: { rename: { _main: __("Review") } },
	related: [
		{
			key: "history",
			label: __("This employee's other reviews"),
			doctype: "Talent Review",
			filters: (rec) => [
				["employee", "=", rec.employee],
				["name", "!=", rec.name],
			],
			fields: ["name", "review_cycle", "review_date", "nine_box_cell"],
			columns: [
				{ key: "review_cycle", label: __("Cycle") },
				{ key: "nine_box_cell", label: __("Nine-box") },
				{ key: "review_date", label: __("Date"), type: "date" },
			],
			orderBy: "review_date desc",
			limit: 8,
		},
		{
			key: "succession",
			label: __("Succession plans naming them"),
			doctype: "Succession Plan",
			filters: (rec) => ({ incumbent: rec.employee }),
			fields: ["name", "job_profile", "status", "risk_of_loss"],
			columns: [
				{ key: "job_profile", label: __("Job profile") },
				{ key: "risk_of_loss", label: __("Risk") },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "creation desc",
			limit: 5,
		},
	],
};

// ---------------------------------------------------------------------------
// Training
// ---------------------------------------------------------------------------

recordViews["Training Plan"] = {
	hero: { title: "plan_name", subtitle: ["company", "fiscal_year"], status: "status" },
	figures: [
		{ key: "total_budget", label: __("Budget"), from: "field", type: "currency" },
		{ key: "committed_amount", label: __("Committed"), from: "field", type: "currency" },
		{ key: "spent_amount", label: __("Spent"), from: "field", type: "currency" },
		{ key: "remaining_budget", label: __("Remaining"), from: "field", type: "currency" },
	],
	sections: { rename: { _main: __("Plan") } },
	// `items` is a child table, rendered by RecordChildTable.
	related: [
		{
			key: "requests",
			label: __("Needs covered"),
			doctype: "Training Request",
			link: "training_plan",
			fields: [
				"name",
				"employee_name",
				"training_program",
				"priority",
				"estimated_cost",
				"status",
			],
			columns: [
				{ key: "employee_name", label: __("Employee") },
				{ key: "training_program", label: __("Programme") },
				{ key: "estimated_cost", label: __("Estimated"), type: "currency" },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "request_date desc",
			limit: 20,
		},
		{
			key: "events",
			label: __("Sessions"),
			doctype: "Training Event",
			link: "training_plan",
			fields: ["name", "event_name", "start_time", "cost", "event_status"],
			columns: [
				{ key: "event_name", label: __("Session") },
				{ key: "start_time", label: __("Starts"), type: "datetime" },
				{ key: "cost", label: __("Cost"), type: "currency" },
				{ key: "event_status", label: __("Status") },
			],
			statusField: "event_status",
			orderBy: "start_time desc",
			limit: 20,
		},
	],
};

recordViews["Training Request"] = {
	hero: { subtitle: ["employee_name", "training_program"], status: "status" },
	figures: [
		{ key: "request_date", label: __("Requested"), from: "field", type: "date" },
		{ key: "priority", label: __("Priority"), from: "field" },
		{ key: "estimated_cost", label: __("Estimated cost"), from: "field", type: "currency" },
		{ key: "source", label: __("Source"), from: "field" },
	],
	sections: { rename: { _main: __("Request") } },
	related: [
		{
			key: "sessions",
			label: __("Sessions for this programme"),
			doctype: "Training Event",
			filters: (rec) =>
				rec.training_program
					? { training_program: rec.training_program }
					: { training_program: "__none__" },
			fields: ["name", "event_name", "start_time", "event_status"],
			columns: [
				{ key: "event_name", label: __("Session") },
				{ key: "start_time", label: __("Starts"), type: "datetime" },
				{ key: "event_status", label: __("Status") },
			],
			statusField: "event_status",
			orderBy: "start_time desc",
			limit: 10,
		},
		{
			key: "same_employee",
			label: __("This employee's other needs"),
			doctype: "Training Request",
			filters: (rec) => [
				["employee", "=", rec.employee],
				["name", "!=", rec.name],
			],
			fields: ["name", "training_program", "linked_skill", "request_date", "status"],
			columns: [
				{ key: "training_program", label: __("Programme") },
				{ key: "linked_skill", label: __("Skill") },
				{ key: "status", label: __("Status") },
			],
			statusField: "status",
			orderBy: "request_date desc",
			limit: 8,
		},
	],
};

recordViews["Training Event"] = {
	hero: {
		title: "event_name",
		subtitle: ["training_program", "location"],
		status: "event_status",
	},
	figures: [
		{ key: "start_time", label: __("Starts"), from: "field", type: "date" },
		{ key: "end_time", label: __("Ends"), from: "field", type: "date" },
		{ key: "delivery_mode", label: __("Delivery"), from: "field" },
		{ key: "cost", label: __("Cost"), from: "field", type: "currency" },
	],
	sections: { rename: { _main: __("Session") } },
	// `employees` is a child table, rendered by RecordChildTable.
	related: [
		{
			key: "results",
			label: __("Results"),
			doctype: "Training Result",
			link: "training_event",
			fields: ["name", "docstatus"],
			columns: [{ key: "name", label: __("Result") }],
			orderBy: "creation desc",
			limit: 5,
		},
		{
			key: "feedback",
			label: __("Feedback"),
			doctype: "Training Feedback",
			link: "training_event",
			fields: ["name", "employee_name", "course", "trainer_name"],
			columns: [
				{ key: "employee_name", label: __("Employee") },
				{ key: "trainer_name", label: __("Trainer") },
			],
			orderBy: "creation desc",
			limit: 20,
		},
	],
};

recordViews["Training Feedback"] = {
	hero: { subtitle: ["employee_name", "event_name"] },
	figures: [
		{ key: "trainer_name", label: __("Trainer"), from: "field" },
		{ key: "department", label: __("Department"), from: "field" },
	],
	sections: { rename: { _main: __("Feedback") } },
	// Both relationships point AT this feedback (Employee.name = employee,
	// Training Event.name = training_event), so the `link` shorthand — which
	// matches a field on the related doctype against THIS record's name — does
	// not apply; filters() expresses each back-reference directly.
	related: [
		{
			key: "employee",
			label: __("Employee"),
			doctype: "Employee",
			filters: (rec) => ({ name: rec.employee || "__none__" }),
			fields: ["name", "employee_name", "designation", "department"],
			columns: [
				{ key: "employee_name", label: __("Employee") },
				{ key: "designation", label: __("Designation") },
				{ key: "department", label: __("Department") },
			],
			limit: 5,
		},
		{
			key: "session",
			label: __("Training session"),
			doctype: "Training Event",
			filters: (rec) => ({ name: rec.training_event || "__none__" }),
			fields: ["name", "event_name", "start_time", "training_program", "event_status"],
			columns: [
				{ key: "event_name", label: __("Session") },
				{ key: "training_program", label: __("Programme") },
				{ key: "start_time", label: __("Starts"), type: "datetime" },
				{ key: "event_status", label: __("Status") },
			],
			statusField: "event_status",
			limit: 5,
		},
	],
};

export function recordView(doctype) {
	return recordViews[doctype] || {};
}
