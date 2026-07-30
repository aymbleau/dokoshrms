# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Aggregation endpoints for the Dokos RH (/dokosrh) web frontend.

This module hosts only the screen-shaped endpoints that have no clean single
source today (translations, dashboard, approvals inbox). Everything else reuses
the per-domain endpoints already in ``hrms.api`` (built for the mobile PWA) or
generic Frappe document/list resources.
"""

import frappe
from frappe.query_builder.functions import Count
from frappe.utils import add_months, cint, flt, getdate, now_datetime, today

from hrms.api import (
	get_attendance_requests,
	get_expense_claims,
	get_leave_applications,
	get_leave_balance_map,
	get_shift_requests,
	get_shifts,
)


@frappe.whitelist()
def get_translations() -> dict:
	"""Return translated UI messages for the Dokos RH SPA."""
	return frappe.translate.get_translations_from_apps(frappe.local.lang, ["frappe", "erpnext", "hrms"])


def _session_employee() -> str | None:
	"""Active Employee linked to the session user, or None."""
	return frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"}, "name")


def _require_employee() -> str:
	employee = _session_employee()
	if not employee:
		frappe.throw(
			frappe._("No Employee is linked to your user account. Ask an administrator to set one up."),
			title=frappe._("Action unavailable"),
		)
	return employee


# ---------------------------------------------------------------------------
# Employee visibility
#
# Administrator and HR roles see every employee. Anyone else sees their own
# Employee plus the whole reports_to subtree below them (the people they manage,
# recursively). The dokosrh employee endpoints own this access control: they
# compute the visible set here, then query with ignore_permissions=True.
# ---------------------------------------------------------------------------

# Roles that see every employee, regardless of hierarchy. Mirrors the SPA's
# session.isHR (HR_ROLES in dokosrh/src/data/session.js).
_FULL_ACCESS_ROLES = ("HR Manager", "HR User")


def _sees_all_employees() -> bool:
	if frappe.session.user == "Administrator":
		return True
	return any(role in _FULL_ACCESS_ROLES for role in frappe.get_roles())


def _visible_employee_names() -> list[str] | None:
	"""Employees the session user may see in dokosrh.

	Returns ``None`` to mean "no restriction" (Administrator / HR). Otherwise the
	session employee plus its whole ``reports_to`` subtree (NestedSet
	descendants). A user without an Employee record (and not HR) sees nobody.
	"""
	if _sees_all_employees():
		return None
	employee = _session_employee()
	if not employee:
		return []
	from frappe.utils.nestedset import get_descendants_of

	return [employee, *get_descendants_of("Employee", employee)]


def _assert_can_view_employee(employee: str) -> None:
	visible = _visible_employee_names()
	if visible is not None and employee not in visible:
		frappe.throw(
			frappe._("You are not permitted to view this employee."),
			frappe.PermissionError,
		)


# ---------------------------------------------------------------------------
# Request lifecycle
#
# In HRMS (without a custom workflow) a request is created as a DRAFT
# (docstatus 0) and the approver SUBMITS it after setting the decision status.
# That is exactly what hrms.api.get_filters(for_approval=True) matches, so the
# create / approve / reject helpers below stay consistent with the inbox query.
# ---------------------------------------------------------------------------

# doctype -> (status field, approved value, rejected value). Doctypes absent
# from this map (e.g. Attendance Request) have no decision field: approving just
# submits them.
_APPROVAL_FIELDS = {
	"Leave Application": ("status", "Approved", "Rejected"),
	"Expense Claim": ("approval_status", "Approved", "Rejected"),
	"Shift Request": ("status", "Approved", "Rejected"),
}

# doctype -> field holding the assigned approver's User. Used to authorise the
# caller before they can act on a request.
_APPROVER_FIELDS = {
	"Leave Application": "leave_approver",
	"Expense Claim": "expense_approver",
	"Shift Request": "approver",
}

_OWN_REQUEST_DOCTYPES = (
	"Leave Application",
	"Expense Claim",
	"Shift Request",
	"Attendance Request",
	"Employee Advance",
)


@frappe.whitelist()
def apply_leave(
	leave_type: str,
	from_date: str,
	to_date: str,
	half_day: int = 0,
	half_day_date: str | None = None,
	description: str | None = None,
	leave_approver: str | None = None,
) -> str:
	"""Create a draft Leave Application for the current employee (pending approval)."""
	employee = _require_employee()
	company = frappe.db.get_value("Employee", employee, "company")
	half_day = cint(half_day)
	doc = frappe.get_doc(
		{
			"doctype": "Leave Application",
			"employee": employee,
			"leave_type": leave_type,
			"from_date": from_date,
			"to_date": to_date,
			"half_day": half_day,
			"half_day_date": half_day_date or (from_date if half_day else None),
			"description": description,
			"leave_approver": leave_approver,
			"company": company,
			"status": "Open",
			"posting_date": today(),
		}
	)
	doc.insert()
	return doc.name


@frappe.whitelist()
def create_expense_claim(
	expenses: list | str,
	expense_approver: str | None = None,
	cost_center: str | None = None,
	payable_account: str | None = None,
) -> str:
	"""Create a draft Expense Claim for the current employee (pending approval).

	`expenses` is a list of {expense_date, expense_type, description, amount}.
	"""
	employee = _require_employee()
	company = frappe.db.get_value("Employee", employee, "company")
	if isinstance(expenses, str):
		expenses = frappe.parse_json(expenses)

	doc = frappe.get_doc(
		{
			"doctype": "Expense Claim",
			"employee": employee,
			"company": company,
			"posting_date": today(),
			"expense_approver": expense_approver,
			"cost_center": cost_center,
			"payable_account": payable_account,
			"approval_status": "Draft",
			"expenses": [
				{
					"expense_date": e.get("expense_date") or today(),
					"expense_type": e.get("expense_type"),
					"description": e.get("description"),
					"amount": e.get("amount"),
					"sanctioned_amount": e.get("amount"),
				}
				for e in (expenses or [])
			],
		}
	)
	doc.insert()
	return doc.name


@frappe.whitelist()
def withdraw_request(doctype: str, name: str) -> None:
	"""Withdraw the current employee's own pending request.

	Deletes a draft; cancels a submitted document.
	"""
	if doctype not in _OWN_REQUEST_DOCTYPES:
		frappe.throw(frappe._("Cannot withdraw {0}.").format(doctype))

	employee = _require_employee()
	doc = frappe.get_doc(doctype, name)
	if doc.get("employee") != employee:
		frappe.throw(frappe._("You can only withdraw your own requests."), frappe.PermissionError)

	if doc.docstatus == 1:
		doc.cancel()
	else:
		doc.delete()


@frappe.whitelist()
def approve_request(doctype: str, name: str) -> str:
	"""Approve a pending request (sets the decision status and submits it)."""
	return _decide_request(doctype, name, approve=True)


@frappe.whitelist()
def reject_request(doctype: str, name: str) -> str:
	"""Reject a pending request (sets the decision status and submits it)."""
	return _decide_request(doctype, name, approve=False)


@frappe.whitelist()
def get_checkin_status() -> dict:
	"""Whether web check-in is enabled and what the next punch should be."""
	allowed = bool(frappe.db.get_single_value("HR Settings", "allow_employee_checkin_from_mobile_app"))
	employee = _session_employee()
	last = None
	next_log_type = "IN"
	if employee:
		last = frappe.db.get_value(
			"Employee Checkin",
			{"employee": employee},
			["name", "log_type", "time"],
			order_by="time desc",
			as_dict=True,
		)
		if last and last.log_type == "IN":
			next_log_type = "OUT"

	return {"allowed": allowed, "employee": employee, "last": last, "next_log_type": next_log_type}


@frappe.whitelist()
def employee_checkin(log_type: str, latitude: float | None = None, longitude: float | None = None) -> dict:
	"""Record an Employee Checkin (IN/OUT) for the current employee."""
	if not frappe.db.get_single_value("HR Settings", "allow_employee_checkin_from_mobile_app"):
		frappe.throw(frappe._("Check-in is not enabled."))
	if log_type not in ("IN", "OUT"):
		frappe.throw(frappe._("Invalid check-in type."))

	employee = _require_employee()
	doc = frappe.get_doc(
		{
			"doctype": "Employee Checkin",
			"employee": employee,
			"log_type": log_type,
			"time": now_datetime(),
			"latitude": latitude,
			"longitude": longitude,
		}
	)
	doc.insert()
	return {"name": doc.name, "log_type": doc.log_type, "time": doc.time}


@frappe.whitelist()
def create_attendance_request(
	from_date: str,
	to_date: str,
	reason: str,
	explanation: str | None = None,
	half_day: int = 0,
	half_day_date: str | None = None,
	shift: str | None = None,
) -> str:
	"""Create a draft Attendance Request (Work From Home / On Duty) for the employee."""
	employee = _require_employee()
	company = frappe.db.get_value("Employee", employee, "company")
	half_day = cint(half_day)
	doc = frappe.get_doc(
		{
			"doctype": "Attendance Request",
			"employee": employee,
			"company": company,
			"from_date": from_date,
			"to_date": to_date,
			"reason": reason,
			"explanation": explanation,
			"half_day": half_day,
			"half_day_date": half_day_date or (from_date if half_day else None),
			"shift": shift,
		}
	)
	doc.insert()
	return doc.name


def _assert_can_approve(doc) -> None:
	"""Authorise the caller to decide this request.

	Allowed if they are the request's assigned approver, or hold the HR Manager
	role (HR can act on behalf). This must not rely on the approvals-inbox query
	(client-side / filtered) — the endpoint is callable directly with any name.
	"""
	user = frappe.session.user
	approver_field = _APPROVER_FIELDS.get(doc.doctype)
	if approver_field and doc.get(approver_field) == user:
		return
	if "HR Manager" in frappe.get_roles(user):
		return
	frappe.throw(
		frappe._("Only the assigned approver may decide this request."),
		frappe.PermissionError,
	)


# Doctypes the approvals inbox can act on (decision-field doctypes + the
# approver-submits-only Attendance Request).
_APPROVABLE_DOCTYPES = (*_APPROVAL_FIELDS.keys(), "Attendance Request")


def _decide_request(doctype: str, name: str, approve: bool) -> str:
	if doctype not in _APPROVABLE_DOCTYPES:
		frappe.throw(frappe._("Cannot action {0}.").format(doctype))

	doc = frappe.get_doc(doctype, name)
	_assert_can_approve(doc)

	if doctype in _APPROVAL_FIELDS:
		field, approved_value, rejected_value = _APPROVAL_FIELDS[doctype]
		doc.set(field, approved_value if approve else rejected_value)
		if doc.docstatus == 0:
			doc.submit()
		else:
			doc.save()
		return doc.get(field)

	# No decision field (e.g. Attendance Request): approve = submit, reject = cancel/delete.
	if approve:
		if doc.docstatus == 0:
			doc.submit()
		return "Approved"

	if doc.docstatus == 1:
		doc.cancel()
	else:
		doc.delete()
	return "Rejected"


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
def get_approvals_inbox() -> list[dict]:
	"""Unified list of items pending the current user's approval.

	Spans Leave Application, Expense Claim, Shift Request and Attendance Request,
	reusing each domain's ``for_approval`` query (which already resolves the
	approver/workflow state). Returns a normalised, route-able shape.
	"""
	user = frappe.session.user
	# Exclude the approver's own requests; "" is a harmless sentinel when the
	# approver has no Employee record of their own.
	employee = _session_employee() or ""
	items: list[dict] = []

	def add(rows, doctype, title_field, route_slug):
		for row in rows or []:
			items.append(
				{
					"doctype": doctype,
					"name": row.get("name"),
					"employee": row.get("employee"),
					"employee_name": row.get("employee_name"),
					"title": row.get(title_field),
					"from_date": row.get("from_date"),
					"to_date": row.get("to_date"),
					"status": row.get("status") or row.get("approval_status"),
					"creation": row.get("creation"),
					"route": f"/app/{route_slug}/{row.get('name')}",
				}
			)

	try:
		add(
			get_leave_applications(employee, approver_id=user, for_approval=True),
			"Leave Application",
			"leave_type",
			"leave-application",
		)
	except Exception:
		pass

	try:
		add(
			get_expense_claims(employee, approver_id=user, for_approval=True),
			"Expense Claim",
			"employee_name",
			"expense-claim",
		)
	except Exception:
		pass

	try:
		add(
			get_shift_requests(employee, approver_id=user, for_approval=True),
			"Shift Request",
			"shift_type",
			"shift-request",
		)
	except Exception:
		pass

	try:
		add(
			get_attendance_requests(employee, for_approval=True),
			"Attendance Request",
			"reason",
			"attendance-request",
		)
	except Exception:
		pass

	items.sort(key=lambda d: d.get("creation") or "", reverse=True)
	return items


# ---------------------------------------------------------------------------
# Directory, org chart and subordinate drill-down
# ---------------------------------------------------------------------------

_DIRECTORY_FIELDS = (
	"name",
	"employee_name",
	"designation",
	"department",
	"company",
	"reports_to",
	"user_id",
	"image",
	"status",
)


@frappe.whitelist()
def get_employees() -> list[dict]:
	"""Employees visible to the session user (self + managed subtree; all for HR/Admin)."""
	visible = _visible_employee_names()
	filters = {} if visible is None else {"name": ["in", visible]}
	return frappe.get_list(
		"Employee",
		fields=list(_DIRECTORY_FIELDS),
		filters=filters,
		limit=999999,
		ignore_permissions=True,  # access control is the visibility filter above
		order_by="employee_name asc",
	)


_ORG_NODE_FIELDS = (
	"name as id",
	"employee_name as name",
	"designation as title",
	"image",
	"reports_to",
	"lft",
	"rgt",
)


@frappe.whitelist()
def get_org_children(parent: str | None = None) -> list[dict]:
	"""Org-chart nodes for the Directory, scoped to who the caller may see.

	With no ``parent`` we return the root level: for HR/Admin the org roots
	(employees with no ``reports_to``); for a manager, just themselves (the top
	of their own subtree). With a ``parent`` we return that employee's direct
	reports, restricted to the visible set.
	"""
	from hrms.hr.page.organizational_chart.organizational_chart import get_connections

	visible = _visible_employee_names()  # None == all

	if not parent:
		if visible is None:
			filters = [["status", "=", "Active"], ["reports_to", "in", ["", None]]]
		else:
			if not visible:
				return []
			filters = [["status", "=", "Active"], ["name", "=", _session_employee()]]
	else:
		_assert_can_view_employee(parent)
		filters = [["status", "=", "Active"], ["reports_to", "=", parent]]
		if visible is not None:
			filters.append(["name", "in", visible])

	nodes = frappe.get_all(
		"Employee",
		fields=list(_ORG_NODE_FIELDS),
		filters=filters,
		order_by="employee_name",
		ignore_permissions=True,
	)
	for node in nodes:
		node["connections"] = get_connections(node["id"], node["lft"], node["rgt"])
		node["expandable"] = bool(node["connections"])
	return nodes


@frappe.whitelist()
def set_reports_to(employee: str, reports_to: str | None = None) -> dict:
	"""Reassign an employee's manager (``reports_to``) from the org chart.

	HR/Admin only — this is the write side of the dokosrh org-chart drag-and-drop.
	``reports_to`` may be empty to promote the employee to a top-level node. Cyclic
	moves (making the employee report to one of its own descendants) are rejected.
	Saving the Employee rebuilds the NestedSet ``lft``/``rgt`` so the tree stays
	consistent.
	"""
	if not _sees_all_employees():
		frappe.throw(
			frappe._("You are not permitted to change reporting relationships."),
			frappe.PermissionError,
		)

	reports_to = reports_to or None
	if reports_to == employee:
		frappe.throw(frappe._("An employee cannot report to themselves."))

	doc = frappe.get_doc("Employee", employee)
	if (doc.reports_to or None) == reports_to:
		return {"employee": employee, "reports_to": reports_to}

	if reports_to:
		if not frappe.db.exists("Employee", reports_to):
			frappe.throw(frappe._("Manager {0} does not exist.").format(reports_to))
		from frappe.utils.nestedset import get_descendants_of

		if reports_to in get_descendants_of("Employee", employee):
			frappe.throw(
				frappe._("Cannot make {0} report to one of its own reports.").format(doc.employee_name)
			)

	doc.reports_to = reports_to
	doc.save(ignore_permissions=True)  # access control is the HR/Admin gate above
	return {"employee": employee, "reports_to": reports_to}


# Read-only display fields for the subordinate drill-down lists.
_LEAVE_FIELDS = (
	"name",
	"posting_date",
	"leave_type",
	"status",
	"from_date",
	"to_date",
	"total_leave_days",
)
_EXPENSE_FIELDS = (
	"name",
	"posting_date",
	"approval_status",
	"status",
	"total_claimed_amount",
	"currency",
)
_ATTENDANCE_REQUEST_FIELDS = (
	"name",
	"reason",
	"from_date",
	"to_date",
	"docstatus",
	"creation",
)


def _list_for_employee(doctype: str, employee: str, fields: tuple, order_by: str) -> list[dict]:
	"""Recent (non-cancelled) documents of ``doctype`` for one employee."""
	return frappe.get_list(
		doctype,
		filters={"employee": employee, "docstatus": ["!=", 2]},
		fields=list(fields),
		order_by=order_by,
		limit=20,
		ignore_permissions=True,
	)


@frappe.whitelist()
def get_employee_profile(employee: str) -> dict:
	"""Read-only profile + recent activity for an employee the caller may view."""
	_assert_can_view_employee(employee)

	info = frappe.db.get_value("Employee", employee, list(_DIRECTORY_FIELDS), as_dict=True)

	leaves: list[dict] = []
	expenses: list[dict] = []
	attendance_requests: list[dict] = []

	leave_balances = get_leave_balance_map(employee) or {}
	try:
		leaves = _list_for_employee("Leave Application", employee, _LEAVE_FIELDS, "posting_date desc")
	except Exception:
		leaves = []
	try:
		expenses = _list_for_employee("Expense Claim", employee, _EXPENSE_FIELDS, "posting_date desc")
	except Exception:
		expenses = []
	try:
		attendance_requests = _list_for_employee(
			"Attendance Request", employee, _ATTENDANCE_REQUEST_FIELDS, "creation desc"
		)
	except Exception:
		attendance_requests = []

	return {
		"employee": info,
		"leave_balances": leave_balances,
		"leaves": leaves,
		"expenses": expenses,
		"attendance_requests": attendance_requests,
	}


# ---------------------------------------------------------------------------
# My Profile settings dialog
#
# The /dokosrh "My Profile" entry opens a tabbed settings dialog (Frappe CRM /
# Builder style): a curated "User" tab, then one tab per Employee Tab Break with
# every field the caller may read. Writable fields are editable, the rest are
# shown disabled. Both read and save operate ONLY on the session user's own User
# and Employee records (names are derived from frappe.session.user, never taken
# from the client) so there is no IDOR surface. Saves are clamped to the User
# allow-list and the permission-derived Employee writable set.
# ---------------------------------------------------------------------------

# Curated, self-editable User fields for the dialog's first tab (display order).
_USER_TAB_FIELDS = (
	"first_name",
	"last_name",
	"full_name",
	"email",
	"username",
	"language",
	"time_zone",
	"phone",
	"mobile_no",
	"gender",
	"birth_date",
	"location",
	"bio",
	"user_image",
)

# Rendered disabled: full_name is computed from first/last; email is the login.
_USER_READONLY = frozenset({"full_name", "email"})

# Fieldtypes the dialog can render/edit. Everything else (Table, Section/Column/
# Tab Break, HTML, Button, Geolocation, Signature, Code, Attach Image, …) is
# skipped — Attach Image (user_image) shows as the avatar, not as an editor.
_EDITABLE_FIELD_TYPES = frozenset(
	{
		"Data",
		"Phone",
		"Select",
		"Link",
		"Small Text",
		"Text",
		"Long Text",
		"Check",
		"Int",
		"Float",
		"Currency",
		"Date",
		"Datetime",
		"Time",
	}
)


def _field_descriptor(df, value, writable: bool) -> dict:
	"""A single form field for the settings dialog (metadata + current value)."""
	return {
		"fieldname": df.fieldname,
		"label": frappe._(df.label) if df.label else df.fieldname,
		"fieldtype": df.fieldtype,
		"options": df.options,
		"reqd": cint(df.reqd),
		"read_only": bool(cint(df.read_only) or not writable),
		"value": value,
	}


def _employee_tabs(employee: str) -> list[dict]:
	"""Employee fields grouped by Tab Break, filtered to the caller's readable set."""
	meta = frappe.get_meta("Employee")
	doc = frappe.get_doc("Employee", employee)
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))
	writable = set(meta.get_permitted_fieldnames(permission_type="write"))

	tabs: list[dict] = []
	current: dict | None = None
	for df in meta.fields:
		if df.fieldtype == "Tab Break":
			current = {"label": frappe._(df.label) if df.label else df.fieldname, "fields": []}
			tabs.append(current)
			continue
		if df.fieldtype not in _EDITABLE_FIELD_TYPES:  # skips Section/Column Break, Table, …
			continue
		if df.hidden or df.fieldname not in readable:
			continue
		if current is None:  # fields appearing before the first Tab Break
			current = {"label": frappe._("Details"), "fields": []}
			tabs.append(current)
		current["fields"].append(_field_descriptor(df, doc.get(df.fieldname), df.fieldname in writable))

	return [tab for tab in tabs if tab["fields"]]  # drop empty tabs


@frappe.whitelist()
def get_profile_settings() -> dict:
	"""Field schema + current values for the My Profile settings dialog.

	Always the SESSION user's own User and Employee — no id is accepted from the
	client. ``employee_name`` is None (and ``employee_tabs`` empty) when the user
	is not linked to an Employee.
	"""
	user_name = frappe.session.user
	user_meta = frappe.get_meta("User")
	user_doc = frappe.get_doc("User", user_name)
	user_fields = []
	for fieldname in _USER_TAB_FIELDS:
		df = user_meta.get_field(fieldname)
		if not df:
			continue
		user_fields.append(_field_descriptor(df, user_doc.get(fieldname), fieldname not in _USER_READONLY))

	employee = _session_employee()
	return {
		"user": {"name": user_name, "label": frappe._("User"), "fields": user_fields},
		"employee_name": employee,
		"employee_tabs": _employee_tabs(employee) if employee else [],
	}


@frappe.whitelist()
def save_profile_settings(user_values: dict | None = None, employee_values: dict | None = None) -> dict:
	"""Persist edits to the session user's own User + Employee.

	Only fields the caller may write are applied; anything else in the payload is
	silently ignored. The endpoint owns access control, so it saves with
	ignore_permissions=True after clamping the payload.
	"""
	user_values = frappe.parse_json(user_values) if user_values else {}
	employee_values = frappe.parse_json(employee_values) if employee_values else {}

	# User: restrict to the curated, self-editable allow-list.
	allowed_user = set(_USER_TAB_FIELDS) - set(_USER_READONLY)
	user_doc = frappe.get_doc("User", frappe.session.user)
	changed = False
	for fieldname, value in user_values.items():
		if fieldname in allowed_user:
			user_doc.set(fieldname, value)
			changed = True
	if changed:
		user_doc.save(ignore_permissions=True)

	# Employee: restrict to the permission-derived writable set of the OWN record.
	employee = _session_employee()
	if employee and employee_values:
		emp_meta = frappe.get_meta("Employee")
		writable = set(emp_meta.get_permitted_fieldnames(permission_type="write"))
		emp_doc = frappe.get_doc("Employee", employee)
		emp_changed = False
		for fieldname, value in employee_values.items():
			df = emp_meta.get_field(fieldname)
			if df and fieldname in writable and df.fieldtype in _EDITABLE_FIELD_TYPES:
				emp_doc.set(fieldname, value)
				emp_changed = True
		if emp_changed:
			emp_doc.save(ignore_permissions=True)

	return {"ok": True}


# ---------------------------------------------------------------------------
# Area pages: generic form schema + config-master / Single settings
#
# The /dokosrh area pages (Recruitment, Leaves, …) show transactions and core
# masters as TABS (listed/created/edited directly through generic Frappe
# document/list resources, which Frappe permission-checks). The "Setup" gear on
# each area edits Type/Category/Template config masters and Single settings via
# the dialogs below.
#
# The two generic, doctype-parameterised endpoints (``get_doctype_form_fields``
# and the Single-settings pair) are guarded two ways: the ``doctype`` argument
# must be in an explicit HRMS allow-list (no arbitrary-doctype introspection),
# AND the caller must hold the matching Frappe permission. They never use
# ignore_permissions.
# ---------------------------------------------------------------------------

# DocTypes whose create/edit form schema the area pages may request. Explicit on
# purpose: a curated HR/Recruitment set, never a wildcard. New areas extend this.
_AREA_FORM_DOCTYPES = frozenset(
	{
		# Recruitment
		"Staffing Plan",
		"Job Requisition",
		"Job Opening",
		"Job Applicant",
		"Job Offer",
		"Interview",
		"Interview Feedback",
		"Employee Referral",
		"Appointment Letter",
		# Recruitment config masters (Setup dialog)
		"Interview Type",
		"Interview Round",
		"Job Applicant Source",
		"Appointment Letter Template",
		"Job Offer Term Template",
		# Leaves
		"Leave Application",
		"Leave Allocation",
		"Leave Policy Assignment",
		"Compensatory Leave Request",
		"Leave Encashment",
		"Holiday List",
		# Leaves config masters (Setup dialog)
		"Leave Type",
		"Leave Period",
		"Leave Policy",
		"Leave Block List",
		# Shift & Attendance
		"Attendance",
		"Attendance Request",
		"Employee Checkin",
		"Shift Assignment",
		"Shift Request",
		"Timesheet",
		"Overtime Slip",
		# Shift & Attendance config masters (Setup dialog)
		"Shift Type",
		"Shift Location",
		"Activity Type",
		"Overtime Type",
		# People (HR Setup)
		"Employee",
		"Department",
		"Designation",
		# People config masters (Setup dialog)
		"Employee Group",
		"Employee Grade",
		"Branch",
		"Employment Type",
		"Identification Document Type",
		# People — employee document vault
		"Employee Document",
		"Employee Document Type",
		# Expenses
		"Expense Claim",
		"Employee Advance",
		"Travel Request",
		"Vehicle Log",
		# Expenses config masters (Setup dialog)
		"Expense Claim Type",
		"Purpose of Travel",
		"Vehicle Service Item",
		# Lifecycle (Tenure)
		"Employee Onboarding",
		"Employee Transfer",
		"Employee Promotion",
		"Employee Separation",
		"Exit Interview",
		"Employee Grievance",
		"Training Event",
		# Lifecycle config masters (Setup dialog)
		"Employee Onboarding Template",
		"Employee Separation Template",
		"Grievance Type",
		"Employment Contract Type",
		"Training Program",
		# Performance
		"Appraisal",
		"Goal",
		"Employee Performance Feedback",
		# Performance config masters (Setup dialog)
		"Appraisal Cycle",
		"Appraisal Template",
		"KRA",
		"Employee Feedback Criteria",
		# Performance — 360 campaigns
		"Feedback Campaign",
		# Skills
		"Employee Skill Map",
		"Job Profile",
		# Skills config masters (Setup dialog)
		"Skill",
		"Skill Category",
		"Skill Proficiency Level",
		# Talent (career & succession)
		"Succession Plan",
		"Talent Review",
		"Talent Pool",
		# Training
		"Training Request",
		"Training Plan",
		"Training Result",
		"Training Feedback",
	}
)

# Single (issingle) settings doctypes editable from an area Setup gear.
_AREA_SINGLE_DOCTYPES = frozenset(
	{
		"HR Settings",
	}
)


def _assert_area_doctype(doctype: str, allowed: frozenset, perm: str, doc: str | None = None) -> None:
	"""Gate a doctype-parameterised area endpoint: allow-list + Frappe permission.

	When ``doc`` is given the permission is checked against that specific record so
	User-Permission restrictions are honoured (guards the IDOR surface of reading an
	individual document's field values).
	"""
	if doctype not in allowed:
		frappe.throw(
			frappe._("{0} is not available here.").format(doctype),
			frappe.PermissionError,
		)
	if not frappe.has_permission(doctype, ptype=perm, doc=doc):
		raise frappe.PermissionError


def _assert_hr_area() -> None:
	"""Gate the HR-only area summary endpoints (mirrors the SPA's requiresHR routes)."""
	if not _sees_all_employees():
		raise frappe.PermissionError


def _form_field_descriptors(meta, doc=None) -> list[dict]:
	"""Editable, non-hidden scalar form fields for a create/edit dialog, in order.

	Reuses ``_field_descriptor``. ``doc`` (optional) seeds current values for edit;
	for a blank create form the values are None. Layout breaks, tables and other
	non-editable fieldtypes are skipped, mirroring the My Profile dialog.
	"""
	writable = set(meta.get_permitted_fieldnames(permission_type="write"))
	fields = []
	for df in meta.fields:
		if df.fieldtype not in _EDITABLE_FIELD_TYPES:
			continue
		if df.hidden:
			continue
		value = doc.get(df.fieldname) if doc else None
		fields.append(_field_descriptor(df, value, df.fieldname in writable))
	return fields


def _child_table_descriptors(meta, doc=None) -> list[dict]:
	"""Editable child-table (grid) specs for the form dialog.

	One entry per non-hidden Table field: its column descriptors (the child
	doctype's editable scalar fields) and, for edit, the current rows. Lets the
	generic dialog handle config/transactions that require child rows (Leave
	Policy details, Appraisal Template goals, …).
	"""
	# Table fields are NOT returned by get_permitted_fieldnames, so a child table's
	# writability is judged by its own read_only/permlevel (the caller's doctype-level
	# write permission is already checked by the endpoint).
	tables = []
	for df in meta.fields:
		if df.fieldtype != "Table" or df.hidden or not df.options:
			continue
		child_meta = frappe.get_meta(df.options)
		columns = [
			_field_descriptor(cdf, None, True)
			for cdf in child_meta.fields
			if cdf.fieldtype in _EDITABLE_FIELD_TYPES and not cdf.hidden
		]
		colnames = [c["fieldname"] for c in columns]
		rows = []
		if doc:
			for child in doc.get(df.fieldname) or []:
				rows.append({fn: child.get(fn) for fn in colnames})
		tables.append(
			{
				"fieldname": df.fieldname,
				"label": frappe._(df.label) if df.label else df.fieldname,
				"child_doctype": df.options,
				"reqd": cint(df.reqd),
				"read_only": bool(cint(df.read_only) or df.permlevel),
				"columns": columns,
				"rows": rows,
			}
		)
	return tables


@frappe.whitelist()
def get_doctype_form_fields(doctype: str, name: str | None = None) -> dict:
	"""Field schema (and, for ``name``, current values) for an area create/edit dialog.

	Restricted to the HR/Recruitment ``_AREA_FORM_DOCTYPES`` allow-list and the
	caller's read permission. Used by the generic ResourceFormDialog for the long
	tail of simple masters; rich transactions use bespoke dialogs instead.
	"""
	# For edit (name given) the permission is checked against that record, so a
	# User-Permission-restricted caller cannot read another record's values.
	_assert_area_doctype(doctype, _AREA_FORM_DOCTYPES, "read", doc=name)
	meta = frappe.get_meta(doctype)
	doc = frappe.get_doc(doctype, name) if name else None
	return {
		"doctype": doctype,
		"name": name,
		"title_field": meta.title_field or "name",
		"is_submittable": bool(meta.is_submittable),
		"docstatus": doc.docstatus if doc else 0,
		"fields": _form_field_descriptors(meta, doc),
		"child_tables": _child_table_descriptors(meta, doc),
	}


@frappe.whitelist()
def save_area_doc(
	doctype: str,
	name: str | None = None,
	values: dict | str | None = None,
	children: dict | str | None = None,
) -> dict:
	"""Create or update an allow-listed area document, including its child tables.

	Loads the existing record on edit (so fields the dialog doesn't expose are
	preserved — a partial ``frappe.client.save`` would blank them) and clamps every
	scalar/child value to the caller's writable, editable-type fields. Permission is
	checked (write, against the record on edit); the normal insert/save then enforces
	Frappe's rules — no ignore_permissions.
	"""
	_assert_area_doctype(doctype, _AREA_FORM_DOCTYPES, "write", doc=name)
	values = frappe.parse_json(values) if values else {}
	children = frappe.parse_json(children) if children else {}

	meta = frappe.get_meta(doctype)
	writable = set(meta.get_permitted_fieldnames(permission_type="write"))
	doc = frappe.get_doc(doctype, name) if name else frappe.new_doc(doctype)

	for fieldname, value in values.items():
		df = meta.get_field(fieldname)
		if df and fieldname in writable and df.fieldtype in _EDITABLE_FIELD_TYPES:
			doc.set(fieldname, value)

	for table_fieldname, rows in children.items():
		df = meta.get_field(table_fieldname)
		# Tables aren't in `writable`; gate on the table field's own read_only/permlevel.
		if not df or df.fieldtype != "Table" or cint(df.read_only) or df.permlevel:
			continue
		child_meta = frappe.get_meta(df.options)
		cleaned = []
		for row in rows or []:
			crow = {
				cfn: cval
				for cfn, cval in row.items()
				if child_meta.get_field(cfn) and child_meta.get_field(cfn).fieldtype in _EDITABLE_FIELD_TYPES
			}
			if crow:
				cleaned.append(crow)
		doc.set(table_fieldname, cleaned)

	if name:
		doc.save()
	else:
		doc.insert()
	return {"name": doc.name}


@frappe.whitelist()
def get_single_settings(doctype: str) -> dict:
	"""Field schema + current values for an allow-listed Single settings doctype."""
	_assert_area_doctype(doctype, _AREA_SINGLE_DOCTYPES, "read")
	meta = frappe.get_meta(doctype)
	doc = frappe.get_single(doctype)
	return {"doctype": doctype, "fields": _form_field_descriptors(meta, doc)}


@frappe.whitelist()
def save_single_settings(doctype: str, values: dict | str | None = None) -> dict:
	"""Persist edits to an allow-listed Single settings doctype.

	Clamps the payload to the caller's writable, editable-type fields; anything
	else is ignored. Requires write permission on the Single.
	"""
	_assert_area_doctype(doctype, _AREA_SINGLE_DOCTYPES, "write")
	values = frappe.parse_json(values) if values else {}

	meta = frappe.get_meta(doctype)
	writable = set(meta.get_permitted_fieldnames(permission_type="write"))
	doc = frappe.get_single(doctype)
	changed = False
	for fieldname, value in values.items():
		df = meta.get_field(fieldname)
		if df and fieldname in writable and df.fieldtype in _EDITABLE_FIELD_TYPES:
			doc.set(fieldname, value)
			changed = True
	if changed:
		doc.save()
	return {"ok": True}


# ---------------------------------------------------------------------------
# Recruitment area summary widgets
# ---------------------------------------------------------------------------


@frappe.whitelist()
def get_recruitment_summary() -> dict:
	"""Number-card figures for the Recruitment area header.

	Read-only counts via permission-checked ``frappe.db.count`` (the caller needs
	read on each doctype; HR roles do). Returns a flat dict the SPA renders as
	SummaryWidget cards.
	"""
	_assert_hr_area()
	month_start = getdate(today()).replace(day=1)

	open_openings = frappe.db.count("Job Opening", {"status": "Open"})
	applicants_this_month = frappe.db.count("Job Applicant", {"creation": [">=", month_start]})
	open_interviews = frappe.db.count("Interview", {"status": "Pending"})
	offers_this_month = frappe.db.count("Job Offer", {"creation": [">=", month_start]})

	return {
		"open_openings": open_openings,
		"applicants_this_month": applicants_this_month,
		"open_interviews": open_interviews,
		"offers_this_month": offers_this_month,
	}


@frappe.whitelist()
def get_leaves_summary() -> dict:
	"""Number-card figures for the Leaves area header."""
	_assert_hr_area()
	t = getdate(today())
	month_start = t.replace(day=1)

	on_leave_today = frappe.db.count(
		"Leave Application",
		{"status": "Approved", "from_date": ["<=", t], "to_date": [">=", t], "docstatus": 1},
	)
	pending_applications = frappe.db.count("Leave Application", {"status": "Open", "docstatus": 0})
	allocations_this_month = frappe.db.count("Leave Allocation", {"creation": [">=", month_start]})
	encashments_this_month = frappe.db.count("Leave Encashment", {"creation": [">=", month_start]})

	return {
		"on_leave_today": on_leave_today,
		"pending_applications": pending_applications,
		"allocations_this_month": allocations_this_month,
		"encashments_this_month": encashments_this_month,
	}


@frappe.whitelist()
def get_attendance_summary() -> dict:
	"""Number-card figures for the Shift & Attendance area header."""
	_assert_hr_area()
	t = getdate(today())
	present_today = frappe.db.count("Attendance", {"attendance_date": t, "status": "Present", "docstatus": 1})
	absent_today = frappe.db.count("Attendance", {"attendance_date": t, "status": "Absent", "docstatus": 1})
	pending_requests = frappe.db.count("Attendance Request", {"docstatus": 0})
	checkins_today = frappe.db.count("Employee Checkin", {"time": [">=", t]})

	return {
		"present_today": present_today,
		"absent_today": absent_today,
		"pending_requests": pending_requests,
		"checkins_today": checkins_today,
	}


@frappe.whitelist()
def get_people_summary() -> dict:
	"""Number-card figures for the People (HR Setup) area header."""
	_assert_hr_area()
	t = getdate(today())
	year_start = t.replace(month=1, day=1)

	total_employees = frappe.db.count("Employee", {"status": "Active"})
	departments = frappe.db.count("Department")
	designations = frappe.db.count("Designation")
	new_this_year = frappe.db.count("Employee", {"date_of_joining": [">=", year_start]})

	return {
		"total_employees": total_employees,
		"departments": departments,
		"designations": designations,
		"new_this_year": new_this_year,
	}


@frappe.whitelist()
def get_expenses_summary() -> dict:
	"""Number-card figures for the Expenses area header."""
	_assert_hr_area()
	month_start = getdate(today()).replace(day=1)

	pending_claims = frappe.db.count("Expense Claim", {"approval_status": "Draft", "docstatus": 0})
	approved_this_month = frappe.db.count(
		"Expense Claim", {"approval_status": "Approved", "posting_date": [">=", month_start]}
	)
	advances_this_month = frappe.db.count("Employee Advance", {"creation": [">=", month_start]})
	travel_pending = frappe.db.count("Travel Request", {"docstatus": 0})

	return {
		"pending_claims": pending_claims,
		"approved_this_month": approved_this_month,
		"advances_this_month": advances_this_month,
		"travel_pending": travel_pending,
	}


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


@frappe.whitelist()
def get_skills_summary() -> dict:
	"""Number-card figures for the Skills area header.

	``employees_with_gaps`` runs the same comparison as the Skill Gap Analysis report
	rather than a second implementation of it, so the card and the report can never
	disagree.
	"""
	_assert_hr_area()

	from hrms.hr.report.skill_gap_analysis.skill_gap_analysis import execute as skill_gap

	_columns, gaps, *_rest = skill_gap(frappe._dict(only_gaps=1))

	return {
		"skills": frappe.db.count("Skill"),
		"job_profiles": frappe.db.count("Job Profile", {"is_active": 1}),
		"employees_with_gaps": len({row["employee"] for row in gaps}),
		"essential_gaps": sum(1 for row in gaps if row["is_essential"]),
	}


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
def get_my_documents() -> dict:
	"""The session user's own vault, both sides, plus what is still missing.

	Reads through the ordinary permission stack (no ignore_permissions), so the
	row-level rules on Employee Document are what decide the contents — including
	hiding confidential documents from the employee they concern.
	"""
	employee = _session_employee()
	if not employee:
		return {"employee": None, "documents": [], "missing": []}

	from hrms.hr.doctype.employee_document.employee_document import (
		get_missing_mandatory_documents,
	)

	documents = frappe.get_list(
		"Employee Document",
		filters={"employee": employee},
		fields=[
			"name",
			"document_type",
			"side",
			"file",
			"valid_from",
			"valid_until",
			"uploaded_by",
			"creation",
		],
		order_by="side asc, creation desc",
	)

	# Only the employee's own side is actionable by them; employer documents are
	# produced by the company, so listing them as "missing" would be misleading.
	missing = [row for row in get_missing_mandatory_documents(employee) if row.get("side") == "Employee"]

	return {"employee": employee, "documents": documents, "missing": missing}


@frappe.whitelist()
def get_training_summary() -> dict:
	"""Number-card figures for the Training area header.

	``budget_utilisation`` is averaged across active plans weighted by envelope size,
	so one small over-spent plan cannot make the whole year look overrun.
	"""
	_assert_hr_area()
	year_start = getdate(today()).replace(month=1, day=1)

	plans = frappe.get_all(
		"Training Plan",
		filters={"status": "Active"},
		fields=["total_budget", "committed_amount", "spent_amount"],
	)
	total_budget = sum(flt(plan.total_budget) for plan in plans)
	consumed = sum(max(flt(plan.committed_amount), flt(plan.spent_amount)) for plan in plans)

	return {
		"open_requests": frappe.db.count("Training Request", {"status": "Open"}),
		"approved_requests": frappe.db.count("Training Request", {"status": "Approved"}),
		"events_this_year": frappe.db.count("Training Event", {"start_time": (">=", year_start)}),
		"budget_utilisation": round((consumed / total_budget) * 100) if total_budget else 0,
	}


@frappe.whitelist()
def get_skill_gap(
	department: str | None = None,
	designation: str | None = None,
	job_profile: str | None = None,
	employee: str | None = None,
	essential_only: int | None = 0,
	limit: int | None = 200,
) -> dict:
	"""Skill gap rows for the Skills area, straight from the report.

	Delegating to the report keeps one implementation of the comparison. The result
	is capped because the area renders a table, not a paginated list — ``truncated``
	tells the UI to say so rather than silently showing a partial picture.
	"""
	_assert_hr_area()

	from hrms.hr.report.skill_gap_analysis.skill_gap_analysis import execute as skill_gap

	_columns, rows, _msg, _chart, summary = skill_gap(
		frappe._dict(
			department=department,
			designation=designation,
			job_profile=job_profile,
			employee=employee,
			essential_only=cint(essential_only),
			only_gaps=1,
		)
	)

	limit = cint(limit) or 200
	return {
		"rows": rows[:limit],
		"total": len(rows),
		"truncated": len(rows) > limit,
		"summary": summary,
	}


@frappe.whitelist()
def get_nine_box(review_cycle: str | None = None) -> dict:
	"""The nine-box grid: every cell, with the employees sitting in it.

	Cells are returned even when empty so the grid always renders 3x3 — an empty
	quadrant is itself a finding in a talent review.
	"""
	_assert_hr_area()

	from hrms.hr.doctype.talent_review.talent_review import NINE_BOX_CELLS

	filters = {"review_cycle": review_cycle} if review_cycle else {}
	reviews = frappe.get_all(
		"Talent Review",
		filters=filters,
		fields=[
			"name",
			"employee",
			"employee_name",
			"department",
			"performance_rating",
			"potential_rating",
			"nine_box_cell",
			"is_high_potential",
		],
		order_by="employee_name asc",
	)

	by_cell = {}
	for review in reviews:
		by_cell.setdefault(review.nine_box_cell, []).append(review)

	cells = [
		{
			"performance": performance,
			"potential": potential,
			"label": label,
			"employees": by_cell.get(label, []),
			"count": len(by_cell.get(label, [])),
		}
		for (performance, potential), label in NINE_BOX_CELLS.items()
	]

	return {
		"cells": cells,
		"total": len(reviews),
		"cycles": frappe.get_all("Appraisal Cycle", pluck="name", order_by="start_date desc"),
	}


@frappe.whitelist()
def get_talent_summary() -> dict:
	"""Number-card figures for the Talent area header.

	``exposed_key_positions`` is the figure worth acting on: key positions with no
	active plan naming an immediately-ready successor.
	"""
	_assert_hr_area()

	from hrms.hr.doctype.succession_plan.succession_plan import get_unprotected_key_positions

	return {
		"key_positions": frappe.db.count("Job Profile", {"is_key_position": 1, "is_active": 1}),
		"succession_plans": frappe.db.count("Succession Plan", {"status": "Active"}),
		"exposed_key_positions": len(get_unprotected_key_positions()),
		"high_potentials": frappe.db.count("Talent Review", {"is_high_potential": 1}),
	}
