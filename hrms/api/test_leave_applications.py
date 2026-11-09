# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Regression coverage for holiday inclusion in leave calendar responses."""

from unittest.mock import Mock, patch

from hrms.api import get_leave_applications
from hrms.tests.utils import HRMSTestSuite


class TestLeaveApplicationHolidays(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		self.employee = "test-employee"
		patches = [
			patch.multiple(
				"hrms.api",
				_session_employee=Mock(return_value=self.employee),
				get_filters=Mock(return_value={}),
				get_workflow_state_field=Mock(return_value=None),
			),
			patch("hrms.api.frappe.get_list", return_value=[]),
			patch("hrms.api.frappe.get_all", return_value=[]),
		]
		mocks = []
		for patcher in patches:
			self.addCleanup(patcher.stop)
			mocks.append(patcher.start())
		self.get_list = mocks[1]
		self.get_all = mocks[2]

	def test_holiday_inclusion_is_returned_for_each_leave_type(self):
		"""Both pending and approved requests expose their type's holiday setting."""
		self.get_list.return_value = [
			{"employee": self.employee, "leave_type": leave_type, "status": status}
			for leave_type in ("Excludes holidays", "Includes holidays")
			for status in ("Open", "Approved")
		]
		self.get_all.return_value = [("Excludes holidays", 0), ("Includes holidays", 1)]

		applications = get_leave_applications()

		self.assertEqual(len(applications), 4)
		for application in applications:
			self.assertIs(application["include_holiday"], application["leave_type"] == "Includes holidays")
		self.get_all.assert_called_once()
		query = self.get_all.call_args.kwargs
		self.assertEqual(set(query["filters"]["name"][1]), {"Excludes holidays", "Includes holidays"})
		self.assertEqual(query["fields"], ["name", "include_holiday"])
		self.assertTrue(query["as_list"])

	def test_empty_applications_skip_leave_type_lookup(self):
		self.assertEqual(get_leave_applications(), [])
		self.get_all.assert_not_called()

	def test_missing_leave_type_defaults_to_excluding_holidays(self):
		self.get_list.return_value = [{"employee": self.employee, "leave_type": "Missing type"}]

		applications = get_leave_applications()

		self.assertIs(applications[0]["include_holiday"], False)
