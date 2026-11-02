// Performance area configuration. Appraisals, Goals and Performance Feedback are
// tabs; appraisal cycles/templates, KRAs and feedback criteria live behind the
// Setup gear. Summary from get_performance_summary.
import { createResource } from "frappe-ui";

const performanceSummary = createResource({ url: "hrms.api.performance.get_performance_summary" });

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
				doctype: "Appraisal",
				fields: ["name", "employee_name", "department", "appraisal_cycle", "end_date"],
				filters: { appraisal_type: "Professional Development" },
				orderBy: "creation desc",
				newLabel: __("New professional review"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "department", label: __("Department") },
					{ key: "appraisal_cycle", label: __("Cycle") },
					{ key: "end_date", label: __("Held On"), type: "date" },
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
