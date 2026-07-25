// Performance area configuration. Appraisals, Goals and Performance Feedback are
// tabs; appraisal cycles/templates, KRAs and feedback criteria live behind the
// Setup gear. Summary from get_performance_summary.
import { createResource } from "frappe-ui";

const performanceSummary = createResource({ url: "hrms.api.dokosrh.get_performance_summary" });

export const performanceArea = {
	key: "performance",
	label: __("Performance"),
	icon: "lucide-star",
	routeName: "Performance",
	basePath: "/performance",

	summary: {
		resource: performanceSummary,
		widgets: [
			{ key: "active_appraisals", label: __("Active appraisals") },
			{ key: "goals_in_progress", label: __("Goals in progress") },
			{ key: "feedback_this_month", label: __("Feedback this month") },
			{ key: "appraisal_cycles", label: __("Appraisal cycles") },
		],
	},

	tabs: [
		{
			name: "appraisals",
			label: __("Appraisals"),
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
			name: "feedback",
			label: __("Feedback"),
			config: {
				doctype: "Employee Performance Feedback",
				fields: ["name", "employee_name", "reviewer", "total_score"],
				orderBy: "creation desc",
				newLabel: __("New feedback"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "reviewer", label: __("Reviewer") },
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
