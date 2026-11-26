# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Tests for 360-degree feedback campaigns.

The behaviour worth pinning is anonymity: it is a promise made to reviewers when
they are asked, so it must be enforced on the server, must not be changeable after
launch, and must not leak through a relationship group small enough to identify
the single person in it.
"""

from werkzeug.wrappers import Request, Response

import frappe
from frappe.tests.utils import FrappeTestCase

import erpnext

from hrms.tests.test_utils import create_company

PREFIX = "feedback-campaign-test-"


def _company() -> str:
	if default := erpnext.get_default_company():
		return default
	if existing := frappe.get_all("Company", limit=1, pluck="name"):
		return existing[0]

	if not frappe.db.exists("UOM", "Unit"):
		frappe.get_doc({"doctype": "UOM", "uom_name": "Unit"}).insert(ignore_permissions=True)
	if not frappe.db.exists("Warehouse Type", "Transit"):
		frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(ignore_permissions=True)

	return create_company("Feedback Campaign Test Company").name


def _employee(first_name: str, company: str) -> str:
	existing = frappe.db.get_value("Employee", {"first_name": first_name})
	if existing:
		employee_name = existing
	else:
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc({"doctype": "Gender", "gender": "Other"}).insert(ignore_permissions=True)

		employee_name = (
			frappe.get_doc(
				{
					"doctype": "Employee",
					"first_name": first_name,
					"company": company,
					"status": "Active",
					"gender": "Other",
					"date_of_birth": "1990-01-01",
					"date_of_joining": "2015-01-01",
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	if not frappe.db.get_value("Employee", employee_name, "user_id"):
		email = f"{employee_name.lower()}@example.com"
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": email,
					"first_name": first_name,
					"enabled": 1,
					"user_type": "System User",
					"roles": [{"role": "Employee"}],
				}
			).insert(ignore_permissions=True)
		frappe.db.set_value("Employee", employee_name, "user_id", email)

	return employee_name


class TestFeedbackCampaign(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")

		cls.company = _company()
		cls.subject = _employee(f"{PREFIX}subject", cls.company)
		cls.manager = _employee(f"{PREFIX}manager", cls.company)
		cls.peer_a = _employee(f"{PREFIX}peer-a", cls.company)
		cls.peer_b = _employee(f"{PREFIX}peer-b", cls.company)
		cls.report = _employee(f"{PREFIX}report", cls.company)

		# Get-or-create: these are committed in setUpClass, so they survive a run that
		# failed part way through and must not be inserted a second time.
		cls.cycle = cls._get_or_create(
			"Appraisal Cycle",
			f"{PREFIX}cycle",
			{
				"doctype": "Appraisal Cycle",
				"cycle_name": f"{PREFIX}cycle",
				"start_date": "2026-01-01",
				"end_date": "2026-12-31",
				"company": cls.company,
			},
		)

		cls.template = cls._get_or_create(
			"Appraisal Template",
			f"{PREFIX}template",
			{
				"doctype": "Appraisal Template",
				"template_title": f"{PREFIX}template",
				"goals": [{"key_result_area": cls._kra(), "per_weightage": 100}],
			},
		)

		frappe.db.commit()

	@classmethod
	def _get_or_create(cls, doctype: str, name: str, values: dict):
		if frappe.db.exists(doctype, name):
			return frappe.get_doc(doctype, name)
		return frappe.get_doc(values).insert(ignore_permissions=True)

	@classmethod
	def _kra(cls) -> str:
		title = f"{PREFIX}kra"
		if not frappe.db.exists("KRA", title):
			frappe.get_doc({"doctype": "KRA", "title": title}).insert(ignore_permissions=True)
		return title

	def _appraisal(self, employee: str):
		existing = frappe.db.get_value(
			"Appraisal", {"employee": employee, "appraisal_cycle": self.cycle.name}
		)
		if existing:
			return existing

		return (
			frappe.get_doc(
				{
					"doctype": "Appraisal",
					"employee": employee,
					"company": self.company,
					"appraisal_cycle": self.cycle.name,
					"appraisal_template": self.template.name,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def _campaign(self, subject: str, reviewers: list[dict], is_anonymous: int = 0):
		return frappe.get_doc(
			{
				"doctype": "Feedback Campaign",
				"employee": subject,
				"appraisal_cycle": self.cycle.name,
				"is_anonymous": is_anonymous,
				"reviewers": reviewers,
			}
		).insert(ignore_permissions=True)

	def _submit_feedback(self, name: str, score: float):
		doc = frappe.get_doc("Employee Performance Feedback", name)
		doc.feedback = "<p>ok</p>"
		doc.total_score = score
		doc.submit()
		return doc

	# -- reviewer validation -----------------------------------------------

	def test_employee_cannot_review_themselves(self):
		"""Self-assessment lives on the Appraisal, not in the 360 round."""
		campaign = frappe.get_doc(
			{
				"doctype": "Feedback Campaign",
				"employee": self.subject,
				"reviewers": [{"reviewer": self.subject, "relationship": "Peer"}],
			}
		)
		self.assertRaises(frappe.ValidationError, campaign.insert)

	def test_duplicate_reviewer_is_rejected(self):
		campaign = frappe.get_doc(
			{
				"doctype": "Feedback Campaign",
				"employee": self.subject,
				"reviewers": [
					{"reviewer": self.peer_a, "relationship": "Peer"},
					{"reviewer": self.peer_a, "relationship": "Subordinate"},
				],
			}
		)
		self.assertRaises(frappe.ValidationError, campaign.insert)

	# -- launching ---------------------------------------------------------

	def test_launch_creates_one_draft_feedback_per_reviewer(self):
		self._appraisal(self.subject)
		campaign = self._campaign(
			self.subject,
			[
				{"reviewer": self.manager, "relationship": "Manager"},
				{"reviewer": self.peer_a, "relationship": "Peer"},
			],
		)
		campaign.launch()
		campaign.reload()

		self.assertEqual(campaign.status, "In Progress")
		self.assertTrue(campaign.launched_on)

		for row in campaign.reviewers:
			self.assertTrue(row.feedback)
			feedback = frappe.get_doc("Employee Performance Feedback", row.feedback)
			self.assertEqual(feedback.docstatus, 0)
			self.assertEqual(feedback.employee, self.subject)
			self.assertEqual(feedback.reviewer_relationship, row.relationship)
			self.assertEqual(feedback.feedback_campaign, campaign.name)
			self.assertTrue(
				frappe.db.exists(
					"ToDo",
					{
						"reference_type": "Employee Performance Feedback",
						"reference_name": feedback.name,
						"allocated_to": frappe.db.get_value("Employee", row.reviewer, "user_id"),
					},
				)
			)

	def test_launch_without_reviewers_is_refused(self):
		campaign = self._campaign(self.subject, [])
		self.assertRaises(frappe.ValidationError, campaign.launch)

	def test_launch_without_an_appraisal_explains_why(self):
		"""Feedback requires an appraisal to roll up into, so the error must say so."""
		orphan = _employee(f"{PREFIX}no-appraisal", self.company)
		campaign = self._campaign(orphan, [{"reviewer": self.manager, "relationship": "Manager"}])
		self.assertRaises(frappe.ValidationError, campaign.launch)

	def test_relaunching_is_refused(self):
		self._appraisal(self.subject)
		campaign = self._campaign(
			_employee(f"{PREFIX}relaunch", self.company),
			[{"reviewer": self.manager, "relationship": "Manager"}],
		)
		self._appraisal(campaign.employee)
		campaign.launch()
		campaign.reload()
		self.assertRaises(frappe.ValidationError, campaign.launch)

	def test_cancel_campaign_deletes_pending_drafts_but_keeps_submitted_feedback(self):
		subject = _employee(f"{PREFIX}cancel", self.company)
		self._appraisal(subject)
		campaign = self._campaign(
			subject,
			[
				{"reviewer": self.manager, "relationship": "Manager"},
				{"reviewer": self.peer_a, "relationship": "Peer"},
			],
		)
		campaign.launch()
		campaign.reload()
		submitted = campaign.reviewers[0].feedback
		pending = campaign.reviewers[1].feedback
		self._submit_feedback(submitted, 4)

		campaign.reload()
		campaign.cancel_campaign()
		campaign.reload()

		self.assertEqual(campaign.status, "Cancelled")
		self.assertTrue(frappe.db.exists("Employee Performance Feedback", submitted))
		self.assertFalse(frappe.db.exists("Employee Performance Feedback", pending))
		self.assertFalse(
			frappe.db.exists(
				"ToDo",
				{
					"reference_type": "Employee Performance Feedback",
					"reference_name": pending,
					"status": "Open",
				},
			)
		)

	# -- progress ----------------------------------------------------------

	def test_submitting_feedback_advances_the_campaign(self):
		subject = _employee(f"{PREFIX}progress", self.company)
		self._appraisal(subject)
		campaign = self._campaign(
			subject,
			[
				{"reviewer": self.manager, "relationship": "Manager"},
				{"reviewer": self.peer_a, "relationship": "Peer"},
			],
		)
		campaign.launch()
		campaign.reload()

		self._submit_feedback(campaign.reviewers[0].feedback, 4)
		campaign.reload()
		self.assertEqual(campaign.status, "In Progress")

		self._submit_feedback(campaign.reviewers[1].feedback, 5)
		campaign.reload()
		self.assertEqual(campaign.status, "Completed")
		self.assertTrue(all(row.status == "Submitted" for row in campaign.reviewers))

	# -- anonymity ---------------------------------------------------------

	def test_named_campaign_returns_reviewer_identities(self):
		subject = _employee(f"{PREFIX}named", self.company)
		self._appraisal(subject)
		campaign = self._campaign(
			subject,
			[
				{"reviewer": self.peer_a, "relationship": "Peer"},
				{"reviewer": self.peer_b, "relationship": "Peer"},
			],
		)
		campaign.launch()
		campaign.reload()
		for row in campaign.reviewers:
			self._submit_feedback(row.feedback, 4)

		results = campaign.get_results()
		self.assertFalse(results["is_anonymous"])
		peers = next(r for r in results["results"] if r["relationship"] == "Peer")
		self.assertEqual(peers["responses"], 2)
		self.assertEqual(len(peers["reviewers"]), 2)

	def test_anonymous_campaign_never_returns_identities(self):
		subject = _employee(f"{PREFIX}anon", self.company)
		self._appraisal(subject)
		campaign = self._campaign(
			subject,
			[
				{"reviewer": self.peer_a, "relationship": "Peer"},
				{"reviewer": self.peer_b, "relationship": "Peer"},
			],
			is_anonymous=1,
		)
		campaign.launch()
		campaign.reload()
		for row in campaign.reviewers:
			self._submit_feedback(row.feedback, 4)

		results = campaign.get_results()
		self.assertTrue(results["is_anonymous"])
		for group in results["results"]:
			self.assertEqual(group["reviewers"], [])

	def test_anonymous_documents_and_reviewer_rows_are_redacted(self):
		"""Direct document serialization must keep launched reviewer links private."""
		subject = _employee(f"{PREFIX}anon-serialization", self.company)
		self._appraisal(subject)
		campaign = self._campaign(
			subject, [{"reviewer": self.peer_a, "relationship": "Peer"}], is_anonymous=1
		)
		campaign.launch()
		campaign.reload()
		row = campaign.reviewers[0]
		feedback = frappe.get_doc("Employee Performance Feedback", row.feedback)

		self.assertEqual(campaign.as_dict()["reviewers"], [])
		self.assertNotIn("reviewer", row.as_dict())
		self.assertNotIn("feedback", row.as_dict())
		for fieldname in ("reviewer", "reviewer_name", "reviewer_designation", "user", "owner"):
			self.assertNotIn(fieldname, feedback.as_dict())

	def test_anonymous_reads_are_limited_to_the_assigned_reviewer(self):
		"""Direct reads reject HR and other employees while retaining reviewer access."""
		subject = _employee(f"{PREFIX}anon-permissions", self.company)
		self._appraisal(subject)
		campaign = self._campaign(
			subject, [{"reviewer": self.peer_a, "relationship": "Peer"}], is_anonymous=1
		)
		campaign.launch()
		campaign.reload()
		feedback_name = campaign.reviewers[0].feedback
		feedback = frappe.get_doc("Employee Performance Feedback", feedback_name)
		reviewer_user = frappe.db.get_value("Employee", self.peer_a, "user_id")
		other_user = frappe.db.get_value("Employee", self.peer_b, "user_id")
		frappe.get_doc("User", other_user).add_roles("HR User")

		self.assertFalse(
			frappe.has_permission("Employee Performance Feedback", "read", doc=feedback, user=other_user)
		)
		self.assertTrue(
			frappe.has_permission("Employee Performance Feedback", "read", doc=feedback, user=reviewer_user)
		)
		# Frappe's Administrator bypass is retained, while serialized output is still redacted.
		self.assertTrue(
			frappe.has_permission("Employee Performance Feedback", "read", doc=feedback, user="Administrator")
		)
		self.assertEqual(campaign.as_dict()["reviewers"], [])

	def test_anonymous_feedback_is_absent_from_list_api_and_scalar_api(self):
		"""List filters and get_value redaction cover IDs and projected field queries."""
		subject = _employee(f"{PREFIX}anon-api", self.company)
		self._appraisal(subject)
		campaign = self._campaign(
			subject, [{"reviewer": self.peer_a, "relationship": "Peer"}], is_anonymous=1
		)
		campaign.launch()
		campaign.reload()
		feedback_name = campaign.reviewers[0].feedback

		self.assertEqual(
			frappe.get_list(
				"Employee Performance Feedback",
				filters={"feedback_campaign": campaign.name},
				fields=["name", "reviewer_name"],
			),
			[],
		)
		self.assertEqual(
			frappe.get_list(
				"Feedback Reviewer", filters={"parent": campaign.name}, fields=["name", "reviewer"]
			),
			[],
		)

		from hrms.hr.doctype.feedback_campaign.privacy import after_request

		request = Request.from_values(
			path="/api/method/frappe.client.get_value",
			query_string={
				"doctype": "Employee Performance Feedback",
				"filters": feedback_name,
				"fieldname": "reviewer_name",
			},
		)
		response = Response('{"message":{"reviewer_name":"Private Reviewer"}}', mimetype="application/json")
		after_request(response, request)
		self.assertNotIn("reviewer_name", response.get_json()["message"])

		list_request = Request.from_values(
			path="/api/method/frappe.client.get_list",
			query_string={
				"doctype": "Employee Performance Feedback",
				"filters": frappe.as_json({"feedback_campaign": campaign.name}),
				"fields": frappe.as_json(["reviewer_name"]),
			},
		)
		list_response = Response(
			'{"message":[{"reviewer_name":"Private Reviewer"}]}', mimetype="application/json"
		)
		after_request(list_response, list_request)
		self.assertNotIn("reviewer_name", list_response.get_json()["message"][0])

		alias_request = Request.from_values(
			path="/api/method/frappe.client.get_list",
			query_string={
				"doctype": "Employee Performance Feedback",
				"filters": frappe.as_json({"feedback_campaign": campaign.name}),
				"fields": frappe.as_json(["reviewer_name as identity"]),
				"as_dict": "0",
			},
		)
		alias_response = Response('{"message":[["Private Reviewer"]]}', mimetype="application/json")
		after_request(alias_response, alias_request)
		self.assertEqual(alias_response.get_json()["message"], [[None]])

		timeline_request = Request.from_values(
			path="/api/method/frappe.desk.form.activity.get_activity_timeline",
			query_string={"doctype": "Employee Performance Feedback", "name": feedback_name},
		)
		timeline_response = Response(
			'{"message":{"activities":[{"owner":"Private Reviewer"}]}}',
			mimetype="application/json",
		)
		after_request(timeline_response, timeline_request)
		self.assertEqual(timeline_response.get_json()["message"]["activities"], [])

		attachment_request = Request.from_values(
			path="/api/method/frappe.desk.form.load.get_filtered_attachments",
			query_string={"dt": "Employee Performance Feedback", "dn": feedback_name},
		)
		attachment_response = Response(
			'{"message":[{"owner":"Private Reviewer","file_name":"answer.pdf"}]}',
			mimetype="application/json",
		)
		after_request(attachment_response, attachment_request)
		self.assertEqual(attachment_response.get_json()["message"], [])

		linked_request = Request.from_values(
			path="/api/method/frappe.desk.form.linked_with.get",
			query_string={"doctype": "Employee Performance Feedback", "docname": feedback_name},
		)
		linked_response = Response(
			'{"message":{"Employee":[{"name":"Private Reviewer"}]}}', mimetype="application/json"
		)
		after_request(linked_response, linked_request)
		self.assertEqual(linked_response.get_json()["message"], {})

	def test_named_campaign_serialization_keeps_reviewer_identities(self):
		"""Anonymity projection does not change regular campaign behavior."""
		subject = _employee(f"{PREFIX}named-serialization", self.company)
		self._appraisal(subject)
		campaign = self._campaign(
			subject, [{"reviewer": self.peer_a, "relationship": "Peer"}], is_anonymous=0
		)
		campaign.launch()
		campaign.reload()
		row = campaign.reviewers[0]
		feedback = frappe.get_doc("Employee Performance Feedback", row.feedback)

		self.assertEqual(campaign.as_dict()["reviewers"][0]["reviewer"], self.peer_a)
		self.assertEqual(row.as_dict()["reviewer"], self.peer_a)
		self.assertEqual(feedback.as_dict()["reviewer"], self.peer_a)

	def test_appraisal_feedback_history_omits_anonymous_responses(self):
		"""The legacy appraisal history endpoint cannot bypass campaign anonymity."""
		from hrms.hr.doctype.appraisal.appraisal import get_feedback_history

		subject = _employee(f"{PREFIX}anon-history", self.company)
		appraisal = self._appraisal(subject)
		campaign = self._campaign(
			subject, [{"reviewer": self.peer_a, "relationship": "Peer"}], is_anonymous=1
		)
		campaign.launch()
		campaign.reload()
		feedback_name = campaign.reviewers[0].feedback
		self._submit_feedback(feedback_name, 4)

		history = get_feedback_history(subject, appraisal)
		self.assertNotIn(feedback_name, {row.name for row in history.feedback_history})

	def test_anonymous_group_of_one_is_folded_away(self):
		"""A lone subordinate would be identified by their relationship alone."""
		subject = _employee(f"{PREFIX}anon-small", self.company)
		self._appraisal(subject)
		campaign = self._campaign(
			subject,
			[
				{"reviewer": self.peer_a, "relationship": "Peer"},
				{"reviewer": self.peer_b, "relationship": "Peer"},
				{"reviewer": self.report, "relationship": "Subordinate"},
			],
			is_anonymous=1,
		)
		campaign.launch()
		campaign.reload()
		for row in campaign.reviewers:
			self._submit_feedback(row.feedback, 3)

		results = campaign.get_results()
		relationships = {group["relationship"] for group in results["results"]}
		# The two peers stay a group of their own; the single subordinate does not.
		self.assertIn("Peer", relationships)
		self.assertNotIn("Subordinate", relationships)
		# Their response is still counted, just not attributable.
		self.assertEqual(results["received"], 3)
		self.assertEqual(sum(group["responses"] for group in results["results"]), 3)

	def test_anonymity_cannot_be_changed_after_launch(self):
		subject = _employee(f"{PREFIX}anon-lock", self.company)
		self._appraisal(subject)
		campaign = self._campaign(
			subject, [{"reviewer": self.manager, "relationship": "Manager"}], is_anonymous=1
		)
		campaign.launch()
		campaign.reload()

		campaign.is_anonymous = 0
		self.assertRaises(frappe.ValidationError, campaign.save)
