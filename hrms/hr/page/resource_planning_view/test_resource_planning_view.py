from datetime import date
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from hrms.hr.page.resource_planning_view.resource_planning_view import get_resources_total


class TestResourcePlanningTotals(FrappeTestCase):
	def test_fullcalendar_exclusive_end_is_not_counted(self):
		assignments = [
			frappe._dict(
				{
					"docstatus": 1,
					"start": date(2026, 11, 29),
					"end": date(2026, 11, 29),
					"duration": 8,
					"resourceId": "EMP-1",
				}
			),
			frappe._dict(
				{
					"docstatus": 1,
					"start": date(2026, 11, 30),
					"end": date(2026, 11, 30),
					"duration": 8,
					"resourceId": "EMP-1",
				}
			),
		]

		with patch(
			"hrms.hr.page.resource_planning_view.resource_planning_view.get_assignments",
			return_value=assignments,
		) as get_assignments:
			total = get_resources_total("2026-11-23", "2026-11-30")

		get_assignments.assert_called_once_with(
			date(2026, 11, 23), date(2026, 11, 29), group_by=None
		)
		self.assertEqual(total, {"EMP-1": 8})

	def test_empty_period_has_no_assigned_hours(self):
		with patch(
			"hrms.hr.page.resource_planning_view.resource_planning_view.get_assignments",
			return_value=[],
		):
			total = get_resources_total("2026-11-23", "2026-11-30")

		self.assertEqual(total, {})
