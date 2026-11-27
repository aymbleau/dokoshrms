# Copyright (c) 2022, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_link_to_form

from hrms.hr.doctype.appraisal_cycle.appraisal_cycle import validate_active_appraisal_cycle
from hrms.hr.doctype.feedback_campaign.privacy import anonymize_feedback_dict, is_anonymous_feedback
from hrms.hr.utils import validate_active_employee
from hrms.mixins.appraisal import AppraisalMixin


class EmployeePerformanceFeedback(Document, AppraisalMixin):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from hrms.hr.doctype.employee_feedback_rating.employee_feedback_rating import EmployeeFeedbackRating

		added_on: DF.Datetime
		amended_from: DF.Link | None
		appraisal: DF.Link
		appraisal_cycle: DF.Link | None
		company: DF.Link
		department: DF.Link | None
		designation: DF.Link | None
		employee: DF.Link
		employee_name: DF.Data | None
		feedback: DF.TextEditor
		feedback_campaign: DF.Link | None
		feedback_ratings: DF.Table[EmployeeFeedbackRating]
		reviewer: DF.Link
		reviewer_relationship: DF.Literal["", "Manager", "Peer", "Subordinate", "External"]
		reviewer_designation: DF.Link | None
		reviewer_name: DF.Data | None
		total_score: DF.Float
		user: DF.Link | None
	# end: auto-generated types

	def as_dict(self, *args, **kwargs):
		"""Remove reviewer identifiers whenever this response belongs to an anonymous round."""
		data = super().as_dict(*args, **kwargs)
		return anonymize_feedback_dict(data) if is_anonymous_feedback(self) else data

	def validate(self):
		self.validate_reviewer_edits()
		validate_active_appraisal_cycle(self.appraisal_cycle)

		self.validate_employee()
		self.validate_appraisal()
		self.validate_total_weightage("feedback_ratings", "Feedback Ratings")
		self.set_total_score()

	def validate_reviewer_edits(self):
		"""Keep an employee's feedback tied to the reviewer and campaign assignment."""
		if frappe.session.user == "Administrator" or {"HR Manager", "HR User", "System Manager"} & set(
			frappe.get_roles(frappe.session.user)
		):
			return

		reviewer = frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"})
		previous = self.get_doc_before_save()
		if not reviewer or not previous or previous.reviewer != reviewer:
			frappe.throw(_("You can only update feedback assigned to you."), frappe.PermissionError)

		protected_fields = {
			"employee", "reviewer", "appraisal", "appraisal_cycle", "feedback_campaign",
			"reviewer_relationship", "company", "department", "designation", "added_on",
		}
		if any(previous.get(fieldname) != self.get(fieldname) for fieldname in protected_fields):
			frappe.throw(_("The assignment details of feedback cannot be changed."), frappe.PermissionError)

		editable_fields = {"feedback", "feedback_ratings"}
		changed_fields = {
			field.fieldname
			for field in self.meta.fields
			if field.fieldname and previous.get(field.fieldname) != self.get(field.fieldname)
		}
		if changed_fields - editable_fields:
			frappe.throw(_("Reviewers may only update their feedback and ratings."), frappe.PermissionError)
		if "feedback_ratings" in changed_fields:
			before = {row.name: (row.criteria, row.per_weightage) for row in previous.feedback_ratings}
			after = {row.name: (row.criteria, row.per_weightage) for row in self.feedback_ratings}
			if before != after:
				frappe.throw(_("Feedback criteria and weightings cannot be changed."), frappe.PermissionError)

	def on_submit(self):
		self.update_avg_feedback_score_in_appraisal()
		self.update_campaign_progress("Submitted")

	def on_cancel(self):
		self.update_avg_feedback_score_in_appraisal()
		self.update_campaign_progress("Pending")

	def update_campaign_progress(self, status: str):
		"""Mark this reviewer's line of the 360 campaign answered (or un-answered).

		Written straight to the child row rather than through the campaign document:
		a reviewer submitting their own feedback has no write permission on the
		campaign, which belongs to HR.
		"""
		if not self.feedback_campaign:
			return

		frappe.db.set_value(
			"Feedback Reviewer",
			{"parent": self.feedback_campaign, "feedback": self.name},
			"status",
			status,
			update_modified=False,
		)

		campaign = frappe.get_doc("Feedback Campaign", self.feedback_campaign)
		all_in = campaign.reviewers and all(row.status == "Submitted" for row in campaign.reviewers)
		campaign.db_set("status", "Completed" if all_in else "In Progress", update_modified=False)

	def validate_employee(self):
		if self.employee == self.reviewer:
			frappe.throw(
				_("Employees cannot give feedback to themselves. Use {0} instead: {1}").format(
					frappe.bold(_("Self Appraisal")), get_link_to_form("Appraisal", self.appraisal)
				)
			)

		validate_active_employee(self.employee)
		validate_active_employee(self.reviewer)

	def validate_appraisal(self):
		employee = frappe.db.get_value("Appraisal", self.appraisal, "employee")

		if employee != self.employee:
			frappe.throw(
				_("Appraisal {0} does not belong to Employee {1}").format(self.appraisal, self.employee)
			)

	def set_total_score(self):
		total = 0
		for entry in self.feedback_ratings:
			score = flt(entry.rating) * 5 * flt(entry.per_weightage / 100)
			total += flt(score)

		self.total_score = flt(total, self.precision("total_score"))

	def update_avg_feedback_score_in_appraisal(self):
		if not self.appraisal:
			return

		appraisal = frappe.get_doc("Appraisal", self.appraisal)
		appraisal.calculate_avg_feedback_score(update=True)

	@frappe.whitelist()
	def set_feedback_criteria(self):
		if not self.appraisal:
			return

		template = frappe.db.get_value("Appraisal", self.appraisal, "appraisal_template")
		template = frappe.get_doc("Appraisal Template", template)

		self.set("feedback_ratings", [])
		for entry in template.rating_criteria:
			self.append(
				"feedback_ratings",
				{
					"criteria": entry.criteria,
					"per_weightage": entry.per_weightage,
				},
			)

		return self
