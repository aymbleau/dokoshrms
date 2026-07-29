# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Headcount movements month by month: who joined, who left, and the resulting size.

Turnover is expressed against the *average* headcount over each month rather than
its closing figure. Using the closing figure inflates the rate in a shrinking
month and understates it in a growing one, which is exactly when the number is
being looked at.
"""

import frappe
from frappe import _
from frappe.utils import add_days, add_months, flt, get_first_day, get_last_day, getdate, today

Filters = frappe._dict


def execute(filters: Filters | None = None) -> tuple:
	filters = frappe._dict(filters or {})

	from_date = getdate(filters.get("from_date") or add_months(today(), -11))
	to_date = getdate(filters.get("to_date") or today())

	if to_date < from_date:
		frappe.throw(_("To Date cannot be before From Date."))

	employees = get_employees(filters)
	data = build_rows(employees, from_date, to_date)

	return get_columns(), data, None, get_chart_data(data), get_report_summary(data)


def get_columns() -> list[dict]:
	return [
		{"label": _("Month"), "fieldname": "month", "fieldtype": "Data", "width": 120},
		{"label": _("Opening"), "fieldname": "opening", "fieldtype": "Int", "width": 100},
		{"label": _("Joiners"), "fieldname": "joiners", "fieldtype": "Int", "width": 100},
		{"label": _("Leavers"), "fieldname": "leavers", "fieldtype": "Int", "width": 100},
		{"label": _("Net"), "fieldname": "net", "fieldtype": "Int", "width": 90},
		{"label": _("Closing"), "fieldname": "closing", "fieldtype": "Int", "width": 100},
		{
			"label": _("Turnover (%)"),
			"fieldname": "turnover",
			"fieldtype": "Percent",
			"width": 120,
		},
	]


def get_employees(filters: Filters) -> list[frappe._dict]:
	"""Every employee ever, whatever their current status.

	Leavers must be counted in the month they left, so filtering to Active here
	would silently erase every departure the report exists to show.
	"""
	conditions = {}
	for key in ("company", "department", "designation"):
		if filters.get(key):
			conditions[key] = filters.get(key)

	return frappe.get_all(
		"Employee",
		filters=conditions,
		fields=["name", "date_of_joining", "relieving_date", "status"],
	)


def build_rows(employees: list[frappe._dict], from_date, to_date) -> list[dict]:
	data = []
	cursor = get_first_day(from_date)
	last = get_first_day(to_date)

	while cursor <= last:
		month_end = get_last_day(cursor)

		joiners = sum(
			1 for e in employees if e.date_of_joining and cursor <= getdate(e.date_of_joining) <= month_end
		)
		leavers = sum(
			1 for e in employees if e.relieving_date and cursor <= getdate(e.relieving_date) <= month_end
		)

		# Opening is the previous month's closing point, i.e. the day before this one.
		opening = headcount_on(employees, add_days(cursor, -1))
		closing = headcount_on(employees, month_end)

		# Average of opening and closing: a fair denominator for a month in which the
		# workforce changed size.
		average = (opening + closing) / 2
		turnover = (leavers / average) * 100 if average else 0

		data.append(
			{
				"month": cursor.strftime("%Y-%m"),
				"opening": opening,
				"joiners": joiners,
				"leavers": leavers,
				"net": joiners - leavers,
				"closing": closing,
				"turnover": round(turnover, 2),
			}
		)

		cursor = get_first_day(add_months(cursor, 1))

	return data


def headcount_on(employees: list[frappe._dict], on_date) -> int:
	"""How many people were on the books on a given date."""
	on_date = getdate(on_date)
	count = 0
	for employee in employees:
		if not employee.date_of_joining or getdate(employee.date_of_joining) > on_date:
			continue
		if employee.relieving_date and getdate(employee.relieving_date) <= on_date:
			continue
		count += 1
	return count


def get_chart_data(data: list[dict]) -> dict | None:
	if not data:
		return None

	return {
		"data": {
			"labels": [row["month"] for row in data],
			"datasets": [
				{"name": _("Joiners"), "values": [row["joiners"] for row in data]},
				{"name": _("Leavers"), "values": [-row["leavers"] for row in data]},
				{"name": _("Closing headcount"), "values": [row["closing"] for row in data]},
			],
		},
		"type": "bar",
		"fieldtype": "Int",
	}


def get_report_summary(data: list[dict]) -> list[dict]:
	if not data:
		return []

	total_joiners = sum(row["joiners"] for row in data)
	total_leavers = sum(row["leavers"] for row in data)
	closing = data[-1]["closing"]
	opening = data[0]["opening"]

	average = (opening + closing) / 2
	period_turnover = (total_leavers / average) * 100 if average else 0

	return [
		{"value": closing, "label": _("Headcount"), "datatype": "Int"},
		{"value": total_joiners, "label": _("Joiners"), "datatype": "Int", "indicator": "Green"},
		{"value": total_leavers, "label": _("Leavers"), "datatype": "Int", "indicator": "Red"},
		{
			"value": flt(period_turnover, 2),
			"label": _("Turnover (%)"),
			"datatype": "Percent",
		},
	]
