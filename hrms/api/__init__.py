from typing import TYPE_CHECKING

import frappe
from frappe import _
from frappe.model import get_permitted_fields
from frappe.model.workflow import apply_workflow, get_transitions, get_workflow_name, has_approval_access
from frappe.query_builder import Order
from frappe.utils import add_days, date_diff, getdate, strip_html

from erpnext.setup.doctype.employee.employee import get_holiday_list_for_employee

if TYPE_CHECKING:
	from frappe.workflow.doctype.workflow.workflow import Workflow
from hrms.api.security_utils import (
	HR_ROLES,
	_assert_can_view_employee,
	_session_employee,
)

SUPPORTED_FIELD_TYPES = [
	"Link",
	"Select",
	"Small Text",
	"Text",
	"Long Text",
	"Text Editor",
	"Table",
	"Check",
	"Data",
	"Float",
	"Int",
	"Section Break",
	"Date",
	"Time",
	"Datetime",
	"Currency",
]


@frappe.whitelist()
def get_current_user_info() -> dict:
	current_user = frappe.session.user
	user = frappe.db.get_value(
		"User", current_user, ["name", "first_name", "full_name", "user_image"], as_dict=True
	)
	user["roles"] = frappe.get_roles(current_user)
	user["hr_roles"] = list(HR_ROLES)

	return user


@frappe.whitelist()
def get_current_employee_info() -> dict:
	current_user = frappe.session.user
	employee = frappe.db.get_value(
		"Employee",
		{"user_id": current_user, "status": "Active"},
		[
			"name",
			"first_name",
			"employee_name",
			"designation",
			"department",
			"company",
			"reports_to",
			"user_id",
		],
		as_dict=True,
	)
	# No active employee linked to this user — return an empty payload rather than
	# raising, so callers can cleanly distinguish "no employee" from a server error.
	if not employee:
		return {}

	employee["country"] = frappe.db.get_value("Company", employee.company, "country")
	return employee


@frappe.whitelist()
def get_all_employees() -> list[dict]:
	return frappe.get_list(
		"Employee",
		fields=[
			"name",
			"employee_name",
			"designation",
			"department",
			"company",
			"reports_to",
			"user_id",
			"image",
			"status",
		],
		limit=999999,
	)


@frappe.whitelist()
def get_reports_to_employee_name(employee: str) -> str:
	reports_to = frappe.db.get_value(
		"Employee", {"user_id": frappe.session.user, "status": "Active"}, "reports_to"
	)
	if not reports_to or reports_to != employee:
		frappe.throw(_("Not permitted"), frappe.PermissionError)

	return frappe.db.get_value("Employee", employee, "employee_name") or ""


def get_current_employee() -> str:
	employee = get_current_employee_info().get("name")
	if not employee:
		frappe.throw(_("Employee not found"), frappe.PermissionError)
	return employee


# HR Settings
@frappe.whitelist()
def get_hr_settings() -> dict:
	settings = frappe.db.get_singles_dict("HR Settings", cast=True)
	return frappe._dict(
		allow_employee_checkin_from_mobile_app=settings.allow_employee_checkin_from_mobile_app,
		allow_geolocation_tracking=settings.allow_geolocation_tracking,
		prevent_self_leave_approval=settings.prevent_self_leave_approval,
		enable_multi_currency_expense_claim=settings.enable_multi_currency_expense_claim,
	)


# Notifications
@frappe.whitelist()
def get_unread_notifications_count() -> int:
	return frappe.db.count(
		"PWA Notification",
		{"to_user": frappe.session.user, "read": 0},
	)


@frappe.whitelist(methods=["POST"])
def mark_all_notifications_as_read() -> None:
	frappe.db.set_value(
		"PWA Notification",
		{"to_user": frappe.session.user, "read": 0},
		"read",
		1,
		update_modified=False,
	)


@frappe.whitelist()
def are_push_notifications_enabled() -> bool:
	try:
		return frappe.db.get_single_value("Push Notification Settings", "enable_push_notification_relay")
	except frappe.DoesNotExistError:
		# push notifications are not supported in the current framework version
		return False


# Attendance
@frappe.whitelist()
def get_attendance_calendar_events(from_date: str, to_date: str) -> dict[str, str]:
	employee = get_current_employee()
	holidays = get_holidays_for_calendar(employee, from_date, to_date)
	attendance = get_attendance_for_calendar(employee, from_date, to_date)
	events = {}

	date = getdate(from_date)
	while date_diff(to_date, date) >= 0:
		date_str = date.strftime("%Y-%m-%d")
		if date in attendance:
			events[date_str] = attendance[date]
		elif date in holidays:
			events[date_str] = "Holiday"
		date = add_days(date, 1)

	return events


def get_attendance_for_calendar(employee: str, from_date: str, to_date: str) -> list[dict[str, str]]:
	attendance = frappe.get_all(
		"Attendance",
		{"employee": employee, "attendance_date": ["between", [from_date, to_date]], "docstatus": 1},
		["attendance_date", "status"],
	)
	return {d["attendance_date"]: d["status"] for d in attendance}


def get_holidays_for_calendar(employee: str, from_date: str, to_date: str) -> list[str]:
	from hrms.utils.holiday_list import get_holiday_dates_between_range

	return get_holiday_dates_between_range(
		employee, from_date, to_date, raise_exception_for_holiday_list=False
	)


@frappe.whitelist()
def get_shift_requests(
	employee: str,
	approver_id: str | None = None,
	for_approval: bool = False,
	limit: int | None = None,
) -> list[dict]:
	filters = get_filters("Shift Request", employee, approver_id, for_approval)
	fields = [
		"name",
		"employee",
		"employee_name",
		"shift_type",
		"from_date",
		"to_date",
		"status",
		"approver",
		"docstatus",
		"creation",
	]

	if workflow_state_field := get_workflow_state_field("Shift Request"):
		fields.append(workflow_state_field)

	shift_requests = frappe.get_list(
		"Shift Request",
		fields=fields,
		filters=filters,
		order_by="creation desc",
		limit=limit,
	)

	if workflow_state_field:
		for application in shift_requests:
			application["workflow_state_field"] = workflow_state_field

	return shift_requests


@frappe.whitelist()
def get_attendance_requests(
	employee: str,
	for_approval: bool = False,
	limit: int | None = None,
) -> list[dict]:
	filters = get_filters("Attendance Request", employee, None, for_approval)
	fields = [
		"name",
		"reason",
		"employee",
		"employee_name",
		"from_date",
		"to_date",
		"include_holidays",
		"shift",
		"docstatus",
		"creation",
	]

	if workflow_state_field := get_workflow_state_field("Attendance Request"):
		fields.append(workflow_state_field)

	attendance_requests = frappe.get_list(
		"Attendance Request",
		fields=fields,
		filters=filters,
		order_by="creation desc",
		limit=limit,
	)

	if workflow_state_field:
		for application in attendance_requests:
			application["workflow_state_field"] = workflow_state_field

	return attendance_requests


def get_filters(
	doctype: str,
	employee: str,
	approver_id: str | None = None,
	for_approval: bool = False,
) -> dict:
	filters = frappe._dict()
	if for_approval:
		filters.docstatus = 0
		filters.employee = ("!=", employee)

		if workflow := get_workflow(doctype):
			allowed_states = get_allowed_states_for_workflow(workflow, approver_id)
			filters[workflow.workflow_state_field] = ("in", allowed_states)
		elif doctype != "Attendance Request":
			approver_field_map = {
				"Shift Request": "approver",
				"Leave Application": "leave_approver",
				"Expense Claim": "expense_approver",
			}
			filters.status = "Open" if doctype == "Leave Application" else "Draft"
			if approver_id:
				filters[approver_field_map[doctype]] = approver_id
	else:
		filters.docstatus = ("!=", 2)
		filters.employee = employee

	return filters


@frappe.whitelist()
def get_shift_request_approvers(employee: str) -> str | list[str]:
	frappe.has_permission("Employee", "read", employee, throw=True)

	shift_request_approver, department = frappe.get_cached_value(
		"Employee",
		employee,
		["shift_request_approver", "department"],
	)

	department_approvers = []
	if department:
		department_approvers = get_department_approvers(department, "shift_request_approver")
		if not shift_request_approver:
			shift_request_approver = frappe.db.get_value(
				"Department Approver",
				{"parent": department, "parentfield": "shift_request_approver", "idx": 1},
				"approver",
			)

	shift_request_approver_name = frappe.db.get_value("User", shift_request_approver, "full_name", cache=True)

	if shift_request_approver and shift_request_approver not in [
		approver.name for approver in department_approvers
	]:
		department_approvers.insert(
			0, {"name": shift_request_approver, "full_name": shift_request_approver_name}
		)

	return department_approvers


@frappe.whitelist()
def get_shifts() -> list[dict[str, str]]:
	employee = get_current_employee()
	ShiftAssignment = frappe.qb.DocType("Shift Assignment")
	ShiftType = frappe.qb.DocType("Shift Type")
	return (
		frappe.qb.from_(ShiftAssignment)
		.join(ShiftType)
		.on(ShiftAssignment.shift_type == ShiftType.name)
		.select(
			ShiftAssignment.name,
			ShiftAssignment.shift_type,
			ShiftAssignment.start_date,
			ShiftAssignment.end_date,
			ShiftType.start_time,
			ShiftType.end_time,
		)
		.where(
			(ShiftAssignment.employee == employee)
			& (ShiftAssignment.status == "Active")
			& (ShiftAssignment.docstatus == 1)
		)
		.orderby(ShiftAssignment.start_date, order=Order.asc)
	).run(as_dict=True)


# Leaves and Holidays
@frappe.whitelist()
def get_leave_applications(
	employee: str | None = None,
	approver_id: str | None = None,
	for_approval: bool = False,
	limit: int | None = None,
) -> list[dict]:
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

	include_holiday_by_type = {
		leave_type: bool(frappe.get_cached_value("Leave Type", leave_type, "include_holiday"))
		for leave_type in {application.get("leave_type") for application in applications}
		if leave_type
	}
	for application in applications:
		application["include_holiday"] = include_holiday_by_type.get(application.get("leave_type"), False)

	# Defense-in-depth: ensure every returned row belongs to the session employee
	# when in self-service mode. This guards against any future filter bypass.
	if not for_approval and employee:
		applications = [a for a in applications if a.get("employee") == employee]

	include_holiday_by_type = {
		leave_type: bool(frappe.get_cached_value("Leave Type", leave_type, "include_holiday"))
		for leave_type in {application.get("leave_type") for application in applications}
		if leave_type
	}
	for application in applications:
		application["include_holiday"] = include_holiday_by_type.get(application.get("leave_type"), False)

	if workflow_state_field:
		for application in applications:
			application["workflow_state_field"] = workflow_state_field

	return applications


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
	frappe.has_permission("Employee", "read", employee, throw=True)

	holiday_list = get_holiday_list_for_employee(employee, raise_exception=False)
	if not holiday_list:
		return []

	# @dokos: Self-service: if the requested employee is the session employee, allow access
	# without requiring explicit Holiday List read permission. Upstream removed this check
	# and dropped the Holiday List read gate for every caller, so colleagues' holidays became
	# readable by anyone with Employee read. Keep the gate for non-self requests.
	session_employee = _session_employee()
	if employee != session_employee:
		frappe.has_permission("Holiday List", "read", holiday_list, throw=True)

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
def get_leave_approval_details(employee: str) -> dict:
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


def get_department_approvers(department: str, parentfield: str) -> list[str]:
	if not department:
		return []

	department_details = frappe.db.get_value("Department", department, ["lft", "rgt"], as_dict=True)
	departments = frappe.get_all(
		"Department",
		filters={
			"lft": ("<=", department_details.lft),
			"rgt": (">=", department_details.rgt),
			"disabled": 0,
		},
		pluck="name",
	)

	Approver = frappe.qb.DocType("Department Approver")
	User = frappe.qb.DocType("User")
	department_approvers = (
		frappe.qb.from_(User)
		.join(Approver)
		.on(Approver.approver == User.name)
		.select(User.name.as_("name"), User.full_name.as_("full_name"))
		.where((Approver.parent.isin(departments)) & (Approver.parentfield == parentfield))
	).run(as_dict=True)

	return department_approvers


@frappe.whitelist()
def get_leave_types(employee: str, date: str) -> list:
	from hrms.hr.doctype.leave_application.leave_application import get_leave_details

	date = date or getdate()

	# Get leave details validate leave access internally
	leave_details = get_leave_details(employee, date)
	leave_types = list(leave_details["leave_allocation"].keys()) + leave_details["lwps"]

	return leave_types


# Expense Claims
@frappe.whitelist()
def get_expense_claims(
	employee: str,
	approver_id: str | None = None,
	for_approval: bool = False,
	limit: int | None = None,
	page: int | None = None,
	page_size: int | None = None,
	search: str | None = None,
	status_filter: str | None = None,
	receipt_filter: str | None = None,
	sort_by: str | None = None,
	sort_order: str | None = None,
) -> list[dict]:
	# Self-service scope (/expenses, dashboard, PWA my claims): ALWAYS filter
	# to the session user's own Employee. The client-side `employee` parameter
	# is ignored for self-service — mirroring get_leave_applications.
	if not for_approval:
		employee = _session_employee()
		if not employee:
			return []
	else:
		# Approval inbox: employee is the approver's scope; validate access if
		# a specific employee is provided.
		if employee:
			_assert_can_view_employee(employee)

	filters = get_filters("Expense Claim", employee, approver_id, for_approval)

	# For personal list (not for_approval), include cancelled (docstatus=2) notes
	# The user should see all their own claims including cancelled ones
	if not for_approval:
		# Remove the docstatus != 2 filter that get_filters adds by default
		# We want to include all docstatus for personal list
		filters.docstatus = ("!=", -1)  # Include all docstatus (0, 1, 2)
	else:
		# For manager approval queue, keep the original logic (docstatus=0)
		pass

	# Search on note name
	if search:
		filters.name = ["like", f"%{search}%"]

	# Filter by status (uses the business status field)
	if status_filter and status_filter != "all":
		filters.status = status_filter

	fields = [
		"`tabExpense Claim`.name",
		"`tabExpense Claim`.posting_date",
		"`tabExpense Claim`.employee",
		"`tabExpense Claim`.employee_name",
		"`tabExpense Claim`.currency",
		"`tabExpense Claim`.approval_status",
		"`tabExpense Claim`.status",
		"`tabExpense Claim`.docstatus",
		"`tabExpense Claim`.expense_approver",
		"`tabExpense Claim`.total_claimed_amount",
		"`tabExpense Claim`.posting_date",
		"`tabExpense Claim`.company",
		"`tabExpense Claim`.creation",
		"`tabExpense Claim`.remark",
		"`tabExpense Claim Detail`.expense_type",
		{"COUNT": "`tabExpense Claim Detail`.expense_type", "as": "total_expenses"},
	]

	if workflow_state_field := get_workflow_state_field("Expense Claim"):
		fields.append(workflow_state_field)

	# Determine sorting
	order_by = "`tabExpense Claim`.posting_date desc"
	if sort_by:
		valid_sort_fields = {
			"posting_date": "`tabExpense Claim`.posting_date",
			"total_claimed_amount": "`tabExpense Claim`.total_claimed_amount",
			"name": "`tabExpense Claim`.name",
			"status": "`tabExpense Claim`.status",
		}
		sort_field = valid_sort_fields.get(sort_by)
		if sort_field:
			sort_order = sort_order or "desc"
			order_by = f"{sort_field} {sort_order}"

	# Pagination
	page = page or 1
	page_size = page_size or 50
	start = (page - 1) * page_size

	# Self-service claims are explicitly scoped to the active session employee
	# above. Use get_all here because Employee users may not have generic
	# Expense Claim read permission; get_list silently hides their own records.
	list_claims = frappe.get_list if for_approval else frappe.get_all
	claims = list_claims(
		"Expense Claim",
		fields=fields,
		filters=filters,
		order_by=order_by,
		group_by="`tabExpense Claim`.name",
		start=start,
		page_length=page_size,
	)

	# Compute has_missing_receipts for each claim
	# A claim has missing receipts if any of its lines has an Expense with empty receipt
	if claims:
		claim_names = [c["name"] for c in claims]
		missing_receipt_claims = set(
			frappe.db.sql_list(
				"""
				SELECT DISTINCT ecd.parent
				FROM `tabExpense Claim Detail` ecd
				INNER JOIN `tabExpense` e ON ecd.expense = e.name
				WHERE ecd.parent IN %(claim_names)s
				AND (e.receipt IS NULL OR e.receipt = '')
			""",
				{"claim_names": tuple(claim_names)},
			)
		)

		for claim in claims:
			claim["has_missing_receipts"] = claim["name"] in missing_receipt_claims

	if workflow_state_field := get_workflow_state_field("Expense Claim"):
		for claim in claims:
			claim["workflow_state_field"] = workflow_state_field

	# Apply receipt filter (all, missing, complete)
	if receipt_filter and receipt_filter != "all":
		if receipt_filter == "missing":
			claims = [c for c in claims if c.get("has_missing_receipts")]
		elif receipt_filter == "complete":
			claims = [c for c in claims if not c.get("has_missing_receipts")]

	# Defense-in-depth: ensure every returned row belongs to the session
	# employee when in self-service mode, mirroring get_leave_applications.
	if not for_approval and employee:
		claims = [c for c in claims if c.get("employee") == employee]

	return claims


@frappe.whitelist()
def get_expense_claim_summary() -> dict:
	employee = get_current_employee()

	from frappe.query_builder.functions import Sum

	Claim = frappe.qb.DocType("Expense Claim")

	pending_claims_case = (
		frappe.qb.terms.Case().when(Claim.approval_status == "Draft", Claim.total_claimed_amount).else_(0)
	)
	sum_pending_claims = Sum(pending_claims_case).as_("total_pending_amount")

	approved_claims_case = (
		frappe.qb.terms.Case()
		.when(Claim.approval_status == "Approved", Claim.total_sanctioned_amount)
		.else_(0)
	)
	sum_approved_claims = Sum(approved_claims_case).as_("total_approved_amount")

	approved_total_claimed_case = (
		frappe.qb.terms.Case().when(Claim.approval_status == "Approved", Claim.total_claimed_amount).else_(0)
	)
	sum_approved_total_claimed = Sum(approved_total_claimed_case).as_("total_claimed_in_approved")

	rejected_claims_case = (
		frappe.qb.terms.Case().when(Claim.approval_status == "Rejected", Claim.total_claimed_amount).else_(0)
	)
	sum_rejected_claims = Sum(rejected_claims_case).as_("total_rejected_amount")

	summary = (
		frappe.qb.from_(Claim)
		.select(
			sum_pending_claims,
			sum_approved_claims,
			sum_rejected_claims,
			sum_approved_total_claimed,
			Claim.company,
		)
		.where((Claim.docstatus != 2) & (Claim.employee == employee))
	).run(as_dict=True)[0]

	currency = frappe.db.get_value("Company", summary.company, "default_currency")
	summary["currency"] = currency

	return summary


@frappe.whitelist()
def get_expense_type_description(expense_type: str) -> str:
	return frappe.db.get_value("Expense Claim Type", expense_type, "description")


@frappe.whitelist()
def get_expense_claim_types() -> list[dict]:
	ClaimType = frappe.qb.DocType("Expense Claim Type")

	return (frappe.qb.from_(ClaimType).select(ClaimType.name, ClaimType.description)).run(as_dict=True)


@frappe.whitelist()
def get_expense_approval_details(employee: str) -> dict:
	frappe.has_permission("Employee", "read", employee, throw=True)
	expense_approver, department = frappe.get_cached_value(
		"Employee",
		employee,
		["expense_approver", "department"],
	)

	if not expense_approver and department:
		expense_approver = frappe.db.get_value(
			"Department Approver",
			{"parent": department, "parentfield": "expense_approvers", "idx": 1},
			"approver",
		)

	expense_approver_name = frappe.db.get_value("User", expense_approver, "full_name", cache=True)
	department_approvers = get_department_approvers(department, "expense_approvers")

	if expense_approver and expense_approver not in [approver.name for approver in department_approvers]:
		department_approvers.append({"name": expense_approver, "full_name": expense_approver_name})

	return dict(
		expense_approver=expense_approver,
		expense_approver_name=expense_approver_name,
		department_approvers=department_approvers,
		is_mandatory=frappe.db.get_single_value("HR Settings", "expense_approver_mandatory_in_expense_claim"),
	)


# Expense


@frappe.whitelist()
def get_expense_summary(employee: str) -> dict:
	from frappe.query_builder.functions import Sum
	from frappe.utils.data import get_first_day

	current_employee = get_current_employee()
	is_hr = any(role in HR_ROLES for role in frappe.get_roles())
	if not is_hr:
		employee = current_employee

	Expense = frappe.qb.DocType("Expense")

	workflow_name = get_workflow_name("Expense")
	workflow: "Workflow | None" = frappe.get_doc("Workflow", workflow_name) if workflow_name else None

	if workflow:
		workflow_state_field = workflow.workflow_state_field or "workflow_state"
		case_pending = Expense.field(workflow_state_field) == "Pending"
		case_approved = Expense.field(workflow_state_field) == "Approved"
		case_rejected = Expense.field(workflow_state_field) == "Rejected"

	else:
		case_pending = Expense.status == "Draft"
		case_approved = Expense.status == "Claimed"
		case_rejected = Expense.status == "Unclaimed"

	pending_expenses_case = frappe.qb.terms.Case().when(case_pending, Expense.grand_total).else_(0)
	approved_expenses_case = frappe.qb.terms.Case().when(case_approved, Expense.grand_total).else_(0)
	rejected_expenses_case = frappe.qb.terms.Case().when(case_rejected, Expense.grand_total).else_(0)

	sum_pending_expenses = Sum(pending_expenses_case).as_("total_draft_amount")
	sum_approved_expenses = Sum(approved_expenses_case).as_("total_claimed_amount")
	sum_rejected_expenses = Sum(rejected_expenses_case).as_("total_unclaimed_amount")

	sums = [
		sum_pending_expenses,
		sum_approved_expenses,
		sum_rejected_expenses,
	]

	summary = (
		frappe.qb.from_(Expense)
		.select(
			*sums,
			Expense.company,
		)
		.where(
			(Expense.docstatus != 2)
			& (Expense.employee == employee)
			& (Expense.expense_date >= get_first_day(None))
		)
	).run(as_dict=True)[0]

	currency = frappe.db.get_value("Company", summary.company, "default_currency")
	summary["currency"] = currency

	return summary


# Employee Advance
@frappe.whitelist()
def get_employee_advance_balance() -> list[dict]:
	employee = get_current_employee()
	Advance = frappe.qb.DocType("Employee Advance")

	advances = (
		frappe.qb.from_(Advance)
		.select(
			Advance.name,
			Advance.employee,
			Advance.status,
			Advance.purpose,
			Advance.paid_amount,
			(Advance.paid_amount - (Advance.claimed_amount + Advance.return_amount)).as_("balance_amount"),
			Advance.posting_date,
			Advance.currency,
		)
		.where(
			(Advance.docstatus == 1)
			& (Advance.paid_amount)
			& (Advance.employee == employee)
			# don't need claimed & returned advances, only partly or completely paid ones
			& (Advance.status.isin(["Paid", "Partially Paid", "Unpaid"]))
		)
		.orderby(Advance.posting_date, order=Order.desc)
	).run(as_dict=True)

	return advances


# Company
@frappe.whitelist()
def get_company_currencies() -> dict:
	companies = frappe.get_list("Company", fields=["name", "default_currency"])
	symbols = get_currency_symbols()
	return {
		company.name: (company.default_currency, symbols.get(company.default_currency))
		for company in companies
		if company.default_currency in symbols
	}


@frappe.whitelist()
def get_currency_symbols() -> dict:
	Currency = frappe.qb.DocType("Currency")

	currencies = (frappe.qb.from_(Currency).select(Currency.name, Currency.symbol)).run(as_dict=True)

	return {currency.name: currency.symbol or currency.name for currency in currencies}


@frappe.whitelist()
def get_company_cost_center_and_expense_account(company: str) -> dict:
	frappe.has_permission("Company", "read", company, throw=True)
	return frappe.db.get_value(
		"Company",
		company,
		["cost_center", "default_expense_claim_payable_account", "default_payroll_payable_account"],
		as_dict=True,
	)


# Form View APIs
@frappe.whitelist()
def get_doctype_fields(doctype: str) -> list[dict]:
	fields = frappe.get_meta(doctype).fields
	custom_labels = {
		ps.field_name: ps.value
		for ps in frappe.get_all(
			"Property Setter",
			filters=dict(doc_type=doctype, property="label"),
			fields=["field_name", "value"],
		)
	}
	for field in fields:
		if custom_labels.get(field.fieldname):
			field.label = custom_labels[field.fieldname]

	return [
		field
		for field in fields
		if field.fieldtype in SUPPORTED_FIELD_TYPES and field.fieldname != "amended_from"
	]


@frappe.whitelist()
def get_doctype_states(doctype: str) -> dict:
	states = frappe.get_meta(doctype).states
	return {state.title: state.color.lower() for state in states}


# File
@frappe.whitelist()
def get_attachments(dt: str, dn: str):
	frappe.has_permission(dt, "read", dn, throw=True)
	return frappe.get_list(
		"File",
		fields=["name", "file_name", "file_url", "is_private"],
		filters={"attached_to_name": str(dn), "attached_to_doctype": dt},
	)


@frappe.whitelist(methods=["POST"])
def upload_base64_file(
	content: str, filename: str, dt: str | None = None, dn: str | None = None, fieldname: str | None = None
):
	import base64
	import io
	from mimetypes import guess_type

	from PIL import Image, ImageOps

	from frappe.handler import ALLOWED_MIMETYPES

	decoded_content = base64.b64decode(content)
	content_type = guess_type(filename)[0]
	if content_type not in ALLOWED_MIMETYPES:
		frappe.throw(_("You can only upload JPG, PNG, PDF, TXT or Microsoft documents."))

	if content_type.startswith("image/jpeg"):
		# transpose the image according to the orientation tag, and remove the orientation data
		with Image.open(io.BytesIO(decoded_content)) as image:
			transpose_img = ImageOps.exif_transpose(image)
			# convert the image back to bytes
			file_content = io.BytesIO()
			transpose_img.save(file_content, format="JPEG")
			file_content = file_content.getvalue()
	else:
		file_content = decoded_content

	frappe.has_permission(dt, "write", dn, throw=True)

	return frappe.get_doc(
		{
			"doctype": "File",
			"attached_to_doctype": dt,
			"attached_to_name": dn,
			"attached_to_field": fieldname,
			# "folder": "Home",  # @dokos: Home might be translated
			"file_name": filename,
			"content": file_content,
			"is_private": 1,
		}
	).insert()


@frappe.whitelist(methods=["POST"])
def delete_attachment(filename: str):
	attached_to_doctype, attached_to_name = frappe.db.get_value(
		"File", filename, ["attached_to_doctype", "attached_to_name"]
	)
	if attached_to_doctype and attached_to_name:
		frappe.has_permission(attached_to_doctype, "write", attached_to_name, throw=True)
	frappe.delete_doc("File", filename)


@frappe.whitelist()
def _download_pdf(doctype: str, docname: str) -> str:
	import base64

	from frappe.utils.print_format import download_pdf

	default_print_format = frappe.get_meta(doctype).default_print_format or "Standard"

	try:
		download_pdf(doctype, docname, format=default_print_format)
	except Exception as e:
		frappe.throw(_("Failed to download PDF: {0}").format(str(e)))

	base64content = base64.b64encode(frappe.local.response.filecontent)
	content_type = frappe.local.response.type

	return f"data:{content_type};base64," + base64content.decode("utf-8")


# Workflow
@frappe.whitelist()
def get_workflow(doctype: str) -> dict:
	workflow = get_workflow_name(doctype)
	if not workflow:
		return frappe._dict()
	return frappe.get_doc("Workflow", workflow)


def get_workflow_state_field(doctype: str) -> str | None:
	workflow_name = get_workflow_name(doctype)
	if not workflow_name:
		return None

	override_status, workflow_state_field = frappe.db.get_value(
		"Workflow",
		workflow_name,
		["override_status", "workflow_state_field"],
	)
	# NOTE: checkbox labelled 'Don't Override Status' is named override_status hence the inverted logic
	if not override_status:
		return workflow_state_field
	return None


def get_allowed_states_for_workflow(workflow: dict, user_id: str) -> list[str]:
	user_roles = frappe.get_roles(user_id)
	return [transition.state for transition in workflow.transitions if transition.allowed in user_roles]


# Permissions
@frappe.whitelist()
def get_permitted_fields_for_write(doctype: str) -> list[str]:
	return get_permitted_fields(doctype, permission_type="write")


# Pwa information front
@frappe.whitelist(allow_guest=True)
def get_website_settings() -> dict:
	settings = frappe.get_single("Website Settings")
	return frappe._dict(
		app_name=settings.app_name,
		app_logo=settings.app_logo,
	)


# Timesheet
@frappe.whitelist(allow_guest=False)
def get_timesheet_workflow_actions(name: str) -> dict:
	"""Return available workflow actions for a Timesheet the caller may access."""
	timesheet = frappe.get_doc("Timesheet", name)
	current_employee = get_current_employee()
	is_hr = any(role in HR_ROLES for role in frappe.get_roles())
	if not is_hr and timesheet.employee != current_employee:
		frappe.throw(_("You can only access your own timesheets."), frappe.PermissionError)
	timesheet.check_permission("read")
	workflow = get_workflow_name("Timesheet", timesheet)
	transitions = get_transitions(timesheet) if workflow else []
	transitions = [
		transition
		for transition in transitions
		if has_approval_access(frappe.session.user, timesheet, transition)
	]
	return {"has_workflow": bool(workflow), "actions": transitions}


@frappe.whitelist(allow_guest=False)
def submit_timesheets(names: list[str], actions: dict | str | None = None) -> dict:
	names = frappe.parse_json(names)  # type: ignore
	actions = frappe.parse_json(actions) if actions else {}

	current_employee = get_current_employee()
	is_hr = any(role in HR_ROLES for role in frappe.get_roles())

	for name in names:
		timesheet = frappe.get_doc("Timesheet", name)
		if not is_hr and timesheet.employee != current_employee:
			frappe.throw(
				_("You can only submit your own timesheets."),
				frappe.PermissionError,
			)
		workflow = get_workflow_name("Timesheet", timesheet)
		action = actions.get(name)
		if workflow:
			if not action:
				frappe.throw(_("Choose a workflow action for {0}.").format(name))
			apply_workflow({"doctype": "Timesheet", "name": name}, action)
		else:
			if action:
				frappe.throw(_("No workflow applies to {0}.").format(name))
			timesheet.submit()
	return {"submitted": len(names)}
