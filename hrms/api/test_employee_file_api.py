from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import dokosrh, employee_file


class TestEmployeeFileRoutes(TestCase):
	def test_routes_preserve_contracts_and_delegate(self):
		for name, args in (("get_employee_file", ("EMP-1",)), ("get_employee_file_tab", ("EMP-1", "documents"))):
			with self.subTest(name=name):
				old, new = getattr(dokosrh, name), getattr(employee_file, name)
				self.assertEqual(signature(old), signature(new))
				self.assertIn(old, frappe.whitelisted)
				self.assertIn(new, frappe.whitelisted)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
				with patch.object(employee_file, name, return_value={}) as endpoint:
					self.assertEqual(old(*args), {})
					endpoint.assert_called_once_with(*args)
