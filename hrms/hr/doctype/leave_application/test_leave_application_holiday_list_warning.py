# Copyright (c) 2026, Dokos SAS and Contributors
# License: See license.txt

import frappe
from frappe.utils import getdate

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.hr.doctype.holiday_list_assignment.test_holiday_list_assignment import (
	create_holiday_list_assignment,
)
from hrms.hr.doctype.leave_type.test_leave_type import create_leave_type
from hrms.tests.utils import HRMSTestSuite
from hrms.utils.holiday_list import get_dates_without_holiday_list

HOLIDAY_LIST = "_Test Holiday List 2026 Only"


class TestLeaveApplicationHolidayListWarning(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		self.make_holiday_list()
		self.employee = make_employee("test_leave_no_holiday_list@example.com", company="_Test Company")
		create_holiday_list_assignment("Employee", self.employee, HOLIDAY_LIST, from_date="2026-01-01")

	def test_period_within_the_holiday_list_is_covered(self):
		self.assertEqual(get_dates_without_holiday_list(self.employee, "2026-06-01", "2026-06-10"), [])

	def test_next_year_is_not_covered(self):
		self.assertEqual(
			get_dates_without_holiday_list(self.employee, "2026-12-28", "2027-01-05"),
			[(getdate("2027-01-01"), getdate("2027-01-05"))],
		)

	def test_employee_without_assignment_is_not_covered(self):
		employee = make_employee("test_leave_no_assignment@example.com", company="_Test Company 1")
		frappe.db.delete("Holiday List Assignment", {"assigned_to": ("in", [employee, "_Test Company 1"])})

		self.assertEqual(
			get_dates_without_holiday_list(employee, "2026-06-01", "2026-06-10"),
			[(getdate("2026-06-01"), getdate("2026-06-10"))],
		)

	def test_leave_application_warns_without_blocking(self):
		leave_type = self.make_leave_type("_Test Leave No Holiday List", include_holiday=0)
		frappe.local.message_log = []

		self.make_leave_application(leave_type, "2026-12-28", "2027-01-05").warn_dates_without_holiday_list()

		self.assertEqual(len(frappe.local.message_log), 1)
		self.assertIn("No holiday list covers", frappe.local.message_log[0]["message"])

	def test_no_warning_when_holidays_count_as_leave(self):
		leave_type = self.make_leave_type("_Test Leave Including Holidays", include_holiday=1)
		frappe.local.message_log = []

		self.make_leave_application(leave_type, "2026-12-28", "2027-01-05").warn_dates_without_holiday_list()

		self.assertEqual(frappe.local.message_log, [])

	def make_leave_type(self, name, include_holiday):
		# create_leave_type always includes holidays
		leave_type = create_leave_type(leave_type_name=name).name
		frappe.db.set_value("Leave Type", leave_type, "include_holiday", include_holiday)
		return leave_type

	def make_holiday_list(self):
		if frappe.db.exists("Holiday List", HOLIDAY_LIST):
			return
		holiday_list = frappe.new_doc("Holiday List")
		holiday_list.update(
			{"holiday_list_name": HOLIDAY_LIST, "from_date": "2026-01-01", "to_date": "2026-12-31"}
		)
		holiday_list.append("holidays", {"holiday_date": "2026-12-25", "description": "Christmas"})
		holiday_list.insert()

	def make_leave_application(self, leave_type, from_date, to_date):
		leave_application = frappe.new_doc("Leave Application")
		leave_application.update(
			{"employee": self.employee, "leave_type": leave_type, "from_date": from_date, "to_date": to_date}
		)
		return leave_application
