// Recruitment area configuration for the AreaPage shell.
// Transactions are tabs (ResourceListTab, or a bespoke dialog for Job Opening);
// all config masters live behind the Setup gear.
// Summary number-cards come from the curated
// hrms.api.dokosrh.get_recruitment_summary endpoint.

import { createResource } from "frappe-ui";
import JobOpeningDialog from "@/components/recruitment/JobOpeningDialog.vue";

const recruitmentSummary = createResource({
	url: "hrms.api.dokosrh.get_recruitment_summary",
});

export const recruitmentArea = {
	key: "recruitment",
	icon: "lucide-users",
	routeName: "Recruitment",
	basePath: "/recruitment",
	layout: "internal-sidebar",

	header: {
		eyebrow: __("Recruitment"),
		icon: "users",
		actions: [
			{
				key: "refresh",
				label: __("Refresh"),
				icon: "refresh-cw",
			},
			{
				key: "new-opening",
				label: __("New opening"),
				icon: "plus",
				primary: true,
			},
		],
	},

	summary: {
		resource: recruitmentSummary,

		widgets: [
			{
				key: "open_openings",
				label: __("Open openings"),
				icon: "briefcase",
				description: __("open openings"),

				route: {
					name: "Recruitment",
					params: {
						tab: "openings",
					},
					query: {
						status: "Open",
					},
				},
			},

			{
				key: "applicants_this_month",
				label: __("Applicants this month"),
				icon: "user-plus",
				description: __("applications this month"),

				route: {
					name: "Recruitment",
					params: {
						tab: "applicants",
					},
				},
			},

			{
				key: "interviews_next_7_days",
				label: __("Candidates to interview"),
				icon: "calendar",
				description: __("upcoming interviews"),

				route: {
					name: "Recruitment",
					params: {
						tab: "interviews",
					},
					query: {
						status: "Pending",
					},
				},
			},

			{
				key: "offers_awaiting_response",
				label: __("Offers awaiting response"),
				icon: "file",
				description: __("offers awaiting response"),

				route: {
					name: "Recruitment",
					params: {
						tab: "offers",
					},
					query: {
						status: "Awaiting Response",
					},
				},
			},
		],
	},

	dashboard: {
		title: __("Recruitment pipeline"),

		quickActions: [
			{
				label: __("New job opening"),
				tab: "openings",
			},
		],

		widgets: [
			{
				type: "pipeline",
				resource: "hrms.api.dokosrh.get_recruitment_pipeline",
			},
		],
	},

	tabs: [
		{
			name: "openings",
			label: __("Job Openings"),
			icon: "lucide-briefcase-business",

			config: {
				doctype: "Job Opening",

				fields: [
					"name",
					"job_title",
					"designation",
					"department",
					"status",
					"vacancies",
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
			icon: "lucide-users",

			config: {
				doctype: "Job Applicant",

				fields: [
					"name",
					"applicant_name",
					"email_id",
					"job_title",
					"status",
				],

				orderBy: "creation desc",
				statusField: "status",

				newLabel: __("New applicant"),

				getRowRoute: (row) => ({
					name: "ApplicantDetail",
					params: {
						name: row.name,
					},
				}),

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
						key: "job_title",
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
			name: "onboarding",
			label: __("Onboarding"),
			icon: "lucide-user-check",
			config: {
				doctype: "Employee Onboarding",
				fields: ["name", "employee_name", "job_applicant", "date_of_joining", "boarding_status"],
				orderBy: "creation desc",
				statusField: "boarding_status",
				newLabel: __("New onboarding"),
				getRowRoute: (row) => ({ name: "OnboardingDetail", params: { name: row.name } }),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "job_applicant", label: __("Applicant") },
					{ key: "date_of_joining", label: __("Joining"), type: "date" },
					{ key: "boarding_status", label: __("Status") },
				],
			},
		},

		{
			name: "interviews",
			label: __("Interviews"),
			icon: "lucide-calendar",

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
			icon: "lucide-file-text",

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
			label: __("Requisitions"),
			icon: "lucide-clipboard-check",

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
			label: __("Referrals"),
			icon: "lucide-user-plus",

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
			{
				key: "onboarding-template",
				label: __("Onboarding Templates"),
				kind: "config-master",
				doctype: "Employee Onboarding Template",
			},
		],
	},
};
