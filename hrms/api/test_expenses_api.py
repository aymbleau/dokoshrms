from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import dokosrh, expenses


class TestExpenseRoutes(TestCase):
	def test_routes_preserve_signatures_and_http_methods(self):
		for name in (
			"create_expense_claim",
			"create_expense_claim_ex",
			"get_expense_claim_lines",
			"get_expense_receipt",
			"update_expense_claim_ex",
		):
			with self.subTest(name=name):
				old, new = getattr(dokosrh, name), getattr(expenses, name)
				self.assertEqual(signature(old), signature(new))
				self.assertIn(old, frappe.whitelisted)
				self.assertIn(new, frappe.whitelisted)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])

	def test_legacy_routes_delegate_arguments_and_responses(self):
		cases = (
			("create_expense_claim", ([{"amount": 10}],), ([{"amount": 10}], None, None, None)),
			("create_expense_claim_ex", ([], None, None, None, True), ([], None, None, None, True)),
			("get_expense_claim_lines", ("CLAIM-1",), ("CLAIM-1",)),
			("get_expense_receipt", ("CLAIM-1", "LINE-1"), ("CLAIM-1", "LINE-1")),
			("update_expense_claim_ex", ("CLAIM-1", []), ("CLAIM-1", [], None)),
		)
		for name, args, expected in cases:
			with self.subTest(name=name), patch.object(expenses, name, return_value={"result": 1}) as endpoint:
				self.assertEqual(getattr(dokosrh, name)(*args), {"result": 1})
				endpoint.assert_called_once_with(*expected)
