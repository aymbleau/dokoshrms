// Leaves area configuration (HR admin view — distinct from employee self-service
// /leave). Transactions + Holiday List are tabs; leave configuration lives behind
// the Setup gear. Summary cards come from hrms.api.dokosrh.get_leaves_summary.
import { createResource } from "frappe-ui";

const leavesSummary = createResource({ url: "hrms.api.dokosrh.get_leaves_summary" });

export const leavesArea = {
	key: "leaves",
	label: __("Leaves"),
	icon: "lucide-calendar",
	routeName: "Leaves",
	basePath: "/leaves",
	layout: "internal-sidebar",

	summary: {
		mode: "hybrid",
		resource: leavesSummary,
		common: [{ key: "on_leave_today", label: __("On leave today") }],
		tabs: {
			applications: [{ key: "pending_applications", label: __("Pending applications") }],
			allocations: [{ key: "allocations_this_month", label: __("Allocations this month") }],
			encashments: [{ key: "encashments_this_month", label: __("Encashments this month") }],
		},
	},

	tabs: [
		{
			name: "applications",
			label: __("Applications"),
			icon: "lucide-calendar",
			config: {
				doctype: "Leave Application",
				fields: [
					"name",
					"employee_name",
					"leave_type",
					"from_date",
					"to_date",
					"total_leave_days",
					"status",
				],
				orderBy: "from_date desc",
				statusField: "status",
				newLabel: __("New application"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "leave_type", label: __("Type") },
					{ key: "from_date", label: __("From"), type: "date" },
					{ key: "to_date", label: __("To"), type: "date" },
					{ key: "total_leave_days", label: __("Days"), type: "number" },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "allocations",
			label: __("Allocations"),
			icon: "lucide-check-circle",
			config: {
				doctype: "Leave Allocation",
				fields: [
					"name",
					"employee_name",
					"leave_type",
					"from_date",
					"to_date",
					"total_leaves_allocated",
				],
				orderBy: "creation desc",
				newLabel: __("New allocation"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "leave_type", label: __("Type") },
					{ key: "from_date", label: __("From"), type: "date" },
					{ key: "to_date", label: __("To"), type: "date" },
					{ key: "total_leaves_allocated", label: __("Allocated"), type: "number" },
				],
			},
		},
		{
			name: "policy-assignments",
			label: __("Policy Assignments"),
			icon: "lucide-clipboard",
			config: {
				doctype: "Leave Policy Assignment",
				fields: [
					"name",
					"employee_name",
					"leave_policy",
					"effective_from",
					"effective_to",
				],
				orderBy: "creation desc",
				newLabel: __("Assign policy"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "leave_policy", label: __("Policy") },
					{ key: "effective_from", label: __("From"), type: "date" },
					{ key: "effective_to", label: __("To"), type: "date" },
				],
			},
		},
		{
			name: "comp-requests",
			label: __("Compensatory"),
			icon: "lucide-clock",
			config: {
				doctype: "Compensatory Leave Request",
				fields: [
					"name",
					"employee_name",
					"leave_type",
					"work_from_date",
					"work_end_date",
					"leave_allocation",
				],
				orderBy: "creation desc",
				newLabel: __("New request"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "leave_type", label: __("Type") },
					{ key: "work_from_date", label: __("Worked from"), type: "date" },
					{ key: "work_end_date", label: __("Worked to"), type: "date" },
				],
			},
		},
		{
			name: "encashments",
			label: __("Encashments"),
			icon: "lucide-wallet",
			config: {
				doctype: "Leave Encashment",
				fields: ["name", "employee_name", "leave_type", "encashment_amount", "status"],
				orderBy: "creation desc",
				statusField: "status",
				newLabel: __("New encashment"),
				columns: [
					{ key: "employee_name", label: __("Employee") },
					{ key: "leave_type", label: __("Type") },
					{ key: "encashment_amount", label: __("Amount"), type: "currency" },
					{ key: "status", label: __("Status") },
				],
			},
		},
		{
			name: "holidays",
			label: __("Holiday Lists"),
			icon: "lucide-calendar-days",
			config: {
				doctype: "Holiday List",
				fields: ["name", "holiday_list_name", "from_date", "to_date", "total_holidays"],
				orderBy: "from_date desc",
				newLabel: __("New holiday list"),
				columns: [
					{ key: "holiday_list_name", label: __("Name") },
					{ key: "from_date", label: __("From"), type: "date" },
					{ key: "to_date", label: __("To"), type: "date" },
					{ key: "total_holidays", label: __("Holidays"), type: "number" },
				],
			},
		},
	],

	setup: {
		title: __("Leaves setup"),
		sections: [
			{
				key: "leave-type",
				label: __("Leave Types"),
				kind: "config-master",
				doctype: "Leave Type",
			},
			{
				key: "leave-period",
				label: __("Leave Periods"),
				kind: "config-master",
				doctype: "Leave Period",
			},
			{
				key: "leave-policy",
				label: __("Leave Policies"),
				kind: "config-master",
				doctype: "Leave Policy",
			},
			{
				key: "leave-block-list",
				label: __("Leave Block Lists"),
				kind: "config-master",
				doctype: "Leave Block List",
			},
		],
	},
};
