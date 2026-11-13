# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Tests for the esignature, helpdesk and lms bridges.

These modules must behave on a site where the app they bridge to is not installed:
hrms is installable on its own, so every entry point either no-ops or raises a
clear message rather than blowing up on a missing doctype.
"""

from unittest.mock import patch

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


class TestESignatureRecordPanel(FrappeTestCase):
	"""The endpoints behind the dokosrh signature panel (RecordSignature.vue).

	The esignature app is not always installed on the test site, so envelope reads
	are patched where the test is about the hrms side of the bridge.
	"""

	def setUp(self):
		frappe.set_user("Administrator")
		self.contract, self.employee_email = make_employment_contract()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_status_of_an_unsignable_doctype_hides_the_panel(self):
		self.assertEqual(
			esignature.get_signature_status("User", "Administrator"),
			{"eligible": False, "envelope": None},
		)

	def test_status_without_the_app_hides_the_panel(self):
		with patch.object(esignature, "is_available", return_value=False):
			status = esignature.get_signature_status("Employment Contract", self.contract.name)
		self.assertEqual(status, {"eligible": False, "envelope": None})

	def test_status_returns_the_latest_envelope(self):
		envelope = {"name": "SIGN-ENV-TEST", "status": "Pending", "provider": "DocuSign"}
		with (
			patch.object(esignature, "is_available", return_value=True),
			patch.object(esignature, "_latest_envelope", return_value=envelope),
		):
			status = esignature.get_signature_status("Employment Contract", self.contract.name)
		self.assertEqual(status, {"eligible": True, "envelope": envelope})

	def test_status_without_envelope_needs_the_right_to_send(self):
		"""No envelope and no right to create one: there is nothing to show."""
		with (
			patch.object(esignature, "is_available", return_value=True),
			patch.object(esignature, "_latest_envelope", return_value=None),
			patch.object(esignature.frappe, "has_permission", side_effect=allow_read_only),
		):
			status = esignature.get_signature_status("Employment Contract", self.contract.name)
		self.assertEqual(status, {"eligible": False, "envelope": None})

	def test_default_signer_is_the_employee(self):
		signer = esignature.resolve_default_signer("Employment Contract", self.contract.name)
		self.assertEqual(signer["email"], self.employee_email)

	def test_default_signer_of_an_unsignable_doctype_is_refused(self):
		with self.assertRaises(frappe.PermissionError):
			esignature.resolve_default_signer("User", "Administrator")

	def test_appointment_letter_is_signed_by_the_applicant(self):
		letter = frappe.get_doc({"doctype": "Appointment Letter", "applicant_email": "applicant@example.com"})
		signers = esignature._resolve_signers(letter, None)
		self.assertEqual(signers[0]["email"], "applicant@example.com")

	def test_download_before_signature_is_refused(self):
		with (
			patch.object(esignature, "is_available", return_value=True),
			patch.object(esignature, "_latest_envelope", return_value=None) as latest,
		):
			with self.assertRaises(frappe.DoesNotExistError):
				esignature.download_signed_document("Employment Contract", self.contract.name)
		self.assertEqual(latest.call_args.kwargs["statuses"], esignature.SIGNED_STATUSES)

	def test_download_of_an_unsignable_doctype_is_refused(self):
		with patch.object(esignature, "is_available", return_value=True):
			with self.assertRaises(frappe.PermissionError):
				esignature.download_signed_document("User", "Administrator")

	def test_user_outside_the_scope_reaches_nothing(self):
		"""A user who cannot read the HR document gets neither status, signer nor file."""
		frappe.set_user(make_user_without_hr_roles())
		with patch.object(esignature, "is_available", return_value=True):
			for method in (
				esignature.get_signature_status,
				esignature.get_envelope,
				esignature.resolve_default_signer,
				esignature.download_signed_document,
			):
				with self.subTest(method=method.__name__):
					with self.assertRaises(frappe.PermissionError):
						method("Employment Contract", self.contract.name)


def allow_read_only(doctype, ptype="read", *args, **kwargs):
	return ptype == "read"


def make_employment_contract():
	"""An Employment Contract of a fresh employee, with its masters, and that employee's email."""
	contract_type = "Test e-signature contract"
	if not frappe.db.exists("Employment Contract Type", contract_type):
		frappe.get_doc(
			{"doctype": "Employment Contract Type", "employment_contract_type": contract_type}
		).insert()

	designation = "Test e-signature designation"
	if not frappe.db.exists("Designation", designation):
		frappe.get_doc({"doctype": "Designation", "designation_name": designation}).insert()

	email = f"esign-{frappe.generate_hash(length=8)}@example.com"
	employee = make_employee(email, company="_Test Company")
	frappe.db.set_value("Employee", employee, "prefered_email", email)
	contract = frappe.get_doc(
		{
			"doctype": "Employment Contract",
			"employee": employee,
			"contract_type": contract_type,
			"designation": designation,
			"date_of_joining": frappe.utils.today(),
		}
	).insert()
	return contract, email


def make_user_without_hr_roles():
	email = f"esign-outsider-{frappe.generate_hash(length=8)}@example.com"
	frappe.get_doc(
		{"doctype": "User", "email": email, "first_name": "Outsider", "send_welcome_email": 0}
	).insert(ignore_permissions=True)
	return email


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
