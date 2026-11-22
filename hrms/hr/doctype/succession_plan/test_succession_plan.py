# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

import erpnext

from hrms.hr.doctype.succession_plan.succession_plan import get_unprotected_key_positions
from hrms.tests.test_utils import create_company

PREFIX = "succession-test-"


def _company() -> str:
	if default := erpnext.get_default_company():
		return default
	if existing := frappe.get_all("Company", limit=1, pluck="name"):
		return existing[0]

	if not frappe.db.exists("UOM", "Unit"):
		frappe.get_doc({"doctype": "UOM", "uom_name": "Unit"}).insert(ignore_permissions=True)
	if not frappe.db.exists("Warehouse Type", "Transit"):
		frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(ignore_permissions=True)

	return create_company("Succession Test Company").name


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


def _job_profile(title: str, is_key: int = 1) -> str:
	if frappe.db.exists("Job Profile", title):
		return title
	return (
		frappe.get_doc(
			{"doctype": "Job Profile", "job_title": title, "is_key_position": is_key, "is_active": 1}
		)
		.insert(ignore_permissions=True)
		.name
	)


class TestSuccessionPlan(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.company = _company()
		cls.incumbent = _employee(f"{PREFIX}incumbent", cls.company)
		cls.successor = _employee(f"{PREFIX}successor", cls.company)
		frappe.db.commit()

	def test_incumbent_cannot_succeed_themselves(self):
		plan = frappe.get_doc(
			{
				"doctype": "Succession Plan",
				"job_profile": _job_profile(f"{PREFIX}self-succession"),
				"incumbent": self.incumbent,
				"candidates": [{"employee": self.incumbent, "readiness": "Ready Now"}],
			}
		)
		self.assertRaises(frappe.ValidationError, plan.insert)

	def test_duplicate_successor_is_rejected(self):
		plan = frappe.get_doc(
			{
				"doctype": "Succession Plan",
				"job_profile": _job_profile(f"{PREFIX}duplicate-successor"),
				"incumbent": self.incumbent,
				"candidates": [
					{"employee": self.successor, "readiness": "Ready Now"},
					{"employee": self.successor, "readiness": "1-2 Years"},
				],
			}
		)
		self.assertRaises(frappe.ValidationError, plan.insert)

	def test_has_ready_successor(self):
		profile = _job_profile(f"{PREFIX}ready")
		plan = frappe.get_doc(
			{
				"doctype": "Succession Plan",
				"job_profile": profile,
				"incumbent": self.incumbent,
				"status": "Active",
				"candidates": [{"employee": self.successor, "readiness": "Ready Now"}],
			}
		).insert(ignore_permissions=True)

		self.assertTrue(plan.has_ready_successor)
		self.assertNotIn(profile, get_unprotected_key_positions())

	def test_key_position_with_only_future_successors_stays_exposed(self):
		"""A successor who needs three years does not protect the position today."""
		profile = _job_profile(f"{PREFIX}exposed")
		plan = frappe.get_doc(
			{
				"doctype": "Succession Plan",
				"job_profile": profile,
				"incumbent": self.incumbent,
				"status": "Active",
				"candidates": [{"employee": self.successor, "readiness": "3+ Years"}],
			}
		).insert(ignore_permissions=True)

		self.assertFalse(plan.has_ready_successor)
		self.assertIn(profile, get_unprotected_key_positions())

	def test_key_position_without_any_plan_is_exposed(self):
		profile = _job_profile(f"{PREFIX}unplanned")
		self.assertIn(profile, get_unprotected_key_positions())

	def test_non_key_position_is_never_reported_as_exposed(self):
		profile = _job_profile(f"{PREFIX}not-key", is_key=0)
		self.assertNotIn(profile, get_unprotected_key_positions())

	def test_draft_plan_does_not_protect_a_position(self):
		profile = _job_profile(f"{PREFIX}draft-only")
		frappe.get_doc(
			{
				"doctype": "Succession Plan",
				"job_profile": profile,
				"incumbent": self.incumbent,
				"status": "Draft",
				"candidates": [{"employee": self.successor, "readiness": "Ready Now"}],
			}
		).insert(ignore_permissions=True)

		self.assertIn(profile, get_unprotected_key_positions())
