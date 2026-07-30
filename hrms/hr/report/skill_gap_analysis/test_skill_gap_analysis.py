# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Tests for the Skill Gap Analysis report.

The report only makes sense if both sides of the comparison stay on the same
rating scale, so these tests pin the arithmetic: a required level of 4 against a
declared level of 2 is a gap of 2, and an undeclared skill is a gap of the full
requirement rather than a silent zero.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

import erpnext

from hrms.hr.doctype.skill_proficiency_level.skill_proficiency_level import (
	level_to_rating,
	rating_to_level,
)
from hrms.hr.report.skill_gap_analysis.skill_gap_analysis import execute
from hrms.tests.test_utils import create_company

PREFIX = "skill-gap-test-"


def _company() -> str:
	"""A company for the test employees, created if the site has none.

	CI runs with --lightmode, which skips before_tests, so no setup wizard has run
	and the site may have no Company, UOM or Warehouse Type at all.
	"""
	if default := erpnext.get_default_company():
		return default

	if existing := frappe.get_all("Company", limit=1, pluck="name"):
		return existing[0]

	if not frappe.db.exists("UOM", "Unit"):
		frappe.get_doc({"doctype": "UOM", "uom_name": "Unit"}).insert(ignore_permissions=True)
	if not frappe.db.exists("Warehouse Type", "Transit"):
		frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(ignore_permissions=True)

	return create_company("Skill Gap Test Company").name


def _designation(name: str) -> str:
	if not frappe.db.exists("Designation", name):
		frappe.get_doc({"doctype": "Designation", "designation_name": name}).insert(ignore_permissions=True)
	return name


def _skill(name: str) -> str:
	if not frappe.db.exists("Skill", name):
		frappe.get_doc({"doctype": "Skill", "skill_name": name}).insert(ignore_permissions=True)
	return name


def _employee(first_name: str, company: str, designation: str | None = None) -> str:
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
				"designation": designation,
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


class TestSkillGapAnalysis(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")

		company = _company()
		cls.designation = _designation(f"{PREFIX}designation")

		cls.python = _skill(f"{PREFIX}Python")
		cls.sql = _skill(f"{PREFIX}SQL")
		cls.leadership = _skill(f"{PREFIX}Leadership")

		# setUpClass commits, so a run that failed part way through leaves these behind:
		# everything here is get-or-create rather than a bare insert.
		#
		# The job asks for Python 4 (essential), SQL 3 (essential) and Leadership 2.
		profile_name = f"{PREFIX}Backend Engineer"
		if frappe.db.exists("Job Profile", profile_name):
			cls.job_profile = frappe.get_doc("Job Profile", profile_name)
		else:
			cls.job_profile = frappe.get_doc(
				{
					"doctype": "Job Profile",
					"job_title": profile_name,
					"designation": cls.designation,
					"job_family": "Engineering",
					"is_key_position": 1,
					"required_skills": [
						{
							"skill": cls.python,
							"required_proficiency": level_to_rating(4),
							"is_essential": 1,
						},
						{"skill": cls.sql, "required_proficiency": level_to_rating(3), "is_essential": 1},
						{
							"skill": cls.leadership,
							"required_proficiency": level_to_rating(2),
							"is_essential": 0,
						},
					],
				}
			).insert(ignore_permissions=True)

		# Declares Python 2 (gap 2), SQL 3 (no gap), never mentions Leadership (gap 2).
		cls.employee = _employee(f"{PREFIX}gapped", company, cls.designation)
		frappe.get_doc("Employee", cls.employee).db_set("job_profile", cls.job_profile.name)

		if not frappe.db.exists("Employee Skill Map", {"employee": cls.employee}):
			frappe.get_doc(
				{
					"doctype": "Employee Skill Map",
					"employee": cls.employee,
					"employee_skills": [
						{"skill": cls.python, "proficiency": level_to_rating(2)},
						{"skill": cls.sql, "proficiency": level_to_rating(3)},
					],
				}
			).insert(ignore_permissions=True)

		frappe.db.commit()

	def _rows(self, **filters) -> dict[str, dict]:
		filters.setdefault("employee", self.employee)
		_columns, data, *_rest = execute(frappe._dict(filters))
		return {row["skill"]: row for row in data}

	def test_rating_scale_round_trips(self):
		for level in range(1, 6):
			self.assertEqual(rating_to_level(level_to_rating(level)), level)

	def test_undeclared_proficiency_is_not_level_zero(self):
		"""No declaration must read as "not declared", not as the bottom of the scale."""
		self.assertEqual(rating_to_level(None), 0)
		self.assertEqual(rating_to_level(0), 0)

	def test_gap_is_required_minus_declared(self):
		rows = self._rows(only_gaps=1)
		self.assertEqual(rows[self.python]["gap"], 2)
		self.assertEqual(rows[self.python]["required_level_label"], "4 — Advanced")
		self.assertEqual(rows[self.python]["current_level_label"], "2 — Working Knowledge")

	def test_met_requirement_is_excluded_when_only_gaps(self):
		self.assertNotIn(self.sql, self._rows(only_gaps=1))
		self.assertIn(self.sql, self._rows(only_gaps=0))

	def test_met_requirement_has_no_gap(self):
		self.assertEqual(self._rows(only_gaps=0)[self.sql]["gap"], 0)

	def test_undeclared_skill_counts_as_full_gap(self):
		row = self._rows(only_gaps=1)[self.leadership]
		self.assertEqual(row["gap"], 2)
		self.assertEqual(row["current_level_label"], "Not declared")

	def test_essential_only_filter(self):
		rows = self._rows(only_gaps=1, essential_only=1)
		self.assertIn(self.python, rows)
		# Leadership is a real gap but not essential, so the filter drops it.
		self.assertNotIn(self.leadership, rows)

	def test_report_summary_counts_essential_gaps(self):
		_columns, data, _msg, _chart, summary = execute(frappe._dict(employee=self.employee, only_gaps=1))
		by_label = {entry["label"]: entry["value"] for entry in summary}
		self.assertEqual(by_label["Skill gaps"], len(data))
		self.assertEqual(by_label["Employees concerned"], 1)
		self.assertEqual(by_label["On essential skills"], 1)

	def test_job_profile_resolved_by_designation_when_unset(self):
		"""An employee with no explicit job profile still falls back to their designation."""
		company = _company()
		employee = _employee(f"{PREFIX}untagged", company, self.designation)
		self.assertFalse(frappe.db.get_value("Employee", employee, "job_profile"))

		_columns, data, *_rest = execute(frappe._dict(employee=employee, only_gaps=1))
		# Nothing declared at all, so every required skill is a gap.
		self.assertEqual(len(data), 3)
		self.assertTrue(all(row["current_level_label"] == "Not declared" for row in data))

	def test_duplicate_required_skill_is_rejected(self):
		profile = frappe.get_doc(
			{
				"doctype": "Job Profile",
				"job_title": f"{PREFIX}duplicate",
				"required_skills": [
					{"skill": self.python, "required_proficiency": level_to_rating(3)},
					{"skill": self.python, "required_proficiency": level_to_rating(4)},
				],
			}
		)
		self.assertRaises(frappe.ValidationError, profile.insert)
