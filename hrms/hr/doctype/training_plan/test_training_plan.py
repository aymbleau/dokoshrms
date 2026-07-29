# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Tests for the training need -> plan -> budget chain.

The arithmetic worth pinning is the remaining envelope: a line that has been
delivered is both committed and spent, so remaining must be measured against
whichever of the two is larger rather than their sum.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

import erpnext

from hrms.hr.doctype.training_request.training_request import create_from_skill_gap
from hrms.tests.test_utils import create_company

PREFIX = "training-plan-test-"


def _company() -> str:
	if default := erpnext.get_default_company():
		return default
	if existing := frappe.get_all("Company", limit=1, pluck="name"):
		return existing[0]

	if not frappe.db.exists("UOM", "Unit"):
		frappe.get_doc({"doctype": "UOM", "uom_name": "Unit"}).insert(ignore_permissions=True)
	if not frappe.db.exists("Warehouse Type", "Transit"):
		frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(ignore_permissions=True)

	return create_company("Training Plan Test Company").name


def _employee(first_name: str, company: str) -> str:
	existing = frappe.db.get_value("Employee", {"first_name": first_name})
	if existing:
		return existing

	if not frappe.db.exists("Gender", "Other"):
		frappe.get_doc({"doctype": "Gender", "gender": "Other"}).insert(ignore_permissions=True)

	return (
		frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": first_name,
				"company": company,
				"status": "Active",
				"gender": "Other",
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2015-01-01",
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


class TestTrainingPlan(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.company = _company()
		cls.employee = _employee(f"{PREFIX}learner", cls.company)
		frappe.db.commit()

	def _plan(self, name: str, budget: float, items: list[dict]):
		return frappe.get_doc(
			{
				"doctype": "Training Plan",
				"plan_name": f"{PREFIX}{name}",
				"company": self.company,
				"from_date": "2026-01-01",
				"to_date": "2026-12-31",
				"status": "Active",
				"total_budget": budget,
				"items": items,
			}
		).insert(ignore_permissions=True)

	def _request(self, name: str, **overrides):
		values = {
			"doctype": "Training Request",
			"employee": self.employee,
			"company": self.company,
			"source": "Manager",
			"training_need": f"{PREFIX}{name}",
		}
		values.update(overrides)
		return frappe.get_doc(values).insert(ignore_permissions=True)

	# -- budget arithmetic -------------------------------------------------

	def test_committed_and_spent_roll_up_from_lines(self):
		plan = self._plan(
			"rollup",
			10000,
			[
				{"estimated_cost": 2000, "actual_cost": 0},
				{"estimated_cost": 3000, "actual_cost": 0},
			],
		)
		self.assertEqual(plan.committed_amount, 5000)
		self.assertEqual(plan.spent_amount, 0)
		self.assertEqual(plan.remaining_budget, 5000)

	def test_delivered_line_is_not_double_counted(self):
		"""A line both committed and spent must consume its budget once, not twice."""
		plan = self._plan("delivered", 10000, [{"estimated_cost": 3000, "actual_cost": 3000}])
		self.assertEqual(plan.committed_amount, 3000)
		self.assertEqual(plan.spent_amount, 3000)
		# Naively summing the two would leave 4000.
		self.assertEqual(plan.remaining_budget, 7000)

	def test_overspend_drives_the_remaining_envelope(self):
		"""When actual exceeds estimate, the larger figure is what is really gone."""
		plan = self._plan("overspend", 10000, [{"estimated_cost": 2000, "actual_cost": 3500}])
		self.assertEqual(plan.remaining_budget, 6500)

	def test_cancelled_lines_consume_nothing(self):
		plan = self._plan(
			"cancelled",
			10000,
			[
				{"estimated_cost": 2000, "actual_cost": 2000, "status": "Cancelled"},
				{"estimated_cost": 1000, "actual_cost": 0},
			],
		)
		self.assertEqual(plan.committed_amount, 1000)
		self.assertEqual(plan.spent_amount, 0)
		self.assertEqual(plan.remaining_budget, 9000)

	def test_utilisation_percentage(self):
		plan = self._plan("utilisation", 8000, [{"estimated_cost": 2000, "actual_cost": 0}])
		self.assertEqual(plan.budget_utilisation, 25)

	def test_utilisation_with_no_budget_does_not_divide_by_zero(self):
		plan = self._plan("nobudget", 0, [{"estimated_cost": 500, "actual_cost": 0}])
		self.assertEqual(plan.budget_utilisation, 0)
		self.assertEqual(plan.remaining_budget, -500)

	def test_period_must_be_ordered(self):
		plan = frappe.get_doc(
			{
				"doctype": "Training Plan",
				"plan_name": f"{PREFIX}backwards",
				"company": self.company,
				"from_date": "2026-12-31",
				"to_date": "2026-01-01",
				"total_budget": 100,
			}
		)
		self.assertRaises(frappe.ValidationError, plan.insert)

	# -- plan <-> request wiring -------------------------------------------

	def test_taking_a_request_into_a_plan_stamps_and_advances_it(self):
		request = self._request("approved")
		request.db_set("status", "Approved")

		plan = self._plan("linking", 5000, [{"training_request": request.name, "estimated_cost": 900}])

		request.reload()
		self.assertEqual(request.training_plan, plan.name)
		self.assertEqual(request.status, "Planned")

	def test_open_request_is_not_advanced_by_being_planned(self):
		"""Only an approved need moves to Planned; an unreviewed one stays Open."""
		request = self._request("still-open")
		plan = self._plan("linking-open", 5000, [{"training_request": request.name, "estimated_cost": 100}])

		request.reload()
		self.assertEqual(request.training_plan, plan.name)
		self.assertEqual(request.status, "Open")

	# -- training request validations --------------------------------------

	def test_request_needs_a_programme_or_a_description(self):
		request = frappe.get_doc(
			{
				"doctype": "Training Request",
				"employee": self.employee,
				"company": self.company,
				"source": "Manager",
			}
		)
		self.assertRaises(frappe.ValidationError, request.insert)

	def test_skill_gap_request_must_name_the_skill(self):
		request = frappe.get_doc(
			{
				"doctype": "Training Request",
				"employee": self.employee,
				"company": self.company,
				"source": "Skill Gap",
				"training_need": "something",
			}
		)
		self.assertRaises(frappe.ValidationError, request.insert)

	def test_create_from_skill_gap_is_idempotent(self):
		"""Raising the same gap twice must not spawn a second open request."""
		if not frappe.db.exists("Skill", f"{PREFIX}Kubernetes"):
			frappe.get_doc({"doctype": "Skill", "skill_name": f"{PREFIX}Kubernetes"}).insert(
				ignore_permissions=True
			)

		first = create_from_skill_gap(self.employee, f"{PREFIX}Kubernetes", required_level=0.8)
		second = create_from_skill_gap(self.employee, f"{PREFIX}Kubernetes", required_level=0.8)
		self.assertEqual(first, second)

		request = frappe.get_doc("Training Request", first)
		self.assertEqual(request.source, "Skill Gap")
		self.assertEqual(request.linked_skill, f"{PREFIX}Kubernetes")
		# The target level is spelled out using the named scale, not a raw fraction.
		self.assertIn("4 — Advanced", request.training_need)
