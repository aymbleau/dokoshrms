// HR Configuration Center — first perimeter.
// Each category reuses EXISTING HRMS config masters (already allow-listed in
// hrms/api/security_utils.py `_AREA_FORM_DOCTYPES`, editable via ConfigMasterList
// + ResourceFormDialog) and HR Settings (single, allow-listed in
// `_AREA_SINGLE_DOCTYPES`, editable via get/save_single_settings). No new backend.
import {
	Calendar,
	Briefcase,
	Rocket,
	GraduationCap,
	ClipboardCheck,
	FileText,
	Receipt,
	ShieldCheck,
} from "lucide-vue-next";

export const configCategories = [
	{
		key: "leaves",
		label: __("Leaves"),
		icon: Calendar,
		title: __("Leaves"),
		description: __(
			"Leave types, accrual periods, allocation policies and blocked days.",
		),
		sections: [
			{
				key: "leave-type",
				label: __("Leave types"),
				description: __("Defines each leave type (annual, sick, RTT…) and its rules."),
				kind: "config-master",
				doctype: "Leave Type",
			},
			{
				key: "leave-period",
				label: __("Leave periods"),
				description: __("The date windows over which leaves are counted."),
				kind: "config-master",
				doctype: "Leave Period",
			},
			{
				key: "leave-policy",
				label: __("Leave policies"),
				description: __("Links leave types, periods and allocation entitlements."),
				kind: "config-master",
				doctype: "Leave Policy",
			},
			{
				key: "leave-block-list",
				label: __("Blocked days"),
				description: __("Dates on which some leave types cannot be taken."),
				kind: "config-master",
				doctype: "Leave Block List",
			},
		],
	},
	{
		key: "expenses",
		label: __("Expense Claims"),
		icon: Receipt,
		title: __("Expense Claims"),
		description: __(
			"For each company, link an expense account and a tax template to the expense types.",
		),
		sections: [
			{
				key: "expense-claim-type",
				label: __("Expense types"),
				description: __(
					"Expense categories and the tax templates linked to each company.",
				),
				kind: "config-master",
				doctype: "Expense Claim Type",
				showExpenseTaxes: true,
				childTableLabels: {
					accounts: __("Accounting and taxes per company"),
				},
				childFieldLabels: {
					company: __("Company"),
					default_account: __("Default expense account"),
					tax_template: __("Tax template"),
				},
				childFieldFilters: {
					default_account: (row, parent) => ({
						is_group: 0,
						root_type: parent.deferred_expense_account ? "Asset" : "Expense",
						company: row.company,
					}),
					tax_template: (row) => ({ company: row.company }),
				},
				childFieldSearchMethods: {
					tax_template: "hrms.api.dokosrh.search_expense_claim_tax_templates",
				},
			},
		],
	},
	{
		key: "contracts",
		label: __("Contrats"),
		icon: Briefcase,
		title: __("Contrats"),
		description: __("Employment contracts, contract types and employment categories."),
		sections: [
			{
				key: "employment-contract",
				label: __("Employment contracts"),
				description: __("Contract templates that define terms and conditions."),
				kind: "config-master",
				doctype: "Employment Contract",
			},
			{
				key: "employment-contract-type",
				label: __("Contract types"),
				description: __("Contract categories (permanent, fixed-term, contractor…)."),
				kind: "config-master",
				doctype: "Employment Contract Type",
			},
			{
				key: "employment-type",
				label: __("Employment categories"),
				description: __("Full time, part time, etc."),
				kind: "config-master",
				doctype: "Employment Type",
			},
		],
	},
	{
		key: "onboarding",
		label: __("Onboarding"),
		icon: Rocket,
		title: __("Onboarding & separations"),
		description: __("Onboarding and separation templates, and grievance categories."),
		sections: [
			{
				key: "onboarding-template",
				label: __("Onboarding templates"),
				description: __("Task lists run when a new employee joins."),
				kind: "config-master",
				doctype: "Employee Onboarding Template",
			},
			{
				key: "separation-template",
				label: __("Separation templates"),
				description: __("Task lists run when an employee leaves."),
				kind: "config-master",
				doctype: "Employee Separation Template",
			},
			{
				key: "grievance-type",
				label: __("Grievance types"),
				description: __("Categories of employee grievances (harassment, salary…)."),
				kind: "config-master",
				doctype: "Grievance Type",
			},
		],
	},
	{
		key: "training",
		label: __("Formation"),
		icon: GraduationCap,
		title: __("Formation"),
		description: __("Catalogue of the training programmes offered to employees."),
		sections: [
			{
				key: "training-program",
				label: __("Training programmes"),
				description: __("Topics, goals and costs of the catalogue trainings."),
				kind: "config-master",
				doctype: "Training Program",
			},
		],
	},
	{
		key: "appraisal",
		label: __("Appraisal"),
		icon: ClipboardCheck,
		title: __("Appraisal"),
		description: __("Annual review templates, cycles, goals and feedback criteria."),
		sections: [
			{
				key: "appraisal-template",
				label: __("Appraisal templates"),
				description: __("Reusable forms with goals and KRAs."),
				kind: "config-master",
				doctype: "Appraisal Template",
			},
			{
				key: "appraisal-cycle",
				label: __("Appraisal cycles"),
				description: __("Review periods and the employees to appraise."),
				kind: "config-master",
				doctype: "Appraisal Cycle",
			},
			{
				key: "kra",
				label: __("Goals (KRA)"),
				description: __("Key results that can be assigned to appraisals."),
				kind: "config-master",
				doctype: "KRA",
			},
			{
				key: "feedback-criteria",
				label: __("Feedback criteria"),
				description: __("Rating criteria for 360° feedback."),
				kind: "config-master",
				doctype: "Employee Feedback Criteria",
			},
		],
	},
	{
		key: "documents",
		label: __("Documents"),
		icon: FileText,
		title: __("Documents"),
		description: __("Employee document types and identity documents."),
		sections: [
			{
				key: "employee-document-type",
				label: __("Employee document types"),
				description: __("Categories of employee file documents (contract, diploma…)."),
				kind: "config-master",
				doctype: "Employee Document Type",
			},
		],
	},
	{
		key: "approvals",
		label: __("Approbations"),
		icon: ShieldCheck,
		title: __("Approbations"),
		description: __(
			"Approval rules for leaves and expenses, notifications and backdated requests.",
		),
		sections: [
			{
				key: "hr-settings-approvals",
				label: __("Approval settings"),
				description: __(
					"Values from HR Settings applied to approval flows.",
				),
				kind: "single",
				doctype: "HR Settings",
				fields: [
					"leave_approver_mandatory_in_leave_application",
					"leave_approval_notification_template",
					"send_leave_notification",
					"restrict_backdated_leave_application",
					"auto_leave_encashment",
					"expense_approver_mandatory_in_expense_claim",
					"prevent_self_leave_approval",
					"prevent_self_expense_approval",
					"check_vacancies",
				],
			},
		],
	},
];