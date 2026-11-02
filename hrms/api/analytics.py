# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""HR analytics and report catalogue."""

import frappe
from frappe.query_builder.functions import Count
from frappe.utils import add_months, cint, getdate, today

from hrms.api.security_utils import _assert_hr_area


# HR report catalogue for the Analytics area, grouped the way an HR user thinks
# about them rather than by which module happens to own the file.
_REPORT_GROUPS = [
	(
		"Workforce",
		[
			"Headcount Movements",
			"Employee Analytics",
			"Employee Information",
			"Employee Exits",
			"Employee Birthday",
		],
	),
	(
		"Skills and Performance",
		["Skill Gap Analysis", "Professional Reviews Due", "Appraisal Overview"],
	),
	(
		"Leave and Attendance",
		[
			"Employee Leave Balance",
			"Employee Leave Balance Summary",
			"Monthly Attendance Sheet",
			"Shift Attendance",
			"Employees working on a holiday",
			"Leave Ledger",
		],
	),
	(
		"Recruitment",
		["Recruitment Analytics"],
	),
	(
		"Expenses",
		["Employee Advance Summary", "Unpaid Expense Claim", "Vehicle Expenses"],
	),
]


@frappe.whitelist()
def get_hr_reports() -> dict:
	"""The HR report catalogue, filtered to what the caller may actually run.

	Both checks matter: a report listed in the catalogue may not exist on this site
	(Skill Gap Analysis needs this app version), and one that exists may still be
	closed to the caller's roles.
	"""
	_assert_hr_area()

	groups = []
	for label, report_names in _REPORT_GROUPS:
		reports = []
		for name in report_names:
			if not frappe.db.exists("Report", name):
				continue
			if not frappe.has_permission("Report", ptype="read", doc=name):
				continue
			reports.append({"name": name, "label": frappe._(name)})

		if reports:
			groups.append({"label": frappe._(label), "reports": reports})

	return {"groups": groups}


@frappe.whitelist()
def get_hr_analytics(company: str | None = None, months: int = 12) -> dict:
	"""Series for the Analytics area charts.

	Each series carries the filter that reproduces it as a list, so a bar can be
	clicked through to the employees behind it rather than being a dead picture.
	"""
	_assert_hr_area()

	from hrms.hr.report.headcount_movements.headcount_movements import execute as headcount

	filters = frappe._dict(company=company) if company else frappe._dict()
	filters.from_date = add_months(getdate(today()), -(cint(months) - 1))
	filters.to_date = today()

	_columns, movements, _msg, _chart, summary = headcount(filters)

	employee_filters = {"status": "Active"}
	if company:
		employee_filters["company"] = company

	return {
		"movements": movements,
		"summary": summary,
		"by_department": _grouped_headcount("department", employee_filters),
		"by_employment_type": _grouped_headcount("employment_type", employee_filters),
		"by_gender": _grouped_headcount("gender", employee_filters),
	}


def _grouped_headcount(fieldname: str, base_filters: dict) -> list[dict]:
	"""Active headcount grouped by one field, largest first.

	Returns the drill-down filter alongside each bucket so the UI does not have to
	reconstruct it and risk disagreeing with what was counted.
	"""
	employee = frappe.qb.DocType("Employee")
	field = employee[fieldname]

	query = frappe.qb.from_(employee).select(field, Count(employee.name)).groupby(field)
	for key, value in base_filters.items():
		query = query.where(employee[key] == value)

	rows = query.run()

	return sorted(
		[
			{
				"label": label or frappe._("Not set"),
				"value": count,
				"filters": {**base_filters, fieldname: label} if label else None,
			}
			for label, count in rows
		],
		key=lambda row: row["value"],
		reverse=True,
	)


@frappe.whitelist()
def get_hr_summary():
	_assert_hr_area()

	return {
		"active_employees": frappe.db.count(
			"Employee",
			{"status": "Active"},
		),
		"open_applicants": frappe.db.count(
			"Job Applicant",
			{
				"status": [
					"not in",
					["Rejected", "Withdrawn", "Accepted"],
				],
			},
		),
		"active_onboardings": frappe.db.count(
			"Employee Onboarding",
			{
				"docstatus": ["!=", 2],
				"boarding_status": ["!=", "Completed"],
			},
		),
		"pending_actions": frappe.db.count(
			"Task",
			{
				"status": [
					"not in",
					["Completed", "Cancelled"],
				],
			},
		),
		"overdue_actions": frappe.db.count(
			"Task",
			{
				"status": "Overdue",
			},
		),
	}
