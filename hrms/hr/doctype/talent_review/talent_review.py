# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.query_builder.functions import Count

# The standard nine-box vocabulary, keyed by (performance, potential). Naming the
# cells is what turns two ratings into something a talent review meeting can
# actually discuss.
NINE_BOX_CELLS = {
	("High", "High"): "Star",
	("Medium", "High"): "High Potential",
	("Low", "High"): "Enigma",
	("High", "Medium"): "High Performer",
	("Medium", "Medium"): "Core Player",
	("Low", "Medium"): "Inconsistent Player",
	("High", "Low"): "Trusted Professional",
	("Medium", "Low"): "Effective",
	("Low", "Low"): "Underperformer",
}

# High potential is derived, never declared: it takes real potential *and* enough
# delivery to back it up. An "Enigma" (high potential, low performance) does not
# qualify until performance follows.
HIGH_POTENTIAL_CELLS = {"Star", "High Potential"}


class TalentReview(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		department: DF.Link | None
		designation: DF.Link | None
		development_actions: DF.TextEditor | None
		employee: DF.Link
		employee_name: DF.Data | None
		is_high_potential: DF.Check
		naming_series: DF.Literal["HR-TREV-.YYYY.-"]
		nine_box_cell: DF.Data | None
		performance_rating: DF.Literal["Low", "Medium", "High"]
		potential_rating: DF.Literal["Low", "Medium", "High"]
		review_cycle: DF.Link | None
		review_date: DF.Date
	# end: auto-generated types

	def validate(self):
		self.set_nine_box_position()
		self.validate_duplicate_review()

	def set_nine_box_position(self):
		self.nine_box_cell = NINE_BOX_CELLS.get((self.performance_rating, self.potential_rating), "")
		self.is_high_potential = 1 if self.nine_box_cell in HIGH_POTENTIAL_CELLS else 0

	def validate_duplicate_review(self):
		"""One position per employee per cycle, otherwise the grid double-counts."""
		if not self.review_cycle:
			return

		existing = frappe.db.exists(
			"Talent Review",
			{
				"employee": self.employee,
				"review_cycle": self.review_cycle,
				"name": ("!=", self.name),
			},
		)
		if existing:
			frappe.throw(
				_("{0} has already been reviewed in cycle {1} ({2}).").format(
					frappe.bold(self.employee_name or self.employee),
					frappe.bold(self.review_cycle),
					frappe.utils.get_link_to_form("Talent Review", existing),
				),
				title=_("Duplicate Review"),
			)


def get_nine_box_distribution(review_cycle: str | None = None) -> dict[str, int]:
	"""Count reviews per nine-box cell, for the grid view and the area summary."""
	review = frappe.qb.DocType("Talent Review")
	query = (
		frappe.qb.from_(review)
		.select(review.nine_box_cell, Count(review.name).as_("count"))
		.groupby(review.nine_box_cell)
	)
	if review_cycle:
		query = query.where(review.review_cycle == review_cycle)

	distribution = {cell: 0 for cell in NINE_BOX_CELLS.values()}
	for cell, count in query.run():
		if cell in distribution:
			distribution[cell] = count
	return distribution
