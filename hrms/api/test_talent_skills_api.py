from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import dokosrh, skills, talent


class TestTalentSkillsRoutes(TestCase):
	def test_routes_preserve_contracts_and_delegate(self):
		for module, name, args, expected in (
			(skills, "get_skill_gap", (), (None, None, None, None, 0, 200)),
			(talent, "get_nine_box", ("CYCLE-1",), ("CYCLE-1",)),
			(talent, "get_talent_summary", (), ()),
		):
			with self.subTest(name=name):
				old, new = getattr(dokosrh, name), getattr(module, name)
				self.assertEqual(signature(old), signature(new))
				self.assertIn(old, frappe.whitelisted)
				self.assertIn(new, frappe.whitelisted)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
				with patch.object(module, name, return_value={"result": 1}) as endpoint:
					self.assertEqual(old(*args), {"result": 1})
					endpoint.assert_called_once_with(*expected)
