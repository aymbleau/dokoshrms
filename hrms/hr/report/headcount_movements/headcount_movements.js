// Copyright (c) 2026, Dokos SAS and contributors
// For license information, please see license.txt

frappe.query_reports["Headcount Movements"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -11),
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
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
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);

		// Net movement reads as growth or contraction at a glance; the sign carries
		// the meaning, the colour only reinforces it.
		if (column.fieldname === "net" && data && data.net !== 0) {
			const colour = data.net > 0 ? "var(--green-600)" : "var(--red-500)";
			const sign = data.net > 0 ? "+" : "";
			value = `<span style="color:${colour};font-weight:600">${sign}${data.net}</span>`;
		}

		return value;
	},
};
