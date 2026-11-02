// Lifecycle (Tenure) area configuration. Employee lifecycle transactions are tabs;
// onboarding/separation templates, grievance types, contract types and training
// programs live behind the Setup gear. Summary from get_lifecycle_summary.
import { createResource } from "frappe-ui";

const lifecycleSummary = createResource({ url: "hrms.api.lifecycle.get_lifecycle_summary" });

export const lifecycleArea = {
	key: "lifecycle",
	label: __("Lifecycle"),
	icon: "lucide-user-check",
	routeName: "Lifecycle",
	basePath: "/lifecycle",
	layout: "internal-sidebar",
	header: {
    eyebrow: __("Employee Lifecycle"),
    icon: "git-branch",
    description: __(
        "Follow the key steps of the employee journey, from onboarding to exit."
    ),
    actions: [
        {
            key: "refresh",
            label: __("refresh"),
            icon: "refresh-cw",
        },
    ],
},
	summary: {
		mode: "hybrid",
		resource: lifecycleSummary,
		common: [],
		tabs: {
			onboarding: [{ key: "new_hires_this_year", label: __("New hires this year") }],
			separations: [{ key: "separations_this_year", label: __("Separations this year") }],
			grievances: [{ key: "grievances_open", label: __("Open grievances") }],
			"training-events": [{ key: "trainings_this_month", label: __("Trainings this month") }],
		},
	},

	dashboard: {
		title: __("Employee lifecycle"),

		quickActions: [
			{
				label: __("Start onboarding"),
				action: "create",
				doctype: "Employee Onboarding",
			},
			{
				label: __("New separation"),
				action: "create",
				doctype: "Employee Separation",
			},
		],

		widgets: [
			{
				type: "onboarding",
				resource: "hrms.api.lifecycle.get_onboarding_dashboard",
			},
		],
	},
	tabs: [
		{
			name: "onboarding",
			label: __("Onboarding"),
			icon: "lucide-user-check",
			config: {
				doctype: "Employee Onboarding",
				fields: [
					"name",
					"employee_name",
					"job_applicant",
					"date_of_joining",
					"boarding_status",
				],
				orderBy: "creation desc",
				statusField: "boarding_status",
				newLabel: __("New onboarding"),
				getRowRoute: (row) => ({ name: "OnboardingDetail", params: { name: row.name } }), // ← ajout ici
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "job_applicant", label: __("Applicant") },
					{ key: "date_of_joining", label: __("Joining"), type: "date" },
					{ key: "boarding_status", label: __("Status") },
				],
			},
		},
		{
			name: "transfers",
			label: __("Transfers"),
			icon: "lucide-repeat",
			config: {
				doctype: "Employee Transfer",
				fields: ["name", "employee_name", "transfer_date", "company", "new_company"],
				orderBy: "transfer_date desc",
				newLabel: __("New transfer"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "transfer_date", label: __("Date"), type: "date" },
					{ key: "company", label: __("From company") },
					{ key: "new_company", label: __("To company") },
				],
			},
		},
		{
			name: "promotions",
			label: __("Promotions"),
			icon: "lucide-trending-up",
			config: {
				doctype: "Employee Promotion",
				fields: ["name", "employee_name", "promotion_date", "department"],
				orderBy: "promotion_date desc",
				newLabel: __("New promotion"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "promotion_date", label: __("Date"), type: "date" },
					{ key: "department", label: __("Department") },
				],
			},
		},
		{
			name: "separations",
			label: __("Separations"),
			icon: "lucide-user-x",
			config: {
				doctype: "Employee Separation",
				fields: [
					"name",
					"employee_name",
					"resignation_letter_date",
					"department",
					"boarding_status",
				],
				orderBy: "creation desc",
				statusField: "boarding_status",
				newLabel: __("New separation"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "resignation_letter_date", label: __("Resigned"), type: "date" },
					{ key: "department", label: __("Department") },
					{ key: "boarding_status", label: __("Status") },
				],
			},
		},
		{
			name: "exit-interviews",
			label: __("Exit Interviews"),
			icon: "lucide-message-square",
			config: {
				doctype: "Exit Interview",
				fields: ["name", "employee_name", "department", "status"],
				orderBy: "creation desc",
				statusField: "status",
				newLabel: __("New exit interview"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "department", label: __("Department") },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "grievances",
			label: __("Grievances"),
			icon: "lucide-alert-triangle",
			config: {
				doctype: "Employee Grievance",
				fields: ["name", "employee_name", "subject", "grievance_type", "status"],
				orderBy: "creation desc",
				statusField: "status",
				newLabel: __("New grievance"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "subject", label: __("Subject") },
					{ key: "grievance_type", label: __("Type") },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "training-events",
			label: __("Training Events"),
			icon: "lucide-calendar-days",
			config: {
				doctype: "Training Event",
				fields: ["name", "event_name", "training_program", "start_time", "event_status"],
				orderBy: "start_time desc",
				statusField: "event_status",
				newLabel: __("New training event"),
				columns: [
					{ key: "event_name", label: __("Event") },
					{ key: "training_program", label: __("Program") },
					{ key: "start_time", label: __("Starts"), type: "datetime" },
					{ key: "event_status", label: __("Status") },
				],
			},
		},
	],

	setup: {
		title: __("Lifecycle setup"),
		sections: [
			{
				key: "onboarding-template",
				label: __("Onboarding Templates"),
				kind: "config-master",
				doctype: "Employee Onboarding Template",
			},
			{
				key: "separation-template",
				label: __("Separation Templates"),
				kind: "config-master",
				doctype: "Employee Separation Template",
			},
			{
				key: "grievance-type",
				label: __("Grievance Types"),
				kind: "config-master",
				doctype: "Grievance Type",
			},
			{
				key: "contract-type",
				label: __("Employment Contract Types"),
				kind: "config-master",
				doctype: "Employment Contract Type",
			},
			{
				key: "training-program",
				label: __("Training Programs"),
				kind: "config-master",
				doctype: "Training Program",
			},
		],
	},
};
