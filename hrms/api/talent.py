# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe

from hrms.api.security_utils import _assert_hr_area


@frappe.whitelist()
def get_nine_box(review_cycle: str | None = None) -> dict:
	"""The nine-box grid: every cell, with the employees sitting in it.

	Cells are returned even when empty so the grid always renders 3x3 — an empty
	quadrant is itself a finding in a talent review.
	"""
	_assert_hr_area()

	from hrms.hr.doctype.talent_review.talent_review import NINE_BOX_CELLS

	filters = {"review_cycle": review_cycle} if review_cycle else {}
	reviews = frappe.get_all(
		"Talent Review",
		filters=filters,
		fields=[
			"name",
			"employee",
			"employee_name",
			"department",
			"performance_rating",
			"potential_rating",
			"nine_box_cell",
			"is_high_potential",
		],
		order_by="employee_name asc",
	)

	by_cell = {}
	for review in reviews:
		by_cell.setdefault(review.nine_box_cell, []).append(review)

	cells = [
		{
			"performance": performance,
			"potential": potential,
			"label": label,
			"employees": by_cell.get(label, []),
			"count": len(by_cell.get(label, [])),
		}
		for (performance, potential), label in NINE_BOX_CELLS.items()
	]

	return {
		"cells": cells,
		"total": len(reviews),
		"cycles": frappe.get_all("Appraisal Cycle", pluck="name", order_by="start_date desc"),
	}


@frappe.whitelist()
def get_talent_summary() -> dict:
	"""Number-card figures for the Talent area header.

	``exposed_key_positions`` is the figure worth acting on: key positions with no
	active plan naming an immediately-ready successor.
	"""
	_assert_hr_area()

	from hrms.hr.doctype.succession_plan.succession_plan import get_unprotected_key_positions

	return {
		"key_positions": frappe.db.count("Job Profile", {"is_key_position": 1, "is_active": 1}),
		"succession_plans": frappe.db.count("Succession Plan", {"status": "Active"}),
		"exposed_key_positions": len(get_unprotected_key_positions()),
		"high_potentials": frappe.db.count("Talent Review", {"is_high_potential": 1}),
	}
