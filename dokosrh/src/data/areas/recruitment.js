// Recruitment area configuration for the AreaPage shell.
// Transactions are tabs (ResourceListTab or custom dialogs).
// Configuration masters live behind the Setup section.
// Summary cards come from hrms.api.dokosrh.get_recruitment_summary.

import { createResource } from "frappe-ui";
import JobOpeningDialog from "@/components/recruitment/JobOpeningDialog.vue";

const recruitmentSummary = createResource({
	url: "hrms.api.dokosrh.get_recruitment_summary",
});

export const recruitmentArea = {
	key: "recruitment",
	label: __("Recruitment"),
	icon: "lucide-users",
	routeName: "Recruitment",
	basePath: "/recruitment",

	summary: {
		resource: recruitmentSummary,
		widgets: [
			{
				key: "open_openings",
				label: __("Open openings"),
			},
			{
				key: "applicants_this_month",
				label: __("Applicants this month"),
			},
			{
				key: "open_interviews",
				label: __("Interviews pending"),
			},
			{
				key: "offers_this_month",
				label: __("Offers this month"),
			},
		],
	},

	tabs: [
		{
			name: "openings",
			label: __("Job Openings"),
			config: {
				doctype: "Job Opening",
				fields: [
					"name",
					"job_title",
					"designation",
					"department",
					"vacancies",
					"status",
				],
				orderBy: "creation desc",
				statusField: "status",
				newLabel: __("New job opening"),
				dialog: JobOpeningDialog,

				columns: [
					{
						key: "job_title",
						label: __("Title"),
					},
					{
						key: "designation",
						label: __("Designation"),
					},
					{
						key: "department",
						label: __("Department"),
					},
					{
						key: "vacancies",
						label: __("Vacancies"),
						type: "number",
					},
					{
						key: "status",
						label: __("Status"),
					},
				],
			},
		},

		{
			name: "applicants",
			label: __("Applicants"),
			config: {
				doctype: "Job Applicant",
				fields: [
					"name",
					"applicant_name",
					"email_id",
					"designation",
					"status",
				],
				orderBy: "creation desc",
				statusField: "status",
				newLabel: __("New applicant"),

				columns: [
					{
						key: "applicant_name",
						label: __("Name"),
					},
					{
						key: "email_id",
						label: __("Email"),
					},
					{
						key: "designation",
						label: __("Applied for"),
					},
					{
						key: "status",
						label: __("Status"),
					},
				],
			},
		},

		{
			name: "interviews",
			label: __("Interviews"),
			config: {
				doctype: "Interview",
				fields: [
					"name",
					"job_applicant",
					"interview_type",
					"designation",
					"scheduled_on",
					"status",
				],
				orderBy: "scheduled_on desc",
				statusField: "status",
				newLabel: __("Schedule interview"),

				columns: [
					{
						key: "job_applicant",
						label: __("Applicant"),
					},
					{
						key: "interview_type",
						label: __("Type"),
					},
					{
						key: "designation",
						label: __("Designation"),
					},
					{
						key: "scheduled_on",
						label: __("Scheduled"),
						type: "date",
					},
					{
						key: "status",
						label: __("Status"),
					},
				],
			},
		},

		{
			name: "offers",
			label: __("Job Offers"),
			config: {
				doctype: "Job Offer",
				fields: [
					"name",
					"job_applicant",
					"designation",
					"offer_date",
					"status",
				],
				orderBy: "offer_date desc",
				statusField: "status",
				newLabel: __("New offer"),

				columns: [
					{
						key: "job_applicant",
						label: __("Applicant"),
					},
					{
						key: "designation",
						label: __("Designation"),
					},
					{
						key: "offer_date",
						label: __("Offer date"),
						type: "date",
					},
					{
						key: "status",
						label: __("Status"),
					},
				],
			},
		},

		{
			name: "requisitions",
			label: __("Job Requisitions"),
			config: {
				doctype: "Job Requisition",
				fields: [
					"name",
					"designation",
					"department",
					"no_of_positions",
					"expected_by",
					"status",
				],
				orderBy: "creation desc",
				statusField: "status",
				newLabel: __("New requisition"),

				columns: [
					{
						key: "designation",
						label: __("Designation"),
					},
					{
						key: "department",
						label: __("Department"),
					},
					{
						key: "no_of_positions",
						label: __("Positions"),
						type: "number",
					},
					{
						key: "expected_by",
						label: __("Expected by"),
						type: "date",
					},
					{
						key: "status",
						label: __("Status"),
					},
				],
			},
		},

		{
			name: "referrals",
			label: __("Employee Referrals"),
			config: {
				doctype: "Employee Referral",
				fields: [
					"name",
					"full_name",
					"for_designation",
					"date",
					"status",
				],
				orderBy: "creation desc",
				statusField: "status",
				newLabel: __("New referral"),

				columns: [
					{
						key: "full_name",
						label: __("Candidate"),
					},
					{
						key: "for_designation",
						label: __("For designation"),
					},
					{
						key: "date",
						label: __("Date"),
						type: "date",
					},
					{
						key: "status",
						label: __("Status"),
					},
				],
			},
		},
	],

	setup: {
		title: __("Recruitment setup"),

		sections: [
			{
				key: "interview-type",
				label: __("Interview Types"),
				kind: "config-master",
				doctype: "Interview Type",
			},
			{
				key: "interview-round",
				label: __("Interview Rounds"),
				kind: "config-master",
				doctype: "Interview Round",
			},
			{
				key: "applicant-source",
				label: __("Applicant Sources"),
				kind: "config-master",
				doctype: "Job Applicant Source",
			},
			{
				key: "appointment-template",
				label: __("Appointment Letter Templates"),
				kind: "config-master",
				doctype: "Appointment Letter Template",
			},
		],
	},
};