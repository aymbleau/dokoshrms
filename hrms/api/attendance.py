"""Employee check-in and attendance request endpoints."""

import frappe
from hrms.api.security_utils import _assert_hr_area
from frappe.utils import getdate, today
from frappe.utils import cint, now_datetime

from hrms.api.security_utils import _require_employee, _session_employee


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
