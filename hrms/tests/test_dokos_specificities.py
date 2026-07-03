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

Leave Application
- get_number_of_leave_days routes through the regional hook (FR jours ouvrables/ouvrés
  bookend counting) instead of a naive date_diff  -> HERE (TestLeaveDaysRegionalHookDokos)

hooks.py identity
- required_apps=["erpnext"] (dokos fork, not "frappe/erpnext"), Dokos source_link / logo,
  app title "HR", app_home "/desk/people"  -> HERE (TestHrmsHooksIdentityDokos)
"""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

import hrms.hr.doctype.leave_application.leave_application as leave_application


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


class TestLeaveDaysRegionalHookDokos(FrappeTestCase):
	"""@dokos: get_number_of_leave_days must delegate to the regional hook
	get_regional_number_of_leave_days(), which France overrides to count leave in
	jours ouvrables / jours ouvrés using bookend dates (hrms/regional/france/hr/utils.py,
	wired in hooks.py). A port that mirrors upstream (e.g. the permission-check PR #4768)
	inlines `number_of_days = date_diff(to_date, from_date) + 1` and silently bypasses the
	regional calculation, breaking FR leave-day counts."""

	def test_get_number_of_leave_days_routes_through_regional_hook(self):
		regional_result = 3.5  # value the regional bookend logic would return, != date_diff
		with (
			patch.object(leave_application, "validate_leave_access", return_value=None),
			patch.object(
				leave_application,
				"get_regional_number_of_leave_days",
				return_value=(regional_result, True),
			) as mock_regional,
		):
			result = leave_application.get_number_of_leave_days(
				"EMP-TEST", "Casual Leave", "2026-01-01", "2026-01-05"
			)

		# The regional hook must be consulted...
		mock_regional.assert_called_once()
		# ...and when it reports has_been_calculated=True its result is returned verbatim.
		# The broken (inlined) version never calls the hook and returns date_diff+1 == 5.
		self.assertEqual(result, regional_result)


class TestHrmsHooksIdentityDokos(FrappeTestCase):
	"""@dokos: hrms/hooks.py carries the Dokos identity — required_apps = ["erpnext"]
	(dokos's erpnext fork, not upstream's "frappe/erpnext"), the Dokos source_link and
	logo, the app title "HR" and app_home "/desk/people". The workspace re-export port
	(upstream PR #4818) clobbered the hooks header with upstream Frappe values; guard the
	identity so a future re-export/port cannot silently drop it again."""

	def test_hooks_keep_dokos_identity(self):
		from hrms import hooks

		self.assertEqual(
			hooks.required_apps,
			["erpnext"],
			'@dokos: hrms must require the dokos "erpnext" fork, not upstream "frappe/erpnext".',
		)
		self.assertIn("gitlab.com/dokos/hrms", hooks.source_link)
		self.assertEqual(hooks.app_logo_url, "/assets/hrms/images/dokos-hr-logo.svg")
		self.assertEqual(hooks.app_home, "/desk/people")

		apps_entry = next(a for a in hooks.add_to_apps_screen if a["name"] == "hrms")
		self.assertEqual(apps_entry["title"], "HR")
		self.assertEqual(apps_entry["logo"], "/assets/hrms/images/dokos-hr-logo.svg")
