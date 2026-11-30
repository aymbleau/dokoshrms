# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Shared security utilities for HRMS API.

This module centralizes the core security primitives used across HRMS API modules
to avoid circular dependencies and duplication. It contains only the fundamental
access-control helpers — not domain-specific business logic.

ARCHITECTURAL DECISION — Manager Authorization Model (Option A)
===============================================================

The explicit Frappe role "Manager" is the SOLE source of authority for accessing
Manager features (endpoints, routes, UI surfaces).

Employee.reports_to hierarchy serves ONLY to determine:
- organizational structure
- team membership (who reports to whom)
- visible employee scope (subtree for drill-down)
- data displayed in Manager features

It is NEVER an authorization mechanism.

Implications:
- An Employee with subordinates but NO "Manager" role has NO Manager permissions.
- A user WITH "Manager" role but ZERO subordinates HAS Manager permissions.
- "HR Manager" does NOT imply "Manager" (and vice versa).
- An HR team lead holds BOTH "Manager" AND "HR Manager" explicitly.
- No automatic derivation from reports_to, subordinate count, or visible employees.

This separation is intentional and must be preserved.
"""

import frappe
from frappe.utils.nestedset import get_descendants_of


# Roles that see every employee, regardless of hierarchy. Mirrors the SPA's
# session.isHR (HR_ROLES in dokosrh/src/data/session.js).
# Exported as HR_ROLES for use by frontend (via get_current_user_info) and
# other backend modules (e.g. employee_vault_document).
HR_ROLES = ("HR Manager", "HR User")

# Backward compatibility alias for existing imports
_FULL_ACCESS_ROLES = HR_ROLES

# Explicit Manager role — the ONLY authorization source for Manager features.
# See module docstring for the architectural decision (Option A).
MANAGER_ROLE = "Manager"


def _session_employee(user: str | None = None) -> str | None:
	"""Active Employee linked to the given user (or session user), or None."""
	user = user or frappe.session.user
	return frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")


def _require_employee() -> str:
	"""Ensure the session user has a linked Employee; raise if not."""
	employee = _session_employee()
	if not employee:
		frappe.throw(
			frappe._("No Employee is linked to your user account. Ask an administrator to set one up."),
			frappe.PermissionError,
			title=frappe._("Action unavailable"),
		)
	return employee


def _sees_all_employees(user: str | None = None) -> bool:
	"""Whether the given user (or session user) sees all employees (Administrator / HR Manager / HR User)."""
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	return any(role in HR_ROLES for role in frappe.get_roles(user))


def _is_manager(user: str | None = None) -> bool:
	"""Whether the given user (or session user) holds the explicit Manager role.

	This is the SOLE authorization check for Manager features.
	Hierarchy (reports_to, subordinates) is NEVER used for authorization.
	"""
	user = user or frappe.session.user
	return MANAGER_ROLE in frappe.get_roles(user)


def _assert_is_manager() -> None:
	"""Gate Manager-only endpoints: raise PermissionError if caller lacks Manager role.

	This must be used by all Manager endpoints (e.g. the roster manager views)
	and must NOT depend on hierarchy or team size.
	"""
	if not _is_manager():
		frappe.throw(
			frappe._("Manager role is required to access this resource."),
			frappe.PermissionError,
			title=frappe._("Manager access required"),
		)


def _visible_employee_names(user: str | None = None) -> list[str] | None:
	"""Employees the given user (or session user) may see in HRMS.

	Returns ``None`` to mean "no restriction" (Administrator / HR). Otherwise the
	user's employee plus its whole ``reports_to`` subtree (NestedSet
	descendants). A user without an Employee record (and not HR) sees nobody.
	"""
	if _sees_all_employees(user):
		return None
	employee = _session_employee(user)
	if not employee:
		return []
	# The hierarchy IS the access boundary here, so it must not itself require
	# permission on Employee: the "Manager" role carries none by design, and
	# get_descendants_of() is permission-checked by default.
	return [employee, *get_descendants_of("Employee", employee, ignore_permissions=True)]


def _assert_can_view_employee(employee: str) -> None:
	"""Validate that the session user may view the given employee.

	Raises PermissionError if the employee is outside the caller's visible set.
	"""
	visible = _visible_employee_names()
	if visible is not None and employee not in visible:
		frappe.throw(
			frappe._("You are not permitted to view this employee."),
			frappe.PermissionError,
		)


def _assert_employee_in_manager_scope(employee: str) -> None:
	"""Raise if a Manager targets an employee outside their visible scope."""
	if not _is_manager():
		return

	visible = _visible_employee_names()

	if visible is not None and employee not in visible:
		frappe.throw(frappe._("Employee not in your team"), frappe.PermissionError)


def _is_manager_acting_in_scope(employee: str) -> bool:
	"""Return True if the current user is a Manager acting within their team scope for the given employee.

	This is used to bypass global Shift Assignment permissions when a Manager
	operates on their own team members.
	"""
	if not _is_manager():
		return False

	visible = _visible_employee_names()
	return visible is not None and employee in visible


# Request lifecycle approval fields
# doctype -> (status field, approved value, rejected value). Doctypes absent
# from this map (e.g. Attendance Request) have no decision field: approving just
# submits them.
_APPROVAL_FIELDS = {
	"Leave Application": ("status", "Approved", "Rejected"),
	"Expense Claim": ("approval_status", "Approved", "Rejected"),
	"Shift Request": ("status", "Approved", "Rejected"),
	"Employee Checkin Correction Request": ("status", "Approved", "Rejected"),
}

# doctype -> field holding the assigned approver's User. Used to authorise the
# caller before they can act on a request.
_APPROVER_FIELDS = {
	"Leave Application": "leave_approver",
	"Expense Claim": "expense_approver",
	"Shift Request": "approver",
	"Employee Checkin Correction Request": "approver",
}

# Doctypes the approvals inbox can act on (decision-field doctypes + the
# approver-submits-only Attendance Request).
_APPROVABLE_DOCTYPES = (*_APPROVAL_FIELDS.keys(), "Attendance Request")

# Doctypes whose own draft/submitted requests the employee may withdraw.
_OWN_REQUEST_DOCTYPES = (
	"Leave Application",
	"Expense Claim",
	"Shift Request",
	"Attendance Request",
	"Employee Checkin Correction Request",
	"Employee Advance",
)


def _assert_can_approve(doc) -> None:
	"""Authorise the caller to decide this request.

	Allowed if they are the request's assigned approver, or hold the HR Manager
	role (HR can act on behalf), or are a Manager and the request's employee
	is within their visible scope. This must not rely on the approvals-inbox query
	(client-side / filtered) — the endpoint is callable directly with any name.
	"""
	user = frappe.session.user
	if doc.doctype == "Employee Checkin Correction Request" and frappe.db.get_value(
		"Employee", doc.employee, "user_id"
	) == user:
		frappe.throw(frappe._("You cannot approve your own check-in correction request."), frappe.PermissionError)
	approver_field = _APPROVER_FIELDS.get(doc.doctype)
	if approver_field and doc.get(approver_field) == user:
		return
	if "HR Manager" in frappe.get_roles(user):
		return
	if _is_manager(user):
		visible = _visible_employee_names(user)
		if visible is not None and doc.employee in visible:
			return
	frappe.throw(
		frappe._("Only the assigned approver may decide this request."),
		frappe.PermissionError,
	)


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
		"Employee Checkin Correction Request",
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
		"Employment Contract",
		# People — employee document vault
		"Employee Vault Document",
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
		# HR task details
		"Task",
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
		"Professional Review",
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


def _assert_can_view_expense_claim(claim: str) -> None:
	"""Row-level guard for Expense Claim reads/writes via generic endpoints.

	Expense Claim carries a finer business scope than DocPerms alone: an
	Expense Approver holds full DocPerms but must only reach the claims
	actually assigned to them, and a Manager must stay within their team.
	Allowed: Administrator, HR roles (global, mirroring current DocPerms),
	the claim owner, the designated approver, a Manager in visible scope.
	Everyone else is refused. This guards document access only — workflow
	decisions stay under ``_assert_can_approve`` and are intentionally separate.
	"""
	user = frappe.session.user
	if user == "Administrator":
		return
	if _sees_all_employees(user):
		return

	info = frappe.db.get_value("Expense Claim", claim, ["employee", "expense_approver"], as_dict=True)
	if not info:
		frappe.throw(
			frappe._("You are not permitted to view this expense claim."),
			frappe.PermissionError,
		)

	# Owner: the employee the claim belongs to.
	if info.employee and info.employee == _session_employee(user):
		return

	# Designated approver only — the Expense Approver role alone grants nothing.
	if info.expense_approver and info.expense_approver == user:
		return

	# Manager within their visible team scope (never a new Manager definition).
	if _is_manager(user):
		visible = _visible_employee_names(user)
		if visible is not None and info.employee in visible:
			return

	frappe.throw(
		frappe._("You are not permitted to view this expense claim."),
		frappe.PermissionError,
	)


def _can_access_assigned_feedback(name: str, perm: str) -> bool:
	"""Check a reviewer task without applying the reviewee's Employee User Permission."""
	if _sees_all_employees() or not frappe.has_permission("Employee Performance Feedback", ptype=perm):
		return False
	employee = _session_employee()
	feedback = frappe.db.get_value(
		"Employee Performance Feedback", name, ["reviewer", "docstatus"], as_dict=True
	)
	if not employee or not feedback or feedback.reviewer != employee:
		return False
	return perm == "read" or (perm in {"write", "submit"} and not feedback.docstatus)


# Doctypes needing a row-level check beyond frappe.has_permission before a record
# page may read or write them.
#
# Employee is the load-bearing entry: it IS in _AREA_FORM_DOCTYPES, but the
# dokosrh visibility rule (self + reports_to subtree) lives in
# _visible_employee_names(), NOT in Frappe permissions. Without this guard a
# manager holding Employee read permission could pull any employee's full record
# through get_record, bypassing the boundary the Employee file enforces.
#
# Expense Claim follows the same pattern with its own business scope (owner,
# designated approver, team scope, HR) — see _assert_can_view_expense_claim.
_RECORD_EXTRA_GUARDS = {
	"Employee": _assert_can_view_employee,
	"Expense Claim": _assert_can_view_expense_claim,
}


def _assert_record_access(doctype: str, name: str, perm: str) -> None:
	"""Allow-list + Frappe permission + any row-level guard, for a record page."""
	# A reviewer is assigned a specific feedback row even though an Employee User
	# Permission normally hides rows whose reviewee is another employee. The
	# scoped helper checks the assignment and the DocType role permission first.
	if doctype == "Employee Performance Feedback" and not _sees_all_employees():
		if _can_access_assigned_feedback(name, perm):
			return
		frappe.throw(frappe._("You are not permitted to access this feedback."), frappe.PermissionError)
	# Expense Claim owners are allowed to read their own claims through the
	# self-service API even when their role has no generic DocPerm read grant.
	if doctype == "Expense Claim" and perm == "read":
		_assert_can_view_expense_claim(name)
		return
	# Approvers and Managers may receive an inbox item through the scoped approval
	# query even when the underlying DocType has not shared the record with them.
	# Let that same server-side decision guard authorize reading its detail page.
	if doctype in _APPROVABLE_DOCTYPES and perm == "read":
		if doctype not in _AREA_FORM_DOCTYPES:
			frappe.throw(frappe._("{0} is not available here.").format(doctype), frappe.PermissionError)
		if frappe.has_permission(doctype, ptype="read", doc=name):
			return
		_assert_can_approve(frappe.get_doc(doctype, name))
		return
	_assert_area_doctype(doctype, _AREA_FORM_DOCTYPES, perm, doc=name)
	if guard := _RECORD_EXTRA_GUARDS.get(doctype):
		guard(name)


# ---------------------------------------------------------------------------
# User-role management from the Employee file
#
# An HR Manager may explicitly grant or revoke a CLOSED set of non-privileged
# roles on the User linked to a visible Employee. Only Administrator may touch
# privileged roles. "Every role except X" is deliberately NOT an allow-list:
# anything absent from the actor's set is refused server-side.
# ---------------------------------------------------------------------------

# Roles an HR Manager may grant or revoke on another user's account.
HR_MANAGER_ASSIGNABLE_ROLES = frozenset(
	{
		"Employee",
		MANAGER_ROLE,
		"HR User",
	}
)

# Roles only an Administrator may grant or revoke through DokosRH.
PRIVILEGED_ROLES = frozenset(
	{
		"HR Manager",
		"System Manager",
		"Administrator",
	}
)

# Technical / system roles DokosRH never manages.
SYSTEM_ROLES = frozenset(
	{
		"Guest",
		"All",
	}
)


def _role_management_actor(user: str | None = None) -> str | None:
	"""Role-management capacity of the given user (or session user).

	Returns ``"administrator"``, ``"hr_manager"`` or ``None`` (no capacity).
	HR User, Manager and plain Employees get nothing here — the need is
	specifically scoped to HR Managers (plus Administrator).
	"""
	user = user or frappe.session.user
	if user == "Administrator":
		return "administrator"
	if "HR Manager" in frappe.get_roles(user):
		return "hr_manager"
	return None


def _assignable_roles(actor: str) -> frozenset:
	"""Closed set of roles the given actor may grant or revoke."""
	if actor == "administrator":
		return HR_MANAGER_ASSIGNABLE_ROLES | PRIVILEGED_ROLES
	return HR_MANAGER_ASSIGNABLE_ROLES


def _explicit_user_roles(user: str) -> set:
	"""Roles explicitly assigned to the user (``Has Role`` rows).

	Unlike ``frappe.get_roles()``, this neither injects the automatic All /
	Guest / Desk User roles nor hides an explicitly assigned ``Administrator``
	row (``Administrator`` is part of Frappe's ``AUTOMATIC_ROLES`` and would
	otherwise be invisible to role diffs). What is stored is what is managed.
	"""
	return set(frappe.get_all("Has Role", filters={"parent": user}, pluck="role"))


def _assert_can_manage_user_roles(target_user: str) -> frozenset:
	"""Gate role read/write on another user's account.

	Enforces, in order: actor capacity, no self-service (except Administrator),
	no privileged target (except Administrator), and returns the actor's closed
	assignable set for the caller to validate the payload against.
	"""
	actor = _role_management_actor()
	if actor is None:
		frappe.throw(
			frappe._("Only HR Managers and Administrators may manage user roles."),
			frappe.PermissionError,
		)

	if actor != "administrator":
		if target_user == frappe.session.user:
			frappe.throw(
				frappe._("You cannot modify your own roles."),
				frappe.PermissionError,
			)
		if set(frappe.get_roles(target_user)) & PRIVILEGED_ROLES:
			frappe.throw(
				frappe._("You cannot manage the roles of a privileged user."),
				frappe.PermissionError,
			)

	return _assignable_roles(actor)
