# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Server-side validation for approvers supplied to employee self-service APIs."""

from unittest import TestCase
from unittest.mock import MagicMock, patch

import frappe

from hrms.api.dokosrh import (
	_validate_expense_approver_or_throw,
	apply_leave,
	create_expense_claim_ex,
)


def _raise_exception(message, exc=frappe.ValidationError):
	"""Mimic frappe.throw while keeping the tests independent of request context."""
	raise exc(message)


class TestLeaveApproverValidation(TestCase):
	def setUp(self):
		self.employee = "EMP-APPROVER-TEST"
		self.direct_approver = "direct@example.com"
		self.department_approver = "department@example.com"
		self.application = MagicMock(name="Leave Application")
		self.application.name = "LEAVE-APPROVER-TEST"
		self.patches = [
			patch("hrms.api.dokosrh._require_employee", return_value=self.employee),
			patch("hrms.api.dokosrh.frappe.db.get_value", return_value="COMPANY-1"),
			patch("hrms.api.dokosrh.frappe.get_cached_value", return_value=(None, "DEPARTMENT-1")),
			patch(
				"hrms.api.dokosrh_workflows.get_department_approvers",
				return_value=[frappe._dict(name=self.department_approver)],
			),
			patch(
				"hrms.api.dokosrh.get_employee_leave_approver",
				return_value=self.direct_approver,
			),
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=self.application),
			patch("hrms.api.dokosrh.today", return_value="2026-11-26"),
		]
		for item in self.patches:
			item.start()
			self.addCleanup(item.stop)

	def test_leave_api_uses_the_server_default_approver(self):
		"""Omitting the field keeps the existing automatic employee configuration."""
		name = apply_leave("Annual", "2026-12-01", "2026-12-01")
		values = frappe.get_doc.call_args.args[0]
		self.assertEqual(name, self.application.name)
		self.assertEqual(values["leave_approver"], self.direct_approver)
		self.application.insert.assert_called_once()

	def test_leave_api_accepts_a_configured_department_approver(self):
		"""A department approver offered by the UI remains a valid choice."""
		apply_leave("Annual", "2026-12-01", "2026-12-01", leave_approver=self.department_approver)
		values = frappe.get_doc.call_args.args[0]
		self.assertEqual(values["leave_approver"], self.department_approver)

	def test_leave_api_rejects_nonexistent_or_unconfigured_approvers(self):
		"""Direct API calls cannot assign users outside the configured approver set."""
		with patch(
			"hrms.api.dokosrh.frappe.throw",
			side_effect=_raise_exception,
		):
			for approver in ("missing@example.com", "unrelated@example.com"):
				with self.subTest(approver=approver), self.assertRaises(frappe.ValidationError):
					apply_leave("Annual", "2026-12-01", "2026-12-01", leave_approver=approver)
		self.assertEqual(frappe.get_doc.call_count, 0)


class TestExpenseApproverValidation(TestCase):
	def setUp(self):
		self.employee = "EMP-APPROVER-TEST"
		self.direct_approver = "direct@example.com"
		self.department_approver = "department@example.com"
		self.patches = [
			patch("hrms.api.dokosrh._require_employee", return_value=self.employee),
			patch("hrms.api.dokosrh._resolve_expense_approver", return_value=self.direct_approver),
			patch("hrms.api.dokosrh._fe12_lines", return_value=[]),
			patch("hrms.api.dokosrh.frappe.db.get_value", return_value="COMPANY-1"),
			patch("hrms.api.dokosrh.frappe.db.get_single_value", return_value=0),
			patch("hrms.api.dokosrh.frappe.get_cached_value", return_value=(None, "DEPARTMENT-1")),
			patch(
				"hrms.api.dokosrh_workflows.get_department_approvers",
				return_value=[frappe._dict(name=self.department_approver)],
			),
			patch("hrms.api.dokosrh.frappe.get_doc"),
		]
		for item in self.patches:
			item.start()
			self.addCleanup(item.stop)

	def test_expense_api_accepts_only_configured_approvers(self):
		"""A department approver is accepted while an unrelated user is rejected."""
		self.assertEqual(
			_validate_expense_approver_or_throw(self.employee, self.department_approver),
			self.department_approver,
		)
		with patch(
			"hrms.api.dokosrh.frappe.throw",
			side_effect=_raise_exception,
		):
			with self.assertRaises(frappe.ValidationError):
				_validate_expense_approver_or_throw(self.employee, "unknown@example.com")

	def test_expense_creation_endpoint_rejects_a_client_selected_user(self):
		"""The direct FE-12 API validates before inserting any claim or Expense."""
		with patch(
			"hrms.api.dokosrh.frappe.throw",
			side_effect=_raise_exception,
		):
			with self.assertRaises(frappe.ValidationError):
				create_expense_claim_ex(
					expenses=[], expense_approver="attacker@example.com", save_draft=True
				)
		frappe.get_doc.assert_not_called()
