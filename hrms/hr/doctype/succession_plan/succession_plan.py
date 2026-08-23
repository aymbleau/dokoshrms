# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class SuccessionPlan(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from hrms.hr.doctype.succession_candidate.succession_candidate import SuccessionCandidate

		candidates: DF.Table[SuccessionCandidate]
		department: DF.Link | None
		impact_of_loss: DF.Literal["Low", "Medium", "High"]
		incumbent: DF.Link | None
		incumbent_name: DF.Data | None
		job_profile: DF.Link
		naming_series: DF.Literal["HR-SUCC-.YYYY.-"]
		notes: DF.TextEditor | None
		review_date: DF.Date | None
		risk_of_loss: DF.Literal["Low", "Medium", "High"]
		status: DF.Literal["Draft", "Active", "Closed"]
	# end: auto-generated types

	def validate(self):
		self.validate_candidates()

	def validate_candidates(self):
		seen = set()
		for row in self.candidates:
			if row.employee == self.incumbent:
				frappe.throw(
					_("{0} already holds this position and cannot be their own successor.").format(
						frappe.bold(row.employee_name or row.employee)
					),
					title=_("Invalid Successor"),
				)
			if row.employee in seen:
				frappe.throw(
					_("{0} is listed more than once as a successor.").format(
						frappe.bold(row.employee_name or row.employee)
					),
					title=_("Duplicate Successor"),
				)
			seen.add(row.employee)

	@property
	def has_ready_successor(self) -> bool:
		"""A plan with no immediately-ready successor is the one HR needs to act on."""
		return any(row.readiness == "Ready Now" for row in self.candidates)


def get_unprotected_key_positions() -> list[str]:
	"""Key positions with no active succession plan holding a Ready Now candidate.

	This is the number that makes a succession dashboard worth looking at: not how
	many plans exist, but how many key positions are still exposed.
	"""
	key_positions = frappe.get_all(
		"Job Profile", filters={"is_key_position": 1, "is_active": 1}, pluck="name"
	)
	if not key_positions:
		return []

	plan = frappe.qb.DocType("Succession Plan")
	candidate = frappe.qb.DocType("Succession Candidate")

	protected = (
		frappe.qb.from_(plan)
		.join(candidate)
		.on(candidate.parent == plan.name)
		.select(plan.job_profile)
		.where(plan.status == "Active")
		.where(plan.job_profile.isin(key_positions))
		.where(candidate.readiness == "Ready Now")
		.distinct()
		.run(pluck=True)
	)

	return [position for position in key_positions if position not in set(protected)]
