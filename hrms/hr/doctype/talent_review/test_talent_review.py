# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

import erpnext

from hrms.hr.doctype.talent_review.talent_review import get_nine_box_distribution
from hrms.tests.test_utils import create_company

PREFIX = "talent-review-test-"


def _company() -> str:
	if default := erpnext.get_default_company():
		return default
	if existing := frappe.get_all("Company", limit=1, pluck="name"):
		return existing[0]

	if not frappe.db.exists("UOM", "Unit"):
		frappe.get_doc({"doctype": "UOM", "uom_name": "Unit"}).insert(ignore_permissions=True)
	if not frappe.db.exists("Warehouse Type", "Transit"):
		frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(ignore_permissions=True)

	return create_company("Talent Review Test Company").name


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


class TestTalentReview(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.company = _company()
		frappe.db.commit()

	def _review(self, name: str, performance: str, potential: str, cycle: str | None = None):
		employee = _employee(f"{PREFIX}{name}", self.company)
		return frappe.get_doc(
			{
				"doctype": "Talent Review",
				"employee": employee,
				"review_date": "2026-01-15",
				"performance_rating": performance,
				"potential_rating": potential,
				"review_cycle": cycle,
			}
		).insert(ignore_permissions=True)

	def test_nine_box_cell_is_derived_from_the_two_ratings(self):
		self.assertEqual(self._review("star", "High", "High").nine_box_cell, "Star")
		self.assertEqual(self._review("core", "Medium", "Medium").nine_box_cell, "Core Player")
		self.assertEqual(self._review("under", "Low", "Low").nine_box_cell, "Underperformer")
		self.assertEqual(self._review("enigma", "Low", "High").nine_box_cell, "Enigma")
		self.assertEqual(self._review("trusted", "High", "Low").nine_box_cell, "Trusted Professional")

	def test_high_potential_requires_delivery_not_just_potential(self):
		"""High potential is derived, so an Enigma does not qualify until performance follows."""
		self.assertTrue(self._review("hipo-star", "High", "High").is_high_potential)
		self.assertTrue(self._review("hipo-mid", "Medium", "High").is_high_potential)
		# High potential but low performance — deliberately not a HiPo.
		self.assertFalse(self._review("hipo-enigma", "Low", "High").is_high_potential)
		self.assertFalse(self._review("hipo-core", "Medium", "Medium").is_high_potential)

	def test_position_is_recomputed_on_update(self):
		review = self._review("moving", "Low", "Low")
		self.assertFalse(review.is_high_potential)

		review.performance_rating = "High"
		review.potential_rating = "High"
		review.save(ignore_permissions=True)

		self.assertEqual(review.nine_box_cell, "Star")
		self.assertTrue(review.is_high_potential)

	def test_one_review_per_employee_per_cycle(self):
		cycle = frappe.get_doc(
			{
				"doctype": "Appraisal Cycle",
				"cycle_name": f"{PREFIX}cycle",
				"start_date": "2026-01-01",
				"end_date": "2026-12-31",
				"company": self.company,
			}
		).insert(ignore_permissions=True)

		self._review("duplicate", "High", "High", cycle=cycle.name)

		employee = frappe.db.get_value("Employee", {"first_name": f"{PREFIX}duplicate"})
		second = frappe.get_doc(
			{
				"doctype": "Talent Review",
				"employee": employee,
				"review_date": "2026-06-15",
				"performance_rating": "Low",
				"potential_rating": "Low",
				"review_cycle": cycle.name,
			}
		)
		self.assertRaises(frappe.ValidationError, second.insert)

	def test_reviews_without_a_cycle_are_not_deduplicated(self):
		"""Ad-hoc reviews outside a campaign may legitimately repeat over time."""
		self._review("adhoc", "Medium", "Medium")
		employee = frappe.db.get_value("Employee", {"first_name": f"{PREFIX}adhoc"})
		second = frappe.get_doc(
			{
				"doctype": "Talent Review",
				"employee": employee,
				"review_date": "2026-09-15",
				"performance_rating": "High",
				"potential_rating": "High",
			}
		)
		second.insert(ignore_permissions=True)
		self.assertEqual(second.nine_box_cell, "Star")

	def test_distribution_covers_every_cell(self):
		distribution = get_nine_box_distribution()
		self.assertEqual(len(distribution), 9)
		# Every cell is present even at zero, so the grid never renders with holes.
		self.assertIn("Star", distribution)
		self.assertIn("Underperformer", distribution)
		self.assertTrue(all(isinstance(count, int) for count in distribution.values()))
