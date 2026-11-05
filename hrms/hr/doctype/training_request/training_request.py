# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from hrms.hr.doctype.skill_proficiency_level.skill_proficiency_level import format_level


class TrainingRequest(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		company: DF.Link
		currency: DF.Link | None
		department: DF.Link | None
		employee: DF.Link
		employee_name: DF.Data | None
		estimated_cost: DF.Currency
		justification: DF.SmallText | None
		linked_skill: DF.Link | None
		naming_series: DF.Literal["HR-TRQ-.YYYY.-"]
		priority: DF.Literal["Low", "Medium", "High"]
		request_date: DF.Date
		requested_by: DF.Link | None
		source: DF.Literal["Employee", "Manager", "Appraisal", "Skill Gap"]
		status: DF.Literal["Open", "Approved", "Rejected", "Planned", "Completed"]
		training_need: DF.SmallText | None
		training_event: DF.Link | None
		training_plan: DF.Link | None
		training_program: DF.Link | None
	# end: auto-generated types

	def before_insert(self):
		if not self.requested_by:
			self.requested_by = frappe.session.user

	def validate(self):
		self.validate_need_is_described()
		self.validate_skill_gap_source()
		self.validate_training_event()

	def validate_training_event(self):
		if not self.training_event:
			return

		program = frappe.db.get_value("Training Event", self.training_event, "training_program")
		if not program:
			frappe.throw(_("The requested session must be linked to a training programme."))
		if self.training_program and self.training_program != program:
			frappe.throw(_("The requested session must belong to the selected training programme."))
		self.training_program = program

	def validate_need_is_described(self):
		"""A request with neither a programme nor a description cannot be acted on."""
		if not self.training_program and not self.training_need:
			frappe.throw(
				_("Set a Training Program or describe the Training Need."),
				title=_("Nothing to Act On"),
			)

	def validate_skill_gap_source(self):
		if self.source == "Skill Gap" and not self.linked_skill:
			frappe.throw(
				_("Requests raised from a skill gap must name the skill they close."),
				title=_("Missing Skill"),
			)


@frappe.whitelist()
def create_from_skill_gap(employee: str, skill: str, required_level: float | None = None) -> str:
	"""Raise a training need straight from a skill gap row.

	This is the link that makes the skill referential worth maintaining: a gap stops
	being a report line and becomes a request somebody owns.
	"""
	if not frappe.has_permission("Training Request", ptype="create"):
		raise frappe.PermissionError

	employee_doc = frappe.db.get_value(
		"Employee", employee, ["name", "employee_name", "company"], as_dict=True
	)
	if not employee_doc:
		frappe.throw(_("Employee {0} not found.").format(employee))

	existing = frappe.db.exists(
		"Training Request",
		{"employee": employee, "linked_skill": skill, "status": ("in", ["Open", "Approved", "Planned"])},
	)
	if existing:
		return existing

	target = format_level(required_level)
	need = _("Reach level {0} on {1}.").format(target, skill) if target else _("Develop {0}.").format(skill)

	request = frappe.get_doc(
		{
			"doctype": "Training Request",
			"employee": employee,
			"company": employee_doc.company,
			"source": "Skill Gap",
			"linked_skill": skill,
			"training_need": need,
			"justification": _("Raised from the skill gap analysis."),
		}
	)
	request.insert()
	return request.name
