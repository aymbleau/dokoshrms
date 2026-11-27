"""
France leave regression tests.

Covers the three tickets that stayed open in the FE-15 audit:

* hrms75 — half-day leave days: the France override returned MORE days for a
  half-day leave than for the same range taken in full, and never deducted the
  half day. The standard implementation in
  ``hrms/hr/doctype/leave_application/leave_application.py`` deducts 0.5 and
  ignores a ``half_day_date`` that falls on a public holiday.
* hrms76 — overlap check ignored ``docstatus``/``status``: a cancelled or
  rejected leave kept blocking new requests.
* hrms77 — overlap check used strict bookend bounds instead of the inclusive
  bounds of the standard implementation, so overlaps starting exactly on the
  last day of an existing leave were silently accepted, and the existing
  leave's ``half_day`` flag was never selected.

Non-destructive by construction: the pre-existing France suites call
``frappe.db.delete("Leave Ledger Entry"/"Leave Allocation"/"Leave Application")``
with no filter, which erases every employee's leave data on the site. This suite
only ever touches records belonging to its own employee, so it is safe to run on
a developer site that holds real leave data.
"""

import frappe
from frappe.utils import cint, flt, getdate

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.hr.doctype.holiday_list_assignment.test_holiday_list_assignment import (
	create_holiday_list_assignment,
)
from hrms.hr.doctype.leave_application.leave_application import OverlapError
from hrms.regional.france.hr.utils import get_regional_number_of_leave_days
from hrms.regional.france.tests.utils import setup_tests_for_france
from hrms.tests.utils import HRMSTestSuite

OUVRABLES = "Congés Payés sur jours ouvrables"
OUVRES = "Congés Payés sur jours ouvrés"

EMPLOYEE_EMAIL = "fe14regression@example.com"

# June 2026 carries no French bank holiday between the 8th and the 15th, so these
# weekdays are plain working days in both leave modes.
MONDAY = "2026-06-08"
TUESDAY = "2026-06-09"
WEDNESDAY = "2026-06-10"
THURSDAY = "2026-06-11"
FRIDAY = "2026-06-12"
NEXT_MONDAY = "2026-06-15"


class FE14FranceLeaveTestBase(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		setup_tests_for_france()
		self.employee = make_employee(EMPLOYEE_EMAIL, company="_Test Company")
		create_holiday_list_assignment(
			"Employee", self.employee, "_Test France Holiday List 2026 - Jours ouvrables"
		)
		for doctype in ("Leave Ledger Entry", "Leave Application", "Leave Allocation"):
			frappe.db.delete(doctype, {"employee": self.employee})

	def tearDown(self):
		frappe.flags.country = None
		frappe.flags.current_date = None
		super().tearDown()

	# ── helpers ──────────────────────────────────────────────────────────────

	def number_of_leave_days(self, from_date, to_date, half_day=0, half_day_date=None, leave_type=OUVRABLES):
		number_of_days, has_been_calculated = get_regional_number_of_leave_days(
			self.employee, leave_type, from_date, to_date, cint(half_day), half_day_date
		)
		self.assertTrue(
			has_been_calculated, "the France override must own the leave-day calculation (hooks.py)"
		)
		return flt(number_of_days)

	def make_leave(
		self, from_date, to_date, half_day=0, half_day_date=None, half_day_type=None, leave_type=OUVRES
	):
		leave = frappe.get_doc(
			{
				"doctype": "Leave Application",
				"employee": self.employee,
				"leave_type": leave_type,
				"from_date": from_date,
				"to_date": to_date,
				"half_day": cint(half_day),
				"half_day_date": half_day_date,
				"half_day_type": half_day_type,
				"company": "_Test Company",
				"status": "Approved",
				"leave_approver": "test@example.com",
			}
		)
		leave.insert()
		leave.submit()
		return leave


# ══════════════════════════════════════════════════════════════════════════════
# hrms75 — half-day leave days
# ══════════════════════════════════════════════════════════════════════════════


class TestFranceHalfDayLeaveDays(FE14FranceLeaveTestBase):
	"""A half day must always remove exactly 0.5 day from the same range taken in full."""

	def test_single_day_half_day_counts_half_a_day(self):
		self.assertEqual(
			self.number_of_leave_days(WEDNESDAY, WEDNESDAY, half_day=1, half_day_date=WEDNESDAY),
			0.5,
		)

	def test_half_day_type_is_saved_with_the_real_leave_dates(self):
		leave = self.make_leave(
			MONDAY,
			MONDAY,
			half_day=1,
			half_day_date=MONDAY,
			half_day_type="Early Departure",
		)

		self.assertEqual(getdate(leave.from_date), getdate(MONDAY))
		self.assertEqual(getdate(leave.to_date), getdate(MONDAY))
		self.assertEqual(leave.half_day_type, "Early Departure")

	def test_half_day_on_last_day_reduces_full_week_by_half(self):
		full = self.number_of_leave_days(MONDAY, FRIDAY)
		half = self.number_of_leave_days(MONDAY, FRIDAY, half_day=1, half_day_date=FRIDAY)
		self.assertEqual(flt(full - half), 0.5, f"full={full} half={half}")

	def test_half_day_on_first_day_reduces_full_week_by_half(self):
		full = self.number_of_leave_days(MONDAY, FRIDAY)
		half = self.number_of_leave_days(MONDAY, FRIDAY, half_day=1, half_day_date=MONDAY)
		self.assertEqual(flt(full - half), 0.5, f"full={full} half={half}")

	def test_half_day_on_middle_day_reduces_full_week_by_half(self):
		full = self.number_of_leave_days(MONDAY, FRIDAY)
		half = self.number_of_leave_days(MONDAY, FRIDAY, half_day=1, half_day_date=WEDNESDAY)
		self.assertEqual(flt(full - half), 0.5, f"full={full} half={half}")

	def test_half_day_reduces_friday_to_monday_range(self):
		full = self.number_of_leave_days(FRIDAY, NEXT_MONDAY)
		half = self.number_of_leave_days(FRIDAY, NEXT_MONDAY, half_day=1, half_day_date=FRIDAY)
		self.assertEqual(flt(full - half), 0.5, f"full={full} half={half}")

	def test_half_day_on_public_holiday_is_not_deducted(self):
		# 2026-07-14 (Bastille Day) is a bank holiday in the French holiday list.
		full = self.number_of_leave_days("2026-07-13", "2026-07-15")
		half = self.number_of_leave_days("2026-07-13", "2026-07-15", half_day=1, half_day_date="2026-07-14")
		self.assertEqual(
			flt(full - half),
			0.0,
			f"a half day landing on a public holiday is not deducted: full={full} half={half}",
		)

	def test_half_day_outside_range_is_not_deducted(self):
		full = self.number_of_leave_days(MONDAY, TUESDAY)
		half = self.number_of_leave_days(MONDAY, TUESDAY, half_day=1, half_day_date=WEDNESDAY)
		self.assertEqual(
			flt(full - half), 0.0, f"half_day_date outside the range is ignored: full={full} half={half}"
		)


# ══════════════════════════════════════════════════════════════════════════════
# hrms76 — overlap check must ignore cancelled / rejected leaves
# ══════════════════════════════════════════════════════════════════════════════


class TestFranceOverlapStatusFilters(FE14FranceLeaveTestBase):
	# The overlapping ranges below are strictly nested on purpose: with two identical
	# ranges the boundary bug of hrms77 hides the docstatus/status bug of hrms76, so
	# each test would pass for the wrong reason.

	def test_cancelled_leave_does_not_block_a_new_request(self):
		cancelled = self.make_leave(MONDAY, FRIDAY)
		cancelled.cancel()
		self.assertEqual(cancelled.docstatus, 2)

		replacement = self.make_leave(TUESDAY, THURSDAY)
		self.assertNotEqual(replacement.name, cancelled.name)

	def test_rejected_leave_does_not_block_a_new_request(self):
		rejected = self.make_leave(MONDAY, FRIDAY)
		frappe.db.set_value("Leave Application", rejected.name, "status", "Rejected")

		replacement = self.make_leave(TUESDAY, THURSDAY)
		self.assertNotEqual(replacement.name, rejected.name)

	def test_approved_leave_still_blocks_a_new_request(self):
		self.make_leave(MONDAY, FRIDAY)
		with self.assertRaises(OverlapError):
			self.make_leave(TUESDAY, THURSDAY)


# ══════════════════════════════════════════════════════════════════════════════
# hrms77 — overlap check bounds and half-day coherence
# ══════════════════════════════════════════════════════════════════════════════


class TestFranceOverlapBounds(FE14FranceLeaveTestBase):
	def test_two_day_leave_then_first_day_is_refused(self):
		# Monday + Tuesday booked, then Monday requested again.
		self.make_leave(MONDAY, TUESDAY)
		with self.assertRaises(OverlapError):
			self.make_leave(MONDAY, MONDAY)

	def test_two_day_leave_then_last_day_is_refused(self):
		# Monday + Tuesday booked, then Tuesday requested again.
		self.make_leave(MONDAY, TUESDAY)
		with self.assertRaises(OverlapError):
			self.make_leave(TUESDAY, TUESDAY)

	def test_single_day_leave_then_next_single_day_is_allowed(self):
		# Monday booked, Tuesday requested: no overlap, must be accepted.
		self.make_leave(MONDAY, MONDAY)
		self.make_leave(TUESDAY, TUESDAY)

	def test_leave_after_existing_range_is_allowed(self):
		self.make_leave(MONDAY, TUESDAY)
		self.make_leave(FRIDAY, FRIDAY)

	def test_two_half_days_on_the_same_day_are_allowed(self):
		# 0.5 + 0.5 makes a full working day, which the standard implementation
		# allows: get_total_leaves_on_half_day() counts the *other* half-day
		# applications and only refuses from 1.0 upward.
		self.make_leave(MONDAY, MONDAY, half_day=1, half_day_date=MONDAY)
		self.make_leave(MONDAY, MONDAY, half_day=1, half_day_date=MONDAY)

	def test_three_half_days_on_the_same_day_are_refused(self):
		self.make_leave(MONDAY, MONDAY, half_day=1, half_day_date=MONDAY)
		self.make_leave(MONDAY, MONDAY, half_day=1, half_day_date=MONDAY)
		with self.assertRaises(OverlapError):
			self.make_leave(MONDAY, MONDAY, half_day=1, half_day_date=MONDAY)

	def test_two_half_days_on_different_days_are_allowed(self):
		self.make_leave(MONDAY, MONDAY, half_day=1, half_day_date=MONDAY)
		self.make_leave(TUESDAY, TUESDAY, half_day=1, half_day_date=TUESDAY)

	def test_full_day_leave_then_half_day_on_its_first_day_is_refused(self):
		self.make_leave(MONDAY, TUESDAY)
		with self.assertRaises(OverlapError):
			self.make_leave(MONDAY, MONDAY, half_day=1, half_day_date=MONDAY)
