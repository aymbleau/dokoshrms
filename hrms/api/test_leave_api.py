from unittest import TestCase
from unittest.mock import Mock, patch

import frappe

import hrms.api as legacy
from hrms.api import dokosrh, leave


class TestLeaveRoute(TestCase):
	def test_legacy_route_preserves_arguments(self):
		with patch.object(leave, "apply_leave", return_value="LEAVE-1") as apply:
			self.assertEqual(dokosrh.apply_leave("Annual", "2026-01-01", "2026-01-01", 1), "LEAVE-1")
			apply.assert_called_once_with("Annual", "2026-01-01", "2026-01-01", 1, None, None, None)
		self.assertIn(dokosrh.apply_leave, frappe.whitelisted)
		self.assertIn(leave.apply_leave, frappe.whitelisted)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[dokosrh.apply_leave], frappe.allowed_http_methods_for_whitelisted_func[leave.apply_leave])

	def test_request_uses_current_employee_and_draft_status(self):
		doc = Mock()
		doc.name = "LEAVE-1"
		with (
			patch.object(leave, "_require_employee", return_value="EMP-1"),
			patch.object(leave, "today", return_value="2026-01-01"),
			patch.object(leave.frappe, "get_doc", return_value=doc) as get_doc,
			patch.object(leave.frappe, "db", Mock()) as db,
		):
			db.get_value.return_value = "Company"
			self.assertEqual(leave.apply_leave("Annual", "2026-01-01", "2026-01-01", 1), "LEAVE-1")
			values = get_doc.call_args.args[0]
			self.assertEqual((values["employee"], values["status"], values["half_day_date"]), ("EMP-1", "Open", "2026-01-01"))
			doc.insert.assert_called_once_with()


class TestLeaveReadRoutes(TestCase):
	def test_legacy_routes_delegate_and_keep_http_methods(self):
		for name, args in (
			("get_leave_balance_map", ("EMP-1",)),
			("get_holidays_for_employee", ("EMP-1",)),
			("get_leave_types", ("EMP-1", "2026-01-01")),
			("get_leave_applications", ("EMP-1",)),
			("get_leave_approval_details", ("EMP-1",)),
		):
			old, new = getattr(legacy, name), getattr(leave, name)
			self.assertIn(old, frappe.whitelisted)
			self.assertIn(new, frappe.whitelisted)
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
			with patch.object(leave, name, return_value=[]) as delegated:
				self.assertEqual(old(*args), [])
				if name == "get_leave_applications":
					delegated.assert_called_once_with("EMP-1", None, False, None)
				else:
					delegated.assert_called_once_with(*args)
