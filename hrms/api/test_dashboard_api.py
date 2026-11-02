from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import dashboard, dokosrh


class TestDashboardRoute(TestCase):
	def test_legacy_route_preserves_contract_and_delegates(self):
		old, new = dokosrh.get_dashboard, dashboard.get_dashboard
		self.assertEqual(signature(old), signature(new))
		self.assertIn(old, frappe.whitelisted)
		self.assertIn(new, frappe.whitelisted)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
		with patch.object(dashboard, "get_dashboard", return_value={"employee": None}) as endpoint:
			self.assertEqual(old(), {"employee": None})
			endpoint.assert_called_once_with()

	def test_manager_summary_route_preserves_contract_and_delegates(self):
		old, new = dokosrh.get_manager_summary, dashboard.get_manager_summary
		self.assertEqual(signature(old), signature(new))
		self.assertIn(old, frappe.whitelisted)
		self.assertIn(new, frappe.whitelisted)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
		with patch.object(dashboard, "get_manager_summary", return_value={"team_members": 1}) as endpoint:
			self.assertEqual(old(), {"team_members": 1})
			endpoint.assert_called_once_with()
