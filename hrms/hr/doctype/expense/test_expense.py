# Copyright (c) 2023, Frappe Technologies Pvt. Ltd. and Contributors
# For license information, please see license.txt

import frappe
from frappe.utils import nowdate

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.tests.utils import HRMSTestSuite


class TestExpense(HRMSTestSuite):
	def test_the_status_follows_submit_and_cancel(self):
		expense = make_expense()
		self.assertEqual(expense.status, "Draft")

		expense.submit()
		self.assertEqual(frappe.db.get_value("Expense", expense.name, "status"), "Unclaimed")

		expense.cancel()
		self.assertEqual(frappe.db.get_value("Expense", expense.name, "status"), "Cancelled")


def make_expense():
	company = "_Test Company"
	if not frappe.db.exists("Expense Claim Type", "_Test Expense Type"):
		frappe.get_doc({"doctype": "Expense Claim Type", "expense_type": "_Test Expense Type"}).insert()
	return frappe.get_doc(
		{
			"doctype": "Expense",
			"employee": make_employee("test_expense@example.com", company=company),
			"company": company,
			"expense_date": nowdate(),
			"expense_details": [{"expense_type": "_Test Expense Type", "amount": 42}],
		}
	).insert()
