"""Employee leave request endpoints."""

import frappe
from hrms.api.security_utils import _assert_hr_area
from frappe.query_builder import Order
from frappe.utils import cint, getdate, strip_html, today

from erpnext.setup.doctype.employee.employee import get_holiday_list_for_employee

from hrms.api.security_utils import _assert_can_view_employee, _require_employee, _session_employee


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
def get_leave_balance_map(employee: str | None = None) -> dict[str, dict[str, float]]:
	"""
	Returns a map of leave type and balance details like:
	{
	        'Casual Leave': {'allocated_leaves': 10.0, 'balance_leaves': 5.0},
	        'Earned Leave': {'allocated_leaves': 3.0, 'balance_leaves': 3.0},
	}
	"""
	from hrms.hr.doctype.leave_application.leave_application import get_leave_details

	if employee:
		# An explicit employee may be another person's record: authorise the
		# caller against their visibility (self + managed subtree; all for HR/Admin).
		from hrms.api.security_utils import _assert_can_view_employee

		_assert_can_view_employee(employee)
	else:
		from hrms.api import get_current_employee

		employee = get_current_employee()

	date = getdate()
	leave_map = {}

	leave_details = get_leave_details(employee, date)
	allocation = leave_details["leave_allocation"]

	for leave_type, details in allocation.items():
		leave_map[leave_type] = {
			"allocated_leaves": details.get("total_leaves"),
			"balance_leaves": details.get("remaining_leaves"),
		}

	return leave_map


@frappe.whitelist()
def get_holidays_for_employee(employee: str) -> list[dict]:
	# @dokos: self-service (/dokosrh leave calendar) — the session employee always gets
	# their own holidays, whatever their Employee/Holiday List permissions (f472bcc61).
	if employee != _session_employee():
		frappe.has_permission("Employee", "read", employee, throw=True)

	holiday_list = get_holiday_list_for_employee(employee, raise_exception=False)
	if not holiday_list:
		return []

	Holiday = frappe.qb.DocType("Holiday")
	holidays = (
		frappe.qb.from_(Holiday)
		.select(Holiday.name, Holiday.holiday_date, Holiday.description)
		.where((Holiday.parent == holiday_list) & (Holiday.weekly_off == 0))
		.orderby(Holiday.holiday_date, order=Order.asc)
	).run(as_dict=True)

	for holiday in holidays:
		holiday["description"] = strip_html(holiday["description"] or "").strip()

	return holidays


@frappe.whitelist()
def get_leave_types(employee: str, date: str) -> list:
	from hrms.hr.doctype.leave_application.leave_application import get_leave_details

	date = date or getdate()

	# Get leave details validate leave access internally
	leave_details = get_leave_details(employee, date)
	leave_types = list(leave_details["leave_allocation"].keys()) + leave_details["lwps"]

	return leave_types


@frappe.whitelist()
def get_leave_applications(
	employee: str | None = None,
	approver_id: str | None = None,
	for_approval: bool = False,
	limit: int | None = None,
) -> list[dict]:
	from hrms.api import get_filters, get_workflow_state_field

	# Self-service scope (/leave, /dashboard/leaves, planning): ALWAYS filter to the
	# session user's own Employee. The HR role does NOT widen this scope.
	# The client-side `employee` parameter is ignored for self-service.
	if not for_approval:
		employee = _session_employee()
		if not employee:
			return []
	else:
		# Approval inbox: employee is the approver; validate access if provided.
		if employee:
			_assert_can_view_employee(employee)

	filters = get_filters("Leave Application", employee, approver_id, for_approval)
	fields = [
		"name",
		"posting_date",
		"employee",
		"employee_name",
		"leave_type",
		"status",
		"docstatus",
		"from_date",
		"to_date",
		"half_day",
		"half_day_date",
		"description",
		"total_leave_days",
		"leave_balance",
		"leave_approver",
		"posting_date",
		"creation",
	]

	if workflow_state_field := get_workflow_state_field("Leave Application"):
		fields.append(workflow_state_field)

	applications = frappe.get_list(
		"Leave Application",
		fields=fields,
		filters=filters,
		order_by="posting_date desc",
		limit=limit,
	)

	# Defense-in-depth: ensure every returned row belongs to the session employee
	# when in self-service mode. This guards against any future filter bypass.
	if not for_approval and employee:
		applications = [a for a in applications if a.get("employee") == employee]

	if workflow_state_field:
		for application in applications:
			application["workflow_state_field"] = workflow_state_field

	return applications


@frappe.whitelist()
def get_leave_approval_details(employee: str) -> dict:
	from hrms.api import get_department_approvers

	frappe.has_permission("Employee", "read", employee, throw=True)
	leave_approver, department = frappe.get_cached_value(
		"Employee",
		employee,
		["leave_approver", "department"],
	)

	if not leave_approver and department:
		leave_approver = frappe.db.get_value(
			"Department Approver",
			{"parent": department, "parentfield": "leave_approvers", "idx": 1},
			"approver",
		)

	leave_approver_name = frappe.db.get_value("User", leave_approver, "full_name", cache=True)
	department_approvers = get_department_approvers(department, "leave_approvers")

	if leave_approver and leave_approver not in [approver.name for approver in department_approvers]:
		department_approvers.append({"name": leave_approver, "full_name": leave_approver_name})

	return dict(
		leave_approver=leave_approver,
		leave_approver_name=leave_approver_name,
		department_approvers=department_approvers,
		is_mandatory=frappe.db.get_single_value(
			"HR Settings", "leave_approver_mandatory_in_leave_application"
		),
	)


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
