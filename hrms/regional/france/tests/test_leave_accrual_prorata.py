# Copyright (c) 2026, Dokos SAS and Contributors
# License: See license.txt
"""Congés payés accrued from employment contracts for employees hired or leaving during the period."""

import frappe
from frappe.utils import flt, get_last_day, getdate

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.hr.doctype.holiday_list_assignment.test_holiday_list_assignment import (
	create_holiday_list_assignment,
)
from hrms.hr.doctype.leave_type.test_leave_type import create_leave_type
from hrms.regional.france.hr.utils import allocate_earned_leaves
from hrms.regional.france.tests.utils import setup_tests_for_france
from hrms.tests.utils import HRMSTestSuite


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
