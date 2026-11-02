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
