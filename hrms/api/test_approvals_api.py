from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import approvals, dokosrh


class TestApprovalInboxRoutes(TestCase):
	def test_legacy_route_preserves_contract_and_delegates(self):
		old, new = dokosrh.get_approvals_inbox, approvals.get_approvals_inbox
		self.assertEqual(signature(old), signature(new))
		self.assertIn(old, frappe.whitelisted)
		self.assertIn(new, frappe.whitelisted)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
		with patch.object(approvals, "get_approvals_inbox", return_value=[]) as endpoint:
			self.assertEqual(old(True), [])
			endpoint.assert_called_once_with(True)

	def test_history_limits_queries_to_designated_approver_and_excludes_self(self):
		with patch.object(approvals.frappe, "get_list", return_value=[]) as query:
			self.assertEqual(approvals._approvals_history("EMP-1", "manager@example.com"), [])
		self.assertEqual(query.call_count, 2)
		for call, field in zip(query.call_args_list, ("leave_approver", "expense_approver"), strict=True):
			filters = call.kwargs["filters"]
			self.assertIn([field, "=", "manager@example.com"], filters)
			self.assertIn(["employee", "!=", "EMP-1"], filters)
			self.assertIn(["docstatus", "in", [1, 2]], filters)
