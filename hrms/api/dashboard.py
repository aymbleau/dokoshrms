# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Employee home dashboard."""

import frappe
from frappe.utils import getdate, today
from frappe.utils.nestedset import get_descendants_of

from hrms.api import get_expense_claims, get_shifts
from hrms.api.approvals import get_approvals_inbox
from hrms.api.leave import get_leave_applications, get_leave_balance_map
from hrms.api.security_utils import _assert_is_manager, _require_employee, _session_employee, _visible_employee_names


@frappe.whitelist()
def get_dashboard() -> dict:
	"""One payload for the /dokosrh home screen.

	Assembled from the existing per-domain endpoints; every section is guarded so
	a user without an Employee, allocations or shifts still gets a usable page.
	"""
	employee = _session_employee()

	leave_balances = {}
	todays_shift = None
	recent_leaves = []
	recent_expenses = []

	if employee:
		leave_balances = get_leave_balance_map() or {}

		todays_shift = _todays_shift()

		try:
			recent_leaves = get_leave_applications(employee, limit=5) or []
		except Exception:
			recent_leaves = []

		try:
			recent_expenses = get_expense_claims(employee, limit=5) or []
		except Exception:
			recent_expenses = []

	approvals = get_approvals_inbox()

	return {
		"employee": employee,
		"leave_balances": leave_balances,
		"todays_shift": todays_shift,
		"recent_leaves": recent_leaves,
		"recent_expenses": recent_expenses,
		"pending_approvals_count": len(approvals),
		"team": _team_overview(),
	}


def _team_overview() -> dict | None:
	"""Team-wide snapshot for the Home screen, scoped to who the caller may see.

	Shown to HR/Admin (who see every employee) and to any manager with at least one
	report. Returns ``None`` for a regular employee with no subtree, so they get no
	team block. Access is enforced by ``_visible_employee_names`` — the queries run
	with ``ignore_permissions`` because the visible set IS the access boundary.
	"""
	visible = _visible_employee_names()  # None == all (HR/Admin)
	if visible is not None and len(visible) <= 1:
		return None

	emp_filters = {"status": "Active"}
	leave_filters = {
		"status": "Approved",
		"from_date": ["<=", getdate(today())],
		"to_date": [">=", getdate(today())],
	}
	if visible is not None:
		emp_filters["name"] = ["in", visible]
		leave_filters["employee"] = ["in", visible]

	headcount = frappe.db.count("Employee", filters=emp_filters)
	on_leave_today = frappe.get_all(
		"Leave Application",
		fields=["employee", "employee_name", "leave_type", "from_date", "to_date"],
		filters=leave_filters,
		order_by="employee_name",
		limit=50,
		ignore_permissions=True,
	)

	return {
		"is_manager_view": True,
		"headcount": headcount,
		"on_leave_today": on_leave_today,
	}


def _todays_shift() -> dict | None:
	"""The employee's active shift covering today, if any."""
	t = getdate(today())
	for shift in get_shifts() or []:
		start = shift.get("start_date")
		end = shift.get("end_date")
		if start and getdate(start) <= t and (not end or getdate(end) >= t):
			return shift
	return None


@frappe.whitelist()
def get_manager_summary():
	"""Manager dashboard summary.

	Authorization: explicit Manager role only (Option A).
	Scope: team members via reports_to hierarchy (descendants only, self excluded).
	A Manager with zero subordinates gets a valid response with team_members=0.
	"""
	_assert_is_manager()
	employee = _require_employee()

	# Manager scope is purely the reports_to subtree (descendants), NOT the HR visibility model.
	# HR roles do not expand Manager scope. ignore_permissions: the "Manager" role holds no
	# doctype permission on Employee, and this subtree is the access boundary.
	team_members = get_descendants_of("Employee", employee, ignore_permissions=True)

	return {
		"team_members": len(team_members),
		"present_today": 0,
		"on_leave_today": 0,
		"pending_approvals": 0,
	}
