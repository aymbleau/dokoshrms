# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from hrms.hr.doctype.feedback_campaign.privacy import (
	anonymize_campaign_dict,
)

# Below this many responses, a relationship group is small enough that naming it
# identifies the person who answered — "your one subordinate said X" is not
# anonymous. Such groups are folded into a combined bucket instead.
MIN_ANONYMOUS_GROUP = 2


class FeedbackCampaign(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from hrms.hr.doctype.feedback_reviewer.feedback_reviewer import FeedbackReviewer

		appraisal_cycle: DF.Link | None
		company: DF.Link | None
		department: DF.Link | None
		due_date: DF.Date | None
		employee: DF.Link
		employee_name: DF.Data | None
		is_anonymous: DF.Check
		launched_on: DF.Datetime | None
		naming_series: DF.Literal["HR-360-.YYYY.-"]
		reviewers: DF.Table[FeedbackReviewer]
		status: DF.Literal["Draft", "In Progress", "Completed", "Cancelled"]
	# end: auto-generated types

	def validate(self):
		self.validate_reviewers()
		self.validate_anonymity_not_changed_after_launch()
		self.refresh_progress()

	def as_dict(self, *args, **kwargs):
		"""Hide the launched anonymous roster in every serialized document response."""
		data = super().as_dict(*args, **kwargs)
		if self.is_anonymous and self.launched_on:
			return anonymize_campaign_dict(data)
		return data

	def validate_reviewers(self):
		seen = set()
		for row in self.reviewers:
			if row.reviewer in seen:
				frappe.throw(
					_("{0} is listed as a reviewer more than once.").format(
						frappe.bold(row.reviewer_name or row.reviewer)
					),
					title=_("Duplicate Reviewer"),
				)
			seen.add(row.reviewer)

			# Self-assessment is not part of a 360 round here: it already lives on the
			# Appraisal (self_score / reflections), and Employee Performance Feedback
			# refuses a document where the reviewer is the employee.
			if row.reviewer == self.employee:
				frappe.throw(
					_(
						"{0} cannot be a reviewer of their own campaign. Self-assessment is recorded on the Appraisal."
					).format(frappe.bold(self.employee_name or self.employee)),
					title=_("Invalid Reviewer"),
				)

	def validate_anonymity_not_changed_after_launch(self):
		"""Reviewers answered on the basis of the promise made when they were asked."""
		if self.is_new() or not self.launched_on:
			return

		previous = self.get_doc_before_save()
		if previous and previous.is_anonymous != self.is_anonymous:
			frappe.throw(
				_("Anonymity cannot be changed once the campaign has been launched."),
				title=_("Campaign Already Launched"),
			)

	def refresh_progress(self):
		if not self.launched_on:
			return

		if self.status not in ("In Progress", "Completed"):
			return

		self.status = (
			"Completed"
			if self.reviewers and all(row.status == "Submitted" for row in self.reviewers)
			else "In Progress"
		)

	@frappe.whitelist()
	def launch(self):
		"""Create one draft feedback document per reviewer.

		Drafts, not submitted documents: each reviewer fills in and submits their own,
		which is what marks their line of the campaign as answered.
		"""
		self.check_permission("write")

		if self.status != "Draft":
			frappe.throw(_("This campaign has already been launched."), title=_("Already Launched"))

		if not self.reviewers:
			frappe.throw(_("Add at least one reviewer before launching."), title=_("No Reviewers"))

		appraisal = self.resolve_appraisal()
		reviewer_users = {}
		for row in self.reviewers:
			if row.feedback:
				continue
			user = frappe.db.get_value("Employee", row.reviewer, "user_id")
			if not user or not frappe.db.get_value("User", user, "enabled"):
				frappe.throw(
					_("Reviewer {0} must have an enabled user account before the campaign can launch.").format(
						frappe.bold(row.reviewer_name or row.reviewer)
					),
					title=_("Reviewer Account Required"),
				)
			reviewer_users[row.name] = user

		for row in self.reviewers:
			if row.feedback:
				continue

			feedback = frappe.get_doc(
				{
					"doctype": "Employee Performance Feedback",
					"employee": self.employee,
					"reviewer": row.reviewer,
					"appraisal": appraisal,
					"appraisal_cycle": self.appraisal_cycle,
					"company": self.company,
					"feedback_campaign": self.name,
					"reviewer_relationship": row.relationship,
				}
			)
			feedback.insert(ignore_permissions=True)
			row.feedback = feedback.name

			from frappe.desk.form.assign_to import add as assign_to

			assign_to(
				{
					"assign_to": [reviewer_users[row.name]],
					"doctype": feedback.doctype,
					"name": feedback.name,
					"description": _("Please submit your feedback for {0}.").format(
						self.employee_name or self.employee
					),
					"date": self.due_date,
					"notify": 1,
				},
				ignore_permissions=True,
			)

		self.status = "In Progress"
		self.launched_on = now_datetime()
		self.save()

		return self.name

	@frappe.whitelist()
	def cancel_campaign(self):
		"""Cancel an active campaign and remove only its unsubmitted feedback drafts."""
		self.check_permission("write")

		if self.status != "In Progress":
			frappe.throw(
				_("Only an active campaign can be cancelled."),
				title=_("Cannot Cancel Campaign"),
			)

		for row in self.reviewers:
			if not row.feedback:
				continue
			feedback = frappe.get_doc("Employee Performance Feedback", row.feedback)
			if feedback.docstatus != 0:
				continue

			frappe.db.set_value(
				"ToDo",
				{
					"reference_type": feedback.doctype,
					"reference_name": feedback.name,
					"status": "Open",
				},
				"status",
				"Cancelled",
				update_modified=False,
			)
			# The reviewer row links to this feedback document. Clear that database
			# link before deleting the draft; Frappe's link check otherwise blocks
			# deletion even though the campaign itself is being cancelled.
			frappe.db.set_value(row.doctype, row.name, "feedback", None, update_modified=False)
			row.feedback = None
			frappe.delete_doc(feedback.doctype, feedback.name, ignore_permissions=True)
			row.status = "Pending"

		self.status = "Cancelled"
		self.save()
		return self.name

	def resolve_appraisal(self) -> str:
		"""The appraisal every feedback in this campaign attaches to.

		Employee Performance Feedback requires one, and rolls its average score up
		into it — so a campaign is only meaningful once the employee's appraisal for
		the cycle exists.
		"""
		filters = {"employee": self.employee, "docstatus": ("<", 2)}
		if self.appraisal_cycle:
			filters["appraisal_cycle"] = self.appraisal_cycle

		appraisal = frappe.db.get_value("Appraisal", filters, "name", order_by="creation desc")
		if not appraisal:
			frappe.throw(
				_("Create the appraisal for {0}{1} before launching this campaign.").format(
					frappe.bold(self.employee_name or self.employee),
					_(" in cycle {0}").format(frappe.bold(self.appraisal_cycle))
					if self.appraisal_cycle
					else "",
				),
				title=_("No Appraisal"),
			)

		return appraisal

	@frappe.whitelist()
	def get_results(self) -> dict:
		"""Scores grouped by relationship, honouring the campaign's anonymity setting.

		Anonymity is applied here, on the server: the reviewer's identity never
		reaches the client for an anonymous campaign, so it cannot be recovered from
		the network response the way a client-side filter would allow.
		"""
		if not frappe.has_permission("Feedback Campaign", ptype="read", doc=self.name):
			raise frappe.PermissionError

		submitted = frappe.get_all(
			"Employee Performance Feedback",
			filters={"feedback_campaign": self.name, "docstatus": 1},
			fields=["name", "reviewer", "reviewer_name", "reviewer_relationship", "total_score"],
		)

		groups = {}
		for row in submitted:
			groups.setdefault(row.reviewer_relationship or "Other", []).append(row)

		if self.is_anonymous:
			groups = self._suppress_identifying_groups(groups)

		results = []
		for relationship, rows in groups.items():
			scores = [flt(row.total_score) for row in rows]
			results.append(
				{
					"relationship": relationship,
					"responses": len(rows),
					"average_score": round(sum(scores) / len(scores), 2) if scores else 0,
					# Identities are omitted entirely for an anonymous campaign.
					"reviewers": []
					if self.is_anonymous
					else [{"reviewer": r.reviewer, "reviewer_name": r.reviewer_name} for r in rows],
				}
			)

		results.sort(key=lambda entry: entry["relationship"])

		return {
			"is_anonymous": bool(self.is_anonymous),
			"expected": len(self.reviewers),
			"received": len(submitted),
			"results": results,
		}

	def _suppress_identifying_groups(self, groups: dict) -> dict:
		"""Fold groups too small to hide a reviewer into a combined bucket."""
		safe, folded = {}, []

		for relationship, rows in groups.items():
			if len(rows) >= MIN_ANONYMOUS_GROUP:
				safe[relationship] = rows
			else:
				folded.extend(rows)

		if folded:
			safe.setdefault(_("Other reviewers"), []).extend(folded)

		return safe
