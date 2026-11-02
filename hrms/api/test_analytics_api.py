from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import analytics, dokosrh


class TestAnalyticsRoutes(TestCase):
	def test_routes_preserve_contracts_and_delegate(self):
		for name, args, expected in (
			("get_hr_reports", (), ()),
			("get_hr_summary", (), ()),
			("get_hr_analytics", ("Company", 6), ("Company", 6)),
			("get_hr_analytics", (), (None, 12)),
		):
			with self.subTest(name=name, args=args):
				old, new = getattr(dokosrh, name), getattr(analytics, name)
				self.assertEqual(signature(old), signature(new))
				self.assertIn(old, frappe.whitelisted)
				self.assertIn(new, frappe.whitelisted)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
				with patch.object(analytics, name, return_value={"result": 1}) as endpoint:
					self.assertEqual(old(*args), {"result": 1})
					endpoint.assert_called_once_with(*expected)
