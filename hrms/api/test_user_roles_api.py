from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import dokosrh, user_roles


class TestUserRolesRoutes(TestCase):
	def test_routes_preserve_contracts_and_delegate(self):
		for name, args in (("get_employee_user_roles", ("EMP-1",)), ("set_employee_user_roles", ("EMP-1", ["Employee"]))):
			with self.subTest(name=name):
				old, new = getattr(dokosrh, name), getattr(user_roles, name)
				self.assertEqual(signature(old), signature(new))
				self.assertIn(old, frappe.whitelisted)
				self.assertIn(new, frappe.whitelisted)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
				with patch.object(user_roles, name, return_value={"result": 1}) as endpoint:
					self.assertEqual(old(*args), {"result": 1})
					endpoint.assert_called_once_with(*args)
