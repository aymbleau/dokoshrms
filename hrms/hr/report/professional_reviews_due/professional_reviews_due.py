# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Which employees are due — or overdue — for their entretien professionnel.

French law (article L6315-1) entitles every employee to a career-development
interview at least once every two years. The clock starts at the date of joining
and restarts at each Professional Review actually held. Older records stored as
Professional Development Appraisals remain part of the history.
"""

import frappe
from frappe import _
from frappe.utils import add_years, getdate, today

from hrms.regional.france.hr.professional_review import PROFESSIONAL_REVIEW_INTERVAL_YEARS

Filters = frappe._dict


def execute(filters: Filters | None = None) -> tuple:
	filters = frappe._dict(filters or {})

	employees = get_employees(filters)
	if not employees:
		return get_columns(), [], None, None, get_report_summary([])

	as_of = getdate(filters.get("as_of") or today())
	last_reviews = get_last_professional_reviews(list(employees), as_of)
	data = build_rows(employees, last_reviews, filters)

	return get_columns(), data, None, None, get_report_summary(data)


def get_columns() -> list[dict]:
	return [
		{
			"label": _("Employee"),
			"fieldname": "employee",
			"fieldtype": "Link",
			"options": "Employee",
			"width": 120,
		},
		{"label": _("Employee Name"), "fieldname": "employee_name", "fieldtype": "Data", "width": 180},
		{
			"label": _("Department"),
			"fieldname": "department",
			"fieldtype": "Link",
			"options": "Department",
			"width": 150,
		},
		{
			"label": _("Date of Joining"),
			"fieldname": "date_of_joining",
			"fieldtype": "Date",
			"width": 120,
		},
		{
			"label": _("Last Review"),
			"fieldname": "last_review_date",
			"fieldtype": "Date",
			"width": 120,
		},
		{"label": _("Due On"), "fieldname": "due_date", "fieldtype": "Date", "width": 120},
		{"label": _("Days Overdue"), "fieldname": "days_overdue", "fieldtype": "Int", "width": 110},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 110},
	]


def get_employees(filters: Filters) -> dict[str, frappe._dict]:
	conditions = {"status": "Active"}
	for key in ("company", "department"):
		if filters.get(key):
			conditions[key] = filters.get(key)
	if filters.get("employee"):
		conditions["name"] = filters.get("employee")

	rows = frappe.get_list(
		"Employee",
		filters=conditions,
		fields=["name", "employee_name", "company", "department", "date_of_joining"],
		order_by="employee_name asc",
	)
	return {row.name: row for row in rows}


def get_last_professional_reviews(
	employees: list[str], as_of=None
) -> dict[str, str]:
	"""Most recent held review per employee, including legacy appraisal records."""
	if not employees:
		return {}

	as_of = getdate(as_of or today())
	last = {}
	reviews = frappe.get_list(
		"Professional Review",
		filters={"employee": ("in", employees), "review_date": ("<=", as_of)},
		fields=["employee", "review_date"],
		order_by="employee asc, review_date desc",
	)
	for review in reviews:
		last.setdefault(review.employee, review.review_date)

	# Keep reviews created before the dedicated DocType was introduced in the due-date history.
	legacy_reviews = frappe.get_list(
		"Appraisal",
		filters={
			"employee": ("in", employees),
			"appraisal_type": "Professional Development",
			"docstatus": 1,
		},
		fields=["employee", "end_date", "modified"],
		order_by="employee asc, end_date desc, modified desc",
	)
	for review in legacy_reviews:
		review_date = getdate(review.end_date or review.modified)
		if review_date <= as_of and (
			review.employee not in last or review_date > getdate(last[review.employee])
		):
			last[review.employee] = review_date

	return last


def build_rows(
	employees: dict[str, frappe._dict], last_reviews: dict[str, str], filters: Filters
) -> list[dict]:
	as_of = getdate(filters.get("as_of") or today())
	overdue_only = filters.get("overdue_only", 0)

	data = []
	for name, employee in employees.items():
		# No review yet means the clock has been running since the employee joined.
		last_review = last_reviews.get(name)
		reference = getdate(last_review) if last_review else getdate(employee.date_of_joining)
		if not reference:
			continue

		due_date = add_years(reference, PROFESSIONAL_REVIEW_INTERVAL_YEARS)
		days_overdue = (as_of - getdate(due_date)).days

		if days_overdue > 0:
			status = _("Overdue")
		elif days_overdue > -90:
			status = _("Due soon")
		else:
			status = _("Up to date")

		if overdue_only and days_overdue <= 0:
			continue

		data.append(
			{
				"employee": name,
				"employee_name": employee.employee_name,
				"company": employee.company,
				"department": employee.department,
				"date_of_joining": employee.date_of_joining,
				"last_review_date": last_review,
				"due_date": due_date,
				"days_overdue": max(days_overdue, 0),
				"status": status,
			}
		)

	data.sort(key=lambda row: (-row["days_overdue"], row["employee_name"] or ""))
	return data


def get_report_summary(data: list[dict]) -> list[dict]:
	overdue = sum(1 for row in data if row["status"] == _("Overdue"))
	never_held = sum(1 for row in data if not row["last_review_date"])

	return [
		{"value": len(data), "label": _("Employees"), "datatype": "Int"},
		{
			"value": overdue,
			"label": _("Overdue"),
			"datatype": "Int",
			"indicator": "Red" if overdue else "Green",
		},
		{"value": never_held, "label": _("Never held"), "datatype": "Int"},
	]
