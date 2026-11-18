# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Tests for the employee document vault, focused on who can see what.

Access is row-level, so both enforcement points are exercised: the permission
query condition that scopes list views, and the has_permission check that guards
a single record fetched directly.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

import erpnext

from hrms.hr.doctype.employee_vault_document.employee_vault_document import (
	get_expiring_documents,
	get_missing_mandatory_documents,
	get_permission_query_conditions,
	has_permission,
)
from hrms.tests.test_utils import create_company

PREFIX = "employee-document-test-"


def _company() -> str:
	if default := erpnext.get_default_company():
		return default
	if existing := frappe.get_all("Company", limit=1, pluck="name"):
		return existing[0]

	if not frappe.db.exists("UOM", "Unit"):
		frappe.get_doc({"doctype": "UOM", "uom_name": "Unit"}).insert(ignore_permissions=True)
	if not frappe.db.exists("Warehouse Type", "Transit"):
		frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(ignore_permissions=True)

	return create_company("Employee Document Test Company").name


def _user(email: str, roles: list[str]) -> str:
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email,
				"send_welcome_email": 0,
				"roles": [{"role": role} for role in roles],
			}
		).insert(ignore_permissions=True)
	return email


def _employee(first_name: str, company: str, user_id: str | None = None) -> str:
	existing = frappe.db.get_value("Employee", {"first_name": first_name})
	if existing:
		return existing

	if not frappe.db.exists("Gender", "Other"):
		frappe.get_doc({"doctype": "Gender", "gender": "Other"}).insert(ignore_permissions=True)

	return (
		frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": first_name,
				"company": company,
				"status": "Active",
				"gender": "Other",
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2015-01-01",
				"user_id": user_id,
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


def _document_type(name: str, side: str, mandatory: int = 0, expiry: int = 0) -> str:
	if not frappe.db.exists("Employee Document Type", name):
		frappe.get_doc(
			{
				"doctype": "Employee Document Type",
				"document_type": name,
				"side": side,
				"is_required": mandatory,
				"has_expiry": expiry,
			}
		).insert(ignore_permissions=True)
	return name


class TestEmployeeVaultDocument(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")

		cls.company = _company()

		cls.owner_user = _user(f"{PREFIX}owner@example.com", ["Employee"])
		cls.other_user = _user(f"{PREFIX}other@example.com", ["Employee"])
		cls.hr_user = _user(f"{PREFIX}hruser@example.com", ["Employee", "HR User"])
		cls.hr_manager = _user(f"{PREFIX}hrmanager@example.com", ["Employee", "HR Manager"])

		cls.owner_employee = _employee(f"{PREFIX}owner", cls.company, cls.owner_user)
		cls.other_employee = _employee(f"{PREFIX}other", cls.company, cls.other_user)

		cls.id_type = _document_type(f"{PREFIX}ID", "Employee", mandatory=1, expiry=1)
		cls.contract_type = _document_type(f"{PREFIX}Contract", "Employer")

		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")

	def _document(self, employee: str, doc_type: str, confidential: int = 0, valid_until=None):
		return frappe.get_doc(
			{
				"doctype": "Employee Vault Document",
				"employee": employee,
				"document_type": doc_type,
				"file": "/files/placeholder.pdf",
				"is_confidential": confidential,
				"valid_until": valid_until,
			}
		).insert(ignore_permissions=True)

	# -- side and metadata --------------------------------------------------

	def test_side_is_taken_from_the_document_type(self):
		employee_side = self._document(self.owner_employee, self.id_type)
		employer_side = self._document(self.owner_employee, self.contract_type)
		self.assertEqual(employee_side.side, "Employee")
		self.assertEqual(employer_side.side, "Employer")

	def test_uploader_is_recorded(self):
		doc = self._document(self.owner_employee, self.id_type)
		self.assertEqual(doc.uploaded_by, "Administrator")

	def test_validity_period_must_be_ordered(self):
		doc = frappe.get_doc(
			{
				"doctype": "Employee Vault Document",
				"employee": self.owner_employee,
				"document_type": self.id_type,
				"file": "/files/placeholder.pdf",
				"valid_from": "2026-12-31",
				"valid_until": "2026-01-01",
			}
		)
		self.assertRaises(frappe.ValidationError, doc.insert)

	# -- query conditions (list views) --------------------------------------

	def test_hr_manager_sees_everything(self):
		frappe.set_user(self.hr_manager)
		self.assertEqual(get_permission_query_conditions(), "")

	def test_hr_user_is_excluded_from_confidential_documents(self):
		frappe.set_user(self.hr_user)
		condition = get_permission_query_conditions()
		self.assertIn("is_confidential", condition)

	def test_employee_condition_is_scoped_to_their_own_file(self):
		frappe.set_user(self.owner_user)
		condition = get_permission_query_conditions()
		self.assertIn(self.owner_employee, condition)
		self.assertIn("is_confidential", condition)

	def test_user_without_an_employee_record_sees_nothing(self):
		stranger = _user(f"{PREFIX}stranger@example.com", ["Employee"])
		frappe.set_user(stranger)
		self.assertEqual(get_permission_query_conditions(), "1 = 0")

	# -- has_permission (single record) -------------------------------------

	def test_employee_can_read_their_own_document(self):
		doc = self._document(self.owner_employee, self.id_type)
		frappe.set_user(self.owner_user)
		self.assertTrue(has_permission(doc, "read"))

	def test_employee_cannot_read_someone_elses_document(self):
		doc = self._document(self.other_employee, self.id_type)
		frappe.set_user(self.owner_user)
		self.assertFalse(has_permission(doc, "read"))

	def test_employee_cannot_read_a_confidential_document_about_themselves(self):
		doc = self._document(self.owner_employee, self.contract_type, confidential=1)
		frappe.set_user(self.owner_user)
		self.assertFalse(has_permission(doc, "read"))

	def test_employee_cannot_rewrite_their_own_file(self):
		"""The vault is a record: an employee files documents but does not edit them."""
		doc = self._document(self.owner_employee, self.id_type)
		frappe.set_user(self.owner_user)
		self.assertTrue(has_permission(doc, "create"))
		self.assertFalse(has_permission(doc, "write"))
		self.assertFalse(has_permission(doc, "delete"))

	def test_hr_user_blocked_from_confidential_but_allowed_otherwise(self):
		confidential = self._document(self.owner_employee, self.contract_type, confidential=1)
		ordinary = self._document(self.other_employee, self.contract_type)
		frappe.set_user(self.hr_user)
		self.assertFalse(has_permission(confidential, "read"))
		self.assertTrue(has_permission(ordinary, "read"))

	def test_hr_manager_reads_confidential_documents(self):
		doc = self._document(self.owner_employee, self.contract_type, confidential=1)
		frappe.set_user(self.hr_manager)
		self.assertTrue(has_permission(doc, "read"))

	# -- employee-side guards on write --------------------------------------

	def test_employee_cannot_file_against_another_employee(self):
		frappe.set_user(self.owner_user)
		doc = frappe.get_doc(
			{
				"doctype": "Employee Vault Document",
				"employee": self.other_employee,
				"document_type": self.id_type,
				"file": "/files/placeholder.pdf",
			}
		)
		self.assertRaises(frappe.PermissionError, doc.insert)

	def test_employee_cannot_mark_a_document_confidential(self):
		frappe.set_user(self.owner_user)
		doc = frappe.get_doc(
			{
				"doctype": "Employee Vault Document",
				"employee": self.owner_employee,
				"document_type": self.id_type,
				"file": "/files/placeholder.pdf",
				"is_confidential": 1,
			}
		)
		self.assertRaises(frappe.PermissionError, doc.insert)

	# -- compliance reporting -----------------------------------------------

	def test_missing_mandatory_documents_lists_what_is_absent(self):
		employee = _employee(f"{PREFIX}incomplete", self.company)
		missing = get_missing_mandatory_documents(employee)
		types_missing = {row["document_type"] for row in missing}
		self.assertIn(self.id_type, types_missing)

	def test_filing_a_document_clears_it_from_the_missing_list(self):
		employee = _employee(f"{PREFIX}completing", self.company)
		self.assertIn(
			self.id_type, {row["document_type"] for row in get_missing_mandatory_documents(employee)}
		)

		self._document(employee, self.id_type)
		self.assertNotIn(
			self.id_type, {row["document_type"] for row in get_missing_mandatory_documents(employee)}
		)

	def test_expiring_documents_are_reported_ahead_of_time(self):
		employee = _employee(f"{PREFIX}expiring", self.company)
		self._document(employee, self.id_type, valid_until=frappe.utils.add_days(frappe.utils.today(), 10))

		expiring = {row.employee for row in get_expiring_documents()}
		self.assertIn(employee, expiring)

	def test_documents_valid_well_into_the_future_are_not_reported(self):
		employee = _employee(f"{PREFIX}notexpiring", self.company)
		self._document(employee, self.id_type, valid_until=frappe.utils.add_days(frappe.utils.today(), 400))

		expiring = {row.employee for row in get_expiring_documents()}
		self.assertNotIn(employee, expiring)

	# -- HR gate on org-wide endpoints --------------------------------------

	def test_missing_mandatory_documents_hr(self):
		frappe.set_user(self.hr_user)
		# HR User may call the endpoint; result is a list (possibly empty).
		result = get_missing_mandatory_documents()
		self.assertIsInstance(result, list)

	def test_missing_mandatory_documents_employee(self):
		frappe.set_user(self.owner_user)
		with self.assertRaises(frappe.PermissionError):
			get_missing_mandatory_documents()

	def test_expiring_documents_hr(self):
		frappe.set_user(self.hr_user)
		# HR User may call the endpoint; result is a list (possibly empty).
		result = get_expiring_documents()
		self.assertIsInstance(result, list)

	def test_expiring_documents_employee(self):
		frappe.set_user(self.owner_user)
		with self.assertRaises(frappe.PermissionError):
			get_expiring_documents()
