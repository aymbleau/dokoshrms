from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

import frappe

from hrms.api.dokosrh import submit_expense_claim_for_approval, update_expense_claim_ex


class TestExpenseClaimSubmission(TestCase):
	def setUp(self):
		self.claim = MagicMock(
			name="CLAIM-1", employee="EMP-1", docstatus=0, approval_status="Draft",
			expense_approver=None, expenses=[SimpleNamespace(expense="EXP-1")],
		)
		self.claim.name = "CLAIM-1"
		self.patches = [
			patch("hrms.api.dokosrh._require_employee", return_value="EMP-1"),
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=self.claim),
			patch("hrms.api.dokosrh.frappe.db", new=MagicMock()),
			patch("hrms.api.dokosrh.frappe._", side_effect=lambda message: message),
			patch("hrms.api.dokosrh._resolve_expense_approver", return_value="manager@example.com"),
			patch("hrms.api.dokosrh.frappe.throw", side_effect=self.throw),
		]
		for item in self.patches:
			item.start()
			self.addCleanup(item.stop)

	@staticmethod
	def throw(message, exc=frappe.ValidationError):
		raise exc(message)

	def test_sends_draft_to_approver_without_approving_it(self):
		self.assertEqual(submit_expense_claim_for_approval("CLAIM-1"), "CLAIM-1")
		self.assertEqual(self.claim.expense_approver, "manager@example.com")
		self.claim.save.assert_called_once()
		self.claim.submit.assert_not_called()

	def test_rejects_other_employees_and_already_sent_claims(self):
		self.claim.employee = "OTHER"
		with self.assertRaises(frappe.PermissionError):
			submit_expense_claim_for_approval("CLAIM-1")
		self.claim.employee = "EMP-1"
		self.claim.expense_approver = "manager@example.com"
		with self.assertRaises(frappe.ValidationError):
			submit_expense_claim_for_approval("CLAIM-1")
		self.claim.save.assert_not_called()

	def test_requires_receipts_and_an_approver(self):
		self.claim.expenses = [SimpleNamespace(expense=None)]
		with self.assertRaises(frappe.ValidationError):
			submit_expense_claim_for_approval("CLAIM-1")
		self.claim.expenses = [SimpleNamespace(expense="EXP-1")]
		with patch("hrms.api.dokosrh._resolve_expense_approver", return_value=None):
			with self.assertRaises(frappe.ValidationError):
				submit_expense_claim_for_approval("CLAIM-1")
		self.claim.save.assert_not_called()

	def test_pending_claim_cannot_be_edited(self):
		self.claim.expense_approver = "manager@example.com"
		with self.assertRaises(frappe.ValidationError):
			update_expense_claim_ex("CLAIM-1", [])
		self.claim.save.assert_not_called()
