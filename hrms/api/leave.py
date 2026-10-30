"""Employee leave request endpoints."""

import frappe
from frappe.utils import cint, today

from hrms.api.security_utils import _require_employee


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
