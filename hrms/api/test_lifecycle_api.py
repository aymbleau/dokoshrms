from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import lifecycle


class TestOnboardingDashboard(TestCase):
	def test_batches_tasks_and_counts_each_existing_task_once_per_onboarding(self):
		onboardings = [frappe._dict(name="A", boarding_status="Pending"), frappe._dict(name="B", boarding_status="Completed"), frappe._dict(name="C", boarding_status="In Process")]
		activities = [frappe._dict(parent="A", task="T1"), frappe._dict(parent="A", task="T1"), frappe._dict(parent="A", task="T2"), frappe._dict(parent="B", task="T1"), frappe._dict(parent="B", task="MISSING")]
		tasks = [frappe._dict(name="T1", status="Completed"), frappe._dict(name="T2", status="Open")]
		with patch.object(lifecycle, "_assert_hr_area"), patch.object(lifecycle.frappe, "get_all", side_effect=[onboardings, activities, tasks]) as query:
			result = lifecycle.get_onboarding_dashboard()
		self.assertEqual(query.call_count, 3)
		self.assertEqual([(row.total_tasks, row.completed_tasks) for row in result["onboardings"]], [(2, 1), (1, 1), (0, 0)])
		self.assertEqual((result["new_joiners"], result["pending"], result["completed"], result["tasks_pending"]), (3, 2, 1, 1))

	def test_empty_dashboard_does_not_query_activities_or_tasks(self):
		with patch.object(lifecycle, "_assert_hr_area"), patch.object(lifecycle.frappe, "get_all", return_value=[]) as query:
			result = lifecycle.get_onboarding_dashboard()
		self.assertEqual(query.call_count, 1)
		self.assertEqual(result["onboardings"], [])
		self.assertEqual(result["tasks_pending"], 0)
