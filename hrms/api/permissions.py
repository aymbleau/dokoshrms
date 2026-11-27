# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Permission Query Conditions for organizational DocTypes (Department, Company).

These functions implement the visibility rules for Department and Company
list views and reports, aligned with the HRMS security model:

- HR roles (HR Manager, HR User) and Administrator see everything.
- Manager role sees departments/companies within their organizational scope.
- Employee sees only their own department/company.
- No implicit privileges: roles are explicit, hierarchy determines scope only.
"""

import frappe

from hrms.api.security_utils import HR_ROLES, MANAGER_ROLE, _sees_all_employees, _visible_employee_names, _session_employee

PERFORMANCE_ADMIN_ROLES = {*HR_ROLES, "System Manager"}


def _performance_employee(user: str) -> str | None:
	"""Return the active employee linked to a performance-task user."""
	return frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")


def _performance_scope(user: str, doctype: str, fieldname: str) -> str:
	"""Build the row condition limiting a performance DocType to its task owner."""
	if user == "Administrator" or set(frappe.get_roles(user)) & PERFORMANCE_ADMIN_ROLES:
		return ""
	employee = _performance_employee(user)
	if not employee:
		return "1 = 0"
	return f"`tab{doctype}`.`{fieldname}` = {frappe.db.escape(employee)}"


def get_appraisal_permission_query_conditions(user: str | None = None) -> str:
	"""Limit employee appraisal lists to their own records; HR keeps DocPerm scope."""
	return _performance_scope(user or frappe.session.user, "Appraisal", "employee")


def get_employee_feedback_permission_query_conditions(user: str | None = None) -> str:
	"""Limit feedback lists to the assigned reviewer; HR keeps DocPerm scope."""
	return _performance_scope(user or frappe.session.user, "Employee Performance Feedback", "reviewer")


def has_performance_record_permission(
	doc, ptype: str = "read", user: str | None = None, debug: bool = False
) -> bool:
	"""Restrict direct performance reads and edits to an employee's assigned task."""
	user = user or frappe.session.user
	if user == "Administrator" or set(frappe.get_roles(user)) & PERFORMANCE_ADMIN_ROLES:
		return True
	if not doc:
		return False
	employee = _performance_employee(user)
	if not employee:
		return False
	if doc.doctype == "Appraisal":
		return ptype in {"read", "write"} and doc.employee == employee
	if doc.doctype == "Employee Performance Feedback":
		assigned = doc.reviewer == employee
		if ptype == "read":
			return assigned
		if ptype in {"write", "submit"}:
			return assigned and not doc.docstatus
		return False
	return False


def get_checkin_correction_permission_query_conditions(
	user: str | None = None, doctype: str | None = None
) -> str:
	"""Limit correction request lists to the requester, approver, HR, or scoped manager."""
	user = user or frappe.session.user
	if user == "Administrator" or set(frappe.get_roles(user)) & PERFORMANCE_ADMIN_ROLES:
		return ""
	conditions = []
	employee = _performance_employee(user)
	if employee:
		conditions.append(f"`tabEmployee Checkin Correction Request`.`employee` = {frappe.db.escape(employee)}")
	conditions.append(f"`tabEmployee Checkin Correction Request`.`approver` = {frappe.db.escape(user)}")
	if MANAGER_ROLE in frappe.get_roles(user):
		visible = _visible_employee_names(user)
		if visible:
			quoted = ", ".join(frappe.db.escape(name) for name in visible)
			conditions.append(f"`tabEmployee Checkin Correction Request`.`employee` in ({quoted})")
	return f"({' OR '.join(conditions)})" if conditions else "1 = 0"


def has_checkin_correction_permission(doc, ptype: str = "read", user: str | None = None, debug=False) -> bool:
	"""Restrict direct correction request reads to its owner or authorised approver scope."""
	user = user or frappe.session.user
	if user == "Administrator" or set(frappe.get_roles(user)) & PERFORMANCE_ADMIN_ROLES:
		return True
	if ptype == "create":
		return bool(_performance_employee(user))
	if ptype != "read":
		return False
	if not doc:
		return False
	if doc.approver == user or doc.employee == _performance_employee(user):
		return True
	return MANAGER_ROLE in frappe.get_roles(user) and doc.employee in (_visible_employee_names(user) or [])


def _get_user_employee(user: str) -> str | None:
	"""Get the Employee linked to a user, if any."""
	return frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")


def _get_user_companies(user: str) -> list[str]:
	"""Get companies accessible to the user via their Employee record."""
	employee = _get_user_employee(user)
	if not employee:
		return []
	company = frappe.db.get_value("Employee", employee, "company")
	return [company] if company else []


def _get_user_departments(user: str) -> list[str]:
	"""Get departments accessible to the user via their Employee record."""
	employee = _get_user_employee(user)
	if not employee:
		return []
	department = frappe.db.get_value("Employee", employee, "department")
	return [department] if department else []


def _get_manager_department_scope(user: str) -> list[str]:
	"""Get all departments in the manager's organizational scope (self + subtree).

	Uses the same visibility logic as _visible_employee_names but extracts
	departments from the visible employees.
	"""
	visible_employees = _visible_employee_names(user)
	if visible_employees is None:
		# HR/Admin sees all
		return []

	if not visible_employees:
		return []

	# Get unique departments from visible employees
	departments = frappe.get_all(
		"Employee",
		filters={"name": ["in", visible_employees], "department": ["!=", ""]},
		pluck="department",
	)
	return list(set(departments))


def _get_manager_company_scope(user: str) -> list[str]:
	"""Get all companies in the manager's organizational scope."""
	visible_employees = _visible_employee_names(user)
	if visible_employees is None:
		return []

	if not visible_employees:
		return []

	companies = frappe.get_all(
		"Employee",
		filters={"name": ["in", visible_employees], "company": ["!=", ""]},
		pluck="company",
	)
	return list(set(companies))


def get_department_permission_query_conditions(user: str | None = None) -> str:
	"""Permission Query Condition for Department.

	Visibility rules:
	- Administrator / HR Manager / HR User: all departments (no restriction)
	- Manager: departments in their organizational scope (self + reports_to subtree)
	- Employee: their own department only
	- No Employee record / no department: no access (1=0)

	Uses NestedSet lft/rgt for subtree inclusion when Manager has a department.
	"""
	user = user or frappe.session.user

	if user == "Administrator":
		return ""

	roles = set(frappe.get_roles(user))

	# HR roles see everything
	if roles & set(HR_ROLES):
		return ""

	# Manager role: departments in organizational scope
	if MANAGER_ROLE in roles:
		departments = _get_manager_department_scope(user)
		if not departments:
			return "1 = 0"

		# Use NestedSet to include sub-departments
		dept_details = frappe.get_all(
			"Department",
			filters={"name": ["in", departments]},
			fields=["name", "lft", "rgt"],
		)

		if not dept_details:
			return "1 = 0"

		# Build OR condition for each department's subtree
		conditions = []
		for dept in dept_details:
			conditions.append(
				f"(`tabDepartment`.`lft` >= {dept.lft} AND `tabDepartment`.`rgt` <= {dept.rgt})"
			)

		return "(" + " OR ".join(conditions) + ")"

	# Regular employee: only their own department
	departments = _get_user_departments(user)
	if not departments:
		return "1 = 0"

	return f"`tabDepartment`.`name` = {frappe.db.escape(departments[0])}"


def get_company_permission_query_conditions(user: str | None = None) -> str:
	"""Permission Query Condition for Company.

	Visibility rules:
	- Administrator / HR Manager / HR User: all companies (no restriction)
	- Manager: companies in their organizational scope (via visible employees)
	- Employee: their own company only
	- No Employee record / no company: no access (1=0), UNLESS the user has
	  explicit read/select permission on the Company doctype (e.g. Accounts User,
	  Accounts Manager, Auditor, System Manager with Company-level access).
	"""
	user = user or frappe.session.user

	if user == "Administrator":
		return ""

	roles = set(frappe.get_roles(user))

	# HR roles see everything
	if roles & set(HR_ROLES):
		return ""

	# Manager role: companies in organizational scope
	if MANAGER_ROLE in roles:
		companies = _get_manager_company_scope(user)
		if not companies:
			return "1 = 0"
		escaped = [frappe.db.escape(c) for c in companies]
		return f"`tabCompany`.`name` IN ({', '.join(escaped)})"

	# Regular employee: only their own company
	# But if the user has read permission on Company doctype (e.g. accounting/audit roles),
	# don't restrict them — let them see all companies via their DocPerm entries.
	if any(
		perm.role in roles - {"Employee", "All", "Guest", "Desk User"}
		and perm.permlevel == 0
		and not perm.if_owner
		and (perm.read or perm.select)
		for perm in frappe.get_meta("Company").permissions
	):
		return ""

	companies = _get_user_companies(user)
	if not companies:
		return "1 = 0"

	return f"`tabCompany`.`name` = {frappe.db.escape(companies[0])}"
