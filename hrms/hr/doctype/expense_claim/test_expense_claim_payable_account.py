# Copyright (c) 2026, Dokos SAS and Contributors
# License: See license.txt

import frappe

from erpnext.accounts.doctype.account.test_account import create_account
from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.hr.doctype.expense_claim.expense_claim import get_default_payable_account
from hrms.hr.doctype.expense_claim.test_expense_claim import make_expense_claim
from hrms.patches.dokos.v5_0.create_expense_claim_payable_account_field import (
	execute as create_payable_account_field,
)
from hrms.tests.utils import HRMSTestSuite

COMPANY = "_Test Company"


class TestEmployeeExpenseClaimPayableAccount(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		create_payable_account_field()
		self.company_account = frappe.get_cached_value(
			"Company", COMPANY, "default_expense_claim_payable_account"
		) or frappe.get_cached_value("Company", COMPANY, "default_payroll_payable_account")
		self.employee_account = self.make_payable_account(COMPANY, "_Test Associate Current Account")
		self.employee = make_employee("test_ec_payable_account@example.com", company=COMPANY)

	def test_claim_uses_the_employee_account(self):
		self.set_employee_account(self.employee_account)

		self.assertEqual(self.make_claim().payable_account, self.employee_account)

	def test_claim_falls_back_to_the_company_account(self):
		self.set_employee_account(None)
		frappe.db.set_value("Company", COMPANY, "default_expense_claim_payable_account", self.company_account)

		self.assertEqual(self.make_claim().payable_account, self.company_account)

	def test_account_of_another_company_is_ignored(self):
		other_company_account = self.make_payable_account(
			"_Test Company 1", "_Test Associate Current Account"
		)
		self.set_employee_account(other_company_account)

		self.assertEqual(get_default_payable_account(COMPANY, self.employee), self.company_account)

	def test_explicit_payable_account_is_kept(self):
		self.set_employee_account(self.employee_account)

		other_account = self.make_payable_account(COMPANY, "_Test Other Payable Account")
		claim = self.make_claim(payable_account=other_account)

		self.assertEqual(claim.payable_account, other_account)

	def test_default_payable_account_api_returns_the_employee_account(self):
		self.set_employee_account(self.employee_account)

		self.assertEqual(get_default_payable_account(COMPANY, self.employee), self.employee_account)
		self.assertEqual(get_default_payable_account(COMPANY), self.company_account)

	def make_payable_account(self, company, account_name):
		parent = frappe.db.get_value(
			"Account", {"company": company, "account_type": "Payable", "is_group": 1}, "name"
		) or frappe.db.get_value("Account", {"company": company, "root_type": "Liability", "is_group": 1})
		return create_account(
			account_name=account_name, parent_account=parent, company=company, account_type="Payable"
		)

	def set_employee_account(self, account):
		frappe.db.set_value("Employee", self.employee, "expense_claim_payable_account", account)

	def make_claim(self, payable_account=None):
		claim = make_expense_claim(
			payable_account,
			300,
			200,
			COMPANY,
			"Travel Expenses - _TC",
			do_not_submit=True,
			employee=self.employee,
			approval_status="Draft",
		)
		claim.insert()
		return claim
