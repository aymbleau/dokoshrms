# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import cint

from hrms.api.security_utils import _assert_hr_area


@frappe.whitelist()
def get_skill_gap(
	department: str | None = None,
	designation: str | None = None,
	job_profile: str | None = None,
	employee: str | None = None,
	essential_only: int | None = 0,
	limit: int | None = 200,
) -> dict:
	"""Skill gap rows for the Skills area, straight from the report.

	Delegating to the report keeps one implementation of the comparison. The result
	is capped because the area renders a table, not a paginated list — ``truncated``
	tells the UI to say so rather than silently showing a partial picture.
	"""
	_assert_hr_area()

	from hrms.hr.report.skill_gap_analysis.skill_gap_analysis import execute as skill_gap

	_columns, rows, _msg, _chart, summary = skill_gap(
		frappe._dict(
			department=department,
			designation=designation,
			job_profile=job_profile,
			employee=employee,
			essential_only=cint(essential_only),
			only_gaps=1,
		)
	)

	limit = cint(limit) or 200
	return {
		"rows": rows[:limit],
		"total": len(rows),
		"truncated": len(rows) > limit,
		"summary": summary,
	}


@frappe.whitelist()
def get_skills_summary() -> dict:
	"""Number-card figures for the Skills area header.

	``employees_with_gaps`` runs the same comparison as the Skill Gap Analysis report
	rather than a second implementation of it, so the card and the report can never
	disagree.
	"""
	_assert_hr_area()

	from hrms.hr.report.skill_gap_analysis.skill_gap_analysis import execute as skill_gap

	_columns, gaps, *_rest = skill_gap(frappe._dict(only_gaps=1))

	return {
		"skills": frappe.db.count("Skill"),
		"job_profiles": frappe.db.count("Job Profile", {"is_active": 1}),
		"employees_with_gaps": len({row["employee"] for row in gaps}),
		"essential_gaps": sum(1 for row in gaps if row["is_essential"]),
	}
