# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class JobProfile(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from hrms.hr.doctype.job_profile_skill.job_profile_skill import JobProfileSkill

		department: DF.Link | None
		designation: DF.Link | None
		employee_grade: DF.Link | None
		is_active: DF.Check
		is_key_position: DF.Check
		job_family: DF.Data | None
		job_title: DF.Data
		mission: DF.TextEditor | None
		required_skills: DF.Table[JobProfileSkill]
	# end: auto-generated types

	def validate(self):
		self.validate_duplicate_skills()

	def validate_duplicate_skills(self):
		"""A skill listed twice would be counted twice by the skill gap analysis."""
		seen = set()
		for row in self.required_skills:
			if row.skill in seen:
				frappe.throw(
					_("Skill {0} is listed more than once in Required Skills.").format(
						frappe.bold(row.skill)
					),
					title=_("Duplicate Skill"),
				)
			seen.add(row.skill)


def get_job_profile_for_employee(employee: str) -> str | None:
	"""Resolve the job profile an employee is measured against.

	Falls back to a profile matching the employee's designation when none is set
	explicitly, so skill gap analysis still works before every record is tagged.
	"""
	job_profile, designation = frappe.db.get_value("Employee", employee, ["job_profile", "designation"]) or (
		None,
		None,
	)

	if job_profile:
		return job_profile

	if designation:
		return frappe.db.get_value("Job Profile", {"designation": designation, "is_active": 1}, "name")

	return None
