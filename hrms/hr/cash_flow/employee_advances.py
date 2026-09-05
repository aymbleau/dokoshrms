# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Advances granted to employees but not paid out yet.

An ``Employee Advance`` that is submitted and still ``Unpaid`` or ``Partially
Paid`` is a committed outflow with no invoice and no supplier behind it: the
receivables/payables providers never see it. The company owes
``advance_amount - paid_amount``, and it usually leaves the account within days
of the request, so an advance whose posting date has passed is forecast today
rather than in the past.

The paid part is already a Payment Entry or a Journal Entry, so it is forecast
(until the bank confirms it) by the payment-level providers of erpnext: only
the remaining amount is emitted here.
"""

import frappe
from frappe.utils import flt, getdate

from erpnext.accounts.cash_flow_forecast.providers.base import CashFlowItem, CashFlowProvider

ADVANCE_CONFIDENCE = 0.8

#: an advance in one of these states has not left the bank account yet
PENDING_STATUSES = ("Unpaid", "Partially Paid")


class EmployeeAdvances(CashFlowProvider):
	"""Unpaid employee advances, at their posting date or today."""

	group = "Employee Advances"

	def get_items(self):
		advances = frappe.get_all(
			"Employee Advance",
			filters={
				"docstatus": 1,
				"company": self.context.company,
				"status": ("in", PENDING_STATUSES),
			},
			fields=[
				"name",
				"employee",
				"posting_date",
				"advance_amount",
				"paid_amount",
				"advance_account",
			],
		)

		today = getdate(self.context.today or self.context.period_start)
		period_end = getdate(self.context.period_end)

		items = []
		for advance in advances:
			amount = flt(advance.advance_amount) - flt(advance.paid_amount)
			if amount <= 0:
				continue
			# an advance already due is expected now, not on the day it was asked for
			date = max(getdate(advance.posting_date), today)
			if date > period_end:
				continue
			items.append(
				CashFlowItem(
					date=date,
					amount=-amount,
					party=advance.employee,
					voucher_type="Employee Advance",
					voucher_no=advance.name,
					account=advance.advance_account,
					category=self.resolve_account(advance.advance_account),
					source=self.group,
					confidence=ADVANCE_CONFIDENCE,
				)
			)
		return items
