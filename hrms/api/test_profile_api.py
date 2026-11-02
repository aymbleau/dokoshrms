from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import dokosrh, profile


class TestProfileRoutes(TestCase):
	def test_routes_preserve_contracts_and_delegate(self):
		for name, args, expected in (
			("get_profile_settings", (), ()),
			("save_profile_settings", (), (None, None)),
			("save_profile_settings", ({"phone": "123"},), ({"phone": "123"}, None)),
		):
			with self.subTest(name=name, args=args):
				old, new = getattr(dokosrh, name), getattr(profile, name)
				self.assertEqual(signature(old), signature(new))
				self.assertIn(old, frappe.whitelisted)
				self.assertIn(new, frappe.whitelisted)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
				with patch.object(profile, name, return_value={"result": 1}) as endpoint:
					self.assertEqual(old(*args), {"result": 1})
					endpoint.assert_called_once_with(*expected)
