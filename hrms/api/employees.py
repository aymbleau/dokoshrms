"""Employee directory endpoints."""

import frappe
from hrms.api.security_utils import _assert_hr_area
from frappe.utils import getdate, today
from frappe import _

from hrms.api.security_utils import (
	_assert_can_view_employee,
	_sees_all_employees,
	_session_employee,
	_visible_employee_names,
)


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
def get_employees(filters: dict | str | None = None) -> list[dict]:
    """Employees visible to the session user, optionally narrowed by Employee filters."""
    if isinstance(filters, str):
        filters = frappe.parse_json(filters)

    if filters is None:
        filters = {}
    if not isinstance(filters, dict):
        frappe.throw("Invalid employee filters", frappe.PermissionError)

    filters = {key: value for key, value in filters.items() if value not in (None, "")}

    # Reuse the roster allow-list to reject unsupported Employee fields.
    from hrms.api.roster import _validate_employee_filters

    _validate_employee_filters(filters)

    visible = _visible_employee_names()
    query_filters = dict(filters)
    if visible is not None:
        query_filters["name"] = ["in", visible]

    return frappe.get_list(
        "Employee",
        fields=list(_DIRECTORY_FIELDS),
        filters=query_filters,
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


# @dokos: ft-pr-5535 removed get_connections from the organizational chart page; the
# dokosrh Directory still needs the active-descendant count to mark nodes expandable.
def _count_active_descendants(lft: int, rgt: int) -> int:
	return frappe.db.count("Employee", {"lft": [">", lft], "rgt": ["<", rgt], "status": "Active"})


@frappe.whitelist()
def get_org_children(parent: str | None = None) -> list[dict]:
	"""Org-chart nodes for the Directory, scoped to who the caller may see.

	With no ``parent`` we return the root level: for HR/Admin the org roots
	(employees with no ``reports_to``); for a manager, just themselves (the top
	of their own subtree). With a ``parent`` we return that employee's direct
	reports, restricted to the visible set.
	"""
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
