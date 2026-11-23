// Performance area configuration. Appraisals, Goals and Performance Feedback are
// tabs; appraisal cycles/templates, KRAs and feedback criteria live behind the
// Setup gear. Summary from get_performance_summary.
import { createResource } from "frappe-ui";
import { session } from "@/data/session";

function localDate() {
	const now = new Date();
	return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}

function queryValue(value) {
	return Array.isArray(value) ? value[0] : value;
}

const performanceSummary = createResource({ url: "hrms.api.dokosrh.get_performance_summary" });

export const performanceArea = {
	key: "performance",
	label: __("Performance"),
	icon: "lucide-star",
	routeName: "Performance",
	basePath: "/performance",
	layout: "internal-sidebar",

	summary: {
		mode: "tab",
		resource: performanceSummary,
		tabs: {
			appraisals: [{ key: "active_appraisals", label: __("Active appraisals") }],
			goals: [{ key: "goals_in_progress", label: __("Goals in progress") }],
			campaigns: [{ key: "campaigns_in_progress", label: __("360° campaigns running") }],
			"professional-reviews": [{ key: "professional_reviews_overdue", label: __("Professional reviews overdue") }],
			feedback: [],
		},
	},

	tabs: [
		{
			name: "appraisals",
			label: __("Appraisals"),
			icon: "lucide-clipboard-check",
			config: {
				doctype: "Appraisal",
				fields: ["name", "employee_name", "appraisal_cycle", "department", "total_score"],
				orderBy: "creation desc",
				newLabel: __("New appraisal"),
				dialogProps: {
					title: __("New evaluation"),
					defaults: { appraisal_type: "Annual" },
					fieldVisibility: {
						naming_series: false, employee_name: false, department: false, designation: false,
						employee_image: false, start_date: false, end_date: false, final_score: false,
						appraisal_template: true, rate_goals_manually: false, appraisal_kra: false,
						goal_score_percentage: false, goals: false, remarks: false, total_score: false,
						feedback_html: false, avg_feedback_score: false, self_ratings: false,
						self_score: false, reflections: false, amended_from: false,
					},
					fieldFilters: { employee: { status: "Active" } },
					childTableVisibility: {
						appraisal_kra: false,
						goals: false,
						self_ratings: false,
					},
				},
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "appraisal_cycle", label: __("Cycle") },
					{ key: "department", label: __("Department") },
					{ key: "total_score", label: __("Score"), type: "number" },
				],
			},
		},
		{
			name: "goals",
			label: __("Goals"),
			icon: "lucide-target",
			config: {
				doctype: "Goal",
				fields: ["name", "goal_name", "employee_name", "progress", "status"],
				orderBy: "creation desc",
				statusField: "status",
				newLabel: __("New goal"),
				dialogProps: {
					title: __("New goal"),
					fieldVisibility: {
						is_group: false, parent_goal: false, progress: false, status: false,
						employee_name: false, company: false, user: false, lft: false, rgt: false, old_parent: false,
					},
					fieldFilters: { employee: { status: "Active" } },
				},
				columns: [
					{ key: "goal_name", label: __("Goal") },
					{ key: "employee_name", label: __("Employee") },
					{ key: "progress", label: __("Progress"), type: "number" },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "campaigns",
			label: __("360° Campaigns"),
			icon: "lucide-users",
			config: {
				doctype: "Feedback Campaign",
				fields: [
					"name",
					"employee_name",
					"department",
					"appraisal_cycle",
					"is_anonymous",
					"due_date",
					"status",
				],
				orderBy: "modified desc",
				statusField: "status",
				newLabel: __("New 360° campaign"),
				dialogProps: {
					title: __("New 360° campaign"),
					fieldVisibility: {
						naming_series: false, employee_name: false, department: false, company: false,
						status: false, launched_on: false,
					},
					fieldFilters: { employee: { status: "Active" } },
					childTableLabels: { reviewers: __("Reviewers to invite") },
					childFieldVisibility: {
						reviewers: {
							reviewer_name: false,
							status: false,
							feedback: false,
						},
					},
					childFieldFilters: {
						reviewer: (row, form) => ({
							status: "Active",
						...(form.employee ? { name: ["!=", form.employee] } : {}),
						}),
					},
				},
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "department", label: __("Department") },
					{ key: "appraisal_cycle", label: __("Cycle") },
					{ key: "is_anonymous", label: __("Anonymous") },
					{ key: "due_date", label: __("Due"), type: "date" },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "professional-reviews",
			label: __("Professional Reviews"),
			icon: "lucide-file-text",
			config: {
				doctype: "Professional Review",
				fields: [
					"name",
					"employee",
					"employee_name",
					"company",
					"department",
					"review_date",
					"interviewer",
				],
				orderBy: "creation desc",
				newLabel: __("New professional review"),
				dialogProps: {
					title: __("New professional review"),
					defaults: (query) => ({
						review_date: localDate(),
						...(queryValue(query.employee) && { employee: queryValue(query.employee) }),
						...(session.employee?.name && { interviewer: session.employee.name }),
					}),
					fieldVisibility: {
						employee_name: false,
						company: false,
						department: false,
					},
					fieldFilters: {
						employee: { status: "Active" },
						interviewer: { status: "Active" },
					},
				},
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "company", label: __("Company") },
					{ key: "department", label: __("Department") },
					{ key: "review_date", label: __("Professional Review Date"), type: "date" },
					{ key: "interviewer", label: __("Interviewer") },
				],
			},
		},
		{
			name: "feedback",
			label: __("Feedback"),
			icon: "lucide-message-square",
			config: {
				doctype: "Employee Performance Feedback",
				fields: [
					"name",
					"employee_name",
					"reviewer",
					"reviewer_relationship",
					"feedback_campaign",
					"total_score",
				],
				orderBy: "creation desc",
				newLabel: __("New feedback"),
				dialogProps: {
					title: __("New feedback"),
					fieldVisibility: {
						employee_name: false, department: false, designation: false, reviewer_name: false,
						reviewer_designation: false, user: false, added_on: false, appraisal_cycle: false,
						feedback_campaign: false, reviewer_relationship: false, company: false,
						total_score: false, amended_from: false,
					},
					fieldFilters: {
						employee: { status: "Active" },
						reviewer: (form) => ({ status: "Active", ...(form.employee ? { name: ["!=", form.employee] } : {}) }),
						appraisal: (form) => (form.employee ? { employee: form.employee, docstatus: ["<", 2] } : { name: "__no_employee_selected__" }),
					},
					childTableLabels: { feedback_ratings: __("Criteria and ratings") },
					childFieldVisibility: {
						feedback_ratings: { per_weightage: false },
					},
					childFieldFilters: { criteria: () => ({ disabled: 0 }) },
				},
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "reviewer", label: __("Reviewer") },
					{ key: "reviewer_relationship", label: __("Relationship") },
					{ key: "feedback_campaign", label: __("Campaign") },
					{ key: "total_score", label: __("Score"), type: "number" },
				],
			},
		},
	],

	setup: {
		title: __("Performance setup"),
		sections: [
			{
				key: "appraisal-cycle",
				label: __("Appraisal Cycles"),
				kind: "config-master",
				doctype: "Appraisal Cycle",
			},
			{
				key: "appraisal-template",
				label: __("Appraisal Templates"),
				kind: "config-master",
				doctype: "Appraisal Template",
			},
			{ key: "kra", label: __("KRAs"), kind: "config-master", doctype: "KRA" },
			{
				key: "feedback-criteria",
				label: __("Feedback Criteria"),
				kind: "config-master",
				doctype: "Employee Feedback Criteria",
			},
		],
	},
};
