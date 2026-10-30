from unittest import TestCase
from unittest.mock import Mock, patch

import frappe

from hrms.api import attendance, dokosrh


class TestAttendanceRoutes(TestCase):
	def test_legacy_routes_delegate_with_the_same_arguments(self):
		with patch.object(attendance, "get_checkin_status", return_value={"allowed": True}) as status:
			self.assertEqual(dokosrh.get_checkin_status(), {"allowed": True})
			status.assert_called_once_with()
		with patch.object(attendance, "employee_checkin", return_value={"name": "IN-1"}) as checkin:
			self.assertEqual(dokosrh.employee_checkin("IN", 1.0, 2.0), {"name": "IN-1"})
			checkin.assert_called_once_with("IN", 1.0, 2.0)
		with patch.object(attendance, "create_attendance_request", return_value="REQ-1") as request:
			self.assertEqual(dokosrh.create_attendance_request("2026-01-01", "2026-01-02", "On Duty"), "REQ-1")
			request.assert_called_once_with("2026-01-01", "2026-01-02", "On Duty", None, 0, None, None)

	def test_routes_keep_their_http_methods(self):
		for name in ("get_checkin_status", "employee_checkin", "create_attendance_request"):
			old, new = getattr(dokosrh, name), getattr(attendance, name)
			self.assertIn(old, frappe.whitelisted)
			self.assertIn(new, frappe.whitelisted)
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])

	def test_attendance_request_uses_current_employee(self):
		doc = Mock(name="REQ-1")
		doc.name = "REQ-1"
		with (
			patch.object(attendance, "_require_employee", return_value="EMP-1"),
			patch.object(attendance.frappe, "get_doc", return_value=doc) as get_doc,
			patch.object(attendance.frappe, "db", Mock()) as db,
		):
			db.get_value.return_value = "Company"
			self.assertEqual(attendance.create_attendance_request("2026-01-01", "2026-01-01", "On Duty", half_day=1), "REQ-1")
			self.assertEqual(get_doc.call_args.args[0]["employee"], "EMP-1")
			self.assertEqual(get_doc.call_args.args[0]["half_day_date"], "2026-01-01")
			doc.insert.assert_called_once_with()
