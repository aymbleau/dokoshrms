from contextlib import contextmanager, nullcontext

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, getdate

from erpnext.setup.doctype.employee.employee import get_holiday_list_for_employee

from hrms.api.security_utils import (
	_assert_employee_in_manager_scope,
	_assert_is_manager,
	_is_manager,
	_is_manager_acting_in_scope,
	_require_employee,
	_visible_employee_names,
)
from hrms.hr.doctype.shift_assignment.shift_assignment import ShiftAssignment
from hrms.hr.doctype.shift_assignment_tool.shift_assignment_tool import create_shift_assignment
from hrms.hr.doctype.shift_schedule.shift_schedule import get_or_insert_shift_schedule
from hrms.telemetry import capture

ALLOWED_EMPLOYEE_FILTERS = {
	"status",
	"company",
	"department",
	"branch",
	"designation",
	"employee_name",
}

ALLOWED_SHIFT_FILTERS = {
	"shift_type",
	"status",
	"shift_location",
}


def _validate_employee_filters(employee_filters: dict[str, str]) -> None:
	for key in employee_filters:
		if key not in ALLOWED_EMPLOYEE_FILTERS:
			frappe.throw(
				_("Invalid employee filter: {0}").format(frappe.bold(key)),
				frappe.PermissionError,
			)


def _validate_shift_filters(shift_filters: dict[str, str]) -> None:
	for key in shift_filters:
		if key not in ALLOWED_SHIFT_FILTERS:
			frappe.throw(
				_("Invalid shift filter: {0}").format(frappe.bold(key)),
				frappe.PermissionError,
			)


FILTER_DOCTYPES = (
	"Company",
	"Department",
	"Branch",
	"Designation",
	"Shift Type",
	"Shift Location",
)


@frappe.whitelist()
def get_default_company() -> str:
	return frappe.defaults.get_user_default("Company")


def _visible_employee_scope() -> list[str] | None:
	"""Employees the session user may see, or None when unrestricted (HR/Admin).

	Callers MUST skip their query when this returns an empty list: a user with no
	Employee record sees nobody, and ``IN ()`` is not valid SQL.

	Same contract as ``hrms.api.dokosrh.get_employees``: the visible set is the
	access boundary for the month grid, so Frappe permissions are not applied to
	it either -- the "Manager" role deliberately carries no doctype permission on
	Employee or Shift Assignment. On Leave Application it does carry the minimal
	approve-only pair (submit + write, at permlevel 0 and 1) that ``doc.submit()``
	requires; that pair is global at the doctype level, so this scope check
	remains what confines a Manager to their own subtree.
	"""
	return _visible_employee_names(frappe.session.user)


def _planning_employee_scope() -> list[str] | None:
	"""Scope Planning to self, a Manager's modifiable team, or all employees for HR."""
	visible = _visible_employee_scope()
	if visible is None:
		return None
	if _is_manager():
		return visible
	return [_require_employee()]


@contextmanager
def _ignoring_permissions():
	"""Run a block with Frappe permission checks suspended.

	Only for lookups that are already bounded by the visible-employee scope.
	``get_holiday_list_for_employee`` is hrms' hook override and reads the
	Employee through ``frappe.db.get_value``, which is permission-checked, so the
	Manager role alone would otherwise get "Insufficient Permission for Employee"
	while resolving a holiday list for a report they are entitled to see.
	"""
	previous = frappe.flags.ignore_permissions
	frappe.flags.ignore_permissions = True
	try:
		yield
	finally:
		frappe.flags.ignore_permissions = previous


@frappe.whitelist()
def get_permitted_filter_doctypes() -> list[str]:
	"""Return the filter doctypes the user can list, so the roster only loads those filters."""
	return [doctype for doctype in FILTER_DOCTYPES if frappe.has_permission(doctype, "select")]


@frappe.whitelist()
def get_permitted_filter_doctypes() -> list[str]:
	"""Return the filter doctypes the user can list, so the roster only loads those filters."""
	return [doctype for doctype in FILTER_DOCTYPES if frappe.has_permission(doctype, "select")]


@frappe.whitelist()
def get_events(
	month_start: str, month_end: str, employee_filters: dict[str, str], shift_filters: dict[str, str]
) -> dict[str, list[dict]]:
	_validate_employee_filters(employee_filters)
	_validate_shift_filters(shift_filters)
	holidays = get_holidays(month_start, month_end, employee_filters)
	leaves = get_leaves(month_start, month_end, employee_filters)
	shifts = get_shifts(month_start, month_end, employee_filters, shift_filters)

	events = {}
	for event in [holidays, leaves, shifts]:
		for key, value in event.items():
			if key in events:
				events[key].extend(value)
			else:
				events[key] = value
	return events


@frappe.whitelist()
def get_manager_events(
	month_start: str, month_end: str, employee_filters: dict[str, str], shift_filters: dict[str, str]
) -> dict[str, list[dict]]:
	"""Month grid for Planning (``/dokosrh/planning``).

	Same data as ``get_events`` -- shifts, holidays, approved leaves and the
	leave requests still awaiting a decision -- but gated on the explicit Manager
	role so the route guard in the SPA is not the only protection. Employee scope
	is still enforced inside ``get_events``, by ``_visible_employee_names()``.
	"""
	_assert_is_manager()
	return get_events(month_start, month_end, employee_filters, shift_filters)


@frappe.whitelist()
def get_planning_events(
	month_start: str, month_end: str, employee_filters: dict[str, str], shift_filters: dict[str, str]
) -> dict[str, list[dict]]:
	"""Planning events scoped to the current user's visible, modifiable employees."""
	_validate_employee_filters(employee_filters)
	_validate_shift_filters(shift_filters)
	employee_scope = _planning_employee_scope()
	events = {}
	for event in (
		get_holidays(month_start, month_end, employee_filters, employee_scope),
		get_leaves(month_start, month_end, employee_filters, employee_scope),
		get_shifts(month_start, month_end, employee_filters, shift_filters, employee_scope),
	):
		for employee, values in event.items():
			events.setdefault(employee, []).extend(values)
	return events


@frappe.whitelist()
def get_schedule_from_assignment(shift_schedule_assignment: str):
	frappe.has_permission("Shift Schedule Assignment", "read", shift_schedule_assignment, throw=True)
	shift_schedule = frappe.db.get_value(
		"Shift Schedule Assignment", shift_schedule_assignment, "shift_schedule"
	)
	frequency = frappe.db.get_value("Shift Schedule", shift_schedule, "frequency")
	repeat_on_days = frappe.get_all("Assignment Rule Day", filters={"parent": shift_schedule}, pluck="day")
	return {"frequency": frequency, "repeat_on_days": repeat_on_days}


@frappe.whitelist(methods=["POST"])
def create_shift_schedule_assignment(
	employee: str,
	company: str,
	shift_type: str,
	status: str,
	start_date: str,
	end_date: str | None,
	repeat_on_days: list[str],
	frequency: str,
	shift_location: str | None = None,
) -> None:
	frappe.has_permission("Employee", "read", employee, throw=True)
	frappe.has_permission("Shift Schedule Assignment", "create", throw=True)
	shift_schedule = get_or_insert_shift_schedule(shift_type, frequency, repeat_on_days)
	shift_schedule_assignment = frappe.get_doc(
		{
			"doctype": "Shift Schedule Assignment",
			"shift_schedule": shift_schedule,
			"employee": employee,
			"company": company,
			"shift_status": status,
			"shift_location": shift_location,
			"enabled": 0 if end_date else 1,
		}
	).insert()

	capture(
		"shift_schedule_assignment_created",
		{
			"frequency": frequency,
			"status": status,
			"has_end_date": bool(end_date),
			"repeat_on_days": len(repeat_on_days or []),
		},
	)

	if not end_date or date_diff(end_date, start_date) <= 90:
		return shift_schedule_assignment.create_shifts(start_date, end_date)

	frappe.enqueue(
		shift_schedule_assignment.create_shifts, timeout=4500, start_date=start_date, end_date=end_date
	)


@frappe.whitelist(methods=["POST"])
def delete_shift_schedule_assignment(shift_schedule_assignment: str) -> None:
	shift_schedule_assignment_doc = frappe.get_doc("Shift Schedule Assignment", shift_schedule_assignment)
	shift_schedule_assignment_doc.check_permission("delete")

	for shift_assignment_name in frappe.get_all(
		"Shift Assignment", {"shift_schedule_assignment": shift_schedule_assignment}, pluck="name"
	):
		shift_assignment_doc = frappe.get_doc("Shift Assignment", shift_assignment_name)
		frappe.has_permission("Employee", "read", shift_assignment_doc.employee, throw=True)
		shift_assignment_doc.check_permission("cancel" if shift_assignment_doc.docstatus == 1 else "delete")
		if shift_assignment_doc.docstatus == 1:
			shift_assignment_doc.cancel()
		frappe.delete_doc("Shift Assignment", shift_assignment_name, ignore_permissions=True)
	frappe.delete_doc("Shift Schedule Assignment", shift_schedule_assignment, ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def swap_shift(
	src_shift: str, src_date: str, tgt_employee: str, tgt_date: str, tgt_shift: str | None
) -> None:
	if src_shift == tgt_shift:
		frappe.throw(_("Source and target shifts cannot be the same"))

	src_shift_doc = frappe.get_doc("Shift Assignment", src_shift)
	frappe.has_permission("Employee", "read", src_shift_doc.employee, throw=True)
	src_shift_doc.check_permission("write")
	# Snapshot before break_shift(): breaking on the start date cancels and deletes
	# the assignment, and ShiftAssignment.on_cancel() flips status to "Inactive",
	# so reading src_shift_doc.status afterwards would carry over the wrong value.
	# break_shift() does the same for the tail it re-creates.
	src_status = src_shift_doc.status

	frappe.has_permission("Employee", "read", tgt_employee, throw=True)
	# Same contract as the insert_shift() below, which creates the target shift:
	# a Manager holds no doctype permission on Shift Assignment, so the plain
	# doctype-level "create" check is unreachable for them even in scope.
	_assert_can_manage_shift("create", tgt_employee)

	if tgt_shift:
		tgt_shift_doc = frappe.get_doc("Shift Assignment", tgt_shift)
		frappe.has_permission("Employee", "read", tgt_shift_doc.employee, throw=True)
		tgt_shift_doc.check_permission("write")
		tgt_status = tgt_shift_doc.status  # snapshot, same reason as src_status
		tgt_company = tgt_shift_doc.company
		break_shift(tgt_shift_doc, tgt_date)
	else:
		tgt_company = frappe.db.get_value("Employee", tgt_employee, "company")

	# All guards passed and the swap is proceeding — capture only successful attempts.
	capture("shift_swapped", {"mutual_swap": bool(tgt_shift)})

	break_shift(src_shift_doc, src_date)
	insert_shift(
		tgt_employee,
		tgt_company,
		src_shift_doc.shift_type,
		tgt_date,
		tgt_date,
		src_status,
		src_shift_doc.shift_location,
	)

	if tgt_shift:
		insert_shift(
			src_shift_doc.employee,
			src_shift_doc.company,
			tgt_shift_doc.shift_type,
			src_date,
			src_date,
			tgt_status,
			tgt_shift_doc.shift_location,
		)


@frappe.whitelist(methods=["POST"])
def update_shift_status_for_date(assignment: str, date: str, status: str) -> None:
	"""Change one calendar day without changing the rest of an assignment."""
	if not date:
		frappe.throw(_("Shift date is required"))
	if status not in ("Active", "Inactive"):
		frappe.throw(_("Invalid shift status"))
	date = getdate(date)
	doc = frappe.get_doc("Shift Assignment", assignment)
	frappe.has_permission("Employee", "read", doc.employee, throw=True)
	_assert_can_manage_shift("write", doc.employee, doc.name)
	if (
		doc.docstatus != 1
		or date < getdate(doc.start_date)
		or (doc.end_date and date > getdate(doc.end_date))
	):
		frappe.throw(_("Date must be within a submitted shift assignment"))
	if doc.status == status:
		return

	if doc.end_date and getdate(doc.start_date) == date == getdate(doc.end_date):
		doc.status = status
		if _is_manager_acting_in_scope(doc.employee):
			doc.flags.ignore_permissions = True
		doc.save()
		return

	_assert_can_manage_shift("create", doc.employee)
	if date == getdate(doc.start_date):
		_assert_can_manage_shift("cancel", doc.employee, doc.name)
		_assert_can_manage_shift("delete", doc.employee, doc.name)

	# All changes remain in the request transaction; a failed validation rolls them back.
	with _ignoring_permissions() if _is_manager_acting_in_scope(doc.employee) else nullcontext():
		break_shift(doc, str(date))
		create_shift_assignment(
			doc.employee,
			doc.company,
			doc.shift_type,
			str(date),
			str(date),
			status,
			doc.shift_location,
			doc.shift_schedule_assignment,
		)


@frappe.whitelist(methods=["POST"])
def break_shift(assignment: str | ShiftAssignment, date: str) -> None:
	if isinstance(assignment, str):
		assignment = frappe.get_doc("Shift Assignment", assignment)

	frappe.has_permission("Employee", "read", assignment.employee, throw=True)
	_assert_can_manage_shift("write", assignment.employee, assignment.name)
	if _is_manager_acting_in_scope(assignment.employee):
		assignment.flags.ignore_permissions = True

	if assignment.end_date and date_diff(assignment.end_date, date) < 0:
		frappe.throw(_("Cannot break shift after end date"))
	if date_diff(assignment.start_date, date) > 0:
		frappe.throw(_("Cannot break shift before start date"))

	employee = assignment.employee
	company = assignment.company
	shift_type = assignment.shift_type
	status = assignment.status
	end_date = assignment.end_date
	shift_location = assignment.shift_location
	shift_schedule_assignment = assignment.shift_schedule_assignment

	if date_diff(date, assignment.start_date) == 0:
		assignment.cancel()
		assignment.delete()
	else:
		assignment.end_date = add_days(date, -1)
		assignment.save()

	if not end_date or date_diff(end_date, date) > 0:
		create_shift_assignment(
			employee,
			company,
			shift_type,
			add_days(date, 1),
			end_date,
			status,
			shift_location,
			shift_schedule_assignment,
		)


def _assert_can_manage_shift(permtype: str, employee: str, shift_assignment: str | None = None) -> None:
	"""Authorize an operation on a Shift Assignment of ``employee``.

	Same contract as ``create_shift_assignment`` : a Manager is only allowed
	inside their visible team scope, and never needs the global Shift Assignment
	permission there. ``_assert_employee_in_manager_scope`` raises for a Manager
	targeting an out-of-scope employee; every other caller (HR Manager, HR User,
	Administrator) falls through to the standard Frappe permission check,
	unchanged.

	``shift_assignment`` is the name of the target document when the operation
	applies to a specific record. Omitting it runs a doctype-level check, the way
	``frappe.has_permission(doctype, ptype, throw=True)`` does.
	"""
	_assert_employee_in_manager_scope(employee)

	if _is_manager_acting_in_scope(employee):
		return

	if shift_assignment:
		frappe.has_permission("Shift Assignment", permtype, shift_assignment, throw=True)
	else:
		frappe.has_permission("Shift Assignment", permtype, throw=True)


@frappe.whitelist(methods=["POST"])
def insert_shift(
	employee: str,
	company: str,
	shift_type: str,
	start_date: str,
	end_date: str | None,
	status: str,
	shift_location: str | None = None,
) -> None:
	frappe.has_permission("Employee", "read", employee, throw=True)
	_assert_can_manage_shift("create", employee)
	filters = {
		"doctype": "Shift Assignment",
		"employee": employee,
		"company": company,
		"shift_type": shift_type,
		"status": status,
		"shift_location": shift_location,
		"docstatus": ["!=", 2],
	}
	prev_shift = frappe.db.exists(dict({"end_date": add_days(start_date, -1)}, **filters))
	next_shift = (
		frappe.db.exists(dict({"start_date": add_days(end_date, 1)}, **filters)) if end_date else None
	)

	# prev_shift and next_shift are looked up with `employee` in `filters`, so they
	# always belong to `employee` and share its scope.
	if prev_shift:
		_assert_can_manage_shift("write", employee, prev_shift)
		if next_shift:
			_assert_can_manage_shift("write", employee, next_shift)
			end_date = frappe.db.get_value("Shift Assignment", next_shift, "end_date")
			_assert_can_manage_shift("delete", employee, next_shift)
			frappe.db.set_value("Shift Assignment", next_shift, "docstatus", 2)
			frappe.delete_doc("Shift Assignment", next_shift)
		frappe.db.set_value("Shift Assignment", prev_shift, "end_date", end_date or None)

	elif next_shift:
		_assert_can_manage_shift("write", employee, next_shift)
		frappe.db.set_value("Shift Assignment", next_shift, "start_date", start_date)

	else:
		create_shift_assignment(employee, company, shift_type, start_date, end_date, status, shift_location)


def get_holidays(
	month_start: str,
	month_end: str,
	employee_filters: dict[str, str],
	employee_scope: list[str] | None = None,
) -> dict[str, list[dict]]:
	_validate_employee_filters(employee_filters)
	holidays = {}
	holiday_lists = {}

	visible_employees = employee_scope if employee_scope is not None else _visible_employee_scope()
	if visible_employees is not None and not visible_employees:
		return holidays

	scoped_filters = employee_filters
	if visible_employees is not None:
		scoped_filters = {**employee_filters, "name": ["in", visible_employees]}

	for employee in frappe.get_list(
		"Employee", filters=scoped_filters, pluck="name", ignore_permissions=True
	):
		with _ignoring_permissions():
			holiday_list = get_holiday_list_for_employee(employee, raise_exception=False, as_on=month_end)
		if not holiday_list:
			continue
		if holiday_list not in holiday_lists:
			holiday_lists[holiday_list] = frappe.get_all(
				"Holiday",
				filters={"parent": holiday_list, "holiday_date": ["between", [month_start, month_end]]},
				fields=["name as holiday", "holiday_date", "description", "weekly_off"],
				ignore_permissions=True,
			)
		holidays[employee] = holiday_lists[holiday_list].copy()

	return holidays


def get_leaves(
	month_start: str,
	month_end: str,
	employee_filters: dict[str, str],
	employee_scope: list[str] | None = None,
) -> dict[str, list[dict]]:
	_validate_employee_filters(employee_filters)

	LeaveApplication = frappe.qb.DocType("Leave Application")
	LeaveType = frappe.qb.DocType("Leave Type")
	Employee = frappe.qb.DocType("Employee")

	visible_employees = employee_scope if employee_scope is not None else _visible_employee_scope()
	if visible_employees is not None and not visible_employees:
		return {}

	query = frappe.qb.get_query(
		"Leave Application",
		fields=[
			LeaveApplication.name.as_("leave"),
			LeaveApplication.employee,
			LeaveApplication.leave_type,
			LeaveApplication.from_date,
			LeaveApplication.to_date,
			LeaveApplication.status.as_("status"),
			LeaveType.include_holiday.as_("include_holiday"),
		],
		filters={
			"from_date": ("<=", month_end),
			"to_date": (">=", month_start),
		},
		# The visible-employee scope below IS the access boundary (same contract as
		# hrms.api.dokosrh.get_employees), so Frappe permissions are not applied.
		ignore_permissions=True,
	)

	# A request awaiting a decision is a DRAFT: LeaveApplication.on_submit refuses
	# to submit a document whose status is still "Open". So the two states the
	# grid cares about are disjoint (docstatus, status) pairs and cannot be
	# expressed as one filter -- (0, "Open") is what makes a request actionable
	# for the Manager, (1, "Approved") is what the roster has always shown.
	query = query.where(
		((LeaveApplication.docstatus == 0) & (LeaveApplication.status == "Open"))
		| ((LeaveApplication.docstatus == 1) & (LeaveApplication.status == "Approved"))
	)

	query = (
		query.left_join(Employee)
		.on(LeaveApplication.employee == Employee.name)
		.left_join(LeaveType)
		.on(LeaveApplication.leave_type == LeaveType.name)
	)

	if visible_employees is not None:
		query = query.where(Employee.name.isin(visible_employees))

	for filter in employee_filters:
		query = query.where(Employee[filter] == employee_filters[filter])

	return group_by_employee(query.run(as_dict=True))


def get_shifts(
	month_start: str,
	month_end: str,
	employee_filters: dict[str, str],
	shift_filters: dict[str, str],
	employee_scope: list[str] | None = None,
) -> dict[str, list[dict]]:
	_validate_employee_filters(employee_filters)
	_validate_shift_filters(shift_filters)
	ShiftAssignment = frappe.qb.DocType("Shift Assignment")
	ShiftType = frappe.qb.DocType("Shift Type")
	Employee = frappe.qb.DocType("Employee")

	visible_employees = employee_scope if employee_scope is not None else _visible_employee_scope()
	if visible_employees is not None and not visible_employees:
		return {}

	query = frappe.qb.get_query(
		"Shift Assignment",
		fields=[
			ShiftAssignment.name,
			ShiftAssignment.employee,
			ShiftAssignment.shift_type,
			ShiftAssignment.shift_location,
			ShiftAssignment.start_date,
			ShiftAssignment.end_date,
			ShiftAssignment.status,
			ShiftAssignment.shift_schedule_assignment,
			ShiftType.start_time,
			ShiftType.end_time,
			ShiftType.color,
		],
		filters={
			"docstatus": 1,
			"start_date": ("<=", month_end),
		},
		# Scope, not doctype permission, governs who reads the team grid -- see the
		# same note in get_leaves().
		ignore_permissions=True,
	)

	query = (
		query.left_join(ShiftType)
		.on(ShiftAssignment.shift_type == ShiftType.name)
		.select(ShiftType.start_time, ShiftType.end_time, ShiftType.color)
		.left_join(Employee)
		.on(ShiftAssignment.employee == Employee.name)
	)

	# end_date is open-ended (None for shifts with no defined end) — must be
	# expressed as an OR, which the filters dict can't represent cleanly.
	query = query.where((ShiftAssignment.end_date >= month_start) | (ShiftAssignment.end_date.isnull()))

	if visible_employees is not None:
		query = query.where(Employee.name.isin(visible_employees))

	for filter in employee_filters:
		query = query.where(Employee[filter] == employee_filters[filter])

	for filter in shift_filters:
		query = query.where(ShiftAssignment[filter] == shift_filters[filter])

	return group_by_employee(query.run(as_dict=True))


def group_by_employee(events: list[dict]) -> dict[str, list[dict]]:
	grouped_events = {}
	for event in events:
		grouped_events.setdefault(event["employee"], []).append(
			{k: v for k, v in event.items() if k != "employee"}
		)
	return grouped_events
