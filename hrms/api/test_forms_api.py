from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import dokosrh, forms


class TestSingleSettingsRoutes(TestCase):
	def test_routes_preserve_contracts_and_delegate(self):
		for name, args, expected in (
			("get_single_settings", ("HR Settings",), ("HR Settings",)),
			("get_doctype_form_fields", ("Employee",), ("Employee", None)),
			("get_list_view_fields", ("Employee",), ("Employee",)),
			("save_area_doc", ("Employee",), ("Employee", None, None, None, None)),
			("save_single_settings", ("HR Settings",), ("HR Settings", None)),
			("save_single_settings", ("HR Settings", {"field": 1}), ("HR Settings", {"field": 1})),
		):
			with self.subTest(name=name, args=args):
				old, new = getattr(dokosrh, name), getattr(forms, name)
				self.assertEqual(signature(old), signature(new))
				self.assertIn(old, frappe.whitelisted)
				self.assertIn(new, frappe.whitelisted)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
				with patch.object(forms, name, return_value={"result": 1}) as endpoint:
					self.assertEqual(old(*args), {"result": 1})
					endpoint.assert_called_once_with(*expected)
