from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import dokosrh, records


class TestRecordComments(TestCase):
	def test_legacy_route_preserves_contract_and_delegates(self):
		old, new = dokosrh.get_record_comments, records.get_record_comments
		self.assertEqual(signature(old), signature(new))
		self.assertIn(old, frappe.whitelisted)
		self.assertIn(new, frappe.whitelisted)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
		with patch.object(records, "get_record_comments", return_value=[]) as endpoint:
			self.assertEqual(old("Expense Claim", "CLAIM-1"), [])
			endpoint.assert_called_once_with("Expense Claim", "CLAIM-1")

	def test_access_is_checked_before_fetching_comments(self):
		with patch.object(records, "_assert_record_access", side_effect=frappe.PermissionError), patch.object(records.frappe, "get_all") as query:
			with self.assertRaises(frappe.PermissionError):
				records.get_record_comments("Expense Claim", "CLAIM-1")
			query.assert_not_called()

	def test_record_routes_preserve_contracts_and_delegate(self):
		for name in ("get_record", "get_record_figures"):
			with self.subTest(name=name):
				old, new = getattr(dokosrh, name), getattr(records, name)
				self.assertEqual(signature(old), signature(new))
				self.assertIn(old, frappe.whitelisted)
				self.assertIn(new, frappe.whitelisted)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
				with patch.object(records, name, return_value={}) as endpoint:
					self.assertEqual(old("Employee", "EMP-1"), {})
					endpoint.assert_called_once_with("Employee", "EMP-1")
