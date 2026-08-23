// Copyright (c) 2026, Dokos SAS and contributors
// For license information, please see license.txt

frappe.query_reports["Professional Reviews Due"] = {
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
			fieldname: "employee",
			label: __("Employee"),
			fieldtype: "Link",
			options: "Employee",
		},
		{
			fieldname: "as_of",
			label: __("As On"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{
			fieldname: "overdue_only",
			label: __("Overdue Only"),
			fieldtype: "Check",
			default: 0,
		},
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);

		if (column.fieldname === "status" && data) {
			const colours = {
				[__("Overdue")]: "var(--red-500)",
				[__("Due soon")]: "var(--orange-500)",
			};
			const colour = colours[data.status];
			if (colour) value = `<span style="color:${colour};font-weight:600">${value}</span>`;
		}

		return value;
	},
};
