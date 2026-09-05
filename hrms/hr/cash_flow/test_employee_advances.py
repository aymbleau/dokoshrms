# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Tests for the employee advance forecast provider."""

import frappe
from frappe.utils import add_days, add_months, getdate, nowdate

from erpnext.accounts.cash_flow_forecast.categories import CategoryResolver
from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.hr.cash_flow import get_providers
from hrms.hr.cash_flow.employee_advances import EmployeeAdvances
from hrms.hr.doctype.employee_advance.test_employee_advance import make_employee_advance
from hrms.tests.utils import HRMSTestSuite

COMPANY = "_Test Company"


class TestEmployeeAdvancesProvider(HRMSTestSuite):
	def setUp(self):
		frappe.db.delete("Employee Advance")
		frappe.db.set_value("Account", "_Test Employee Advance - _TC", "account_type", "Receivable")
		self.employee = make_employee("_T@cash.flow.advance", COMPANY)

	def context(self, **overrides):
		context = frappe._dict(
			company=COMPANY,
			scenario=None,
			period_start=getdate(nowdate()),
			period_end=getdate(add_months(nowdate(), 4)),
			today=getdate(nowdate()),
			resolver=CategoryResolver(),
			items_by_provider={},
		)
		context.update(overrides)
		return context

	# ------------------------------------------------------------------

	def test_the_provider_is_registered_on_the_forecast_hook(self):
		self.assertEqual(
			get_providers(), {"Outflow": ["hrms.hr.cash_flow.employee_advances.EmployeeAdvances"]}
		)
		self.assertIn("hrms.hr.cash_flow.get_providers", frappe.get_hooks("cash_flow_forecast_providers"))
		self.assertEqual(EmployeeAdvances.group, "Employee Advances")

	def test_an_unpaid_advance_is_an_outflow(self):
		advance = make_employee_advance(self.employee)
		self.assertEqual(advance.status, "Unpaid")

		items = EmployeeAdvances(self.context(), "Outflow").get_items()

		self.assertEqual(len(items), 1)
		item = items[0]
		self.assertEqual(item.voucher_type, "Employee Advance")
		self.assertEqual(item.voucher_no, advance.name)
		self.assertEqual(item.amount, -1000.0)
		self.assertEqual(item.party, self.employee)
		self.assertEqual(item.account, advance.advance_account)
		self.assertEqual(item.source, "Employee Advances")
		self.assertEqual(item.confidence, 0.8)

	def test_only_the_unpaid_share_of_a_partially_paid_advance_is_forecast(self):
		advance = make_employee_advance(self.employee)
		frappe.db.set_value(
			"Employee Advance",
			advance.name,
			{"paid_amount": 400, "status": "Partially Paid"},
			update_modified=False,
		)

		items = EmployeeAdvances(self.context(), "Outflow").get_items()
		self.assertEqual(len(items), 1)
		self.assertEqual(items[0].amount, -600.0)

	def test_an_advance_asked_for_in_the_past_is_expected_today(self):
		advance = make_employee_advance(self.employee, args={"posting_date": add_days(nowdate(), -20)})

		items = EmployeeAdvances(self.context(), "Outflow").get_items()
		self.assertEqual(len(items), 1)
		self.assertEqual(items[0].voucher_no, advance.name)
		self.assertEqual(items[0].date, getdate(nowdate()))

	def test_a_paid_advance_is_left_to_the_payment_providers(self):
		advance = make_employee_advance(self.employee)
		frappe.db.set_value(
			"Employee Advance",
			advance.name,
			{"paid_amount": 1000, "status": "Paid"},
			update_modified=False,
		)

		self.assertEqual(EmployeeAdvances(self.context(), "Outflow").get_items(), [])
