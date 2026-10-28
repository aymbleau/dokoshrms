# Copyright (c) 2026, Dokos SAS and Contributors
# License: See license.txt
"""Regressions for the France earned-leave allocator (hrms/regional/france/hr/utils.py).

These cover the *shipped* Monthly/Quarterly/Half-Yearly/Yearly frequencies going through the
France override — the path a French company uses for RTT, congés d'ancienneté, or any earned
leave that is not congés payés. The two congés payés modes have their own suite in
test_leave_system.py; TestFranceCongesPayesProRata only covers new hires and leavers.

Every test drives the scheduler over a leave period that lies entirely in the future, so the
Leave Policy Assignment back-allocates nothing and each leave counted is the scheduler's doing.
"""

import frappe
from frappe.utils import add_months, flt, get_first_day, get_last_day, get_quarter_ending, getdate

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.hr.doctype.holiday_list_assignment.test_holiday_list_assignment import (
	create_holiday_list_assignment,
)
from hrms.hr.doctype.leave_period.test_leave_period import create_leave_period
from hrms.hr.doctype.leave_policy.test_leave_policy import create_leave_policy
from hrms.hr.doctype.leave_policy_assignment.leave_policy_assignment import (
	create_assignment_for_multiple_employees,
)
from hrms.hr.doctype.leave_type.test_leave_type import create_leave_type
from hrms.regional.france.hr.utils import allocate_earned_leaves
from hrms.regional.france.tests.utils import setup_tests_for_france
from hrms.tests.utils import HRMSTestSuite


class TestFranceEarnedLeaveAccrual(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		self.period_start = get_first_day(add_months(getdate(), 1))
		self.period_end = get_last_day(add_months(self.period_start, 11))

		self.employee = make_employee("testfrearnedaccrual@example.com", company="_Test Company")
		frappe.db.set_value("Employee", self.employee, "date_of_joining", add_months(self.period_start, -12))

		for doctype in ("Leave Ledger Entry", "Leave Allocation", "Leave Policy Assignment"):
			frappe.db.delete(doctype, {"employee": self.employee})

	def tearDown(self):
		frappe.flags.current_date = None
		super().tearDown()

	# ── helpers ───────────────────────────────────────────────────────────────

	def assign(self, frequency, annual_allocation, allocate_on_day="Last Day", rounding=None):
		"""Create an earned Leave Type + Policy and assign it over the future leave period."""
		leave_type = create_leave_type(
			leave_type_name=f"_Test FR Earned {frequency}",
			is_earned_leave=True,
			earned_leave_frequency=frequency,
			allocate_on_day=allocate_on_day,
			max_leaves_allowed=annual_allocation,
		)
		if rounding is not None:
			leave_type.db_set("rounding", rounding)

		policy = create_leave_policy(leave_type=leave_type.name, annual_allocation=annual_allocation)
		policy.submit()

		leave_period = create_leave_period(self.period_start, self.period_end, "_Test Company")
		assignments = create_assignment_for_multiple_employees(
			[self.employee],
			frappe._dict(
				{
					"assignment_based_on": "Leave Period",
					"leave_policy": policy.name,
					"leave_period": leave_period.name,
				}
			),
		)
		allocation = frappe.db.get_value(
			"Leave Allocation", {"leave_policy_assignment": assignments[0]}, "name"
		)
		self.assertIsNotNone(allocation, "Leave Policy Assignment did not create an allocation")
		self.assertEqual(
			self.total(allocation), 0, "the future leave period should not back-allocate anything"
		)
		return allocation

	def month_ends(self):
		"""Every month end inside the leave period, in chronological order."""
		date = get_last_day(self.period_start)
		while date <= self.period_end:
			yield date
			date = get_last_day(add_months(date, 1))

	def run_scheduler(self, date):
		frappe.flags.current_date = getdate(date)
		allocate_earned_leaves(getdate(date))

	def total(self, allocation):
		return flt(frappe.db.get_value("Leave Allocation", allocation, "total_leaves_allocated"))

	def ledger_total(self, allocation):
		return flt(
			sum(
				frappe.get_all(
					"Leave Ledger Entry",
					filters={
						"transaction_type": "Leave Allocation",
						"transaction_name": allocation,
						"docstatus": 1,
					},
					pluck="leaves",
				)
			)
		)

	def precision(self, allocation):
		return frappe.get_doc("Leave Allocation", allocation).precision("total_leaves_allocated")

	# ── tests ─────────────────────────────────────────────────────────────────

	@HRMSTestSuite.change_settings("HR Settings", {"allocate_leaves_from_contracts": 0})
	def test_monthly_accrual_accumulates_over_the_period(self):
		"""The scheduler used to stall at one month's worth.

		`new_leaves_allocated` is never written back by the scheduler — only
		`total_leaves_allocated` is — so deriving the running target from it made every run
		after the first compute a target equal to the stored total and return early.
		"""
		allocation = self.assign("Monthly", annual_allocation=12)

		for month_end in list(self.month_ends())[:4]:
			self.run_scheduler(month_end)

		self.assertEqual(self.total(allocation), 4)
		self.assertEqual(self.ledger_total(allocation), 4, "ledger and allocation disagree")

	@HRMSTestSuite.change_settings("HR Settings", {"allocate_leaves_from_contracts": 0})
	def test_monthly_accrual_reaches_exactly_the_annual_allocation(self):
		allocation = self.assign("Monthly", annual_allocation=12)

		for month_end in self.month_ends():
			self.run_scheduler(month_end)

		self.assertEqual(self.total(allocation), 12)
		self.assertEqual(self.ledger_total(allocation), 12)

	@HRMSTestSuite.change_settings("HR Settings", {"allocate_leaves_from_contracts": 0})
	def test_half_yearly_accrues_half_the_annual_allocation(self):
		"""`divide_by_frequency` had `"Half-Yearly": 6`, so each accrual granted a sixth of the
		annual allocation instead of a half."""
		allocation = self.assign("Half-Yearly", annual_allocation=12)

		for month_end in self.month_ends():
			self.run_scheduler(month_end)

		# A 12-month period contains exactly two calendar semester ends.
		self.assertEqual(self.total(allocation), 12)

	@HRMSTestSuite.change_settings("HR Settings", {"allocate_leaves_from_contracts": 0})
	def test_quarterly_accrues_only_on_quarter_ends(self):
		"""The gate only checked `allocate_on_day`, so a quarterly type fired at every month end."""
		allocation = self.assign("Quarterly", annual_allocation=12)

		month_ends = list(self.month_ends())
		plain_month_end = next(d for d in month_ends if d != getdate(get_quarter_ending(d)))
		quarter_end = next(
			d for d in month_ends if d > plain_month_end and d == getdate(get_quarter_ending(d))
		)

		self.run_scheduler(plain_month_end)
		self.assertEqual(self.total(allocation), 0, "quarterly leave accrued at a plain month end")

		self.run_scheduler(quarter_end)
		self.assertEqual(self.total(allocation), 3)

	@HRMSTestSuite.change_settings("HR Settings", {"allocate_leaves_from_contracts": 0})
	def test_unrounded_earned_leave_keeps_its_fraction(self):
		"""`rounding` was compared against the string "None", which the field never stores, so an
		unrounded leave type fell through to the else branch and was rounded to a whole day."""
		allocation = self.assign("Monthly", annual_allocation=10, rounding="")

		self.run_scheduler(get_last_day(self.period_start))

		expected = flt(10 / 12, self.precision(allocation))
		self.assertEqual(self.total(allocation), expected)
		self.assertNotEqual(self.total(allocation), 1, "unrounded leave was rounded to a whole day")

	@HRMSTestSuite.change_settings("HR Settings", {"allocate_leaves_from_contracts": 0})
	def test_explicit_date_backfills_without_the_test_flag(self):
		"""The `allocate_on_day` gate compared against `nowdate()` rather than the date being
		processed, so `allocate_earned_leaves(date=X)` — how a missed run is caught up in
		production — was a silent no-op unless the caller also set frappe.flags.current_date."""
		allocation = self.assign("Monthly", annual_allocation=12)
		month_end = get_last_day(self.period_start)
		self.assertNotEqual(month_end, getdate(), "this test needs a month end that is not today")

		allocate_earned_leaves(month_end)

		self.assertEqual(self.total(allocation), 1)


class TestFranceCongesPayesProRata(HRMSTestSuite):
	"""Congés payés (jours ouvrés) accrued from employment contracts over a calendar-year period.

	The number of months that caps the accrual, and that the "no absence" fallback grants at each
	month end, was counted from the start of the allocation: an employee hired on 1 June was also
	credited for January to May.
	"""

	def setUp(self):
		super().setUp()
		setup_tests_for_france()
		self.leave_type = create_leave_type(
			leave_type_name="_Test FR CP ouvrés civil year",
			is_earned_leave=True,
			earned_leave_frequency="Congés payés sur jours ouvrés",
			max_leaves_allowed=25,
		).name

	def tearDown(self):
		frappe.flags.country = None
		frappe.flags.current_date = None
		super().tearDown()

	def make_contract(self, user, date_of_joining, relieving_date=None):
		employee = make_employee(user, company="_Test Company")
		frappe.db.set_value(
			"Employee",
			employee,
			{"date_of_joining": date_of_joining, "relieving_date": relieving_date},
		)
		for doctype in ("Leave Ledger Entry", "Leave Allocation", "Employment Contract"):
			frappe.db.delete(doctype, {"employee": employee})
		create_holiday_list_assignment(
			"Employee", employee, "_Test France Holiday List 2026 - Jours ouvrés", from_date="2026-01-01"
		)

		frappe.get_doc(
			{
				"doctype": "Employment Contract",
				"employee": employee,
				"company": "_Test Company",
				"date_of_joining": date_of_joining,
				"contract_type": "Temps plein",
				"designation": "Engineer",
				**{day: 7 for day in ("monday", "tuesday", "wednesday", "thursday", "friday")},
				"leave_types": [{"leave_type": self.leave_type}],
			}
		).insert()
		return employee

	def run_scheduler_2026(self, employee):
		"""Run the scheduler at every month end of 2026, return the accrued total at each one."""
		totals = {}
		for month in range(1, 13):
			date = get_last_day(getdate(f"2026-{month:02d}-01"))
			frappe.flags.current_date = date
			allocate_earned_leaves(date)
			totals[str(date)] = flt(
				frappe.db.get_value(
					"Leave Allocation",
					{"employee": employee, "leave_type": self.leave_type, "docstatus": 1},
					"total_leaves_allocated",
				)
			)

		ledger = frappe.get_all(
			"Leave Ledger Entry",
			filters={"employee": employee, "leave_type": self.leave_type, "docstatus": 1},
			pluck="leaves",
		)
		self.assertEqual(flt(sum(ledger), 2), totals["2026-12-31"], "ledger and allocation disagree")
		return totals

	def assert_new_hire(self):
		employee = self.make_contract("testfrcpnewhire@example.com", "2026-06-01")
		totals = self.run_scheduler_2026(employee)

		self.assertEqual(totals["2026-05-31"], 0, "leaves accrued before the joining date")
		self.assertEqual(totals["2026-06-30"], 2.08)
		self.assertEqual(totals["2026-11-30"], 12.48)
		# 7 x 2.08 = 14.56, rounded up at the end of the period
		self.assertEqual(totals["2026-12-31"], 15)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": 1, "calculate_attendances": 0}
	)
	def test_new_hire_accrues_from_joining_date(self):
		self.assert_new_hire()

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": 1, "calculate_attendances": 1}
	)
	def test_new_hire_accrues_from_joining_date_with_attendance(self):
		self.assert_new_hire()

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": 1, "calculate_attendances": 0}
	)
	def test_leaver_stops_accruing_at_relieving_date(self):
		employee = self.make_contract("testfrcpleaver@example.com", "2020-01-01", "2026-09-30")
		totals = self.run_scheduler_2026(employee)

		self.assertEqual(totals["2026-09-30"], 18.72)
		self.assertEqual(totals["2026-11-30"], 18.72)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": 1, "calculate_attendances": 0}
	)
	def test_full_year_employee_is_unchanged(self):
		employee = self.make_contract("testfrcpfullyear@example.com", "2020-01-01")
		totals = self.run_scheduler_2026(employee)

		self.assertEqual(totals["2026-01-31"], 2.08)
		self.assertEqual(totals["2026-06-30"], 12.48)
		self.assertEqual(totals["2026-12-31"], 25)
