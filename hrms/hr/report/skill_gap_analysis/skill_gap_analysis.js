// Copyright (c) 2026, Dokos SAS and contributors
// For license information, please see license.txt

frappe.query_reports["Skill Gap Analysis"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "department",
			label: __("Department"),
			fieldtype: "Link",
			options: "Department",
		},
		{
			fieldname: "designation",
			label: __("Designation"),
			fieldtype: "Link",
			options: "Designation",
		},
		{
			fieldname: "job_profile",
			label: __("Job Profile"),
			fieldtype: "Link",
			options: "Job Profile",
		},
		{
			fieldname: "employee",
			label: __("Employee"),
			fieldtype: "Link",
			options: "Employee",
		},
		{
			fieldname: "only_gaps",
			label: __("Only Show Gaps"),
			fieldtype: "Check",
			default: 1,
		},
		{
			fieldname: "essential_only",
			label: __("Essential Skills Only"),
			fieldtype: "Check",
			default: 0,
		},
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);

		// A gap on an essential skill is the one that needs acting on, so it reads red;
		// anything else stays neutral rather than colouring the whole column.
		if (column.fieldname === "gap" && data && data.gap > 0) {
			const colour = data.is_essential ? "var(--red-500)" : "var(--orange-500)";
			value = `<span style="color:${colour};font-weight:600">${value}</span>`;
		}

		return value;
	},
};
