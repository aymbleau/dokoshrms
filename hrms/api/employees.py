"""Employee directory endpoints."""

import frappe
from frappe import _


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


