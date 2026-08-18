# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Tests for the esignature, helpdesk and lms bridges.

These modules must behave on a site where the app they bridge to is not installed:
hrms is installable on its own, so every entry point either no-ops or raises a
clear message rather than blowing up on a missing doctype.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.integrations import esignature, helpdesk, lms


class TestESignatureBridge(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def test_availability_tracks_the_doctype(self):
		expected = bool(frappe.db.exists("DocType", "ESignature Envelope"))
		self.assertEqual(esignature.is_available(), expected)

	def test_unsignable_doctype_is_refused(self):
		"""The allow-list is what stops an arbitrary doctype being sent for signature."""
		if not esignature.is_available():
			self.skipTest("esignature app not installed")

		with self.assertRaises(frappe.PermissionError):
			esignature.send_for_signature("User", "Administrator")

	def test_send_without_the_app_explains_why(self):
		if esignature.is_available():
			self.skipTest("esignature app is installed")

		with self.assertRaises(frappe.ValidationError):
			esignature.send_for_signature("Job Offer", "does-not-matter")

	def test_get_envelope_returns_none_without_the_app(self):
		if esignature.is_available():
			self.skipTest("esignature app is installed")

		self.assertIsNone(esignature.get_envelope("Job Offer", "does-not-matter"))

	def test_get_envelope_returns_none_for_unsignable_doctype(self):
		self.assertIsNone(esignature.get_envelope("User", "Administrator"))

	def test_provider_mapping_translates_adobe(self):
		"""Settings say "Adobe", the envelope expects "Adobe Sign"."""
		self.assertEqual(esignature.PROVIDER_BY_SETTING["Adobe"], "Adobe Sign")
		self.assertEqual(esignature.PROVIDER_BY_SETTING["DocuSign"], "DocuSign")

	def test_signable_doctypes_are_hr_documents(self):
		self.assertIn("Job Offer", esignature.SIGNABLE_DOCTYPES)
		self.assertIn("Employment Contract", esignature.SIGNABLE_DOCTYPES)
		self.assertIn("Appointment Letter", esignature.SIGNABLE_DOCTYPES)


class TestHelpdeskBridge(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def test_availability_tracks_the_doctype(self):
		expected = bool(frappe.db.exists("DocType", "HD Ticket"))
		self.assertEqual(helpdesk.is_available(), expected)

	def test_setup_is_a_no_op_without_the_app(self):
		if helpdesk.is_available():
			self.skipTest("helpdesk app is installed")

		# Must not raise on a site without helpdesk.
		helpdesk.setup_hr_desk()

	def test_my_requests_reports_unavailability_rather_than_failing(self):
		result = helpdesk.get_my_requests()
		self.assertIn("available", result)
		self.assertIsInstance(result["tickets"], list)
		if not helpdesk.is_available():
			self.assertFalse(result["available"])
			self.assertEqual(result["tickets"], [])

	def test_knowledge_base_search_returns_a_list(self):
		self.assertIsInstance(helpdesk.search_knowledge_base("anything"), list)

	def test_create_request_without_the_app_explains_why(self):
		if helpdesk.is_available():
			self.skipTest("helpdesk app is installed")

		with self.assertRaises(frappe.ValidationError):
			helpdesk.create_request("Subject", "Details")

	def test_blank_subject_is_refused(self):
		if not helpdesk.is_available():
			self.skipTest("helpdesk app not installed")

		with self.assertRaises(frappe.ValidationError):
			helpdesk.create_request("   ", "Details")

	def test_setup_seeds_hr_ticket_types(self):
		if not helpdesk.is_available():
			self.skipTest("helpdesk app not installed")

		helpdesk.setup_hr_desk()
		# Idempotent: running it twice must not raise on duplicates.
		helpdesk.setup_hr_desk()

		for ticket_type, _description in helpdesk.HR_TICKET_TYPES:
			self.assertTrue(frappe.db.exists("HD Ticket Type", frappe._(ticket_type)))

		# The team needs at least one member, so it only exists where HR Managers do.
		if helpdesk._hr_manager_users():
			self.assertTrue(frappe.db.exists("HD Team", helpdesk.HR_TEAM_NAME))

	def test_team_is_skipped_rather_than_failing_without_agents(self):
		"""HD Team requires a member; no HR Managers must not break the whole setup."""
		if not helpdesk.is_available():
			self.skipTest("helpdesk app not installed")

		original = helpdesk._hr_manager_users
		helpdesk._hr_manager_users = lambda: []
		try:
			# Must not raise even though no team can be created.
			helpdesk.setup_hr_desk()
		finally:
			helpdesk._hr_manager_users = original

	def test_my_requests_is_scoped_to_the_caller(self):
		if not helpdesk.is_available():
			self.skipTest("helpdesk app not installed")

		result = helpdesk.get_my_requests()
		self.assertTrue(result["available"])
		# Every returned ticket must belong to the session user, whatever roles they hold.
		for ticket in result["tickets"]:
			raised_by = frappe.db.get_value("HD Ticket", ticket["name"], "raised_by")
			self.assertEqual(raised_by, frappe.session.user)

	def test_create_request_as_plain_employee(self):
		"""HD Ticket's own permissions only grant `create` to agents/customers, not
		Employee — this is the case ignore_permissions=True exists to cover."""
		if not helpdesk.is_available():
			self.skipTest("helpdesk app not installed")

		user = "test_employee_helpdesk@example.com"
		make_employee(user)

		frappe.set_user(user)
		try:
			roles = frappe.get_roles()
			for role in ("Agent", "HD Customer", "HD Customer Manager", "System Manager"):
				self.assertNotIn(role, roles)

			ticket_name = helpdesk.create_request("Test subject", "Test details")
		finally:
			frappe.set_user("Administrator")

		ticket = frappe.get_doc("HD Ticket", ticket_name)
		self.assertEqual(ticket.raised_by, user)
		self.assertTrue(ticket.via_customer_portal)


class TestLmsBridge(FrappeTestCase):
	def test_availability_tracks_the_doctype(self):
		expected = bool(frappe.db.exists("DocType", "LMS Course"))
		self.assertEqual(lms.is_available(), expected)
