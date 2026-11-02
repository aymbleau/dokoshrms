# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Self-service employee planning."""

import frappe
from frappe.utils import getdate

from hrms.api import get_shifts
from hrms.api.leave import get_leave_applications
from hrms.api.security_utils import _require_employee


@frappe.whitelist()
def get_employee_planning(month_start: str, month_end: str) -> dict:
	"""Return leaves and shifts for the current employee in the given month range.

	Used by the employee self-service planning view. Both leaves and shifts are
	filtered to the session user's own Employee record — no employee id is accepted
	from the client, so there is no IDOR surface.
	"""
	employee = _require_employee()

	# Leaves: approved + open (pending) applications overlapping the month
	leaves = get_leave_applications(employee, limit=200) or []
	month_start_dt = getdate(month_start)
	month_end_dt = getdate(month_end)
	filtered_leaves = [
		l for l in leaves if getdate(l.from_date) <= month_end_dt and getdate(l.to_date) >= month_start_dt
	]

	# Shifts: active Shift Assignments overlapping the month
	shifts = get_shifts() or []
	filtered_shifts = [
		s
		for s in shifts
		if getdate(s.start_date) <= month_end_dt and (not s.end_date or getdate(s.end_date) >= month_start_dt)
	]

	return {
		"leaves": filtered_leaves,
		"shifts": filtered_shifts,
	}
