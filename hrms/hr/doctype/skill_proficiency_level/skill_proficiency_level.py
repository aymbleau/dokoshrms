# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

# Number of stars on the Rating controls that carry a proficiency (Employee Skill,
# Job Profile Skill). Frappe stores a Rating as a fraction of this maximum, so a
# 3-out-of-5 proficiency is persisted as 0.6. Keep this in sync with the `options`
# of those Rating fields — it is the bridge between the stored value and the
# named levels held by this DocType.
RATING_SCALE_MAX = 5


def rating_to_level(rating: float | None) -> int:
	"""Convert a stored Rating fraction (0..1) to a level rank (0..RATING_SCALE_MAX).

	Returns 0 when no proficiency has been recorded, which reads as "not declared"
	rather than "lowest level" — the distinction matters for skill gap analysis.
	"""
	if not rating:
		return 0
	return round(float(rating) * RATING_SCALE_MAX)


def level_to_rating(level: int | None) -> float:
	"""Convert a level rank back to the Rating fraction Frappe persists."""
	if not level:
		return 0.0
	return float(level) / RATING_SCALE_MAX


def get_level_names() -> dict[int, str]:
	"""Map each configured level rank to its name, e.g. ``{1: "Notion", 2: "Application"}``.

	Cached because the skill gap report resolves a label for every row.
	"""

	def _fetch():
		rows = frappe.get_all(
			"Skill Proficiency Level",
			fields=["level", "level_name"],
			order_by="level asc",
		)
		return {row.level: row.level_name for row in rows}

	return frappe.cache().get_value("skill_proficiency_levels", _fetch)


def format_level(rating: float | None) -> str:
	"""Render a stored Rating as ``"3 — Maîtrise"``, falling back to the bare rank."""
	level = rating_to_level(rating)
	if not level:
		return ""
	name = get_level_names().get(level)
	return f"{level} — {name}" if name else str(level)


class SkillProficiencyLevel(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		description: DF.SmallText | None
		level: DF.Int
		level_name: DF.Data
	# end: auto-generated types

	def validate(self):
		if not 1 <= self.level <= RATING_SCALE_MAX:
			frappe.throw(
				_("Level must be between {0} and {1}.").format(1, RATING_SCALE_MAX),
				title=_("Invalid Level"),
			)

	def on_update(self):
		frappe.cache().delete_value("skill_proficiency_levels")

	def on_trash(self):
		frappe.cache().delete_value("skill_proficiency_levels")
