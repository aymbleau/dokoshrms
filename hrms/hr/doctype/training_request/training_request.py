# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from hrms.hr.doctype.skill_proficiency_level.skill_proficiency_level import format_level

DECISION_STATUSES = ("Approved", "Rejected")
HR_ROLES = ("System Manager", "HR Manager")


def get_approver(employee: str) -> str | None:
	"""The user who approves this employee's training requests: the manager (``reports_to``).

	Returns None when the employee has no manager, or the manager has no user.
	Only HR Manager and System Manager can decide such requests.
	"""
	manager = frappe.db.get_value("Employee", employee, "reports_to")
	return frappe.db.get_value("Employee", manager, "user_id") if manager else None


def can_decide(doc, user: str | None = None) -> bool:
	"""Whether ``user`` may approve or reject ``doc``. Nobody decides their own request."""
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	if frappe.db.get_value("Employee", doc.employee, "user_id") == user:
		return False
	return user == get_approver(doc.employee) or bool(set(HR_ROLES) & set(frappe.get_roles(user)))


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
		self.validate_decision_rights()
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

	def validate_decision_rights(self):
		"""Only the employee's manager (or HR) may approve, reject or move a request out of Open."""
		previous = self.get_db_value("status") if not self.is_new() else "Open"
		if self.status == previous:
			return
		if self.status not in DECISION_STATUSES and previous != "Open":
			return
		if not can_decide(self):
			frappe.throw(
				_("Only the manager of {0} can decide this training request.").format(
					self.employee_name or self.employee
				),
				frappe.PermissionError,
				title=_("Not Allowed"),
			)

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


@frappe.whitelist()
def decide(name: str, approve: bool | int | str, reason: str | None = None) -> str:
	"""Approve or reject an open request on behalf of the session user.

	The manager has no write access on the status field (permission level 1), so
	this is the one way for them to change it, after ``can_decide`` has passed.
	"""
	doc = frappe.get_doc("Training Request", name)
	doc.check_permission("read")
	if doc.status != "Open":
		frappe.throw(_("Only an open request can be approved or rejected."))

	doc.status = "Approved" if frappe.utils.cint(approve) else "Rejected"
	doc.flags.ignore_permissions = True  # can_decide() is enforced in validate()
	doc.save()
	if doc.status == "Rejected" and reason and reason.strip():
		doc.add_comment("Comment", _("Rejection reason: {0}").format(reason.strip()))
	return doc.status


@frappe.whitelist()
def can_decide_request(name: str) -> bool:
	"""Whether the session user may approve or reject this request (drives the portal buttons)."""
	doc = frappe.get_doc("Training Request", name)
	doc.check_permission("read")
	return doc.status == "Open" and can_decide(doc)


def get_awaiting_decision(user: str | None = None) -> list[dict]:
	"""Open requests the user is expected to decide, for the approvals inbox.

	That is the requests of their direct reports, plus, for HR Managers, those whose
	employee has no manager with a user account.
	"""
	user = user or frappe.session.user
	own = frappe.db.get_value("Employee", {"user_id": user}, "name") or ""
	rows = frappe.get_all(
		"Training Request",
		filters={"status": "Open", "employee": ("!=", own)},
		fields=[
			"name",
			"employee",
			"employee_name",
			"training_program",
			"linked_skill",
			"training_need",
			"creation",
		],
		order_by="creation desc",
	)
	is_hr = "HR Manager" in frappe.get_roles(user)
	return [
		row for row in rows if (approver := get_approver(row.employee)) == user or (is_hr and not approver)
	]


def get_permission_query_conditions(user: str | None = None) -> str:
	"""List views: HR sees all; others see their own requests and their direct reports'."""
	user = user or frappe.session.user
	if user == "Administrator" or {*HR_ROLES, "HR User"} & set(frappe.get_roles(user)):
		return ""

	own = frappe.db.get_value("Employee", {"user_id": user}, "name")
	owner = f"`tabTraining Request`.`owner` = {frappe.db.escape(user)}"
	if not own:
		return owner
	return (
		f"({owner} or `tabTraining Request`.`employee` = {frappe.db.escape(own)}"
		f" or `tabTraining Request`.`employee` in"
		f" (select `name` from `tabEmployee` where `reports_to` = {frappe.db.escape(own)}))"
	)


def has_permission(doc, ptype: str = "read", user: str | None = None) -> bool:
	"""Single-record counterpart of the query condition, for reads only."""
	user = user or frappe.session.user
	if ptype != "read" or user == "Administrator" or {*HR_ROLES, "HR User"} & set(frappe.get_roles(user)):
		return True
	if doc.owner == user:
		return True
	employee_user = frappe.db.get_value("Employee", doc.employee, "user_id")
	return employee_user == user or get_approver(doc.employee) == user
