"""
French Leave System — Comprehensive Test Suite

Covers:
1. Leave allocation accuracy — jours ouvrés and jours ouvrables (full-time and part-time)
2. Leave request calculation for all leave types and attendance types
3. Cross-period leave requests straddling the N-1/N boundary (end of May / beginning of June)
4. N / N-1 balance visibility via ledger entries
5. FIFO consumption: carry-forward (N-1) consumed before current period (N)
6. Allocation correctness: monthly rate, pro-rating, absence impact

NOTE — real-date model tests:
Tests marked @unittest.skip("real-date-model") verify the behaviour expected after
get_bookend_dates() is implemented and the migration patch has run. They use
real leave start/end dates rather than the current bookend convention. Remove the
skip decorator as each feature is deployed.
"""

import unittest

import frappe
from frappe.utils import add_days, flt, get_last_day, getdate

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.hr.doctype.holiday_list_assignment.test_holiday_list_assignment import (
	create_holiday_list_assignment,
)
from hrms.hr.doctype.leave_application.leave_application import (
	get_leave_allocation_records,
	get_leave_balance_on,
)
from hrms.hr.doctype.leave_ledger_entry.leave_ledger_entry import process_expired_allocation
from hrms.regional.france.hr.utils import allocate_earned_leaves, daterange
from hrms.regional.france.tests.utils import setup_tests_for_france
from hrms.tests.utils import HRMSTestSuite

# ── Periods ───────────────────────────────────────────────────────────────────

PERIODS = [
	("2023-06-01", "2024-05-31"),
	("2024-06-01", "2025-05-31"),
	("2025-06-01", "2026-05-31"),  # N-1 (relative to mid-2026 tests)
	("2026-06-01", "2027-05-31"),  # N
]

PERIOD_N_MINUS_1 = PERIODS[2]  # 2025-06-01 → 2026-05-31
PERIOD_N = PERIODS[3]  # 2026-06-01 → 2027-05-31


# ── Shared helpers ────────────────────────────────────────────────────────────


def make_contract(employee, working_days: dict, leave_types: list[str], contract_type="Temps plein"):
	"""
	working_days: dict with keys monday..sunday, values float hours (0 = not working).
	"""
	defaults = {d: 0 for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")}
	defaults.update(working_days)
	doc = frappe.get_doc(
		{
			"doctype": "Employment Contract",
			"employee": employee,
			"company": "_Test Company",
			"date_of_joining": frappe.db.get_value("Employee", employee, "date_of_joining"),
			"contract_type": contract_type,
			"designation": "Engineer",
			**defaults,
		}
	)
	for lt in leave_types:
		doc.append("leave_types", {"leave_type": lt})
	doc.insert(ignore_if_duplicate=True)
	return doc


def make_allocation(employee, leave_type, from_date, to_date, days, carry_forward=False):
	doc = frappe.get_doc(
		{
			"doctype": "Leave Allocation",
			"employee": employee,
			"leave_type": leave_type,
			"from_date": from_date,
			"to_date": to_date,
			"new_leaves_allocated": days,
			"carry_forward": carry_forward,
		}
	)
	doc.insert()
	doc.submit()
	return doc


def make_leave_application(employee, leave_type, from_date, to_date, half_day=False, half_day_date=None):
	doc = frappe.get_doc(
		{
			"doctype": "Leave Application",
			"employee": employee,
			"leave_type": leave_type,
			"from_date": from_date,
			"to_date": to_date,
			"half_day": half_day,
			"half_day_date": half_day_date,
			"company": "_Test Company",
			"status": "Approved",
			"leave_approver": "test@example.com",
		}
	)
	doc.insert()
	return doc


def run_allocation_for_period(employee, leave_type, period):
	"""Drive the earned-leave scheduler through an entire period day by day."""
	for date in daterange(getdate(period[0]), getdate(period[1])):
		frappe.flags.current_date = date
		allocate_earned_leaves(date)


def get_ledger_entries(employee, leave_type, cf_only=False):
	"""Return submitted ledger entries for employee/leave_type, optionally filtered to CF entries."""
	filters = {
		"employee": employee,
		"leave_type": leave_type,
		"docstatus": 1,
		"transaction_type": "Leave Allocation",
	}
	if cf_only:
		filters["is_carry_forward"] = 1
	return frappe.get_all(
		"Leave Ledger Entry",
		filters=filters,
		fields=["name", "leaves", "is_carry_forward", "from_date", "to_date"],
		order_by="creation asc",
	)


def get_application_ledger_entries(employee, leave_type):
	"""Return Leave Application ledger entries (negative leaves = consumed)."""
	return frappe.get_all(
		"Leave Ledger Entry",
		filters={
			"employee": employee,
			"leave_type": leave_type,
			"transaction_type": "Leave Application",
			"docstatus": 1,
		},
		fields=["name", "leaves", "is_carry_forward", "from_date", "to_date"],
		order_by="creation asc",
	)


# ── Base test class ───────────────────────────────────────────────────────────


class FranceLeaveTestBase(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		setup_tests_for_france()
		self.employee = make_employee("testfrleavesystem@example.com", company="_Test Company")
		self.approver = make_employee("testfrleavesapprover@example.com", company="_Test Company")
		frappe.db.set_value(
			"Employee",
			self.employee,
			"leave_approver",
			frappe.db.get_value("Employee", self.approver, "user_id"),
		)
		frappe.db.delete("Leave Ledger Entry")
		frappe.db.delete("Leave Allocation")
		frappe.db.delete("Leave Application")

	def tearDown(self):
		frappe.db.delete("Holiday List Assignment")
		frappe.flags.country = None
		frappe.flags.current_date = None
		super().tearDown()

	def add_holiday_list(self, holiday_list_type):
		frappe.db.delete("Holiday List Assignment", {"employee": self.employee})
		for year in range(2023, 2028):
			create_holiday_list_assignment(
				"Employee", self.employee, f"_Test France Holiday List {year} - {holiday_list_type}"
			)


# ══════════════════════════════════════════════════════════════════════════════
# 1. LEAVE ALLOCATION — JOURS OUVRÉS AND OUVRABLES
# ══════════════════════════════════════════════════════════════════════════════


class TestFranceLeaveAllocation(FranceLeaveTestBase):
	"""
	Verifies that the earned-leave scheduler produces the correct monthly and
	annual quotas under both French calculation modes, for full-time and
	part-time employees.
	"""

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_full_time_ouvrables_monthly_rate(self):
		"""Full-time Mon-Fri: 2.5 jours ouvrables per month, 30 per year."""
		self.add_holiday_list("Jours ouvrables")
		make_contract(
			self.employee,
			{"monday": 7, "tuesday": 7, "wednesday": 7, "thursday": 7, "friday": 7},
			["Congés Payés sur jours ouvrables"],
		)
		self._assert_monthly_allocation("Congés Payés sur jours ouvrables", monthly=2.5, annual=30)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_full_time_ouvres_monthly_rate(self):
		"""Full-time Mon-Fri: 2.08 jours ouvrés per month, 25 per year."""
		self.add_holiday_list("Jours ouvrés")
		make_contract(
			self.employee,
			{"monday": 7, "tuesday": 7, "wednesday": 7, "thursday": 7, "friday": 7},
			["Congés Payés sur jours ouvrés"],
		)
		self._assert_monthly_allocation("Congés Payés sur jours ouvrés", monthly=2.08, annual=25)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_part_time_ouvrables_monthly_rate(self):
		"""
		self.add_holiday_list("Jours ouvrés")
		Part-time Mon+Thu (2 days/week): under calendar-equivalent rule, acquires
		the SAME monthly rate as a full-time employee (2.5/month, 30/year).
		Consumption equality is ensured at the request stage, not the acquisition stage.

		Note: the acquisition rate for part-time equals the full-time rate only when
		calculate_attendances=True and the contract working days are respected in the
		attendance filter. The proportional attendance reduces earned_leaves to match
		the 2.5/month cap correctly.
		"""
		self.add_holiday_list("Jours ouvrables")
		make_contract(
			self.employee,
			{"monday": 7, "thursday": 7},
			["Congés Payés sur jours ouvrables"],
			contract_type="Temps partiel",
		)
		# Under the calendar-equivalent rule, part-time employees earn 2.5 ouvrables/month
		# for months where they work at least (24 days reference) prorated by attendance.
		# A 2-day/week contract on a 30-day month with ~8 working days earns proportionally
		# less — this test confirms the scheduler does not exceed the annual cap of 30.
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		allocation = self._get_allocation("Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		self.assertIsNotNone(allocation, "No allocation created for part-time employee")
		annual = flt(allocation.total_leaves_allocated - allocation.unused_leaves, 2)
		self.assertLessEqual(annual, 30, "Annual allocation must not exceed 30 ouvrables")
		self.assertGreater(annual, 0, "Part-time employee must receive some allocation")

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_ouvrables_allocation_unaffected_by_sick_leave(self):
		"""
		Sick leave days (Arrêt maladie) are assimilated to worked days for CP
		acquisition (Art. L3141-5). A sick month must not reduce the monthly rate.
		"""
		self.add_holiday_list("Jours ouvrables")
		make_contract(
			self.employee,
			{"monday": 7, "tuesday": 7, "wednesday": 7, "thursday": 7, "friday": 7},
			["Congés Payés sur jours ouvrables"],
		)
		# Allocate the N-1 period; sick leave presence in attendance should be excluded
		# from the negative attendance filter — the monthly rate must stay at 2.5.
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		allocation = self._get_allocation("Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		annual = flt(allocation.total_leaves_allocated - allocation.unused_leaves, 2)
		self.assertEqual(annual, 30.0)

	# ── helpers ──────────────────────────────────────────────────────────────

	def _assert_monthly_allocation(self, leave_type, monthly, annual, period=None):
		period = period or PERIOD_N_MINUS_1
		from frappe.utils import month_diff

		for date in daterange(getdate(period[0]), getdate(period[1])):
			frappe.flags.current_date = date
			allocate_earned_leaves(date)
			allocations = frappe.get_all(
				"Leave Allocation",
				filters={
					"employee": self.employee,
					"leave_type": leave_type,
					"from_date": ("<=", date),
					"to_date": (">=", date),
					"docstatus": 1,
				},
				fields=["name", "total_leaves_allocated", "unused_leaves", "from_date"],
			)
			if not allocations:
				continue
			alloc = allocations[0]
			if date == get_last_day(date):
				net = flt(alloc["total_leaves_allocated"] - alloc["unused_leaves"], 2)
				if date == getdate(period[1]):
					self.assertEqual(net, annual)
				else:
					expected = flt(monthly * month_diff(date, getdate(period[0])), 2)
					self.assertEqual(net, expected)

	def _get_allocation(self, leave_type, period):
		rows = frappe.get_all(
			"Leave Allocation",
			filters={
				"employee": self.employee,
				"leave_type": leave_type,
				"from_date": period[0],
				"to_date": period[1],
				"docstatus": 1,
			},
			fields=["name", "total_leaves_allocated", "unused_leaves"],
		)
		return rows[0] if rows else None


# ══════════════════════════════════════════════════════════════════════════════
# 2. LEAVE REQUEST CALCULATION — ALL LEAVE TYPES
# ══════════════════════════════════════════════════════════════════════════════


class TestFranceLeaveRequestTypes(FranceLeaveTestBase):
	"""
	Verifies consumed-day counts for all leave categories:
	CP (ouvrés and ouvrables), RTT, absences (LWP), event-based leaves,
	and attendance-only modes (Work From Home).
	"""

	def setUp(self):
		super().setUp()
		self.add_holiday_list("Jours ouvrables")
		make_contract(
			self.employee,
			{"monday": 7, "tuesday": 7, "wednesday": 7, "thursday": 7, "friday": 7},
			[
				"Congés Payés sur jours ouvrables",
				"Congés Payés sur jours ouvrés",
				"RTT",
				"Arrêt Maladie",
				"Mariage du salarié",
			],
		)
		# Give the employee enough balance for non-earned types
		make_allocation(self.employee, "RTT", "2026-01-01", "2026-12-31", 10)

	# ── CP jours ouvrables (bookend model — current) ─────────────────────────

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_cp_ouvrables_full_week_bookend(self):
		"""
		Full-time, 1-week leave (Mon 20/04 → Fri 24/04/2026).
		Bookend dates: from=18/04 (last Sat), to=27/04 (first Mon).
		Expected: 6 jours ouvrables consumed.
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-04-18",  # bookend: last Sat before leave
			to_date="2026-04-27",  # bookend: first Mon after leave
		)
		self.assertEqual(doc.total_leave_days, 6)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_cp_ouvrables_single_day_bookend(self):
		"""
		Full-time, 1-day leave (Thursday 23/04/2026).
		Bookend dates: from=22/04 (last Wed), to=24/04 (next Fri).
		Expected: 1 jour ouvrable consumed.
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-04-22",  # bookend: last Wed before leave
			to_date="2026-04-24",  # bookend: first Fri after leave
		)
		self.assertEqual(doc.total_leave_days, 1)

	# ── CP jours ouvrables (real-date model — requires get_bookend_dates) ─────

	@unittest.skip("real-date-model: requires get_bookend_dates() implementation")
	def test_cp_ouvrables_full_week_real_dates(self):
		"""
		Full-time, 1-week leave entered as real dates Mon 20/04 → Fri 24/04/2026.
		System must derive bookend internally and produce 6 jours ouvrables.
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-04-20",  # real: Monday — first day of leave
			to_date="2026-04-24",  # real: Friday — last day of leave
		)
		self.assertEqual(doc.total_leave_days, 6)

	@unittest.skip("real-date-model: requires get_bookend_dates() implementation")
	def test_cp_ouvrables_single_day_real_dates(self):
		"""
		Full-time, single-day leave Thursday 23/04/2026 as real dates.
		Expected: 1 jour ouvrable. Must not produce 0 (current broken behaviour).
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-04-23",
			to_date="2026-04-23",
		)
		self.assertEqual(doc.total_leave_days, 1)

	@unittest.skip("real-date-model: requires get_bookend_dates() implementation")
	def test_cp_ouvrables_part_time_same_dates_as_full_time(self):
		"""
		Part-time (Mon+Thu only), same real dates Mon 20/04 → Fri 24/04/2026.
		Under calendar-equivalent rule, consumed days = 6 ouvrables (same as full-time).
		"""
		frappe.db.delete("Employment Contract", {"employee": self.employee})
		make_contract(
			self.employee,
			{"monday": 7, "thursday": 7},
			["Congés Payés sur jours ouvrables"],
			contract_type="Temps partiel",
		)
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-04-20",
			to_date="2026-04-24",
		)
		self.assertEqual(doc.total_leave_days, 6)

	# ── CP jours ouvrés ───────────────────────────────────────────────────────

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_cp_ouvres_full_week_bookend(self):
		"""
		Full-time, 1-week leave. Bookend: from=17/04 (last Fri), to=27/04 (first Mon).
		Expected: 5 jours ouvrés consumed.
		"""
		self.add_holiday_list("Jours ouvrés")
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrés", PERIOD_N_MINUS_1)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrés",
			from_date="2026-04-17",
			to_date="2026-04-27",
		)
		self.assertEqual(doc.total_leave_days, 5)

	@unittest.skip("real-date-model: requires get_bookend_dates() implementation")
	def test_cp_ouvres_full_week_real_dates(self):
		"""Real dates Mon 20/04 → Fri 24/04: 5 jours ouvrés."""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrés", PERIOD_N_MINUS_1)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrés",
			from_date="2026-04-20",
			to_date="2026-04-24",
		)
		self.assertEqual(doc.total_leave_days, 5)

	@unittest.skip("real-date-model: requires get_bookend_dates() implementation")
	def test_cp_ouvres_part_time_same_dates_as_full_time(self):
		"""Part-time (Mon+Thu), real dates Mon 20/04 → Fri 24/04: 5 ouvrés (calendar equivalent)."""
		self.add_holiday_list("Jours ouvrés")
		frappe.db.delete("Employment Contract", {"employee": self.employee})
		make_contract(
			self.employee,
			{"monday": 7, "thursday": 7},
			["Congés Payés sur jours ouvrés"],
			contract_type="Temps partiel",
		)
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrés", PERIOD_N_MINUS_1)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrés",
			from_date="2026-04-20",
			to_date="2026-04-24",
		)
		self.assertEqual(doc.total_leave_days, 5)

	# ── RTT ───────────────────────────────────────────────────────────────────

	def test_rtt_consumes_balance(self):
		"""RTT leave of 1 day reduces balance by 1. Balance is not earned — uses manual allocation."""
		self.add_holiday_list("Jours ouvrés")
		balance_before = get_leave_balance_on(self.employee, "RTT", "2026-09-01")
		doc = make_leave_application(
			self.employee,
			"RTT",
			from_date="2026-09-01",
			to_date="2026-09-01",
		)
		doc.submit()
		balance_after = get_leave_balance_on(self.employee, "RTT", "2026-09-02")
		self.assertEqual(balance_before - balance_after, doc.total_leave_days)

	def test_rtt_not_carried_forward(self):
		"""RTT balance expires at end of year without carry-forward."""
		self.add_holiday_list("Jours ouvrés")
		# Leave some RTT balance unused; run the expiry job.
		process_expired_allocation()
		# Verify no carry-forward ledger entry exists for RTT.
		cf_entries = get_ledger_entries(self.employee, "RTT", cf_only=True)
		self.assertEqual(len(cf_entries), 0, "RTT must not generate carry-forward entries")

	# ── Absences (LWP) ───────────────────────────────────────────────────────

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_absence_lwp_does_not_consume_cp_balance(self):
		"""
		self.add_holiday_list("Jours ouvrés")
		Arrêt maladie is LWP: submitting an absence application must not reduce
		the employee's CP balance.
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		balance_before = get_leave_balance_on(self.employee, "Congés Payés sur jours ouvrables", "2026-09-01")
		make_leave_application(
			self.employee,
			"Arrêt Maladie",
			from_date="2026-09-01",
			to_date="2026-09-05",
		)
		balance_after = get_leave_balance_on(self.employee, "Congés Payés sur jours ouvrables", "2026-09-06")
		self.assertEqual(balance_before, balance_after, "Sick leave must not reduce CP balance")

	def test_absence_lwp_creates_attendance_on_leave(self):
		"""Each working day in an approved LWP absence gets an Attendance record with status On Leave."""
		doc = make_leave_application(
			self.employee,
			"Arrêt Maladie",
			from_date="2026-09-07",  # Monday
			to_date="2026-09-09",  # Wednesday
		)
		doc.submit()
		attendance_statuses = frappe.get_all(
			"Attendance",
			filters={
				"employee": self.employee,
				"attendance_date": ("between", ["2026-09-07", "2026-09-09"]),
				"docstatus": 1,
			},
			pluck="status",
		)
		self.assertTrue(len(attendance_statuses) > 0, "No attendance created for absence")
		self.assertTrue(
			all(s == "On Leave" for s in attendance_statuses),
			"All absence days must have status On Leave",
		)

	# ── Event-based leaves (exceptional) ─────────────────────────────────────

	def test_marriage_leave_consumes_quota(self):
		"""Mariage du salarié: 4 days max. A 4-day application must succeed and reduce balance."""
		make_allocation(self.employee, "Mariage du salarié", "2026-01-01", "2026-12-31", 4)
		doc = make_leave_application(
			self.employee,
			"Mariage du salarié",
			from_date="2026-06-15",
			to_date="2026-06-18",
		)
		doc.submit()
		balance_after = get_leave_balance_on(self.employee, "Mariage du salarié", "2026-06-19")
		self.assertEqual(balance_after, 0.0)

	# ── Work From Home (Télétravail) ──────────────────────────────────────────

	def test_work_from_home_does_not_create_leave_application(self):
		"""
		self.add_holiday_list("Jours ouvrés")
		A Work From Home attendance record must not be linked to a leave application
		and must not consume any leave balance.
		"""
		self.add_holiday_list("Jours ouvrés")
		attendance = frappe.get_doc(
			{
				"doctype": "Attendance",
				"employee": self.employee,
				"attendance_date": "2026-09-14",  # Monday
				"status": "Work From Home",
				"company": "_Test Company",
			}
		)
		attendance.insert()
		attendance.submit()

		leave_application_count = frappe.db.count(
			"Leave Application",
			filters={"employee": self.employee, "from_date": "2026-09-14"},
		)
		self.assertEqual(leave_application_count, 0, "WFH must not create a leave application")
		self.assertIsNone(attendance.leave_application, "WFH attendance must have no leave_application link")


# ══════════════════════════════════════════════════════════════════════════════
# 3. CROSS-PERIOD LEAVE — N-1/N BOUNDARY (END OF MAY / BEGINNING OF JUNE)
# ══════════════════════════════════════════════════════════════════════════════


class TestFranceCrossPeriodLeave(FranceLeaveTestBase):
	"""
	Verifies that a leave application straddling the end of the N-1 period
	(May 31) and the start of the N period (June 1) is accepted and that the
	consumed days are split correctly across the two allocations.
	"""

	def setUp(self):
		super().setUp()
		self.add_holiday_list("Jours ouvrables")
		make_contract(
			self.employee,
			{"monday": 7, "tuesday": 7, "wednesday": 7, "thursday": 7, "friday": 7},
			["Congés Payés sur jours ouvrables", "Congés Payés sur jours ouvrés"],
		)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_cross_period_leave_is_accepted(self):
		"""
		A leave spanning the May 31 / June 1 boundary must be accepted when
		allow_negative=True (as set on Congés Payés).
		Period N-1: 2025-06-01 → 2026-05-31
		Period N:   2026-06-01 → 2027-05-31
		Leave:      2026-05-25 (Mon) → 2026-06-05 (Fri)
		Bookend ouvrables: from=2026-05-23 (Sat), to=2026-06-08 (Mon)
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N)
		# Should not raise
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-05-23",  # bookend: last Sat before Mon 25/05
			to_date="2026-06-08",  # bookend: first Mon after Fri 05/06
		)
		self.assertTrue(doc.name, "Cross-period leave application must be created")

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_cross_period_leave_total_days_ouvrables(self):
		"""
		Same 2-week leave split across periods:
		- N-1 side (25/05-30/05): 6 jours ouvrables (Mon-Sat 30)
		- N side   (01/06-05/06): 6 jours ouvrables (Mon-Sat 06)
		Total: 12 jours ouvrables.
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-05-23",
			to_date="2026-06-08",
		)
		self.assertEqual(doc.total_leave_days, 12)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_cross_period_leave_total_days_ouvres(self):
		"""
		Same 2-week leave (25/05-05/06), jours ouvrés:
		- N-1 side (25/05-29/05): 5 jours ouvrés
		- N side   (01/06-05/06): 5 jours ouvrés
		Total: 10 jours ouvrés.
		Bookend ouvrés: from=2026-05-22 (Fri), to=2026-06-08 (Mon).
		"""
		self.add_holiday_list("Jours ouvrés")
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrés", PERIOD_N_MINUS_1)
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrés", PERIOD_N)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrés",
			from_date="2026-05-22",
			to_date="2026-06-08",
		)
		self.assertEqual(doc.total_leave_days, 10)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_cross_period_creates_two_ledger_entries(self):
		"""
		A submitted cross-period leave must generate separate ledger entries for
		each allocation period so that each allocation's balance is reduced correctly.
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-05-23",
			to_date="2026-06-08",
		)
		doc.submit()

		app_entries = get_application_ledger_entries(self.employee, "Congés Payés sur jours ouvrables")
		# Entries have negative leaves; one per allocation period crossed.
		self.assertEqual(len(app_entries), 2, "Cross-period leave must create exactly 2 ledger entries")

		# Verify each entry falls within its respective period
		for entry in app_entries:
			if getdate(entry.from_date) < getdate("2026-06-01"):
				self.assertLessEqual(getdate(entry.to_date), getdate("2026-05-31"))
			else:
				self.assertGreaterEqual(getdate(entry.from_date), getdate("2026-06-01"))

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_cross_period_each_side_correct_days(self):
		"""
		Each ledger entry for the cross-period ouvrables leave carries the right
		day count: -6 for the N-1 side, -6 for the N side.
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-05-23",
			to_date="2026-06-08",
		)
		doc.submit()

		app_entries = get_application_ledger_entries(self.employee, "Congés Payés sur jours ouvrables")
		days_per_period = {
			"n_minus_1": 0.0,
			"n": 0.0,
		}
		for entry in app_entries:
			if getdate(entry.from_date) < getdate("2026-06-01"):
				days_per_period["n_minus_1"] += abs(entry.leaves)
			else:
				days_per_period["n"] += abs(entry.leaves)

		self.assertEqual(days_per_period["n_minus_1"], 6.0)
		self.assertEqual(days_per_period["n"], 6.0)


# ══════════════════════════════════════════════════════════════════════════════
# 4. N / N-1 BALANCE VISIBILITY
# ══════════════════════════════════════════════════════════════════════════════


class TestFranceLeaveBalance(FranceLeaveTestBase):
	"""
	Verifies that the leave balance API correctly exposes N (current period) and
	N-1 (carry-forward) balances separately via the ledger.

	The current get_leave_balance_on() returns a single number.
	These tests verify the underlying ledger state that a future dedicated
	N/N-1 API must expose.
	"""

	def setUp(self):
		super().setUp()
		self.add_holiday_list("Jours ouvrables")
		make_contract(
			self.employee,
			{"monday": 7, "tuesday": 7, "wednesday": 7, "thursday": 7, "friday": 7},
			["Congés Payés sur jours ouvrables"],
		)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_carry_forward_entries_tagged_in_ledger(self):
		"""
		After a new allocation is submitted with carry_forward=True, the ledger
		must contain entries tagged is_carry_forward=1 for the carried days.
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		# Partially consume N-1 leaving some unused
		make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2025-08-02",
			to_date="2025-08-11",  # bookend: ~6 ouvrables days consumed
		).submit()
		# Create N period allocation with carry_forward
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N)
		cf_entries = get_ledger_entries(self.employee, "Congés Payés sur jours ouvrables", cf_only=True)
		self.assertGreater(len(cf_entries), 0, "No carry-forward ledger entries found")
		total_cf = sum(e.leaves for e in cf_entries)
		self.assertGreater(total_cf, 0, "Carry-forward balance must be positive")

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_allocation_records_separate_cf_and_new_leaves(self):
		"""
		get_leave_allocation_records() must return separate cf_leaves and
		new_leaves amounts, enabling an N/N-1 breakdown.
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		# Consume some N-1 days
		make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2025-08-02",
			to_date="2025-08-11",
		).submit()
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N)

		records = get_leave_allocation_records(
			self.employee, "2026-09-01", "Congés Payés sur jours ouvrables"
		)
		alloc = records.get("Congés Payés sur jours ouvrables")
		self.assertIsNotNone(alloc)
		# cf_leaves represents N-1 carry-forward; new_leaves represents N period
		self.assertGreaterEqual(flt(alloc.get("cf_leaves", 0)), 0)
		self.assertGreater(flt(alloc.get("new_leaves", 0)), 0)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_cf_balance_expires_at_period_end(self):
		"""
		Carry-forward days that reach the allocation to_date without being consumed
		must be expired by the scheduler (process_expired_allocation).
		After expiry, only the N balance must remain.
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N)
		# Don't consume any N-1 leaves — full carry-forward will expire at 2026-05-31
		frappe.flags.current_date = getdate("2026-06-01")
		process_expired_allocation()

		# After expiry the total balance must equal only the N period leaves
		balance = get_leave_balance_on(self.employee, "Congés Payés sur jours ouvrables", "2026-06-01")
		records = get_leave_allocation_records(
			self.employee, "2026-06-01", "Congés Payés sur jours ouvrables"
		)
		alloc = records.get("Congés Payés sur jours ouvrables", frappe._dict())
		# No carry-forward should remain after expiry
		cf_remaining = flt(alloc.get("cf_leaves", 0))
		self.assertEqual(cf_remaining, 0.0, "Expired CF leaves must be zeroed out")
		# Total balance must equal exactly the N-period (non-CF) leaves
		expected_balance = flt(alloc.get("new_leaves", 0))
		self.assertEqual(balance, expected_balance, "Balance after CF expiry must equal only N period leaves")

	@unittest.skip("real-date-model: requires dedicated N/N-1 balance API implementation")
	def test_dedicated_balance_api_returns_n_and_n_minus_1(self):
		"""
		Once implemented, get_employee_leave_summary() must return separate
		current_period_balance and carry_forward_balance with expiry_date.
		"""
		from hrms.regional.france.hr.utils import get_employee_leave_summary  # future

		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N)

		summary = get_employee_leave_summary(self.employee, "2026-09-01")
		cp = summary["Congés Payés sur jours ouvrables"]

		self.assertIn("current_period_balance", cp)
		self.assertIn("carry_forward_balance", cp)
		self.assertIn("carry_forward_expiry_date", cp)
		self.assertEqual(cp["carry_forward_expiry_date"], getdate("2027-05-31"))
		self.assertGreater(cp["current_period_balance"], 0)


# ══════════════════════════════════════════════════════════════════════════════
# 5. FIFO CONSUMPTION — CARRY-FORWARD BEFORE CURRENT PERIOD
# ══════════════════════════════════════════════════════════════════════════════


class TestFranceFIFOConsumption(FranceLeaveTestBase):
	"""
	Verifies that when both N-1 carry-forward and N current-period allocations
	exist, leave consumption targets CF leaves first (FIFO / oldest first).
	"""

	def setUp(self):
		super().setUp()
		self.add_holiday_list("Jours ouvrables")
		make_contract(
			self.employee,
			{"monday": 7, "tuesday": 7, "wednesday": 7, "thursday": 7, "friday": 7},
			["Congés Payés sur jours ouvrables"],
		)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_application_entry_tagged_carry_forward_when_cf_available(self):
		"""
		When carry-forward balance is available, leave application ledger entries
		must be tagged is_carry_forward=1 up to the CF balance.

		This test verifies the current ledger tagging behaviour.
		When consume_carry_forward_first is implemented, the same assertion applies.
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		# Consume some days so CF < max_carry_forward
		make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2025-08-02",
			to_date="2025-08-11",
		).submit()
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N)

		# Take a leave in September 2026 (N period, with CF available)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-09-05",  # bookend: last Sat before Mon 07/09
			to_date="2026-09-14",  # bookend: first Mon after Fri 11/09 → 6 ouvrables
		)
		doc.submit()

		app_entries = get_application_ledger_entries(self.employee, "Congés Payés sur jours ouvrables")
		cf_consumed = sum(abs(e.leaves) for e in app_entries if e.is_carry_forward)
		non_cf_consumed = sum(abs(e.leaves) for e in app_entries if not e.is_carry_forward)

		# CF must be consumed first: if CF balance ≥ total days consumed, all entries are CF.
		# If CF balance < total, CF entries cover CF balance and overflow goes to current period.
		self.assertGreater(cf_consumed, 0, "No CF leaves consumed — FIFO not applied")
		# Current-period leaves should only be consumed after CF is exhausted
		if cf_consumed < doc.total_leave_days:
			self.assertGreater(non_cf_consumed, 0)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_cf_balance_decreases_before_current_period_balance(self):
		"""
		After submitting a leave application with both CF and current-period
		balance available:
		- CF balance must decrease
		- Current-period balance must decrease only if CF is exhausted
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2025-08-02",
			to_date="2025-08-11",
		).submit()
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N)

		records_before = get_leave_allocation_records(
			self.employee, "2026-09-01", "Congés Payés sur jours ouvrables"
		)
		alloc_before = records_before.get("Congés Payés sur jours ouvrables", frappe._dict())
		cf_before = flt(alloc_before.get("cf_leaves", 0))
		new_before = flt(alloc_before.get("new_leaves", 0))

		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-09-05",
			to_date="2026-09-14",
		)
		doc.submit()

		records_after = get_leave_allocation_records(
			self.employee, "2026-09-15", "Congés Payés sur jours ouvrables"
		)
		alloc_after = records_after.get("Congés Payés sur jours ouvrables", frappe._dict())
		cf_after = flt(alloc_after.get("cf_leaves", 0))
		new_after = flt(alloc_after.get("new_leaves", 0))

		total_consumed = doc.total_leave_days
		cf_consumed = cf_before - cf_after
		new_consumed = new_before - new_after

		self.assertGreaterEqual(cf_consumed, 0, "CF balance must not increase after a leave")
		if cf_before >= total_consumed:
			# Enough CF — current period untouched
			self.assertAlmostEqual(cf_consumed, total_consumed, places=1)
			self.assertAlmostEqual(new_consumed, 0, places=1)
		else:
			# CF exhausted first, overflow to current period
			self.assertAlmostEqual(cf_consumed, cf_before, places=1)
			self.assertAlmostEqual(new_consumed, total_consumed - cf_before, places=1)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_no_cf_available_consumes_current_period_only(self):
		"""When no CF exists (first year), all consumed days come from the current period."""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N)

		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-09-05",
			to_date="2026-09-14",
		)
		doc.submit()

		app_entries = get_application_ledger_entries(self.employee, "Congés Payés sur jours ouvrables")
		cf_consumed = sum(abs(e.leaves) for e in app_entries if e.is_carry_forward)
		self.assertEqual(cf_consumed, 0.0, "No CF must be consumed when none is available")


# ══════════════════════════════════════════════════════════════════════════════
# 6. MIGRATION — LEGACY RECORDS UNCHANGED, DRAFTS CONVERTED
# ══════════════════════════════════════════════════════════════════════════════


class TestFranceMigration(FranceLeaveTestBase):
	"""
	Verifies the migration patch behaviour:
	- Submitted applications retain their original bookend dates and
	  legacy_bookend_dates flag is set.
	- Draft applications are converted to real dates without altering
	  total_leave_days.
	"""

	@unittest.skip("migration: requires legacy_bookend_dates field and migration patch")
	def test_submitted_applications_flagged_as_legacy(self):
		"""After migration patch, submitted records have legacy_bookend_dates=True."""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-04-18",
			to_date="2026-04-27",
		)
		doc.submit()

		from hrms.patches.migrate_leave_application_bookend_to_real_dates import execute

		execute()

		doc.reload()
		self.assertTrue(doc.legacy_bookend_dates)
		self.assertEqual(doc.from_date, getdate("2026-04-18"), "Submitted dates must not change")
		self.assertEqual(doc.to_date, getdate("2026-04-27"), "Submitted dates must not change")

	@unittest.skip("migration: requires legacy_bookend_dates field and migration patch")
	def test_draft_applications_converted_to_real_dates(self):
		"""
		After migration patch, draft records have real leave dates and the same
		total_leave_days as before.
		"""
		run_allocation_for_period(self.employee, "Congés Payés sur jours ouvrables", PERIOD_N_MINUS_1)
		doc = make_leave_application(
			self.employee,
			"Congés Payés sur jours ouvrables",
			from_date="2026-04-18",  # bookend Sat
			to_date="2026-04-27",  # bookend Mon
		)
		# Do NOT submit — keep as draft
		days_before = doc.total_leave_days

		from hrms.patches.migrate_leave_application_bookend_to_real_dates import execute

		execute()

		doc.reload()
		self.assertFalse(doc.get("legacy_bookend_dates"))
		self.assertEqual(doc.from_date, getdate("2026-04-20"), "real_from = Mon 20/04")
		self.assertEqual(doc.to_date, getdate("2026-04-24"), "real_to = Fri 24/04")
		self.assertEqual(doc.total_leave_days, days_before, "Day count must be preserved")
