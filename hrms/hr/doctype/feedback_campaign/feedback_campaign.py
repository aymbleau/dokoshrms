# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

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
		if self.status != "Draft":
			frappe.throw(_("This campaign has already been launched."), title=_("Already Launched"))

		if not self.reviewers:
			frappe.throw(_("Add at least one reviewer before launching."), title=_("No Reviewers"))

		appraisal = self.resolve_appraisal()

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

		self.status = "In Progress"
		self.launched_on = now_datetime()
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
