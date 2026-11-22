from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

import frappe

from hrms.api.dokosrh import pay_expense_claim


class TestExpensePayment(TestCase):
	def setUp(self):
		self.claim = MagicMock(docstatus=1, approval_status="Approved", status="Unpaid", currency="EUR", company="ACME", payable_account="Payable")
		self.claim.precision.return_value = 2
		self.payment = MagicMock()
		self.payment.name = "PAY-1"
		self.payment.flags = SimpleNamespace()
		self.payment.references = [SimpleNamespace(allocated_amount=100)]
		self.patches = [
			patch("hrms.api.dokosrh._sees_all_employees", return_value=True),
			patch("hrms.api.dokosrh.frappe.db", new=MagicMock()),
			patch("hrms.api.dokosrh.frappe.has_permission", return_value=True),
			patch("hrms.api.dokosrh.frappe._", side_effect=lambda text: text),
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=self.claim),
			patch("hrms.api.dokosrh.frappe.get_cached_value", return_value="EUR"),
			patch("hrms.api.dokosrh.flt", side_effect=lambda value, precision=None: round(float(value), precision) if precision is not None else float(value)),
			# Import the payment module before mocking the function it imports from expense_claim.
			patch("hrms.overrides.employee_payment_entry.get_grand_total_and_outstanding_amount", return_value=(100, 100)),
			patch("hrms.overrides.employee_payment_entry.get_payment_entry_for_employee", return_value=self.payment),
			patch("hrms.hr.doctype.expense_claim.expense_claim.get_outstanding_amount_for_claim", return_value=100),
			patch("hrms.api.dokosrh.frappe.throw", side_effect=lambda message, exc=frappe.ValidationError: (_ for _ in ()).throw(exc(message))),
		]
		for p in self.patches:
			p.start()
			self.addCleanup(p.stop)

	def test_records_outstanding_payment(self):
		self.assertEqual(pay_expense_claim("CLAIM-1", "transfer-123", "2026-11-03", "Bank", 100), "PAY-1")
		self.claim.check_permission.assert_called_once_with("read")
		self.assertEqual(self.payment.reference_no, "transfer-123")
		self.assertEqual(self.payment.mode_of_payment, "Bank")
		self.payment.insert.assert_called_once()
		self.payment.submit.assert_called_once()

	def test_rejects_non_hr(self):
		with patch("hrms.api.dokosrh._sees_all_employees", return_value=False):
			with self.assertRaises(frappe.PermissionError):
				pay_expense_claim("CLAIM-1", "transfer-123", "2026-11-03", "Bank", 100)
		self.payment.insert.assert_not_called()

	def test_rejects_invalid_claim_states(self):
		for docstatus, approval, status in [(0, "Approved", "Unpaid"), (1, "Rejected", "Unpaid"), (1, "Approved", "Paid")]:
			with self.subTest(status=status, docstatus=docstatus):
				self.claim.docstatus, self.claim.approval_status, self.claim.status = docstatus, approval, status
				with self.assertRaises(frappe.ValidationError):
					pay_expense_claim("CLAIM-1", "transfer-123", "2026-11-03", "Bank", 100)
		self.payment.insert.assert_not_called()

	def test_rejects_missing_reference_and_zero_balance(self):
		with self.assertRaises(frappe.ValidationError):
			pay_expense_claim("CLAIM-1", " ", "2026-11-03", "Bank", 100)
		self.payment.references[0].allocated_amount = 0
		with self.assertRaises(frappe.ValidationError):
			pay_expense_claim("CLAIM-1", "transfer-123", "2026-11-03", "Bank", 100)
		self.payment.insert.assert_not_called()

	def test_partial_payment_and_amount_validation(self):
		with patch("hrms.overrides.employee_payment_entry.get_payment_entry_for_employee", return_value=self.payment) as factory:
			pay_expense_claim("CLAIM-1", "transfer-123", "2026-11-03", "Bank", 40)
			factory.assert_called_once_with("Expense Claim", "CLAIM-1", party_amount=40, bank_account=frappe.db.get_value.return_value)
		for amount in (0, -1, 100.01, 10.001):
			with self.subTest(amount=amount), self.assertRaises(frappe.ValidationError):
				pay_expense_claim("CLAIM-1", "transfer-123", "2026-11-03", "Bank", amount)

	def test_missing_accounting_permission_is_rejected(self):
		with patch("hrms.api.dokosrh.frappe.has_permission", return_value=False):
			with self.assertRaises(frappe.PermissionError):
				pay_expense_claim("CLAIM-1", "transfer-123", "2026-11-03", "Bank", 100)
		self.payment.insert.assert_not_called()
