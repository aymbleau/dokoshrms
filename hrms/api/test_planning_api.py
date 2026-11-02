from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import dokosrh, planning


class TestPlanningRoutes(TestCase):
	def test_legacy_route_preserves_contract_and_arguments(self):
		old, new = dokosrh.get_employee_planning, planning.get_employee_planning
		self.assertEqual(signature(old), signature(new))
		self.assertIn(old, frappe.whitelisted)
		self.assertIn(new, frappe.whitelisted)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
		with patch.object(planning, "get_employee_planning", return_value={"leaves": [], "shifts": []}) as endpoint:
			self.assertEqual(old("2026-01-01", "2026-01-31"), {"leaves": [], "shifts": []})
			endpoint.assert_called_once_with("2026-01-01", "2026-01-31")

	def test_planning_filters_session_employee_records_to_overlapping_dates(self):
		leaves = [frappe._dict(from_date="2025-12-31", to_date="2026-01-01"), frappe._dict(from_date="2026-02-01", to_date="2026-02-02")]
		shifts = [frappe._dict(start_date="2026-01-31", end_date=None), frappe._dict(start_date="2025-12-01", end_date="2025-12-31")]
		with (
			patch.object(planning, "_require_employee", return_value="EMP-1"),
			patch.object(planning, "get_leave_applications", return_value=leaves) as get_leaves,
			patch.object(planning, "get_shifts", return_value=shifts),
		):
			result = planning.get_employee_planning("2026-01-01", "2026-01-31")
		get_leaves.assert_called_once_with("EMP-1", limit=200)
		self.assertEqual(result, {"leaves": leaves[:1], "shifts": shifts[:1]})
