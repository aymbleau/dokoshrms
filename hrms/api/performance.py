# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import getdate, today

from hrms.api.security_utils import _assert_hr_area


@frappe.whitelist()
def get_performance_summary() -> dict:
	"""Number-card figures for the Performance area header."""
	_assert_hr_area()
	t = getdate(today())
	month_start = t.replace(day=1)

	active_appraisals = frappe.db.count("Appraisal", {"docstatus": 0})
	goals_in_progress = frappe.db.count("Goal", {"status": "In Progress"})
	feedback_this_month = frappe.db.count("Employee Performance Feedback", {"creation": [">=", month_start]})
	appraisal_cycles = frappe.db.count("Appraisal Cycle")
	campaigns_in_progress = frappe.db.count("Feedback Campaign", {"status": "In Progress"})

	from hrms.hr.report.professional_reviews_due.professional_reviews_due import execute as reviews_due

	_columns, overdue_rows, *_rest = reviews_due(frappe._dict(overdue_only=1))

	return {
		"active_appraisals": active_appraisals,
		"goals_in_progress": goals_in_progress,
		"feedback_this_month": feedback_this_month,
		"appraisal_cycles": appraisal_cycles,
		"campaigns_in_progress": campaigns_in_progress,
		"professional_reviews_overdue": len(overdue_rows),
	}
