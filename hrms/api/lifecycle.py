# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import getdate, today

from hrms.api.security_utils import _assert_hr_area


@frappe.whitelist()
def get_lifecycle_summary() -> dict:
	"""Number-card figures for the Lifecycle (Tenure) area header."""
	_assert_hr_area()
	t = getdate(today())
	year_start = t.replace(month=1, day=1)
	month_start = t.replace(day=1)

	new_hires_this_year = frappe.db.count("Employee", {"date_of_joining": [">=", year_start]})
	separations_this_year = frappe.db.count("Employee Separation", {"creation": [">=", year_start]})
	grievances_open = frappe.db.count("Employee Grievance", {"status": "Open"})
	trainings_this_month = frappe.db.count("Training Event", {"creation": [">=", month_start]})

	return {
		"new_hires_this_year": new_hires_this_year,
		"separations_this_year": separations_this_year,
		"grievances_open": grievances_open,
		"trainings_this_month": trainings_this_month,
	}
