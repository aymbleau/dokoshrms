from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import attendance, dokosrh, employees, expenses, leave, lifecycle, performance, recruitment, skills


class TestAreaSummaryRoutes(TestCase):
	def test_summary_routes_preserve_contracts(self):
		for module, name in (
			(recruitment, "get_recruitment_summary"),
			(leave, "get_leaves_summary"),
			(attendance, "get_attendance_summary"),
			(employees, "get_people_summary"),
			(expenses, "get_expenses_summary"),
			(lifecycle, "get_lifecycle_summary"),
			(performance, "get_performance_summary"),
			(skills, "get_skills_summary"),
		):
			with self.subTest(name=name):
				old, new = getattr(dokosrh, name), getattr(module, name)
				self.assertEqual(signature(old), signature(new))
				self.assertIn(old, frappe.whitelisted)
				self.assertIn(new, frappe.whitelisted)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
				with patch.object(frappe, "conf", frappe._dict(read_from_replica=False)), patch.object(module, name, return_value={"result": 1}) as endpoint:
					self.assertEqual(old(), {"result": 1})
					endpoint.assert_called_once_with()

	def test_onboarding_dashboard_route_preserves_contract_and_delegates(self):
		old, new = dokosrh.get_onboarding_dashboard, lifecycle.get_onboarding_dashboard
		self.assertEqual(signature(old), signature(new))
		self.assertIn(old, frappe.whitelisted)
		self.assertIn(new, frappe.whitelisted)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
		with patch.object(lifecycle, "get_onboarding_dashboard", return_value={"onboardings": []}) as endpoint:
			self.assertEqual(old(), {"onboardings": []})
			endpoint.assert_called_once_with()
