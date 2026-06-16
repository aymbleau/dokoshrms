# Copyright (c) 2026, Dokos SAS and Contributors
# License: GNU General Public License v3. See license.txt
"""Regression guard for Dokos-specific (``@dokos`` / ``@lne``) customizations in hrms.

This module asserts the *behaviour* of fork customizations directly, so a future
upstream port or refactor cannot drop them again without a red test.

Coverage catalog — every identified specificity and where it is guarded.
"HERE" = a test in this module; otherwise the existing test file that exercises it,
or "inline // @dokos in <path>" for JS/Vue/HTML behaviour that has no Python test.

Employee Advance
- repay_unclaimed_amount_from_salary -> "Paid" status (not "Partially Paid")  -> HERE (TestEmployeeAdvanceDokos)
"""

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEmployeeAdvanceDokos(FrappeTestCase):
	"""@dokos: a partially-paid advance whose unclaimed remainder is recovered from
	salary is considered fully "Paid". Upstream set_status has no such condition, so a
	port mirroring upstream (e.g. MR !2295) silently drops it and the advance is left
	"Partially Paid"."""

	def test_repay_unclaimed_from_salary_marks_advance_paid(self):
		advance = frappe.new_doc("Employee Advance")
		advance.docstatus = 1
		advance.advance_amount = 1000
		advance.paid_amount = 700  # strictly less than advance_amount
		advance.claimed_amount = 0
		advance.return_amount = 0
		advance.repay_unclaimed_amount_from_salary = 1

		advance.set_status(update=False)

		# Without the @dokos condition this would fall through to "Partially Paid".
		self.assertEqual(advance.status, "Paid")

	def test_partially_paid_without_repay_flag(self):
		# Control: same amounts, flag off -> the new upstream "Partially Paid" status.
		advance = frappe.new_doc("Employee Advance")
		advance.docstatus = 1
		advance.advance_amount = 1000
		advance.paid_amount = 700
		advance.claimed_amount = 0
		advance.return_amount = 0
		advance.repay_unclaimed_amount_from_salary = 0

		advance.set_status(update=False)

		self.assertEqual(advance.status, "Partially Paid")
