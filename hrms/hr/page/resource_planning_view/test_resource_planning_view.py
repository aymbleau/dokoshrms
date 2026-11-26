from datetime import date
from unittest.mock import Mock, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from hrms.hr.page.resource_planning_view.resource_planning_view import (
	ResourceQuery,
	get_assignments,
	get_resources_total,
)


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

	def test_multi_day_assignment_counts_both_inclusive_dates(self):
		assignment = frappe._dict(
			{
				"docstatus": 1,
				"start": date(2026, 11, 23),
				"end": date(2026, 11, 27),
				"duration": 8,
				"resourceId": "EMP-1",
			}
		)
		with patch(
			"hrms.hr.page.resource_planning_view.resource_planning_view.get_assignments",
			return_value=[assignment],
		):
			total = get_resources_total("2026-11-23", "2026-11-30")

		self.assertEqual(total, {"EMP-1": 40})

	def test_resource_rows_include_period_hours_before_render(self):
		query = ResourceQuery(
			company="_Test Company",
			start="2026-11-23",
			end="2026-11-30",
			resources_view="Employee",
		)
		with (
			patch.object(query, "get_employees"),
			patch.object(query, "get_working_time"),
			patch.object(
				query,
				"get_individual_resources",
				side_effect=lambda: query.resources.append(
					{"id": "EMP-1", "working_time": 35, "total": None}
				),
			),
			patch(
				"hrms.hr.page.resource_planning_view.resource_planning_view.get_resources_total",
				return_value={"EMP-1": 32},
			),
		):
			resources = query.get_resources()

		self.assertEqual(resources[0]["total"], 32)


class TestResourceAssignmentQuery(FrappeTestCase):
	def test_date_filters_include_assignments_overlapping_the_visible_period(self):
		meta = Mock()
		meta.has_field.return_value = False
		with (
			patch("hrms.hr.page.resource_planning_view.resource_planning_view.frappe.get_meta", return_value=meta),
			patch(
				"hrms.hr.page.resource_planning_view.resource_planning_view.frappe.get_list",
				return_value=[],
			) as get_list,
		):
			get_assignments("2026-11-23", "2026-11-29", return_records=True)

		self.assertEqual(
			get_list.call_args.kwargs["filters"],
			{"start_date": ("<=", date(2026, 11, 29)), "end_date": (">=", date(2026, 11, 23))},
		)
		self.assertEqual(get_list.call_args.kwargs["limit_page_length"], 0)
