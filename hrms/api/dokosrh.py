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
from frappe.utils import add_months, cint, flt, getdate, now_datetime, today, add_days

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


# ---------------------------------------------------------------------------
# Employee file
#
# The one screen that recaps everything HR holds about a person. Two endpoints:
# a cheap manifest (identity + per-tab counts) and a per-tab loader, because
# fanning out over ~30 doctypes in a single payload would stall a page most
# people open to read one tab.
#
# _EMPLOYEE_FILE_TABS is the security boundary for the loader: the client names a
# TAB KEY, never a doctype and never a filter. Row-level access is
# _assert_can_view_employee (self + reports_to subtree, or everything for HR) —
# the dokosrh rule, which is why these lists cannot be built client-side from
# frappe.client.get_list: that would return rows for any employee an HR User can
# read, ignoring the hierarchy.
#
# Payroll is absent by construction: no Payroll doctype appears in any panel.
# ---------------------------------------------------------------------------


def _panel(doctype: str, label: str, fields: str, order_by: str, field: str = "employee") -> dict:
	"""One list on an employee-file tab. ``field`` is the Link back to Employee."""
	return {
		"doctype": doctype,
		"label": label,  # translated at render time, not at import time
		"fields": fields.split(","),
		"order_by": order_by,
		"field": field,
	}


_FILE_PANELS = {
	"contract": (
		_panel(
			"Employment Contract",
			"Contracts",
			"name,contract_type,designation,weekly_working_hours,date_of_joining,relieving_date",
			"date_of_joining desc",
		),
		_panel(
			"Employee Onboarding",
			"Onboarding",
			"name,date_of_joining,boarding_status,company",
			"date_of_joining desc",
		),
		_panel("Employee Promotion", "Promotions", "name,promotion_date,company", "promotion_date desc"),
		_panel(
			"Employee Transfer",
			"Transfers",
			"name,transfer_date,new_company,department",
			"transfer_date desc",
		),
		_panel(
			"Employee Separation",
			"Separation",
			"name,resignation_letter_date,boarding_status",
			"resignation_letter_date desc",
		),
		_panel("Exit Interview", "Exit interview", "name,date,status,employee_status", "date desc"),
		_panel(
			"Full and Final Statement",
			"Full & final",
			"name,transaction_date,status,total_payable_amount",
			"transaction_date desc",
		),
	),
	"leave": (
		_panel(
			"Leave Application",
			"Leave requests",
			"name,leave_type,from_date,to_date,total_leave_days,status",
			"from_date desc",
		),
		_panel(
			"Leave Allocation",
			"Allocations",
			"name,leave_type,from_date,to_date,total_leaves_allocated",
			"from_date desc",
		),
		_panel(
			"Leave Policy Assignment",
			"Policy assignments",
			"name,leave_policy,effective_from,effective_to",
			"effective_from desc",
		),
		_panel(
			"Compensatory Leave Request",
			"Compensatory requests",
			"name,leave_type,work_from_date,work_end_date",
			"work_from_date desc",
		),
		_panel(
			"Leave Encashment",
			"Encashments",
			"name,leave_type,encashment_date,encashment_amount,status",
			"encashment_date desc",
		),
	),
	"attendance": (
		_panel(
			"Attendance",
			"Attendance",
			"name,attendance_date,status,working_hours,shift",
			"attendance_date desc",
		),
		_panel(
			"Attendance Request",
			"Attendance requests",
			"name,from_date,to_date,reason,docstatus",
			"from_date desc",
		),
		_panel("Employee Checkin", "Check-ins", "name,log_type,time,shift", "time desc"),
		_panel(
			"Shift Assignment",
			"Shift assignments",
			"name,shift_type,start_date,end_date,status",
			"start_date desc",
		),
		_panel(
			"Shift Request", "Shift requests", "name,shift_type,from_date,to_date,status", "from_date desc"
		),
		_panel(
			"Overtime Slip",
			"Overtime",
			"name,posting_date,start_date,end_date,total_overtime_duration",
			"posting_date desc",
		),
		_panel("Timesheet", "Timesheets", "name,start_date,end_date,total_hours,status", "start_date desc"),
	),
	"expenses": (
		_panel(
			"Expense Claim",
			"Expense claims",
			"name,posting_date,total_claimed_amount,total_amount_reimbursed,approval_status,currency",
			"posting_date desc",
		),
		_panel(
			"Employee Advance",
			"Advances",
			"name,posting_date,purpose,advance_amount,claimed_amount,status,currency",
			"posting_date desc",
		),
		_panel("Travel Request", "Travel requests", "name,travel_type,purpose_of_travel", "creation desc"),
		_panel("Vehicle Log", "Vehicle logs", "name,date,license_plate,odometer", "date desc"),
	),
	"performance": (
		_panel(
			"Appraisal",
			"Appraisals",
			"name,appraisal_cycle,appraisal_type,total_score,self_score,final_score",
			"creation desc",
		),
		_panel("Goal", "Goals", "name,goal_name,start_date,end_date,progress,status", "end_date desc"),
		_panel(
			"Employee Performance Feedback",
			"Feedback received",
			"name,reviewer_name,reviewer_relationship,total_score,added_on",
			"added_on desc",
		),
		_panel(
			"Employee Performance Feedback",
			"Feedback given",
			"name,employee_name,total_score,added_on",
			"added_on desc",
			field="reviewer",
		),
		_panel(
			"Feedback Campaign", "360° campaigns", "name,appraisal_cycle,due_date,status", "due_date desc"
		),
	),
	"training": (
		_panel(
			"Training Request",
			"Training needs",
			"name,request_date,training_program,linked_skill,priority,status",
			"request_date desc",
		),
		_panel(
			"Training Feedback",
			"Session feedback",
			"name,event_name,course,trainer_name",
			"creation desc",
		),
	),
	"talent": (
		_panel(
			"Talent Review",
			"Nine-box reviews",
			"name,review_cycle,review_date,performance_rating,potential_rating,nine_box_cell,is_high_potential",
			"review_date desc",
		),
		_panel(
			"Succession Plan",
			"Key positions held",
			"name,job_profile,status,risk_of_loss,impact_of_loss",
			"creation desc",
			field="incumbent",
		),
	),
	"other": (
		_panel(
			"Employee Referral",
			"Referrals made",
			"name,full_name,for_designation,date,status",
			"date desc",
			field="referrer",
		),
		_panel(
			"Job Applicant",
			"Candidates sourced",
			"name,applicant_name,designation,status",
			"creation desc",
			field="source_name",
		),
		_panel(
			"Job Requisition",
			"Requisitions raised",
			"name,designation,no_of_positions,posting_date,status",
			"posting_date desc",
			field="requested_by",
		),
	),
	# Grievances are separated out because they are gated differently: see
	# _SELF_RESTRICTED_TABS below.
	"grievances": (
		_panel(
			"Employee Grievance",
			"Raised by this employee",
			"name,subject,grievance_type,date,status",
			"date desc",
			field="raised_by",
		),
		_panel(
			"Employee Grievance",
			"Naming this employee",
			"name,subject,grievance_type,date,status",
			"date desc",
			field="employee_responsible",
		),
	),
}

# Tabs an employee may not open about themselves. _assert_can_view_employee
# returns True for your OWN record, so without this a self-view would surface the
# grievances filed against you — which is exactly what the subject must not read.
_SELF_RESTRICTED_TABS = frozenset({"grievances"})

_FILE_TAB_LABELS = {
	"overview": "Overview",
	"contract": "Contract & tenure",
	"leave": "Leave",
	"attendance": "Attendance & time",
	"expenses": "Expenses & travel",
	"documents": "Documents",
	"performance": "Performance",
	"skills": "Skills",
	"training": "Training",
	"talent": "Career & succession",
	"other": "Recruitment",
	"grievances": "Grievances",
}

_FILE_PANEL_LIMIT = 20

# Employee fields the file never shows: payroll figures and the bank coordinates
# that exist to pay them. Frappe's permlevels already restrict some of these, but
# /dokosrh excludes payroll by product decision, not by permission accident.
# Employee's whole Salary tab is dropped from the file. Keyed on the Tab Break's
# FIELDNAME, not its label: "Salary" is translated ("Salaire"), and an earlier
# attempt that keyed on the section instead matched nothing and let the tab through.
_PAYROLL_EMPLOYEE_TABS = frozenset({"salary_information"})

_PAYROLL_EMPLOYEE_FIELDS = frozenset(
	{
		"ctc",
		"salary_currency",
		"salary_mode",
		"payroll_cost_center",
		"bank_name",
		"bank_ac_no",
		"iban",
	}
)


def _restricted_for(employee: str, tab: str) -> bool:
	"""True when the caller may see the employee but not THIS tab about them."""
	return tab in _SELF_RESTRICTED_TABS and not _sees_all_employees() and employee == _session_employee()


def _load_panels(employee: str, tab: str) -> list[dict]:
	"""Every panel of a tab. A failing panel degrades to empty, never to a 500.

	ignore_permissions is deliberate and safe here: _assert_can_view_employee has
	already run and IS the access control for these lists (see the module header).
	The one exception is Employee Document, which has row-level rules of its own
	and therefore gets its own loader — see _file_tab_documents.
	"""
	panels = []
	for spec in _FILE_PANELS.get(tab, ()):
		try:
			rows = frappe.get_list(
				spec["doctype"],
				filters={spec["field"]: employee, "docstatus": ["!=", 2]},
				fields=spec["fields"],
				order_by=spec["order_by"],
				limit=_FILE_PANEL_LIMIT,
				ignore_permissions=True,
			)
			columns = _panel_columns(spec)
		except Exception:
			# Doctype missing (app not installed) or a field renamed upstream.
			continue
		panels.append(
			{
				"key": f"{spec['doctype']}:{spec['field']}",
				"label": frappe._(spec["label"]),
				"doctype": spec["doctype"],
				"columns": columns,
				"rows": rows,
			}
		)
	return panels


def _panel_columns(spec: dict) -> list[dict]:
	"""Column headers for a panel, from the doctype's own meta.

	Labels come from the schema rather than being humanised client-side, so a
	panel says "Date of Joining", not "date of joining", and stays translated.
	``name`` is the row identifier and is never rendered as a column.
	"""
	meta = frappe.get_meta(spec["doctype"])
	columns = []
	for fieldname in spec["fields"]:
		if fieldname in ("name", "docstatus"):
			continue
		df = meta.get_field(fieldname)
		columns.append(
			{
				"fieldname": fieldname,
				"label": (frappe._(df.label) if df and df.label else fieldname),
				"fieldtype": df.fieldtype if df else "Data",
				"options": df.options if df else None,
			}
		)
	return columns


def _file_tab_overview(employee: str) -> dict:
	"""The Employee document itself, grouped by its own Tab/Section Breaks.

	Reuses _record_sections so the overview edits exactly like a record page,
	minus the payroll block: /dokosrh does not do payroll, and salary and bank
	details are the fields people least expect a manager drill-down to reveal.
	Filtering by FIELDNAME rather than by section, because Employee's salary
	Section Break carries no fieldname — keying on the section silently matched
	nothing and let every one of these through.
	"""
	meta = frappe.get_meta("Employee")
	doc = frappe.get_doc("Employee", employee)
	sections = []
	for section in _record_sections(meta, doc):
		if section["tab_key"] in _PAYROLL_EMPLOYEE_TABS:
			continue
		fields = [f for f in section["fields"] if f["fieldname"] not in _PAYROLL_EMPLOYEE_FIELDS]
		if fields:
			sections.append({**section, "fields": fields})
	return {
		"sections": sections,
		"modified": str(doc.modified),
		"can_edit": frappe.has_permission("Employee", ptype="write", doc=doc),
	}


def _file_tab_leave(employee: str) -> dict:
	"""Leave panels plus the balance map — the most expensive call in the file, so
	it lives here and never in the manifest."""
	try:
		balances = get_leave_balance_map(employee) or {}
	except Exception:
		balances = {}
	return {"balances": balances, "panels": _load_panels(employee, "leave")}


def _file_tab_documents(employee: str) -> dict:
	"""The vault, permission-checked.

	NOT _load_panels: that passes ignore_permissions=True, which would bypass
	Employee Document's get_permission_query_conditions and expose confidential
	files to a viewer who must not see them. frappe.get_list applies the query
	condition, so an HR User silently gets the non-confidential subset — which is
	the intended behaviour, and why no "N hidden" count is reported (that would
	leak the very thing the condition hides).
	"""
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
			"is_confidential",
			"uploaded_by",
		],
		order_by="side asc, creation desc",
		limit=100,
	)
	try:
		from hrms.hr.doctype.employee_document.employee_document import (
			get_missing_mandatory_documents,
		)

		missing = get_missing_mandatory_documents(employee) or []
	except Exception:
		missing = []
	return {"documents": documents, "missing": missing}


def _file_tab_skills(employee: str) -> dict:
	"""The employee's skill map rows (the child table is the interesting part)."""
	name = frappe.db.get_value("Employee Skill Map", {"employee": employee}, "name")
	if not name:
		return {"skills": [], "trainings": []}
	doc = frappe.get_doc("Employee Skill Map", name)
	return {
		"name": name,
		"skills": [
			{
				"skill": row.skill,
				"proficiency": row.proficiency,
				"evaluation_date": row.evaluation_date,
			}
			for row in doc.employee_skills or []
		],
		"trainings": [
			{"training": row.training, "training_date": row.training_date} for row in doc.trainings or []
		],
	}


def _file_tab_panels_only(tab: str):
	return lambda employee: {"panels": _load_panels(employee, tab)}


# tab key -> loader. The allow-list IS the boundary: the client can name a key
# here and nothing else.
_EMPLOYEE_FILE_TABS = {
	"overview": _file_tab_overview,
	"contract": _file_tab_panels_only("contract"),
	"leave": _file_tab_leave,
	"attendance": _file_tab_panels_only("attendance"),
	"expenses": _file_tab_panels_only("expenses"),
	"documents": _file_tab_documents,
	"performance": _file_tab_panels_only("performance"),
	"skills": _file_tab_skills,
	"training": _file_tab_panels_only("training"),
	"talent": _file_tab_panels_only("talent"),
	"other": _file_tab_panels_only("other"),
	"grievances": _file_tab_panels_only("grievances"),
}

# Extra identity fields the file header shows beyond the directory set.
_FILE_HEADER_FIELDS = (
	"date_of_joining",
	"relieving_date",
	"employment_type",
	"grade",
	"branch",
	"holiday_list",
	"job_profile",
	"employee_number",
)


def _file_tab_count(employee: str, tab: str) -> int:
	"""Rows across a tab's panels. Counting is 1 indexed COUNT(*) per panel."""
	total = 0
	for spec in _FILE_PANELS.get(tab, ()):
		try:
			total += frappe.db.count(spec["doctype"], {spec["field"]: employee, "docstatus": ["!=", 2]})
		except Exception:
			continue
	return total


@frappe.whitelist()
def get_employee_file(employee: str) -> dict:
	"""Identity header and tab manifest for the Employee file. No document bodies."""
	_assert_can_view_employee(employee)

	# job_profile / employment_type / grade are HRMS custom fields on Employee; on a
	# site whose patches have not run they simply do not exist, and asking for a
	# missing column would 500 the whole page.
	meta = frappe.get_meta("Employee")
	fields = [f for f in (*_DIRECTORY_FIELDS, *_FILE_HEADER_FIELDS) if f == "name" or meta.has_field(f)]
	info = frappe.db.get_value("Employee", employee, fields, as_dict=True) or {}

	manager = None
	if info.get("reports_to"):
		manager = frappe.db.get_value(
			"Employee", info["reports_to"], ["name", "employee_name", "image", "designation"], as_dict=True
		)
	direct_reports = frappe.get_list(
		"Employee",
		filters={"reports_to": employee, "status": "Active"},
		fields=["name", "employee_name", "image", "designation"],
		order_by="employee_name asc",
		limit=50,
		ignore_permissions=True,
	)

	tabs = []
	for key in _EMPLOYEE_FILE_TABS:
		if _restricted_for(employee, key):
			continue  # not merely empty — the tab must not exist for the subject
		entry = {"key": key, "label": frappe._(_FILE_TAB_LABELS[key]), "count": None}
		if key in _FILE_PANELS:
			entry["count"] = _file_tab_count(employee, key)
		tabs.append(entry)

	return {
		"employee": info,
		"manager": manager,
		"direct_reports": direct_reports,
		"tabs": tabs,
		"can_edit": frappe.has_permission("Employee", ptype="write", doc=employee),
	}


@frappe.whitelist()
def get_employee_file_tab(employee: str, tab: str) -> dict:
	"""One tab's contents. ``tab`` must name a key in the allow-list."""
	_assert_can_view_employee(employee)
	loader = _EMPLOYEE_FILE_TABS.get(tab)
	if not loader:
		frappe.throw(frappe._("Unknown tab."), frappe.PermissionError)
	if _restricted_for(employee, tab):
		frappe.throw(frappe._("This information is visible to HR only."), frappe.PermissionError)
	return loader(employee)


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

# What a record PAGE may render. A superset of _EDITABLE_FIELD_TYPES: a page must
# show everything the reader would see in desk, including fieldtypes the SPA has
# no editor for (Rating, Attach, Text Editor, …). _EDITABLE_FIELD_TYPES stays the
# write clamp — these extra types are display-only, flagged `editable: False`.
_DISPLAY_FIELD_TYPES = _EDITABLE_FIELD_TYPES | frozenset(
	{
		"Percent",
		"Rating",
		"Color",
		"Duration",
		"Read Only",
		"Text Editor",
		"Markdown Editor",
		"HTML Editor",
		"Code",
		"Dynamic Link",
		"Table MultiSelect",
		"Attach",
		"Attach Image",
	}
)

# Layout-only fieldtypes. Never returned as fields; Section/Tab Breaks are what
# _record_sections groups on, Column Breaks are dropped (the SPA lays out its own
# responsive grid).
_LAYOUT_BREAKS = frozenset({"Section Break", "Column Break", "Tab Break"})


def _field_descriptor(df, value, writable: bool, *, extended: bool = False) -> dict:
	"""A single form field for the settings dialog (metadata + current value).

	``extended`` adds the keys a record page needs (display/edit split, conditional
	display, precision). It defaults to False so the dialog endpoints
	(get_profile_settings / get_doctype_form_fields / get_single_settings) keep
	their existing payload shape exactly.
	"""
	descriptor = {
		"fieldname": df.fieldname,
		"label": frappe._(df.label) if df.label else df.fieldname,
		"fieldtype": df.fieldtype,
		"options": df.options,
		"reqd": cint(df.reqd),
		"read_only": bool(cint(df.read_only) or not writable),
		"value": value,
	}
	if extended:
		descriptor |= {
			# Display-only fieldtypes stay read-only even when the caller may write
			# the field: ProfileFieldControl has no renderer for Rating/Attach/….
			"editable": df.fieldtype in _EDITABLE_FIELD_TYPES,
			"depends_on": df.depends_on,
			"mandatory_depends_on": df.mandatory_depends_on,
			"read_only_depends_on": df.read_only_depends_on,
			"precision": df.precision,
			"description": frappe._(df.description) if df.description else None,
			"default": df.default,
		}
	return descriptor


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
		"Employment Contract",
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
	# Filter on `readable` too, not just `writable`: without it a permlevel-restricted
	# field's VALUE reaches the dialog (rendered read-only, but present in the JSON).
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))
	writable = set(meta.get_permitted_fieldnames(permission_type="write"))
	fields = []
	for df in meta.fields:
		if df.fieldtype not in _EDITABLE_FIELD_TYPES:
			continue
		if df.hidden or df.fieldname not in readable:
			continue
		value = doc.get(df.fieldname) if doc else None
		fields.append(_field_descriptor(df, value, df.fieldname in writable))
	return fields

def _attach_field_descriptor(meta, doc=None) -> dict | None:
    """The doctype's Attach field (fieldname, label, reqd), if any.

    Attach fields are excluded from _form_field_descriptors' generic list —
    they're rendered by the dialog's own uploader, not ProfileFieldControl —
    so the frontend needs this separately to know the real fieldname to fill.
    """
    readable = set(meta.get_permitted_fieldnames(permission_type="read"))
    writable = set(meta.get_permitted_fieldnames(permission_type="write"))
    for df in meta.fields:
        if df.fieldtype != "Attach":
            continue
        if df.hidden or df.fieldname not in readable:
            continue
        return {
            "fieldname": df.fieldname,
            "label": df.label,
            "reqd": bool(df.reqd),
            "read_only": df.fieldname not in writable,
            "value": doc.get(df.fieldname) if doc else None,
        }
    return None

def _record_sections(meta, doc) -> list[dict]:
	"""Readable fields grouped by Tab Break > Section Break, in meta order.

	Returns ``[{key, tab, label, collapsible, fields: [descriptor, …]}]``. The key
	is the Section Break's own fieldname so a client registry can address a section
	stably across upgrades; breaks without one get a positional fallback. Fields
	appearing before the first break land in a synthetic ``_main`` section, and
	sections left with no visible field are dropped so a permlevel-restricted caller
	never sees an empty heading.
	"""
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))
	writable = set(meta.get_permitted_fieldnames(permission_type="write"))

	sections: list[dict] = []
	current: dict | None = None
	tab: str | None = None
	tab_key: str | None = None

	def start_section(df=None, index=0):
		section = {
			"key": (df.fieldname if df is not None and df.fieldname else f"_section_{index}"),
			# tab_key is the Tab Break's FIELDNAME: stable across upgrades and
			# languages, so callers can group or exclude a tab without matching on
			# its translated label.
			"tab_key": tab_key,
			"tab": tab,
			"label": frappe._(df.label) if df is not None and df.label else None,
			"collapsible": bool(cint(df.collapsible)) if df is not None else False,
			"fields": [],
		}
		sections.append(section)
		return section

	for index, df in enumerate(meta.fields):
		if df.fieldtype == "Tab Break":
			tab = frappe._(df.label) if df.label else df.fieldname
			tab_key = df.fieldname or f"_tab_{index}"
			current = None
			continue
		if df.fieldtype == "Section Break":
			current = start_section(df, index)
			continue
		if df.fieldtype in _LAYOUT_BREAKS:  # Column Break
			continue
		if df.fieldtype not in _DISPLAY_FIELD_TYPES:  # Table, Button, Geolocation, …
			continue
		if df.hidden or df.fieldname not in readable:
			continue
		# naming_series holds the pattern ("HR-LAP-.YYYY.-"), not the name. It is
		# consumed at insert and meaningless afterwards; desk hides it on saved docs
		# and a record page only ever shows saved docs.
		if df.fieldname == "naming_series":
			continue
		if current is None:
			current = start_section(None, index)
			if len(sections) == 1:  # fields before any break at all
				current["key"] = "_main"
		current["fields"].append(
			_field_descriptor(df, doc.get(df.fieldname), df.fieldname in writable, extended=True)
		)

	return [section for section in sections if section["fields"]]


def _record_title(meta, doc) -> str:
	"""The document's display title: its title_field value, falling back to name."""
	if meta.title_field:
		return str(doc.get(meta.title_field) or doc.name)
	return str(doc.name)


# DocTypes needing a row-level check beyond frappe.has_permission before a record
# page may read or write them.
#
# Employee is the load-bearing entry: it IS in _AREA_FORM_DOCTYPES, but the
# dokosrh visibility rule (self + reports_to subtree) lives in
# _visible_employee_names(), NOT in Frappe permissions. Without this guard a
# manager holding Employee read permission could pull any employee's full record
# through get_record, bypassing the boundary the Employee file enforces.
_RECORD_EXTRA_GUARDS = {"Employee": _assert_can_view_employee}


def _assert_record_access(doctype: str, name: str, perm: str) -> None:
	"""Allow-list + Frappe permission + any row-level guard, for a record page."""
	_assert_area_doctype(doctype, _AREA_FORM_DOCTYPES, perm, doc=name)
	if guard := _RECORD_EXTRA_GUARDS.get(doctype):
		guard(name)


@frappe.whitelist()
def get_record(doctype: str, name: str) -> dict:
	"""Full read projection of one allow-listed document, for a record page.

	Distinct from ``get_doctype_form_fields``, which answers "what may a create
	dialog edit" (a flat, editable-only list). A page answers "what may this reader
	see", grouped the way the doctype lays itself out, so it returns sections and
	the wider _DISPLAY_FIELD_TYPES. ``modified`` is the optimistic-concurrency token
	the client hands back to ``save_area_doc``.
	"""
	_assert_record_access(doctype, name, "read")
	meta = frappe.get_meta(doctype)
	doc = frappe.get_doc(doctype, name)
	return {
		"doctype": doctype,
		"name": doc.name,
		"title": _record_title(meta, doc),
		"docstatus": doc.docstatus,
		"is_submittable": bool(meta.is_submittable),
		"modified": str(doc.modified),
		"owner": doc.owner,
		"creation": str(doc.creation),
		"permissions": {
			"read": True,  # implied by reaching here
			"write": frappe.has_permission(doctype, ptype="write", doc=doc),
			"submit": bool(meta.is_submittable) and frappe.has_permission(doctype, ptype="submit", doc=doc),
			"cancel": bool(meta.is_submittable) and frappe.has_permission(doctype, ptype="cancel", doc=doc),
			"delete": frappe.has_permission(doctype, ptype="delete", doc=doc),
		},
		"sections": _record_sections(meta, doc),
		"child_tables": _child_table_descriptors(meta, doc),
	}


# ---------------------------------------------------------------------------
# Record page key figures
#
# Only for figures that need AGGREGATION — anything readable straight off the
# document is pulled from get_record's own sections by the client. Each callable
# is written against exactly one doctype and takes no client input beyond the
# record name, and every query inside goes through permission-checked
# frappe.get_list so a figure can never widen what the caller may see.
# ---------------------------------------------------------------------------


def _leave_application_figures(name: str) -> dict:
	row = frappe.db.get_value(
		"Leave Application", name, ["employee", "leave_type", "from_date", "to_date"], as_dict=True
	)
	if not row:
		return {}
	year = getdate(row.from_date).year
	taken = frappe.get_list(
		"Leave Application",
		filters={
			"employee": row.employee,
			"leave_type": row.leave_type,
			"status": "Approved",
			"docstatus": 1,
			"from_date": ["between", [f"{year}-01-01", f"{year}-12-31"]],
		},
		fields=["total_leave_days"],
		limit_page_length=0,
	)
	overlapping = frappe.get_list(
		"Leave Application",
		filters={
			"name": ["!=", name],
			"status": "Approved",
			"docstatus": 1,
			"from_date": ["<=", row.to_date],
			"to_date": [">=", row.from_date],
		},
		fields=["name"],
		limit_page_length=0,
	)
	return {
		"taken_this_year": flt(sum(flt(r.total_leave_days) for r in taken), 1),
		"others_away": len(overlapping),
	}


def _expense_claim_figures(name: str) -> dict:
	row = frappe.db.get_value("Expense Claim", name, ["employee", "posting_date"], as_dict=True)
	if not row:
		return {}
	year = getdate(row.posting_date).year
	claims = frappe.get_list(
		"Expense Claim",
		filters={
			"employee": row.employee,
			"docstatus": 1,
			"posting_date": ["between", [f"{year}-01-01", f"{year}-12-31"]],
		},
		fields=["total_claimed_amount", "total_amount_reimbursed"],
		limit_page_length=0,
	)
	return {
		"claimed_this_year": flt(sum(flt(r.total_claimed_amount) for r in claims), 2),
		"reimbursed_this_year": flt(sum(flt(r.total_amount_reimbursed) for r in claims), 2),
		"claims_this_year": len(claims),
	}


def _job_opening_figures(name: str) -> dict:
	posted_on = frappe.db.get_value("Job Opening", name, "posted_on")
	applicants = frappe.get_list(
		"Job Applicant", filters={"job_title": name}, fields=["name", "status"], limit_page_length=0
	)
	interviews = frappe.get_list(
		"Interview", filters={"job_opening": name}, fields=["name"], limit_page_length=0
	)
	return {
		"applicants": len(applicants),
		"shortlisted": sum(1 for a in applicants if a.status == "Shortlisted"),
		"interviews": len(interviews),
		"days_open": (getdate(today()) - getdate(posted_on)).days if posted_on else None,
	}


def _job_applicant_figures(name: str) -> dict:
	creation = frappe.db.get_value("Job Applicant", name, "creation")
	interviews = frappe.get_list(
		"Interview",
		filters={"job_applicant": name},
		fields=["name", "average_rating"],
		limit_page_length=0,
	)
	offers = frappe.get_list(
		"Job Offer", filters={"job_applicant": name}, fields=["name"], limit_page_length=0
	)
	rated = [flt(i.average_rating) for i in interviews if i.average_rating]
	return {
		"interviews": len(interviews),
		"offers": len(offers),
		"average_rating": flt(sum(rated) / len(rated), 2) if rated else None,
		"days_in_pipeline": (getdate(today()) - getdate(creation)).days if creation else None,
	}


def _job_profile_figures(name: str) -> dict:
	"""How real a job profile is: who holds it, and whether it is covered."""
	# Employee.job_profile is an HRMS custom field; on a site whose patches have not
	# run it does not exist and filtering on it would error.
	employees = (
		frappe.get_list(
			"Employee",
			filters={"job_profile": name, "status": "Active"},
			fields=["name"],
			limit_page_length=0,
		)
		if frappe.get_meta("Employee").has_field("job_profile")
		else []
	)
	plans = frappe.get_list(
		"Succession Plan",
		filters={"job_profile": name},
		fields=["name", "status"],
		limit_page_length=0,
	)
	return {
		"employees": len(employees),
		"succession_plans": len(plans),
		"active_plans": sum(1 for p in plans if p.status == "Active"),
	}


def _feedback_campaign_figures(name: str) -> dict:
	"""Reviewer progress. Read off the doc: reviewers are a child table."""
	doc = frappe.get_doc("Feedback Campaign", name)
	reviewers = doc.reviewers or []
	submitted = sum(1 for r in reviewers if r.status == "Submitted")
	return {
		"reviewers": len(reviewers),
		"submitted": submitted,
		"pending": len(reviewers) - submitted,
	}


def _appraisal_figures(name: str) -> dict:
	feedback = frappe.get_list(
		"Employee Performance Feedback",
		filters={"appraisal": name, "docstatus": 1},
		fields=["name"],
		limit_page_length=0,
	)
	row = frappe.db.get_value("Appraisal", name, ["employee", "appraisal_cycle"], as_dict=True)
	goals = (
		frappe.get_list(
			"Goal",
			filters={"employee": row.employee, "appraisal_cycle": row.appraisal_cycle},
			fields=["name", "status"],
			limit_page_length=0,
		)
		if row
		else []
	)
	return {
		"feedback_received": len(feedback),
		"goals": len(goals),
		"goals_completed": sum(1 for g in goals if g.status == "Completed"),
	}


_RECORD_FIGURES = {
	"Leave Application": _leave_application_figures,
	"Expense Claim": _expense_claim_figures,
	"Job Opening": _job_opening_figures,
	"Job Applicant": _job_applicant_figures,
	"Job Profile": _job_profile_figures,
	"Feedback Campaign": _feedback_campaign_figures,
	"Appraisal": _appraisal_figures,
}


@frappe.whitelist()
def get_record_figures(doctype: str, name: str) -> dict:
	"""Aggregated key figures for a record page. ``{}`` for uncurated doctypes."""
	_assert_record_access(doctype, name, "read")
	provider = _RECORD_FIGURES.get(doctype)
	return provider(name) if provider else {}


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
  		"attach_field": _attach_field_descriptor(meta, doc),
	}


# What a list tab may filter and sort on. Wider than _EDITABLE_FIELD_TYPES on
# purpose — a computed Percent or a Read Only field is perfectly good to filter by
# even though no dialog will ever let you type into it. Only layout breaks, child
# tables and blobs (which have no meaningful comparison) are out.
_UNFILTERABLE_FIELD_TYPES = frozenset(
	{
		"Section Break",
		"Column Break",
		"Tab Break",
		"Table",
		"Table MultiSelect",
		"HTML",
		"Image",
		"Button",
		"Fold",
		"Heading",
		"Signature",
		"Geolocation",
		"Attach",
		"Attach Image",
		"Password",
		"Barcode",
	}
)

# Free-text search LIKEs every field it is given, so the set has to stay short:
# each extra column is another OR against an unindexed string on every keystroke.
_MAX_SEARCH_FIELDS = 6

# Standard columns every doctype carries. Offered last — useful ("created this
# month", "owned by me") but never what someone reaches for first.
_STANDARD_FILTER_FIELDS = (
	("name", "ID", "Data", None),
	("owner", "Created By", "Link", "User"),
	("creation", "Created On", "Datetime", None),
	("modified", "Last Modified On", "Datetime", None),
)


def _search_fieldnames(meta, readable: set) -> list[str]:
	"""The columns free-text search LIKEs across, best first.

	`name` and the title field are what people actually type; the doctype's own
	search_fields are the schema's opinion of the rest. Anything left is filled in
	from short text columns already shown in list view, so the box finds what the
	table displays.
	"""
	ordered = ["name"]
	if meta.title_field and meta.title_field in readable:
		ordered.append(meta.title_field)
	for fieldname in (meta.search_fields or "").split(","):
		fieldname = fieldname.strip()
		if fieldname and fieldname in readable:
			ordered.append(fieldname)
	for df in meta.fields:
		if len(ordered) >= _MAX_SEARCH_FIELDS:
			break
		if df.fieldtype not in ("Data", "Small Text", "Link", "Select"):
			continue
		if df.hidden or not df.in_list_view or df.fieldname not in readable:
			continue
		ordered.append(df.fieldname)
	# dict.fromkeys de-duplicates while keeping the priority order above.
	return list(dict.fromkeys(ordered))[:_MAX_SEARCH_FIELDS]


@frappe.whitelist()
def get_list_view_fields(doctype: str) -> dict:
	"""What a /dokosrh list tab may filter, sort and search on.

	Separate from get_doctype_form_fields because the two answer different
	questions: that one describes what may be WRITTEN, this one what may be
	QUERIED, and the second set is the wider of the two.

	Restricted to the same area allow-list, and to the caller's readable
	fieldnames — so a permlevel-restricted field can never be used to probe values
	the caller is not allowed to see.
	"""
	_assert_area_doctype(doctype, _AREA_FORM_DOCTYPES, "read")
	meta = frappe.get_meta(doctype)
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))

	fields = [
		{
			"fieldname": df.fieldname,
			"label": frappe._(df.label) if df.label else df.fieldname,
			"fieldtype": df.fieldtype,
			"options": df.options,
		}
		for df in meta.fields
		if df.fieldtype not in _UNFILTERABLE_FIELD_TYPES and not df.hidden and df.fieldname in readable
	]
	fields += [
		{"fieldname": fieldname, "label": frappe._(label), "fieldtype": fieldtype, "options": options}
		for fieldname, label, fieldtype, options in _STANDARD_FILTER_FIELDS
	]

	return {
		"doctype": doctype,
		"title_field": meta.title_field or "name",
		"fields": fields,
		"search_fields": _search_fieldnames(meta, readable),
	}


@frappe.whitelist()
def save_area_doc(
	doctype: str,
	name: str | None = None,
	values: dict | str | None = None,
	children: dict | str | None = None,
	modified: str | None = None,
) -> dict:
	"""Create or update an allow-listed area document, including its child tables.

	Loads the existing record on edit (so fields the dialog doesn't expose are
	preserved — a partial ``frappe.client.save`` would blank them) and clamps every
	scalar/child value to the caller's writable, editable-type fields. Permission is
	checked (write, against the record on edit); the normal insert/save then enforces
	Frappe's rules — no ignore_permissions.

	``modified`` is an optional optimistic-concurrency token. The record page edits
	one section at a time and sends only that section's changed fields, so two people
	editing two different sections would otherwise clobber each other silently. The
	create/edit dialog sends the whole form and omits the token, which stays valid.
	"""
	if name:
		_assert_record_access(doctype, name, "write")
	else:
		_assert_area_doctype(doctype, _AREA_FORM_DOCTYPES, "write")
	values = frappe.parse_json(values) if values else {}
	children = frappe.parse_json(children) if children else {}

	meta = frappe.get_meta(doctype)
	writable = set(meta.get_permitted_fieldnames(permission_type="write"))
	doc = frappe.get_doc(doctype, name) if name else frappe.new_doc(doctype)

	if name and modified and str(doc.modified) != str(modified):
		frappe.throw(
			frappe._("This record was changed by someone else. Reload the page and try again."),
			frappe.TimestampMismatchError,
		)

	for fieldname, value in values.items():
		df = meta.get_field(fieldname)
		if df and fieldname in writable and (df.fieldtype in _EDITABLE_FIELD_TYPES or df.fieldtype == "Attach"):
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
	# The refreshed token lets the record page keep editing without a full refetch.
	return {"name": doc.name, "modified": str(doc.modified)}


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
@frappe.read_only()
def get_recruitment_summary() -> dict:
    """Number-card figures for the Recruitment area header.

    Returns recruitment KPIs used by the SPA SummaryWidget cards.
    """
    _assert_hr_area()

    month_start = getdate(today()).replace(day=1)
    next_week = add_days(today(), 7)

    open_openings = frappe.db.count(
        "Job Opening",
        {
            "status": "Open"
        }
    )

    applicants_this_month = frappe.db.count(
        "Job Applicant",
        {
            "creation": [">=", month_start]
        }
    )

    interviews_next_7_days = frappe.db.sql(
    """
    SELECT COUNT(DISTINCT job_applicant)
    FROM `tabInterview`
    WHERE scheduled_on BETWEEN %s AND %s
    """,
    (today(), next_week)
	)[0][0]

    offers_awaiting_response = frappe.db.count(
        "Job Offer",
        {
            "status": "Awaiting Response"
        }
    )

    return {
        "open_openings": open_openings,
        "applicants_this_month": applicants_this_month,
        "interviews_next_7_days": interviews_next_7_days,
        "offers_awaiting_response": offers_awaiting_response,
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
    """Return the session user's document vault and missing mandatory documents."""

    employee = _session_employee()

    if not employee:
        return {
            "employee": None,
            "documents": [],
            "missing_employee": [],
            "missing_employer": [],
        }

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

    missing = get_missing_mandatory_documents(employee)

    missing_employee = [
        row for row in missing
        if row.get("side") == "Employee"
    ]

    missing_employer = [
        row for row in missing
        if row.get("side") == "Employer"
    ]

    return {
        "employee": employee,
        "documents": documents,
        "missing_employee": missing_employee,
        "missing_employer": missing_employer,
    }

@frappe.whitelist()
def get_hr_documents_overview() -> dict:
	"""Org-wide view of missing mandatory documents, grouped by document type.

	Reuses the same per-employee rule as get_my_documents (get_missing_mandatory_
	documents) rather than re-deriving mandatory/side logic here — just aggregated
	the other way round: by document type instead of by employee.
	"""
	_assert_hr_area()

	from hrms.hr.doctype.employee_document.employee_document import (
		get_missing_mandatory_documents,
	)

	employees = frappe.get_all(
		"Employee",
		filters={"status": "Active"},
		fields=["name", "employee_name", "department", "designation"],
	)

	by_type = {}
	for emp in employees:
		for row in get_missing_mandatory_documents(emp.name):
			key = (row.get("document_type"), row.get("side"))
			by_type.setdefault(key, []).append(emp)

	groups = [
		{
			"document_type": doc_type,
			"side": side,
			"employees": emps,
		}
		for (doc_type, side), emps in by_type.items()
	]
	# Employee-side gaps (the person owes the document) surface before
	# Employer-side ones (HR owes it) — that's the actionable-for-HR order.
	groups.sort(key=lambda g: (g["side"] != "Employee", g["document_type"]))

	return {
		"employees_total": len(employees),
		"groups": groups,
	}

@frappe.whitelist()
def get_hr_documents() -> dict:
	_assert_hr_area()

	documents = frappe.get_all(
		"Employee Document",
		fields=[
			"name",
			"employee",
			"employee_name",
			"document_type",
			"side",
			"file",
			"valid_until",
			"is_confidential",
			"creation",
			"modified",
	],
	order_by="modified desc",
	limit_page_length=1000,
)

	return {
		"documents": documents,
		"total": len(documents),
}


@frappe.whitelist()
def get_employee_document_type(document_type: str) -> dict:
    """Return the rules attached to an Employee Document Type."""

    if not document_type:
        return {}

    if not frappe.db.exists("Employee Document Type", document_type):
        return {}

    doc = frappe.get_doc("Employee Document Type", document_type)

    return {
        "name": doc.name,
        "side": doc.side,
        "is_mandatory": doc.is_mandatory,
        "has_expiry": doc.has_expiry,
        "retention_months": doc.retention_months,
        "description": doc.description,
    }
    
@frappe.whitelist()
def get_training_summary() -> dict:
    """Summary figures for the Training area header."""

    _assert_hr_area()

    now = now_datetime()

    # ---------------------------------------------------------
    # Training requests
    # ---------------------------------------------------------

    open_requests = frappe.db.count(
        "Training Request",
        {"status": "Open"},
    )

    approved_requests = frappe.db.count(
        "Training Request",
        {"status": "Approved"},
    )

    # ---------------------------------------------------------
    # Training events this year
    # ---------------------------------------------------------

    current_year = now.year

    training_events_this_year = frappe.db.count(
        "Training Event",
        {
            "start_time": [
                "between",
                [
                    f"{current_year}-01-01 00:00:00",
                    f"{current_year}-12-31 23:59:59",
                ],
            ],
        },
    )

    # ---------------------------------------------------------
    # Upcoming training events
    # ---------------------------------------------------------

    upcoming_events = frappe.get_all(
        "Training Event",
        filters={
            "event_status": "Scheduled",
            "start_time": (">=", now),
        },
        fields=["name"],
    )

    upcoming_event_names = [event.name for event in upcoming_events]

    # ---------------------------------------------------------
    # Participants on upcoming events
    # ---------------------------------------------------------

    upcoming_participants = 0
    mandatory_participants = 0

    if upcoming_event_names:
        participants = frappe.get_all(
            "Training Event Employee",
            filters={
                "parent": ["in", upcoming_event_names],
                "parenttype": "Training Event",
            },
            fields=["is_mandatory"],
        )

        upcoming_participants = len(participants)

        mandatory_participants = sum(
            1
            for participant in participants
            if participant.is_mandatory
        )

    # ---------------------------------------------------------
    # Result
    # ---------------------------------------------------------

    return {
        "open_requests": open_requests,
        "approved_requests": approved_requests,
        "upcoming_events": len(upcoming_events),
        "training_events_this_year": training_events_this_year,
        "upcoming_participants": upcoming_participants,
        "mandatory_participants": mandatory_participants,
    }

@frappe.whitelist()
def get_training_dashboard() -> dict:
    """Dashboard data for the Training area."""

    _assert_hr_area()

    now = now_datetime()

    # =========================================================
    # PROCHAINES SESSIONS
    # =========================================================

    events = frappe.get_all(
        "Training Event",
        filters={
            "start_time": (">=", now),
            "event_status": "Scheduled",
        },
        fields=[
            "name",
            "event_name",
            "training_program",
            "event_status",
            "type",
            "level",
            "location",
            "delivery_mode",
            "start_time",
            "end_time",
            "cost",
            "has_certificate",
        ],
        order_by="start_time asc",
        limit_page_length=6,
    )

    upcoming_events = []

    for event in events:
        participants = frappe.get_all(
            "Training Event Employee",
            filters={
                "parent": event.name,
                "parenttype": "Training Event",
            },
            fields=[
                "employee",
                "employee_name",
                "status",
                "attendance",
                "is_mandatory",
            ],
            order_by="idx asc",
        )

        participant_count = len(participants)

        mandatory_participants = [
            participant
            for participant in participants
            if cint(participant.is_mandatory)
        ]

        upcoming_events.append(
            {
                **event,
                "participants": participants,
                "participant_count": participant_count,
                "mandatory_count": len(mandatory_participants),
            }
        )

    # =========================================================
    # DEMANDES À TRAITER
    # =========================================================

    requests = frappe.get_all(
        "Training Request",
        filters={
            "status": ["in", ["Open", "Approved"]],
        },
        fields=[
            "name",
            "employee",
            "employee_name",
            "department",
            "request_date",
            "source",
            "training_program",
            "priority",
            "estimated_cost",
            "status",
            "training_need",
            "justification",
        ],
        order_by="request_date desc, creation desc",
        limit_page_length=8,
    )

    pending_requests = []

    for request in requests:
        pending_requests.append(
            {
                **request,
                "action_required": request.status == "Open",
            }
        )

    # =========================================================
    # STATISTIQUES
    # =========================================================

    upcoming_count = frappe.db.count(
        "Training Event",
        {
            "start_time": (">=", now),
            "event_status": "Scheduled",
        },
    )

    open_requests = frappe.db.count(
        "Training Request",
        {
            "status": "Open",
        },
    )

    approved_requests = frappe.db.count(
        "Training Request",
        {
            "status": "Approved",
        },
    )

    completed_requests = frappe.db.count(
        "Training Request",
        {
            "status": "Completed",
        },
    )

    # =========================================================
    # FORMATIONS CETTE ANNÉE
    # =========================================================

    training_events_this_year = frappe.db.count(
        "Training Event",
        {
            "start_time": [
                "between",
                [
                    f"{now.year}-01-01 00:00:00",
                    f"{now.year}-12-31 23:59:59",
                ],
            ],
        },
    )

    # =========================================================
    # BUDGET
    # =========================================================

    budget_row = frappe.db.get_all(
        "Training Plan",
        filters={
            "status": ["!=", "Cancelled"],
        },
        fields=[
            "total_budget",
            "committed_amount",
            "spent_amount",
            "remaining_budget",
        ],
    )

    total_budget = sum(
        flt(row.total_budget)
        for row in budget_row
    )

    committed_amount = sum(
        flt(row.committed_amount)
        for row in budget_row
    )

    spent_amount = sum(
        flt(row.spent_amount)
        for row in budget_row
    )

    remaining_budget = sum(
        flt(row.remaining_budget)
        for row in budget_row
    )

    # =========================================================
    # PARTICIPANTS DES PROCHAINES SESSIONS
    # =========================================================

    upcoming_participant_count = sum(
        event["participant_count"]
        for event in upcoming_events
    )

    mandatory_participant_count = sum(
        event["mandatory_count"]
        for event in upcoming_events
    )

    # =========================================================
    # ALERTES — À SURVEILLER
    # =========================================================

    alerts = []

    # ---------------------------------------------------------
    # 1. DEMANDES OUVERTES DEPUIS 5 JOURS OU PLUS
    # ---------------------------------------------------------

    old_request_cutoff = add_days(now, -5)

    old_requests = frappe.get_all(
        "Training Request",
        filters={
            "status": "Open",
            "request_date": ("<=", old_request_cutoff.date()),
        },
        fields=[
            "name",
            "employee_name",
            "training_program",
            "request_date",
            "priority",
        ],
        order_by="request_date asc",
        limit_page_length=20,
    )

    if old_requests:
        alerts.append(
            {
                "type": "warning",
                "icon": "clock",
                "title": f"{len(old_requests)} demande(s) en attente",
                "description": "Certaines demandes attendent depuis plus de 5 jours.",
                "count": len(old_requests),
                "route": "/training/requests",
            }
        )

    # ---------------------------------------------------------
    # 2. SESSIONS SANS PARTICIPANTS
    # ---------------------------------------------------------

    empty_events = [
        event
        for event in upcoming_events
        if event["participant_count"] == 0
    ]

    if empty_events:
        first_empty_event = empty_events[0]

        alerts.append(
            {
                "type": "danger",
                "icon": "user-x",
                "title": first_empty_event["event_name"],
                "description": "Aucun participant n'est actuellement inscrit.",
                "count": len(empty_events),
                "event": first_empty_event["name"],
                "route": "/training/events",
            }
        )

    # ---------------------------------------------------------
    # 3. FORMATIONS AVEC PARTICIPANTS OBLIGATOIRES
    # ---------------------------------------------------------

    mandatory_events = [
        event
        for event in upcoming_events
        if event["mandatory_count"] > 0
    ]

    if mandatory_events:
        first_mandatory_event = mandatory_events[0]

        alerts.append(
            {
                "type": "info",
                "icon": "shield",
                "title": first_mandatory_event["event_name"],
                "description": (
                    f"{first_mandatory_event['mandatory_count']} "
                    "participant(s) obligatoire(s)."
                ),
                "count": first_mandatory_event["mandatory_count"],
                "event": first_mandatory_event["name"],
                "route": "/training/events",
            }
        )

    # =========================================================
    # RETOUR
    # =========================================================

    return {
        "upcoming_events": upcoming_events,
        "pending_requests": pending_requests,

        "alerts": alerts,

        "stats": {
            "upcoming_events": upcoming_count,
            "open_requests": open_requests,
            "approved_requests": approved_requests,
            "completed_requests": completed_requests,
            "training_events_this_year": training_events_this_year,
            "upcoming_participants": upcoming_participant_count,
            "mandatory_participants": mandatory_participant_count,
        },

        "budget": {
            "total_budget": total_budget,
            "committed_amount": committed_amount,
            "spent_amount": spent_amount,
            "remaining_budget": remaining_budget,
        },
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


@frappe.whitelist()
def get_onboarding_dashboard():
	onboardings = frappe.get_all(
		"Employee Onboarding",
		fields=[
			"name", "employee_name", "designation", "department",
			"boarding_status", "date_of_joining",
		],
		order_by="date_of_joining desc",
	)

	pipeline_counts = {}
	tasks_pending_total = 0

	for ob in onboardings:
		activities = frappe.get_all(
			"Employee Boarding Activity",
			filters={"parent": ob.name, "task": ["is", "set"]},
			pluck="task",
		)

		if not activities:
			ob["completed_tasks"] = 0
			ob["total_tasks"] = 0
		else:
			statuses = frappe.get_all(
				"Task", filters={"name": ["in", activities]}, pluck="status"
			)
			ob["total_tasks"] = len(statuses)
			ob["completed_tasks"] = len([s for s in statuses if s == "Completed"])
			tasks_pending_total += ob["total_tasks"] - ob["completed_tasks"]

		pipeline_counts[ob.boarding_status] = pipeline_counts.get(ob.boarding_status, 0) + 1

	pending_statuses = {"Pending", "In Process"}

	return {
		"new_joiners": len(onboardings),
		"pending": len([o for o in onboardings if o.boarding_status in pending_statuses]),
		"tasks_pending": tasks_pending_total,
		"completed": len([o for o in onboardings if o.boarding_status == "Completed"]),
		"pipeline": [{"status": k, "count": v} for k, v in pipeline_counts.items()],
		"onboardings": onboardings,
	}

@frappe.whitelist()
def get_recruitment_pipeline():
    applicants = frappe.get_all(
        "Job Applicant",
        fields=[
            "name",
            "applicant_name",
            "job_title",
            "status",
            "email_id",
            "applicant_rating",
            "creation",
            "designation",
        ],
        order_by="creation desc",
    )

    if not applicants:
        return {"pipeline": []}

    applicant_names = [applicant.name for applicant in applicants]

    # ------------------------------------------------------------------
    # Job Openings
    # ------------------------------------------------------------------

    job_opening_names = list(
        {
            applicant.job_title
            for applicant in applicants
            if applicant.job_title
        }
    )

    job_openings = {}

    if job_opening_names:
        openings = frappe.get_all(
            "Job Opening",
            filters={"name": ["in", job_opening_names]},
            fields=[
                "name",
                "job_title",
                "designation",
                "department",
                "location",
            ],
        )

        job_openings = {
            opening.name: opening
            for opening in openings
        }

    # ------------------------------------------------------------------
    # Interviews
    # ------------------------------------------------------------------

    interview_rows = frappe.get_all(
        "Interview",
        filters={
            "job_applicant": ["in", applicant_names],
        },
        fields=[
            "name",
            "job_applicant",
            "interview_type",
            "status",
            "scheduled_on",
            "from_time",
            "to_time",
            "designation",
        ],
        order_by="scheduled_on asc, from_time asc",
    )

    interviews_by_applicant = {}

    for interview in interview_rows:
        interviews_by_applicant.setdefault(
            interview.job_applicant,
            [],
        ).append(interview)

    # ------------------------------------------------------------------
    # Job Offers
    # ------------------------------------------------------------------

    offer_rows = frappe.get_all(
        "Job Offer",
        filters={
            "job_applicant": ["in", applicant_names],
        },
        fields=[
            "name",
            "job_applicant",
            "status",
            "offer_date",
        ],
        order_by="offer_date desc",
    )

    offers_by_applicant = {}

    for offer in offer_rows:
        # Keep the most recent offer only.
        if offer.job_applicant not in offers_by_applicant:
            offers_by_applicant[offer.job_applicant] = offer

    # ------------------------------------------------------------------
    # Employees
    # ------------------------------------------------------------------

    employee_rows = frappe.get_all(
        "Employee",
        filters={
            "job_applicant": ["in", applicant_names],
        },
        fields=[
            "name",
            "employee_name",
            "job_applicant",
        ],
    )

    employees_by_applicant = {
        employee.job_applicant: employee
        for employee in employee_rows
    }

    # ------------------------------------------------------------------
    # Employee Onboarding
    # ------------------------------------------------------------------

    onboarding_rows = frappe.get_all(
        "Employee Onboarding",
        filters={
            "job_applicant": ["in", applicant_names],
            "docstatus": ["!=", 2],
        },
        fields=[
            "name",
            "job_applicant",
            "employee",
            "employee_name",
            "boarding_status",
            "date_of_joining",
            "boarding_begins_on",
        ],
    )

    onboarding_by_applicant = {
        onboarding.job_applicant: onboarding
        for onboarding in onboarding_rows
    }

    # ------------------------------------------------------------------
    # Compute recruitment stage
    # ------------------------------------------------------------------

    def compute_stage(applicant):
        status = applicant.status
        applicant_interviews = interviews_by_applicant.get(
            applicant.name,
            [],
        )

        offer = offers_by_applicant.get(applicant.name)
        onboarding = onboarding_by_applicant.get(applicant.name)
        employee = employees_by_applicant.get(applicant.name)

        # --------------------------------------------------------------
        # Terminal / transversal statuses
        # --------------------------------------------------------------

        if status == "Rejected":
            return "rejected", False

        if status == "Hold":
            return "hold", False

        # --------------------------------------------------------------
        # Initial qualification
        # --------------------------------------------------------------

        if status in ("Open", "Replied"):
            return "to_qualify", False

        # --------------------------------------------------------------
        # Accepted
        # --------------------------------------------------------------

        if status == "Accepted":
            if onboarding:
                return "onboarding", False

            return "offer_accepted", False

        # --------------------------------------------------------------
        # Shortlisted
        # --------------------------------------------------------------

        if status == "Shortlisted":
            # Cancelled interviews do not participate in the calculation.
            active_interviews = [
                interview
                for interview in applicant_interviews
                if interview.status != "Cancelled"
            ]

            has_rejected_interview = any(
                interview.status == "Rejected"
                for interview in active_interviews
            )

            # No active interview means that an interview must be scheduled.
            if not active_interviews:
                return "interview_to_schedule", has_rejected_interview

            # Any Pending / Under Review means that the interview process
            # is still active.
            has_pending_interview = any(
                interview.status in ("Pending", "Under Review")
                for interview in active_interviews
            )

            if has_pending_interview:
                return "interviews_in_progress", has_rejected_interview

            # At this point there are no Pending / Under Review interviews.
            #
            # If all active interviews are Cleared, the candidate is ready
            # for an offer.
            all_cleared = all(
                interview.status == "Cleared"
                for interview in active_interviews
            )

            if all_cleared:
                if offer:
                    return "offer_sent", has_rejected_interview

                return "ready_for_offer", has_rejected_interview

            # Defensive fallback.
            #
            # This protects the pipeline if HRMS introduces another
            # Interview status later that we do not know about yet.
            return "interviews_in_progress", has_rejected_interview

        # --------------------------------------------------------------
        # Unknown status
        # --------------------------------------------------------------

        return "to_qualify", False

    # ------------------------------------------------------------------
    # Build pipeline
    # ------------------------------------------------------------------

    pipeline = {}

    for applicant in applicants:
        job_opening = job_openings.get(applicant.job_title)
        offer = offers_by_applicant.get(applicant.name)
        employee = employees_by_applicant.get(applicant.name)
        onboarding = onboarding_by_applicant.get(applicant.name)

        stage, has_rejected_interview = compute_stage(applicant)

        applicant["job_opening"] = job_opening
        applicant["offer"] = offer
        applicant["employee"] = employee
        applicant["onboarding"] = onboarding

        applicant["interviews"] = interviews_by_applicant.get(
            applicant.name,
            [],
        )

        applicant["has_rejected_interview"] = has_rejected_interview
        applicant["recruitment_stage"] = stage

        pipeline.setdefault(stage, []).append(applicant)

    # ------------------------------------------------------------------
    # Fixed Kanban order
    # ------------------------------------------------------------------

    stage_order = [
        "to_qualify",
        "interview_to_schedule",
        "interviews_in_progress",
        "ready_for_offer",
        "offer_sent",
        "offer_accepted",
        "onboarding",
        "hold",
        "rejected",
    ]

    return {
        "pipeline": [
            {
                "status": stage,
                "applicants": pipeline.get(stage, []),
            }
            for stage in stage_order
            if pipeline.get(stage)
        ]
    }

@frappe.whitelist()
def get_job_openings(
    filters: dict | None = None,
    fields: list[str] | None = None,
    limit_start: int = 0,
    limit_page_length: int = 20,
) -> list[dict]:
    if not filters:
        filters = {}

    if not fields:
        fields = [
            "name",
            "job_title",
            "designation",
            "department",
            "location",
            "status",
            "posted_on",
            "employment_type",
            "company",
        ]

    job_openings = frappe.get_all(
        "Job Opening",
        filters=filters,
        fields=fields,
        limit_start=limit_start,
        limit_page_length=limit_page_length,
        order_by="posted_on desc",
    )

    if not job_openings:
        return []

    # Le Job Applicant est lié au Job Opening via son champ `job_title`.
    # Ici, `job_title` contient donc le nom de l'offre (name),
    # pas le titre affiché de l'offre.
    job_opening_names = list(
        {
            opening.get("name")
            for opening in job_openings
            if opening.get("name")
        }
    )

    applicant_counts = {}

    if job_opening_names:
        rows = frappe.db.sql(
            """
            SELECT
                job_title,
                COUNT(*) AS applicants_count
            FROM `tabJob Applicant`
            WHERE job_title IN %(job_openings)s
            GROUP BY job_title
            """,
            {
                "job_openings": tuple(job_opening_names),
            },
            as_dict=True,
        )

        applicant_counts = {
            row["job_title"]: row["applicants_count"]
            for row in rows
        }

    for opening in job_openings:
        opening["applicants_count"] = applicant_counts.get(
            opening.get("name"),
            0,
        )

    return job_openings


@frappe.whitelist()
def get_manager_summary():
    user = frappe.session.user

    employee = frappe.db.get_value(
        "Employee",
        {"user_id": user},
        ["name", "employee_name", "department"],
        as_dict=True,
    )

    if not employee:
        return {
            "team_members": 0,
            "present_today": 0,
            "on_leave_today": 0,
            "pending_approvals": 0,
        }

    team_members = frappe.get_all(
        "Employee",
        filters={
            "reports_to": employee.name,
            "status": "Active",
        },
        pluck="name",
    )

    return {
        "team_members": len(team_members),
        "present_today": 0,
        "on_leave_today": 0,
        "pending_approvals": 0,
    }
    
@frappe.whitelist()
def get_hr_summary():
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
    
@frappe.whitelist()
def get_my_training() -> dict:
    """Return the current employee's training journey."""

    employee = frappe.db.get_value(
        "Employee",
        {"user_id": frappe.session.user},
        ["name", "employee_name"],
        as_dict=True,
    )

    if not employee:
        return {
            "employee": None,
            "upcoming": [],
            "ongoing": [],
            "completed": [],
            "stats": {
                "this_year": 0,
                "upcoming": 0,
                "to_evaluate": 0,
                "catalog": 0,
            },
        }

    events = frappe.db.sql(
        """
        SELECT
            te.name,
            te.event_name,
            te.training_program,
            te.event_status,
            te.has_certificate,
            te.type,
            te.level,
            te.location,
            te.delivery_mode,
            te.start_time,
            te.end_time,

            tee.status AS participant_status,
            tee.attendance,
            tee.is_mandatory

        FROM `tabTraining Event` te

        INNER JOIN `tabTraining Event Employee` tee
            ON tee.parent = te.name

        WHERE tee.employee = %(employee)s

        ORDER BY te.start_time DESC
        """,
        {
            "employee": employee.name,
        },
        as_dict=True,
    )

    now = now_datetime()
    current_year = now.year

    upcoming = []
    ongoing = []
    completed = []

    for event in events:
        start_time = event.start_time
        end_time = event.end_time

        # Session à venir
        if (
            event.event_status == "Scheduled"
            and start_time
            and start_time > now
        ):
            upcoming.append(event)

        # Session actuellement en cours
        elif (
            event.event_status == "Scheduled"
            and start_time
            and end_time
            and start_time <= now <= end_time
        ):
            ongoing.append(event)

        # Session officiellement terminée
        elif event.event_status == "Completed":
            completed.append(event)

    this_year_events = [
        event
        for event in events
        if event.start_time
        and getdate(event.start_time).year == current_year
    ]

    to_evaluate = [
        event
        for event in completed
        if event.participant_status != "Feedback Submitted"
    ]

    # Nombre de formations disponibles dans le catalogue
    catalog = frappe.db.count(
        "Training Program",
        {"status": "Scheduled"},
    )

    return {
        "employee": employee,

        "upcoming": upcoming,

        "ongoing": ongoing,

        "completed": completed,

        "stats": {
            "this_year": len(this_year_events),
            "upcoming": len(upcoming),
            "to_evaluate": len(to_evaluate),
            "catalog": catalog,
        },
    }


@frappe.whitelist()
def get_training_catalogue(search: str | None = None) -> dict:
    """Return active training programs with their next scheduled session."""

    filters = {
        "status": "Scheduled",
    }

    programs = frappe.get_all(
        "Training Program",
        filters=filters,
        fields=[
            "name",
            "training_program",
            "status",
            "company",
            "trainer_name",
            "trainer_email",
            "supplier",
            "description",
        ],
        order_by="training_program asc",
    )

    if search:
        search = search.strip().lower()

        programs = [
            program
            for program in programs
            if search in (program.training_program or "").lower()
            or search in (program.description or "").lower()
            or search in (program.trainer_name or "").lower()
        ]

    now = now_datetime()

    for program in programs:
        next_event = frappe.db.sql(
            """
            SELECT
                name,
                event_name,
                event_status,
                type,
                level,
                location,
                delivery_mode,
                start_time,
                end_time,
                has_certificate
            FROM `tabTraining Event`
            WHERE
                training_program = %(training_program)s
                AND event_status = 'Scheduled'
                AND start_time >= %(now)s
            ORDER BY start_time ASC
            LIMIT 1
            """,
            {
                "training_program": program.name,
                "now": now,
            },
            as_dict=True,
        )

        program["next_event"] = next_event[0] if next_event else None

    return {
        "programs": programs,
    }

@frappe.whitelist()
def get_training_program_detail(training_program: str) -> dict:
        """Return the employee-facing details of a training programme."""
        program = frappe.db.get_value(
                "Training Program",
                training_program,
                [
                        "name",
                        "training_program",
                        "status",
                        "company",
                        "trainer_name",
                        "trainer_email",
                        "supplier",
                        "description",
                ],
                as_dict=True,
        )

        if not program:
                frappe.throw(
                        frappe._("Training Program {0} not found.").format(training_program)
                )

        events = frappe.db.sql(
                """
                SELECT
                        name,
                        event_name,
                        event_status,
                        type,
                        level,
                        location,
                        delivery_mode,
                        start_time,
                        end_time,
                        has_certificate
                FROM `tabTraining Event`
                WHERE training_program = %(training_program)s
                  AND event_status = 'Scheduled'
                  AND start_time >= %(now)s
                ORDER BY start_time ASC
                """,
                {
                        "training_program": training_program,
                        "now": now_datetime(),
                },
                as_dict=True,
        )

        return {
                "program": program,
                "upcoming_events": events,
        }
        
@frappe.whitelist()
def request_training(training_program: str) -> str:
    """Create a training request for the current employee."""
    employee = _require_employee()

    if not frappe.db.exists("Training Program", training_program):
        frappe.throw(
            frappe._("Training Program {0} not found.").format(training_program)
        )

    company = frappe.db.get_value("Employee", employee, "company")

    # Avoid duplicate active requests for the same programme.
    existing = frappe.db.exists(
        "Training Request",
        {
            "employee": employee,
            "training_program": training_program,
            "status": ("in", ["Open", "Approved", "Planned"]),
        },
    )

    if existing:
        return existing

    request = frappe.get_doc(
        {
            "doctype": "Training Request",
            "employee": employee,
            "company": company,
            "source": "Employee",
            "training_program": training_program,
            "status": "Open",
            "priority": "Medium",
        }
    )

    request.insert()

    return request.name