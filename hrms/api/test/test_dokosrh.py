# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Tests for the Dokos RH (/dokosrh) employee-visibility scoping.

Administrator and HR roles see every employee; everyone else sees their own
Employee plus the whole reports_to subtree below them (the people they manage).
The drill-down endpoints authorise the caller against that visible set.
"""

from unittest.mock import Mock, patch

import frappe
from frappe.permissions import remove_user_permission
from frappe.tests.utils import FrappeTestCase

import erpnext

from hrms.api import get_leave_balance_map
from hrms.api.dokosrh_records import _RECORD_FIGURES, _record_child_table_descriptors
from hrms.api.dokosrh import (
	_AREA_FORM_DOCTYPES,
	apply_leave,
	_FILE_PANELS,
	_permission_count,
	create_expense_claim_ex,
	get_approvals_inbox,
	get_attendance_summary,
	get_checkin_status,
	get_dashboard,
	get_doctype_form_fields,
	get_employee_file,
	get_employee_file_tab,
	get_employee_user_roles,
	get_employees,
	get_expense_claims,
	get_expenses_summary,
	get_hr_documents,
	get_hr_documents_overview,
	get_hr_summary,
	get_job_openings,
	get_leaves_summary,
	get_lifecycle_summary,
	get_list_view_fields,
	get_my_documents,
	get_my_training,
	get_onboarding_dashboard,
	get_org_children,
	get_people_summary,
	get_performance_dashboard,
	get_performance_summary,
	get_profile_settings,
	get_recruitment_pipeline,
	get_record,
	get_record_comments,
	get_record_figures,
	get_recruitment_summary,
	get_single_settings,
	get_training_program_detail,
	get_skill_gap,
	get_skills_summary,
	save_area_doc,
	save_profile_settings,
	save_single_settings,
	set_employee_user_roles,
	set_reports_to,
)
from hrms.api import (
	get_holidays_for_employee,
	get_leave_applications,
)
from hrms.hr.doctype.employee_vault_document.employee_vault_document import (
	get_missing_mandatory_documents,
)

from hrms.api.security_utils import (
	_assert_can_view_employee,
	_explicit_user_roles,
	_sees_all_employees,
	_visible_employee_names,
)
from hrms.hr.doctype.employee_vault_document.employee_vault_document import remind_missing_document
from hrms.tests.test_utils import create_company, ensure_expense_claim_setup, ensure_manager_role

PREFIX = "dokosrh-test-"


class TestCheckinStatus(FrappeTestCase):
	def test_status_reports_when_geolocation_is_required(self):
		with (
			patch("hrms.api.dokosrh.frappe.db.get_single_value", side_effect=[1, 1]),
			patch("hrms.api.dokosrh._session_employee", return_value=None),
		):
			status = get_checkin_status()

		self.assertTrue(status["allowed"])
		self.assertTrue(status["geolocation_required"])


class TestApprovalsInboxPartialLoad(FrappeTestCase):
	def test_failed_category_is_reported_and_successful_rows_are_kept(self):
		with (
			patch("hrms.api.dokosrh._session_employee", return_value=None),
			patch(
				"hrms.api.dokosrh.get_leave_applications",
				return_value=[{"name": "LEAVE-1", "employee": "EMP-1", "leave_type": "Casual Leave"}],
			),
			patch("hrms.api.dokosrh.get_expense_claims", side_effect=RuntimeError("private details")),
			patch("hrms.api.dokosrh.get_shift_requests", return_value=[]),
			patch("hrms.api.dokosrh.get_attendance_requests", return_value=[]),
			patch("hrms.api.dokosrh.get_training_requests_awaiting_decision", return_value=[]),
			patch("hrms.api.dokosrh.frappe.logger") as logger,
		):
			result = get_approvals_inbox()

		self.assertFalse(result["complete"])
		self.assertEqual(result["failed_categories"], ["expense_claims"])
		self.assertEqual([row["name"] for row in result["items"]], ["LEAVE-1"])
		self.assertNotIn("private details", str(result))
		logger.return_value.exception.assert_called_once()

	def test_successful_categories_report_a_complete_inbox(self):
		with (
			patch("hrms.api.dokosrh._session_employee", return_value=None),
			patch("hrms.api.dokosrh.get_leave_applications", return_value=[]),
			patch("hrms.api.dokosrh.get_expense_claims", return_value=[]),
			patch("hrms.api.dokosrh.get_shift_requests", return_value=[]),
			patch("hrms.api.dokosrh.get_attendance_requests", return_value=[]),
			patch("hrms.api.dokosrh.get_training_requests_awaiting_decision", return_value=[]),
		):
			result = get_approvals_inbox()

		self.assertTrue(result["complete"])
		self.assertEqual(result["failed_categories"], [])
		self.assertEqual(result["items"], [])


class TestApplyLeave(FrappeTestCase):
	def test_half_day_type_is_forwarded_for_real_leave_dates(self):
		doc = Mock()
		with (
			patch("hrms.api.dokosrh._require_employee", return_value="EMP-1"),
			patch("hrms.api.dokosrh.frappe.db.get_value", return_value="Company"),
			patch("hrms.api.dokosrh.get_employee_leave_approver", return_value="manager@example.com"),
			patch("hrms.api.dokosrh._validate_requested_approver", return_value="manager@example.com"),
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=doc) as get_doc,
		):
			apply_leave(
				leave_type="Paid Leave",
				from_date="2026-11-30",
				to_date="2026-11-30",
				half_day=1,
				half_day_type="Early Departure",
			)

		payload = get_doc.call_args.args[0]
		self.assertEqual(payload["from_date"], "2026-11-30")
		self.assertEqual(payload["to_date"], "2026-11-30")
		self.assertEqual(payload["half_day_date"], "2026-11-30")
		self.assertEqual(payload["half_day_type"], "Early Departure")


def _company() -> str:
	"""A company to hang test employees off, created if the site has none.

	CI runs the suite with --lightmode, which skips the before_tests hook, so no
	setup wizard runs and the site has no Company at all. This module sorts ahead
	of the rest of the suite and is the first to need one, so it cannot assume a
	previous test file left one behind.
	"""
	if default := erpnext.get_default_company():
		return default

	if existing := frappe.get_all("Company", limit=1, pluck="name"):
		return existing[0]

	# Company defaults default_advance_received_uom to UOM "Unit", which only the
	# setup wizard creates -- so without it the insert fails its link check.
	if not frappe.db.exists("UOM", "Unit"):
		frappe.get_doc({"doctype": "UOM", "uom_name": "Unit"}).insert(ignore_permissions=True)

	# Company.on_update creates a "Goods In Transit" warehouse of type "Transit",
	# another Warehouse Type the setup wizard seeds -- absent here, so seed it too.
	if not frappe.db.exists("Warehouse Type", "Transit"):
		frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(ignore_permissions=True)

	# Use a dedicated name, NOT the default "_Test Company": setUpClass commits the
	# company, and erpnext.tests.utils' module-level bootstrap (imported later in the
	# same bucket) skips creating "_Test Company" if it already exists -- leaving its
	# Standard chart of accounts unbuilt and blowing up make_test_account down the line.
	return create_company("Dokos RH Test").name


def _designation() -> str:
	"""Ditto for Designation, which a bare site does not ship either."""
	existing = frappe.get_all("Designation", limit=1, pluck="name")
	if existing:
		return existing[0]

	return (
		frappe.get_doc({"doctype": "Designation", "designation_name": f"{PREFIX}designation"})
		.insert(ignore_permissions=True)
		.name
	)


def _ensure_holiday_list(company: str) -> str:
	"""A Holiday List covering the leave-application fixture dates, assigned to the company.

	LeaveApplication.validate() -> get_number_of_leave_days() requires a submitted
	Holiday List Assignment for the employee or their company on the leave dates;
	without one every Leave Application insert raises "No Holiday List was found".
	A single company-level assignment covers all employees created by this module.
	"""
	name = f"{PREFIX}holiday-list"
	if not frappe.db.exists("Holiday List", name):
		frappe.get_doc(
			{
				"doctype": "Holiday List",
				"holiday_list_name": name,
				"from_date": "2026-01-01",
				"to_date": "2026-12-31",
			}
		).insert(ignore_permissions=True)

	if not frappe.db.exists(
		"Holiday List Assignment", {"assigned_to": company, "from_date": "2026-01-01", "docstatus": 1}
	):
		hla = frappe.get_doc(
			{
				"doctype": "Holiday List Assignment",
				"applicable_for": "Company",
				"assigned_to": company,
				"holiday_list": name,
				"from_date": "2026-01-01",
			}
		).insert(ignore_permissions=True)
		hla.submit()
	return name


def _make_user(email: str, roles: list[str]) -> str:
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email,
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
	return email


def _make_employee(email: str, company: str, reports_to: str | None = None) -> str:
	existing = frappe.db.get_value("Employee", {"user_id": email})
	if existing:
		return existing

	# Gender is a mandatory link on Employee; "Other" is one more setup-wizard
	# fixture absent on a bare --lightmode site, so seed it before inserting.
	if not frappe.db.exists("Gender", "Other"):
		frappe.get_doc({"doctype": "Gender", "gender": "Other"}).insert(ignore_permissions=True)

	doc = frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": email,
			"company": company,
			"status": "Active",
			"gender": "Other",
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2015-01-01",
			"user_id": email,
			"reports_to": reports_to,
		}
	).insert(ignore_permissions=True)
	return doc.name


def _mandatory_document_type() -> str:
	"""A mandatory Employee-side document type, created if the site has none."""
	existing = frappe.db.get_value(
		"Employee Document Type",
		{"is_required": 1, "side": "Employee"},
		pluck="name",
	)
	if existing:
		return existing

	name = f"{PREFIX}mandatory-document"
	if not frappe.db.exists("Employee Document Type", name):
		frappe.get_doc(
			{
				"doctype": "Employee Document Type",
				"document_type": name,
				"side": "Employee",
				"is_required": 1,
			}
		).insert(ignore_permissions=True)
	return name


def _make_no_email_employee(company: str) -> str:
	"""An active employee with no user_id and no email on file."""
	existing = frappe.db.get_value("Employee", {"first_name": f"{PREFIX}No Email"})
	if existing:
		return existing

	if not frappe.db.exists("Gender", "Other"):
		frappe.get_doc({"doctype": "Gender", "gender": "Other"}).insert(ignore_permissions=True)

	doc = frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": f"{PREFIX}No Email",
			"company": company,
			"status": "Active",
			"gender": "Other",
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2015-01-01",
		}
	).insert(ignore_permissions=True)
	return doc.name


class TestDokosRHVisibility(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_manager_role()
		company = _company()

		# A non-HR management chain: mgr -> rep1 -> rep2, plus an unrelated leaf.
		# mgr_user now has "Manager" role to test role-based authorization (Option A)
		cls.mgr_user = _make_user(f"{PREFIX}mgr@example.com", ["Employee", "Manager"])
		cls.rep1_user = _make_user(f"{PREFIX}rep1@example.com", ["Employee"])
		cls.rep2_user = _make_user(f"{PREFIX}rep2@example.com", ["Employee"])
		cls.other_user = _make_user(f"{PREFIX}other@example.com", ["Employee"])
		cls.hr_user = _make_user(f"{PREFIX}hr@example.com", ["Employee", "HR User"])
		cls.hr_manager_user = _make_user(f"{PREFIX}hrmgr@example.com", ["Employee", "HR Manager"])

		cls.mgr = _make_employee(cls.mgr_user, company)
		cls.rep1 = _make_employee(cls.rep1_user, company, reports_to=cls.mgr)
		cls.rep2 = _make_employee(cls.rep2_user, company, reports_to=cls.rep1)
		cls.other = _make_employee(cls.other_user, company)
		cls.hr = _make_employee(cls.hr_user, company)
		cls.hr_manager = _make_employee(cls.hr_manager_user, company)

		# Employee creation auto-creates an Employee User Permission restricting
		# frappe-level reads to one's own record (create_user_permission=1 by
		# default). The HR approval-inbox test needs the HR User role's global
		# Leave Application read to actually apply, so drop it for the HR user
		# only. Self-service tests filter by employee explicitly and are
		# unaffected; every other employee keeps the restriction.
		# Guarded for setUpClass re-runs on the same site (already removed).
		if frappe.db.exists(
			"User Permission", {"user": cls.hr_user, "allow": "Employee", "for_value": cls.hr}
		):
			remove_user_permission("Employee", cls.hr, cls.hr_user)

		# Create leave applications for each employee (approved + pending)
		cls._create_test_leave_applications(company)

		frappe.db.commit()  # nosemgrep

	@classmethod
	def _create_test_leave_applications(cls, company: str) -> None:
		"""Create approved and pending leave applications for all test employees."""
		# Leave validation resolves holidays through a submitted Holiday List
		# Assignment (employee or company); without one every insert below raises
		# "No Holiday List was found". Assigned at company level so it covers all
		# employees of this fixture for the whole 2026 leave period.
		_ensure_holiday_list(company)
		# Idempotent fixture: setUpClass commits, so a re-run on the same site
		# must reuse the previous run's docs instead of re-inserting them
		# (DuplicateEntryError on Leave Type, overlap errors on Allocation /
		# Application). On a fresh CI site every guard misses and the fixture
		# is created exactly as before.
		lt_name = f"{PREFIX}LT"
		if frappe.db.exists("Leave Type", lt_name):
			lt = frappe.get_doc("Leave Type", lt_name)
		else:
			lt = frappe.get_doc({"doctype": "Leave Type", "leave_type_name": lt_name}).insert(
				ignore_permissions=True
			)
		for emp in [cls.mgr, cls.rep1, cls.rep2, cls.other, cls.hr, cls.hr_manager]:
			# Create leave allocation for the employee covering the test period.
			# Autonomous fixture for --lightmode CI (no before_tests data):
			# covers both Leave Applications below (2026-01-15/20 and 2026-02-15/20),
			# so validate_dates_across_allocation() passes without touching prod logic.
			# Pattern: draft insert() then submit() (cf. make_allocation_record) —
			# insert() with docstatus=1 already runs the submit path, so it must
			# not be followed by a second submit().
			if not frappe.db.exists(
				"Leave Allocation",
				{
					"employee": emp,
					"leave_type": lt.name,
					"from_date": "2026-01-01",
					"to_date": "2026-12-31",
					"docstatus": 1,
				},
			):
				allocation = frappe.get_doc({
					"doctype": "Leave Allocation",
					"employee": emp,
					"leave_type": lt.name,
					"from_date": "2026-01-01",
					"to_date": "2026-12-31",
					"new_leaves_allocated": 30,
				}).insert(ignore_permissions=True)
				allocation.submit()

			# Approved leave
			if not frappe.db.exists(
				"Leave Application",
				{
					"employee": emp,
					"leave_type": lt.name,
					"from_date": "2026-01-15",
					"docstatus": ["!=", 2],
				},
			):
				la = frappe.get_doc({
					"doctype": "Leave Application",
					"employee": emp,
					"leave_type": lt.name,
					"from_date": "2026-01-15",
					"to_date": "2026-01-20",
					"status": "Approved",
				}).insert(ignore_permissions=True)
				la.submit()
			# Pending leave
			if not frappe.db.exists(
				"Leave Application",
				{
					"employee": emp,
					"leave_type": lt.name,
					"from_date": "2026-02-15",
					"docstatus": ["!=", 2],
				},
			):
				frappe.get_doc({
					"doctype": "Leave Application",
					"employee": emp,
					"leave_type": lt.name,
					"from_date": "2026-02-15",
					"to_date": "2026-02-20",
					"status": "Open",
					"docstatus": 0,
				}).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.set_user("Administrator")

	# -- "sees all" gate -----------------------------------------------------

	def test_administrator_sees_all(self):
		frappe.set_user("Administrator")
		self.assertTrue(_sees_all_employees())
		self.assertIsNone(_visible_employee_names())

	def test_hr_sees_all(self):
		frappe.set_user(self.hr_user)
		self.assertTrue(_sees_all_employees())
		self.assertIsNone(_visible_employee_names())

	def test_performance_counts_match_permission_filtered_lists(self):
		"""HR counters use the same company and row permissions as Performance lists."""
		frappe.set_user(self.hr_user)
		filters = {"docstatus": 0}
		visible_appraisals = frappe.get_list("Appraisal", filters=filters, pluck="name", limit=1000)
		self.assertEqual(_permission_count("Appraisal", filters), len(visible_appraisals))
		self.assertEqual(_permission_count("Appraisal", {"name": "__no_such_appraisal__"}), 0)

		dashboard = get_performance_dashboard()
		self.assertEqual(dashboard["stats"]["open_appraisals"], len(visible_appraisals))
		visible_employees = set(frappe.get_list("Employee", pluck="name", limit=1000))
		self.assertTrue(all(row["employee"] in visible_employees for row in dashboard["professional_reviews"]))

	def test_manager_does_not_see_all(self):
		frappe.set_user(self.mgr_user)
		self.assertFalse(_sees_all_employees())

	# -- subtree scoping -----------------------------------------------------

	def test_manager_sees_whole_subtree(self):
		frappe.set_user(self.mgr_user)
		visible = set(_visible_employee_names())
		self.assertEqual(visible, {self.mgr, self.rep1, self.rep2})
		self.assertNotIn(self.other, visible)

	def test_leaf_sees_only_self(self):
		frappe.set_user(self.rep2_user)
		self.assertEqual(_visible_employee_names(), [self.rep2])

	def test_get_employees_is_scoped(self):
		frappe.set_user(self.mgr_user)
		names = {e["name"] for e in get_employees()}
		self.assertEqual(names, {self.mgr, self.rep1, self.rep2})

	def test_get_employees_unscoped_for_hr(self):
		frappe.set_user(self.hr_user)
		names = {e["name"] for e in get_employees()}
		self.assertTrue({self.mgr, self.rep1, self.rep2, self.other, self.hr} <= names)

	def test_get_employees_applies_filters(self):
		frappe.set_user(self.hr_user)
		self.assertEqual(get_employees({"status": "Inactive"}), [])

	def test_get_employees_rejects_invalid_filter(self):
		frappe.set_user(self.hr_user)
		with self.assertRaises(frappe.PermissionError):get_employees({"name": self.other})

    # -- drill-down authorisation -------------------------------------------

	def test_assert_can_view_subordinate(self):
		frappe.set_user(self.mgr_user)
		_assert_can_view_employee(self.rep2)  # should not raise

	def test_assert_cannot_view_unrelated(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			_assert_can_view_employee(self.other)

	# -- employee file -------------------------------------------------------

	def test_employee_file_manifest_shape(self):
		frappe.set_user(self.mgr_user)
		manifest = get_employee_file(self.rep1)
		self.assertEqual(manifest["employee"]["name"], self.rep1)
		for key in ("manager", "direct_reports", "tabs", "can_edit"):
			self.assertIn(key, manifest)
		keys = [t["key"] for t in manifest["tabs"]]
		self.assertIn("overview", keys)
		self.assertIn("leave", keys)

	def test_employee_file_blocks_unrelated(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			get_employee_file(self.other)
		with self.assertRaises(frappe.PermissionError):
			get_employee_file_tab(self.other, "leave")

	def test_employee_file_tab_rejects_unknown_key(self):
		"""An unknown tab must be a permission error, not a KeyError/500."""
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			get_employee_file_tab(self.rep1, "salary")

	def test_employee_file_excludes_payroll(self):
		"""No Payroll doctype may be reachable through the file's panels.

		/dokosrh deliberately does not do payroll (France), so this is a product
		boundary, not a permission accident — assert it structurally.
		"""
		payroll = {
			"Salary Slip",
			"Salary Structure Assignment",
			"Additional Salary",
			"Employee Incentive",
			"Retention Bonus",
			"Gratuity",
			"Employee Benefit Claim",
			"Employee Benefit Application",
			"Employee Tax Exemption Declaration",
		}
		used = {spec["doctype"] for panels in _FILE_PANELS.values() for spec in panels}
		self.assertEqual(used & payroll, set())

	def test_employee_file_overview_hides_salary_fields(self):
		frappe.set_user("Administrator")
		sections = get_employee_file_tab(self.rep1, "overview")["sections"]
		fieldnames = {f["fieldname"] for s in sections for f in s["fields"]}
		for hidden in ("ctc", "salary_currency", "salary_mode", "bank_ac_no", "iban"):
			self.assertNotIn(hidden, fieldnames)

	def test_employee_file_grievances_hidden_from_subject(self):
		"""The subject of a grievance must not read it about themselves.

		_assert_can_view_employee returns True for your OWN record, so the tab has
		to be withheld explicitly rather than relying on the visibility rule.
		"""
		frappe.set_user(self.rep1_user)
		keys = [t["key"] for t in get_employee_file(self.rep1)["tabs"]]
		self.assertNotIn("grievances", keys)
		with self.assertRaises(frappe.PermissionError):
			get_employee_file_tab(self.rep1, "grievances")

	def test_employee_file_grievances_visible_to_manager_and_hr(self):
		frappe.set_user(self.mgr_user)
		self.assertIn("grievances", [t["key"] for t in get_employee_file(self.rep1)["tabs"]])
		frappe.set_user(self.hr_user)
		self.assertIn("grievances", [t["key"] for t in get_employee_file(self.hr)["tabs"]])

	def test_employee_file_panels_carry_columns(self):
		frappe.set_user(self.mgr_user)
		panels = get_employee_file_tab(self.rep1, "contract")["panels"]
		self.assertTrue(panels)
		for panel in panels:
			self.assertTrue(panel["columns"])
			# `name` is the row id, never a rendered column.
			self.assertNotIn("name", [c["fieldname"] for c in panel["columns"]])

	# -- record page ---------------------------------------------------------

	def test_get_record_employee_blocks_unrelated(self):
		"""The guard that makes get_record safe for Employee.

		Employee is in _AREA_FORM_DOCTYPES and its Frappe permissions are
		role-based, so without _RECORD_EXTRA_GUARDS a manager could read any
		employee's whole record — a hole the endpoint would have opened.
		"""
		frappe.set_user(self.mgr_user)
		self.assertEqual(get_record("Employee", self.rep1)["name"], self.rep1)
		with self.assertRaises(frappe.PermissionError):
			get_record("Employee", self.other)

	def test_save_area_doc_employee_blocks_unrelated(self):
		"""The write-side twin of the guard above."""
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			save_area_doc("Employee", self.other, {"designation": _designation()})

	def test_get_record_rejects_doctype_outside_allowlist(self):
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.PermissionError):
			get_record("Salary Slip", "whatever")

	def test_get_record_returns_sections_not_layout_breaks(self):
		frappe.set_user("Administrator")
		record = get_record("Employee", self.rep1)
		self.assertTrue(record["sections"])
		fieldtypes = {f["fieldtype"] for s in record["sections"] for f in s["fields"]}
		self.assertEqual(fieldtypes & {"Section Break", "Column Break", "Tab Break"}, set())
		# Every section the client is asked to render has at least one field.
		for section in record["sections"]:
			self.assertTrue(section["fields"])

	def test_get_record_returns_docstatus_and_permissions(self):
		frappe.set_user("Administrator")
		record = get_record("Employee", self.rep1)
		self.assertEqual(record["docstatus"], 0)
		self.assertIn("modified", record)
		for key in ("read", "write", "submit", "cancel", "delete"):
			self.assertIn(key, record["permissions"])
		# Employee is not submittable, so submit/cancel must be False, not absent.
		self.assertFalse(record["permissions"]["submit"])
		self.assertFalse(record["permissions"]["cancel"])

	def test_get_record_marks_display_only_fields_not_editable(self):
		"""Guards against re-narrowing _DISPLAY_FIELD_TYPES back to the editable set.

		`bio` is a Text Editor: the create/edit dialog's _EDITABLE_FIELD_TYPES drops
		it entirely, but a record page must still SHOW it — read-only, because the
		SPA has no rich-text editor.
		"""
		frappe.set_user("Administrator")
		record = get_record("Employee", self.rep1)
		fields = {f["fieldname"]: f for s in record["sections"] for f in s["fields"]}
		self.assertIn("bio", fields)
		self.assertEqual(fields["bio"]["fieldtype"], "Text Editor")
		self.assertFalse(fields["bio"]["editable"])
		self.assertTrue(fields["employee_name"]["editable"])

	def test_get_record_omits_hidden_fields(self):
		"""Employee.image is hidden:1 (it renders as the avatar, not as a field)."""
		frappe.set_user("Administrator")
		record = get_record("Employee", self.rep1)
		fieldnames = {f["fieldname"] for s in record["sections"] for f in s["fields"]}
		self.assertNotIn("image", fieldnames)

	def test_save_area_doc_rejects_stale_modified(self):
		frappe.set_user("Administrator")
		record = get_record("Employee", self.rep1)
		save_area_doc("Employee", self.rep1, {"designation": _designation()}, modified=record["modified"])
		with self.assertRaises(frappe.TimestampMismatchError):
			save_area_doc("Employee", self.rep1, {"designation": _designation()}, modified=record["modified"])

	def test_save_area_doc_without_modified_still_saves(self):
		"""Back-compat: the create/edit dialog sends no concurrency token."""
		frappe.set_user("Administrator")
		result = save_area_doc("Employee", self.rep1, {"designation": _designation()})
		self.assertEqual(result["name"], self.rep1)
		self.assertIn("modified", result)

	def test_record_figures_empty_for_uncurated_doctype(self):
		frappe.set_user("Administrator")
		self.assertEqual(get_record_figures("Employee", self.rep1), {})

	def test_record_figures_rejects_doctype_outside_allowlist(self):
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.PermissionError):
			get_record_figures("Salary Slip", "whatever")

	def test_every_figure_provider_is_allow_listed(self):
		"""A provider for a doctype outside the allow-list is unreachable dead code.

		get_record_figures gates on _AREA_FORM_DOCTYPES before dispatching, so a
		provider keyed on anything else would silently never run.
		"""
		unreachable = set(_RECORD_FIGURES) - set(_AREA_FORM_DOCTYPES)
		self.assertEqual(unreachable, set())

	def test_figure_providers_survive_a_bare_record(self):
		"""Each provider must cope with a record whose related data is all empty.

		They fan out over other doctypes, so the empty case is the common one on a
		fresh site — and a raise here blanks the figure row on a real page.
		"""
		frappe.set_user("Administrator")
		for doctype, provider in _RECORD_FIGURES.items():
			name = frappe.db.get_value(doctype, {}, "name")
			if not name:
				continue
			with self.subTest(doctype=doctype):
				self.assertIsInstance(provider(name), dict)

	# -- org chart -----------------------------------------------------------

	def test_org_root_is_self_for_manager(self):
		frappe.set_user(self.mgr_user)
		roots = get_org_children()
		self.assertEqual([r["id"] for r in roots], [self.mgr])
		self.assertTrue(roots[0]["expandable"])

	def test_org_expand_returns_direct_reports(self):
		frappe.set_user(self.mgr_user)
		kids = get_org_children(parent=self.mgr)
		self.assertEqual([k["id"] for k in kids], [self.rep1])

	def test_org_expand_unrelated_parent_blocked(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			get_org_children(parent=self.other)

	# -- leave-balance IDOR guard -------------------------------------------

	def test_leave_balance_explicit_subordinate_allowed(self):
		frappe.set_user(self.mgr_user)
		# Should authorise (subordinate) and return a dict, not raise PermissionError.
		self.assertIsInstance(get_leave_balance_map(self.rep1), dict)

	def test_leave_balance_explicit_unrelated_blocked(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			get_leave_balance_map(self.other)

	# -- get_leave_applications self-service scoping --------------------------

	def test_leave_applications_self_service_regular_employee(self):
		"""Regular employee sees only their own leave applications (approved + pending)."""
		frappe.set_user(self.rep2_user)
		leaves = get_leave_applications()
		# Should only see rep2's leaves (2: one approved, one open)
		self.assertEqual(len(leaves), 2)
		for leave in leaves:
			self.assertEqual(leave["employee"], self.rep2)

	def test_leave_applications_self_service_hr_user(self):
		"""HR User sees only their own leave applications on self-service endpoint, NOT all employees."""
		frappe.set_user(self.hr_user)
		leaves = get_leave_applications()
		# Should only see HR's own leaves (2), NOT all employees' leaves
		self.assertEqual(len(leaves), 2)
		for leave in leaves:
			self.assertEqual(leave["employee"], self.hr)

	def test_leave_applications_self_service_hr_manager(self):
		"""HR Manager sees only their own leave applications on self-service endpoint."""
		frappe.set_user(self.hr_manager_user)
		leaves = get_leave_applications()
		# Should only see HR Manager's own leaves (2), NOT all employees' leaves
		self.assertEqual(len(leaves), 2)
		for leave in leaves:
			self.assertEqual(leave["employee"], self.hr_manager)

	def test_leave_applications_self_service_includes_pending(self):
		"""Self-service includes pending (Open) applications, not just approved."""
		frappe.set_user(self.rep2_user)
		leaves = get_leave_applications()
		statuses = {leave["status"] for leave in leaves}
		self.assertIn("Approved", statuses)
		self.assertIn("Open", statuses)

	def test_leave_applications_for_approval_hr_user_sees_team(self):
		"""HR User with for_approval=True sees pending applications for their team (approval inbox)."""
		frappe.set_user(self.hr_user)
		# HR User can see all pending applications when for_approval=True.
		# The employee must be passed explicitly: get_filters() only excludes
		# the given employee, and None is a no-op (it does NOT default to the
		# session user in for_approval mode, unlike self-service mode).
		leaves = get_leave_applications(self.hr, for_approval=True)
		# Should see pending (Open) applications from all employees (6 employees * 1 open each = 6)
		# But exclude their own (since employee != session_employee in for_approval mode)
		self.assertGreaterEqual(len(leaves), 5)
		for leave in leaves:
			self.assertEqual(leave["status"], "Open")
			self.assertNotEqual(leave["employee"], self.hr)

	# -- dashboard team overview --------------------------------------------

	def test_dashboard_team_for_admin(self):
		frappe.set_user("Administrator")
		team = get_dashboard()["team"]
		self.assertIsNotNone(team)
		self.assertTrue(team["is_manager_view"])
		self.assertGreaterEqual(team["headcount"], 5)
		self.assertIn("on_leave_today", team)

	def test_dashboard_team_for_manager(self):
		frappe.set_user(self.mgr_user)
		team = get_dashboard()["team"]
		self.assertIsNotNone(team)
		self.assertTrue(team["is_manager_view"])
		# Manager sees their own subtree: mgr + rep1 + rep2.
		self.assertEqual(team["headcount"], 3)

	def test_dashboard_no_team_for_leaf(self):
		frappe.set_user(self.rep2_user)
		self.assertIsNone(get_dashboard()["team"])

	# -- get_my_training ------------------------------------------------------

	def test_get_my_training_no_employee(self):
		"""User without linked Employee must get PermissionError."""
		user = _make_user(f"{PREFIX}noemp2@example.com", ["Employee"])
		frappe.set_user(user)
		with self.assertRaises(frappe.PermissionError):
			get_my_training()

	def test_get_my_training_with_employee(self):
		"""Employee gets their training journey (empty if no trainings)."""
		frappe.set_user(self.mgr_user)
		result = get_my_training()
		self.assertIsNotNone(result["employee"])
		self.assertEqual(result["employee"]["name"], self.mgr)
		self.assertIn("upcoming", result)
		self.assertIn("ongoing", result)
		self.assertIn("completed", result)
		self.assertIn("stats", result)

	# -- set_reports_to (org-chart drag-and-drop) ---------------------------

	def test_set_reports_to_by_hr(self):
		frappe.set_user(self.hr_user)
		set_reports_to(self.rep2, self.mgr)
		self.assertEqual(frappe.db.get_value("Employee", self.rep2, "reports_to"), self.mgr)

	def test_set_reports_to_clear_promotes_to_top(self):
		frappe.set_user(self.hr_user)
		set_reports_to(self.rep1, None)
		self.assertFalse(frappe.db.get_value("Employee", self.rep1, "reports_to"))

	def test_set_reports_to_blocked_for_non_hr(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			set_reports_to(self.rep1, self.other)

	def test_set_reports_to_rejects_self(self):
		frappe.set_user(self.hr_user)
		with self.assertRaises(frappe.ValidationError):
			set_reports_to(self.mgr, self.mgr)

	def test_set_reports_to_rejects_cycle(self):
		frappe.set_user(self.hr_user)
		# rep2 is a descendant of mgr; making mgr report to it would be cyclic.
		with self.assertRaises(frappe.ValidationError):
			set_reports_to(self.mgr, self.rep2)

	# -- My Profile settings dialog ------------------------------------------

	def test_get_profile_settings_shape(self):
		frappe.set_user(self.mgr_user)
		result = get_profile_settings()

		# User tab: curated fields present, with the computed/login fields locked.
		user_fields = {f["fieldname"]: f for f in result["user"]["fields"]}
		self.assertIn("first_name", user_fields)
		self.assertIn("bio", user_fields)
		self.assertTrue(user_fields["full_name"]["read_only"])
		self.assertTrue(user_fields["email"]["read_only"])

		# Employee tabs: one per Tab Break, each a {label, fields} dict with fields.
		self.assertEqual(result["employee_name"], self.mgr)
		self.assertIsInstance(result["employee_tabs"], list)
		self.assertTrue(result["employee_tabs"])
		first = result["employee_tabs"][0]
		self.assertIn("label", first)
		self.assertTrue(first["fields"])

	def test_get_profile_settings_no_employee(self):
		# A user with no linked Employee still gets the User tab, no employee tabs.
		user = _make_user(f"{PREFIX}noemp@example.com", ["Employee"])
		frappe.set_user(user)
		result = get_profile_settings()
		self.assertIsNone(result["employee_name"])
		self.assertEqual(result["employee_tabs"], [])
		self.assertTrue(result["user"]["fields"])

	def test_save_profile_settings_user(self):
		frappe.set_user(self.mgr_user)
		save_profile_settings(user_values={"bio": "On parental leave", "location": "Paris"})
		self.assertEqual(frappe.db.get_value("User", self.mgr_user, "bio"), "On parental leave")
		self.assertEqual(frappe.db.get_value("User", self.mgr_user, "location"), "Paris")

	def test_save_profile_settings_ignores_readonly_user(self):
		frappe.set_user(self.mgr_user)
		before = frappe.db.get_value("User", self.mgr_user, "email")
		save_profile_settings(user_values={"email": "hacked@example.com", "full_name": "HACKED"})
		self.assertEqual(frappe.db.get_value("User", self.mgr_user, "email"), before)
		self.assertNotEqual(frappe.db.get_value("User", self.mgr_user, "full_name"), "HACKED")

	def test_save_profile_settings_employee_writable(self):
		# HR User may write level-0 Employee fields on their own record.
		frappe.set_user(self.hr_user)
		save_profile_settings(employee_values={"cell_number": "0102030405"})
		self.assertEqual(frappe.db.get_value("Employee", self.hr, "cell_number"), "0102030405")

	def test_save_profile_settings_ignores_non_writable_employee(self):
		# A regular employee cannot write a restricted field like ctc via the dialog.
		frappe.set_user(self.mgr_user)
		before = frappe.db.get_value("Employee", self.mgr, "ctc")
		save_profile_settings(employee_values={"ctc": 999999})
		self.assertEqual(frappe.db.get_value("Employee", self.mgr, "ctc"), before)

	def test_save_profile_settings_targets_only_self(self):
		# The endpoint accepts no record id — it always operates on the session user.
		import inspect

		params = set(inspect.signature(save_profile_settings).parameters)
		self.assertEqual(params, {"user_values", "employee_values"})

	def test_job_openings_block_non_hr_even_with_sensitive_requested_fields(self):
		frappe.set_user("Administrator")
		opening = frappe.get_doc(
			{
				"doctype": "Job Opening",
				"job_title": f"{PREFIX}private-opening-{frappe.generate_hash(length=8)}",
				"designation": _designation(),
				"company": _company(),
				"status": "Open",
				"publish": 0,
				"publish_salary_range": 0,
				"lower_range": 125000,
				"upper_range": 150000,
			}
		).insert(ignore_permissions=True)

		try:
			frappe.set_user(self.rep1_user)
			with self.assertRaises(frappe.PermissionError):
				get_job_openings(
					filters={"name": opening.name},
					fields=["name", "lower_range", "upper_range", "staffing_plan"],
				)

			frappe.set_user(self.hr_user)
			result = get_job_openings(
				filters={"name": opening.name},
				fields=["name", "lower_range", "upper_range"],
			)
			self.assertEqual(len(result), 1)
			self.assertEqual(
				set(result[0]),
				{"name", "lower_range", "upper_range", "applicants_count"},
			)
			self.assertEqual(result[0]["name"], opening.name)
			self.assertEqual(result[0]["lower_range"], 125000)
			self.assertEqual(result[0]["upper_range"], 150000)
			self.assertEqual(result[0]["applicants_count"], 0)
			self.assertNotIn("staffing_plan", result[0])
			self.assertNotIn("publish_salary_range", result[0])
		finally:
			frappe.set_user("Administrator")

	def test_training_program_detail_requires_a_linked_employee(self):
		user = _make_user(
			f"{PREFIX}training-no-employee-{frappe.generate_hash(length=8)}@example.com",
			["Employee"],
		)
		try:
			frappe.set_user(user)
			with self.assertRaises(frappe.PermissionError):
				get_training_program_detail("TRAINING-PROGRAM-NOT-LOOKED-UP")
		finally:
			frappe.set_user("Administrator")

	def test_employee_can_read_scheduled_training_program_detail(self):
		frappe.set_user("Administrator")
		program = frappe.get_doc(
			{
				"doctype": "Training Program",
				"training_program": f"{PREFIX}program-{frappe.generate_hash(length=8)}",
				"status": "Scheduled",
				"company": _company(),
				"trainer_name": "Training Contact",
				"trainer_email": "trainer@example.com",
				"description": "Employee catalogue description",
			}
		).insert(ignore_permissions=True)

		try:
			frappe.set_user(self.mgr_user)
			result = get_training_program_detail(program.name)
			self.assertEqual(result["program"]["name"], program.name)
			self.assertEqual(result["program"]["trainer_email"], "trainer@example.com")
			self.assertIsInstance(result["upcoming_events"], list)
		finally:
			frappe.set_user("Administrator")


class TestDokosRHAreaEndpoints(FrappeTestCase):
	"""Generic area-page endpoints: form schema, Single settings, summaries.

	These are doctype-parameterised, so the key guarantee is the allow-list +
	permission gate: an arbitrary (non-HR) doctype can never be introspected or
	written, even by a caller (Administrator) who otherwise has permission on it.
	"""

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_timesheet_record_rows_keep_time_project_and_task_columns(self):
		table = {
			"fieldname": "time_logs",
			"child_doctype": "Timesheet Detail",
			"columns": [
				{"fieldname": name}
				for name in (
					"description", "task", "project", "hours", "to_time", "activity_type", "from_time"
				)
			],
			"rows": [{name: name for name in ("description", "task", "project", "hours", "to_time", "activity_type", "from_time")}],
		}
		result = _record_child_table_descriptors("Timesheet", None, None, [table])
		self.assertEqual(
			[column["fieldname"] for column in result[0]["columns"]],
			["activity_type", "from_time", "to_time", "hours", "project", "task", "description"],
		)
		self.assertEqual(
			set(result[0]["rows"][0]),
			{"activity_type", "from_time", "to_time", "hours", "project", "task", "description"},
		)
		self.assertEqual(result[0]["rows"][0]["project"], "project")
		self.assertEqual(result[0]["rows"][0]["task"], "task")

	# -- get_doctype_form_fields --------------------------------------------

	def test_form_fields_for_allowed_doctype(self):
		frappe.set_user("Administrator")
		result = get_doctype_form_fields("Job Opening")
		self.assertEqual(result["doctype"], "Job Opening")
		names = {f["fieldname"] for f in result["fields"]}
		# Editable fields present; layout/table fields excluded.
		self.assertIn("job_title", names)
		self.assertIn("designation", names)
		self.assertNotIn("description", names)  # Text Editor is not an editable type
		# status is hidden:1 (toggled via the desk Close/Reopen button, not typed in directly).
		self.assertNotIn("status", names)

	def test_form_fields_seeds_values_for_edit(self):
		frappe.set_user("Administrator")
		opening = frappe.get_doc(
			{
				"doctype": "Job Opening",
				"job_title": f"{PREFIX}opening",
				"designation": _designation(),
				"company": _company(),
				"status": "Open",
			}
		).insert(ignore_permissions=True)
		result = get_doctype_form_fields("Job Opening", opening.name)
		values = {f["fieldname"]: f["value"] for f in result["fields"]}
		self.assertEqual(values["job_title"], f"{PREFIX}opening")

	def test_form_fields_rejects_doctype_outside_allowlist(self):
		# Administrator HAS read permission on User, so only the allow-list can block it.
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.PermissionError):
			get_doctype_form_fields("User")

	# -- get_list_view_fields ------------------------------------------------

	def test_list_view_fields_are_wider_than_the_form_schema(self):
		"""A list may filter on what no dialog will ever let you type into."""
		frappe.set_user("Administrator")
		result = get_list_view_fields("Job Opening")
		self.assertEqual(result["doctype"], "Job Opening")
		names = {f["fieldname"] for f in result["fields"]}
		self.assertIn("job_title", names)
		# A Text Editor: excluded from the form schema, filterable here.
		self.assertIn("description", names)
		# Layout breaks, child tables and hidden fields are never queryable.
		self.assertNotIn("section_break_6", names)
		self.assertNotIn("status", names)
		for field in result["fields"]:
			self.assertNotIn(field["fieldtype"], ("Section Break", "Column Break", "Tab Break", "Table"))

	def test_list_view_fields_offer_the_standard_columns(self):
		frappe.set_user("Administrator")
		names = {f["fieldname"] for f in get_list_view_fields("Job Opening")["fields"]}
		for fieldname in ("name", "owner", "creation", "modified"):
			self.assertIn(fieldname, names)

	def test_list_view_fields_bound_the_search_columns(self):
		"""Search LIKEs every column it is given, so the set stays short and starts at name."""
		frappe.set_user("Administrator")
		search_fields = get_list_view_fields("Job Opening")["search_fields"]
		self.assertEqual(search_fields[0], "name")
		self.assertLessEqual(len(search_fields), 6)
		self.assertEqual(len(search_fields), len(set(search_fields)))

	def test_list_view_fields_rejects_doctype_outside_allowlist(self):
		# Administrator HAS read permission on User, so only the allow-list can block it.
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.PermissionError):
			get_list_view_fields("User")

	# -- Single settings -----------------------------------------------------

	def test_single_settings_for_allowed_doctype(self):
		frappe.set_user("Administrator")
		result = get_single_settings("HR Settings")
		self.assertEqual(result["doctype"], "HR Settings")
		self.assertTrue(result["fields"])

	def test_single_settings_rejects_doctype_outside_allowlist(self):
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.PermissionError):
			get_single_settings("System Settings")

	def test_save_single_settings_writes_allowed_field(self):
		frappe.set_user("Administrator")
		save_single_settings("HR Settings", values={"standard_working_hours": 7})
		self.assertEqual(frappe.db.get_single_value("HR Settings", "standard_working_hours"), 7)

	def test_save_single_settings_rejects_doctype_outside_allowlist(self):
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.PermissionError):
			save_single_settings("System Settings", values={"time_zone": "UTC"})

	# -- Recruitment summary -------------------------------------------------

	def test_recruitment_summary_shape(self):
		frappe.set_user("Administrator")
		summary = get_recruitment_summary()
		for key in (
			"open_openings",
			"applicants_this_month",
			"interviews_next_7_days",
			"offers_awaiting_response",
		):
			self.assertIn(key, summary)
			self.assertIsInstance(summary[key], int)

	def test_leaves_summary_shape(self):
		frappe.set_user("Administrator")
		summary = get_leaves_summary()
		for key in (
			"on_leave_today",
			"pending_applications",
			"allocations_this_month",
			"encashments_this_month",
		):
			self.assertIn(key, summary)
			self.assertIsInstance(summary[key], int)

	def test_attendance_summary_shape(self):
		frappe.set_user("Administrator")
		summary = get_attendance_summary()
		for key in ("present_today", "absent_today", "pending_requests", "checkins_today"):
			self.assertIn(key, summary)
			self.assertIsInstance(summary[key], int)

	def test_people_summary_shape(self):
		frappe.set_user("Administrator")
		summary = get_people_summary()
		for key in ("total_employees", "departments", "designations", "new_this_year"):
			self.assertIn(key, summary)
			self.assertIsInstance(summary[key], int)

	def test_expenses_summary_shape(self):
		frappe.set_user("Administrator")
		summary = get_expenses_summary()
		for key in ("pending_claims", "approved_this_month", "advances_this_month", "travel_pending"):
			self.assertIn(key, summary)
			self.assertIsInstance(summary[key], int)

	def test_lifecycle_summary_shape(self):
		frappe.set_user("Administrator")
		summary = get_lifecycle_summary()
		for key in (
			"new_hires_this_year",
			"separations_this_year",
			"grievances_open",
			"trainings_this_month",
		):
			self.assertIn(key, summary)
			self.assertIsInstance(summary[key], int)

	def test_performance_summary_shape(self):
		frappe.set_user("Administrator")
		summary = get_performance_summary()
		for key in (
			"active_appraisals",
			"goals_in_progress",
			"feedback_this_month",
			"appraisal_cycles",
			"campaigns_in_progress",
			"professional_reviews_overdue",
		):
			self.assertIn(key, summary)
			self.assertIsInstance(summary[key], int)

	def test_performance_dashboard_lists_due_reviews(self):
		"""The professional-review report returns plain dicts, not frappe._dict rows."""
		_make_employee(_make_user(f"{PREFIX}review-due@example.com", ["Employee"]), _company())
		frappe.set_user("Administrator")
		dashboard = get_performance_dashboard()
		stats = dashboard["stats"]
		pending_feedback = frappe.get_list(
			"Employee Performance Feedback",
			filters={"docstatus": 0},
			fields=["name"],
			limit_page_length=0,
		)
		self.assertEqual(stats["pending_feedback"], len(pending_feedback))
		# Joined in 2015 with no review: the biennial professional review is overdue.
		self.assertGreaterEqual(stats["professional_reviews_overdue"], 1)
		self.assertGreaterEqual(stats["professional_reviews_due"], stats["professional_reviews_overdue"])
		self.assertLessEqual(len(dashboard["professional_reviews"]), 8)

	def test_skills_summary_shape(self):
		frappe.set_user("Administrator")
		summary = get_skills_summary()
		for key in ("skills", "job_profiles", "employees_with_gaps", "essential_gaps"):
			self.assertIn(key, summary)
			self.assertIsInstance(summary[key], int)

	def test_skill_gap_returns_capped_rows(self):
		frappe.set_user("Administrator")
		result = get_skill_gap(limit=5)
		self.assertIsInstance(result["rows"], list)
		self.assertLessEqual(len(result["rows"]), 5)
		self.assertIsInstance(result["total"], int)
		self.assertIsInstance(result["truncated"], bool)
		# truncated must be an honest reflection of the cap, not a fixed flag.
		self.assertEqual(result["truncated"], result["total"] > 5)

	def test_summary_blocked_for_non_hr(self):
		# Area summaries are HR-only (mirrors the requiresHR routes): a plain
		# employee must not be able to read global aggregate counts.
		user = _make_user(f"{PREFIX}plain@example.com", ["Employee"])
		frappe.set_user(user)
		for fn in (
			get_recruitment_summary,
			get_leaves_summary,
			get_people_summary,
			get_skills_summary,
			get_skill_gap,
			get_performance_summary,
			get_performance_dashboard,
		):
			with self.assertRaises(frappe.PermissionError):
				fn()

	# -- save_area_doc (generic create/edit incl. child tables) -------------

	def test_form_fields_includes_child_tables(self):
		frappe.set_user("Administrator")
		result = get_doctype_form_fields("Leave Policy")
		tables = {t["fieldname"]: t for t in result["child_tables"]}
		self.assertIn("leave_policy_details", tables)
		cols = {c["fieldname"] for c in tables["leave_policy_details"]["columns"]}
		self.assertIn("leave_type", cols)
		self.assertIn("annual_allocation", cols)

	def _a_leave_type(self) -> str:
		existing = frappe.get_all("Leave Type", limit=1, pluck="name")
		if existing:
			return existing[0]
		return (
			frappe.get_doc({"doctype": "Leave Type", "leave_type_name": f"{PREFIX}LT"})
			.insert(ignore_permissions=True)
			.name
		)

	def test_save_area_doc_creates_with_children(self):
		frappe.set_user("Administrator")
		leave_type = self._a_leave_type()
		result = save_area_doc(
			"Leave Policy",
			values={"title": f"{PREFIX}policy"},
			children={"leave_policy_details": [{"leave_type": leave_type, "annual_allocation": 12}]},
		)
		name = result["name"]
		self.assertTrue(frappe.db.exists("Leave Policy", name))
		details = frappe.get_all(
			"Leave Policy Detail", filters={"parent": name}, fields=["leave_type", "annual_allocation"]
		)
		self.assertEqual(len(details), 1)
		self.assertEqual(details[0]["leave_type"], leave_type)

	def test_save_area_doc_edit_replaces_children(self):
		frappe.set_user("Administrator")
		leave_type = self._a_leave_type()
		created = save_area_doc(
			"Leave Policy",
			values={"title": f"{PREFIX}policy2"},
			children={"leave_policy_details": [{"leave_type": leave_type, "annual_allocation": 5}]},
		)
		name = created["name"]
		# Re-save with an updated allocation: the row set is replaced wholesale.
		save_area_doc(
			"Leave Policy",
			name=name,
			values={"title": f"{PREFIX}policy2"},
			children={"leave_policy_details": [{"leave_type": leave_type, "annual_allocation": 9}]},
		)
		alloc = frappe.db.get_value(
			"Leave Policy Detail", {"parent": name, "leave_type": leave_type}, "annual_allocation"
		)
		self.assertEqual(alloc, 9)

	def test_save_area_doc_rejects_outside_allowlist(self):
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.PermissionError):
			save_area_doc("User", values={"first_name": "Nope"})


class TestDokosRHAreaProtections(FrappeTestCase):
	"""Verify that HR-area backend endpoints reject non-HR callers."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		company = _company()

		cls.hr_user = _make_user(f"{PREFIX}area-hr@example.com", ["Employee", "HR User"])
		cls.emp_user = _make_user(f"{PREFIX}area-emp@example.com", ["Employee"])

		cls.hr_employee = _make_employee(cls.hr_user, company)
		cls.emp_employee = _make_employee(cls.emp_user, company)
		cls.no_email_employee = _make_no_email_employee(company)
		frappe.db.commit()  # nosemgrep

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_training_event_participant_read_only(self):
		event = frappe.get_doc({
			"doctype": "Training Event", "event_name": PREFIX + "participant-training",
			"event_status": "Scheduled", "type": "Workshop", "location": "Paris",
			"start_time": "2026-01-01 09:00:00", "end_time": "2026-01-01 10:00:00",
			"introduction": "Training details", "cost": 123,
			"employees": [{"employee": self.emp_employee}],
		}).insert(ignore_permissions=True)
		frappe.set_user(self.emp_user)
		result = get_record("Training Event", event.name)
		self.assertTrue(result["participant_view"])
		self.assertFalse(result["permissions"]["write"])
		fields = {field["fieldname"] for section in result["sections"] for field in section["fields"]}
		self.assertIn("introduction", fields)
		self.assertNotIn("cost", fields)
		self.assertEqual(result["child_tables"], [])
		with self.assertRaises(frappe.PermissionError):
			save_area_doc("Training Event", event.name, {"location": "Changed"})
		# The Employee created for the HR user may have an automatic User
		# Permission limiting access to events involving that employee. Remove
		# it here so this check exercises the HR role's unrestricted access.
		frappe.set_user("Administrator")
		if frappe.db.exists(
			"User Permission", {"user": self.hr_user, "allow": "Employee", "for_value": self.hr_employee}
		):
			remove_user_permission("Employee", self.hr_employee, self.hr_user)
		frappe.set_user(self.hr_user)
		hr_result = get_record("Training Event", event.name)
		self.assertTrue(hr_result["permissions"]["write"])
		self.assertNotIn("participant_view", hr_result)
		frappe.set_user("Administrator")
		event.set("employees", [])
		event.save(ignore_permissions=True)
		frappe.set_user(self.emp_user)
		with self.assertRaises(frappe.PermissionError):
			get_record("Training Event", event.name)

	# -- get_onboarding_dashboard -------------------------------------------

	def test_onboarding_dashboard_hr(self):
		frappe.set_user(self.hr_user)
		result = get_onboarding_dashboard()
		self.assertIsInstance(result, dict)
		self.assertIn("onboardings", result)
		self.assertIn("pipeline", result)

	def test_onboarding_dashboard_employee(self):
		frappe.set_user(self.emp_user)
		with self.assertRaises(frappe.PermissionError):
			get_onboarding_dashboard()

	# -- get_recruitment_pipeline -------------------------------------------

	def test_recruitment_pipeline_hr(self):
		frappe.set_user(self.hr_user)
		result = get_recruitment_pipeline()
		self.assertIsInstance(result, dict)
		self.assertIn("pipeline", result)

	def test_recruitment_pipeline_employee(self):
		frappe.set_user(self.emp_user)
		with self.assertRaises(frappe.PermissionError):
			get_recruitment_pipeline()

	# -- get_hr_summary -------------------------------------------------------

	def test_hr_summary_employee(self):
		"""Plain Employee must get PermissionError."""
		frappe.set_user(self.emp_user)
		with self.assertRaises(frappe.PermissionError):
			get_hr_summary()

	def test_hr_summary_hr_user(self):
		"""HR User gets HR summary."""
		frappe.set_user(self.hr_user)
		result = get_hr_summary()
		self.assertIn("active_employees", result)
		self.assertIn("open_applicants", result)
		self.assertIn("active_onboardings", result)
		self.assertIn("pending_actions", result)
		self.assertIn("overdue_actions", result)
		self.assertIsInstance(result["active_employees"], int)

	# -- get_hr_documents_overview / get_hr_documents (FE-17) ---------------

	def test_hr_documents_overview_hr(self):
		"""HR can read the org-wide compliance overview (grouped by type/side)."""
		frappe.set_user(self.hr_user)
		result = get_hr_documents_overview()
		self.assertIn("employees_total", result)
		self.assertIsInstance(result["employees_total"], int)
		self.assertIn("groups", result)
		self.assertIsInstance(result["groups"], list)
		for group in result["groups"]:
			self.assertIn("document_type", group)
			self.assertIn("side", group)
			self.assertIn(group["side"], ("Employee", "Employer"))
			self.assertIn("employees", group)

	def test_hr_documents_overview_employee(self):
		"""A plain Employee cannot read the HR compliance overview."""
		frappe.set_user(self.emp_user)
		with self.assertRaises(frappe.PermissionError):
			get_hr_documents_overview()

	def test_hr_documents_hr(self):
		"""HR can read the flat list of filed employee documents."""
		frappe.set_user(self.hr_user)
		result = get_hr_documents()
		self.assertIn("documents", result)
		self.assertIn("total", result)
		self.assertIsInstance(result["documents"], list)

	def test_hr_documents_employee(self):
		"""A plain Employee cannot read the HR document list."""
		frappe.set_user(self.emp_user)
		with self.assertRaises(frappe.PermissionError):
			get_hr_documents()

	# -- remind_missing_document (FE-17) ------------------------------------

	def test_remind_missing_document_hr(self):
		"""HR sends the employee a reminder for a still-missing mandatory document."""
		doc_type = _mandatory_document_type()
		frappe.set_user(self.hr_user)
		with patch("frappe.sendmail") as send:
			result = remind_missing_document(self.emp_employee, doc_type)
			self.assertEqual(result, {"status": "sent"})
			send.assert_called_once()
			kwargs = send.call_args.kwargs
			self.assertEqual(kwargs["recipients"], [self.emp_user])
			self.assertTrue(kwargs["subject"])
			self.assertIn(doc_type, kwargs["message"])

	def test_remind_missing_document_employee_forbidden(self):
		"""A plain Employee cannot trigger a reminder."""
		frappe.set_user(self.emp_user)
		with self.assertRaises(frappe.PermissionError):
			remind_missing_document(self.emp_employee, _mandatory_document_type())

	def test_remind_missing_document_already_filed(self):
		"""No reminder is sent when the document was filed in the meantime."""
		doc_type = _mandatory_document_type()
		frappe.set_user("Administrator")
		doc = frappe.get_doc(
			{
				"doctype": "Employee Vault Document",
				"naming_series": "HR-DOC-.YYYY.-",
				"employee": self.emp_employee,
				"document_type": doc_type,
				"side": "Employee",
				"file": "/files/remind-test.txt",
			}
		).insert(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
		try:
			frappe.set_user(self.hr_user)
			with patch("frappe.sendmail") as send:
				result = remind_missing_document(self.emp_employee, doc_type)
				self.assertEqual(result, {"status": "already_filed"})
				send.assert_not_called()
		finally:
			frappe.set_user("Administrator")
			doc.delete(ignore_permissions=True)
			frappe.db.commit()  # nosemgrep

	def test_remind_missing_document_no_email(self):
		"""No sendmail is attempted when the employee has no resolvable email."""
		doc_type = _mandatory_document_type()
		frappe.set_user(self.hr_user)
		with patch("frappe.sendmail") as send:
			result = remind_missing_document(self.no_email_employee, doc_type)
			self.assertEqual(result, {"status": "no_email"})
			send.assert_not_called()


class TestDokosRHSelfService(FrappeTestCase):
	"""Self-service documents and holidays: own data only, org-wide data stays HR-only."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		company = _company()

		cls.hr_user = _make_user(f"{PREFIX}self-hr@example.com", ["Employee", "HR User"])
		cls.mgr_user = _make_user(f"{PREFIX}self-mgr@example.com", ["Employee", "Manager"])
		cls.emp_user = _make_user(f"{PREFIX}self-emp@example.com", ["Employee"])

		cls.hr_employee = _make_employee(cls.hr_user, company)
		cls.mgr = _make_employee(cls.mgr_user, company)
		cls.emp_employee = _make_employee(cls.emp_user, company, reports_to=cls.mgr)
		frappe.db.commit()  # nosemgrep

	def tearDown(self):
		frappe.set_user("Administrator")

	# -- Self-service document visibility ------------------------------------------

	def test_get_my_documents_self_service(self):
		"""A plain employee can retrieve their own documents and missing mandatory docs."""
		frappe.set_user(self.emp_user)

		# Create a mandatory document type on Employee side
		doc_type = _mandatory_document_type()

		result = get_my_documents()

		# Employee info present
		self.assertEqual(result["employee"], self.emp_employee)
		self.assertIsInstance(result["documents"], list)
		self.assertIsInstance(result["missing_employee"], list)
		self.assertIsInstance(result["missing_employer"], list)

		# Missing mandatory docs (Employee side only) are returned
		missing = [row["document_type"] for row in result["missing_employee"]]
		self.assertIn(doc_type, missing)

		# Employer-side missing is empty for self-service
		self.assertEqual(result["missing_employer"], [])


	def test_get_my_documents_returns_only_own_missing(self):
		"""Self-service missing docs only include the session employee, never others."""
		frappe.set_user(self.emp_user)

		result = get_my_documents()

		# All missing docs should be for the current employee only
		for row in result["missing_employee"]:
			self.assertEqual(row["employee"], self.emp_employee)
			self.assertEqual(row["side"], "Employee")


	def test_get_missing_mandatory_documents_hr_still_requires_hr_role(self):
		"""The org-wide function still blocks non-HR users."""
		frappe.set_user(self.emp_user)
		with self.assertRaises(frappe.PermissionError):
			get_missing_mandatory_documents(self.emp_employee)

		frappe.set_user(self.mgr_user)  # Manager but not HR
		with self.assertRaises(frappe.PermissionError):
			get_missing_mandatory_documents(self.emp_employee)

		# HR user can access
		frappe.set_user(self.hr_user)
		result = get_missing_mandatory_documents(self.emp_employee)
		self.assertIsInstance(result, list)


	def test_get_missing_mandatory_documents_hr_sees_all_employees(self):
		"""HR can see missing docs for any employee via the org-wide function."""
		frappe.set_user(self.hr_user)

		# Should be able to query missing docs for another employee
		result = get_missing_mandatory_documents(self.mgr)
		self.assertIsInstance(result, list)

		# With no employee param, should return missing for all active employees
		result_all = get_missing_mandatory_documents()
		self.assertIsInstance(result_all, list)
		self.assertTrue(len(result_all) >= 0)


	# -- Self-service holidays -----------------------------------------------------

	def test_get_holidays_for_employee_self_service(self):
		"""An employee can fetch their own holiday list for the calendar."""
		frappe.set_user(self.emp_user)

		# This should not raise PermissionError even without Holiday List read permission
		result = get_holidays_for_employee(self.emp_employee)
		self.assertIsInstance(result, list)


	def test_get_holidays_for_employee_other_employee_blocked(self):
		"""An employee cannot fetch another employee's holiday list without permission."""
		frappe.set_user(self.emp_user)

		with self.assertRaises(frappe.PermissionError):
			get_holidays_for_employee(self.mgr)


class TestEmployeeRoleManagement(FrappeTestCase):
	"""HR Managers manage non-privileged roles from the Employee file.

	Only Administrator may touch privileged roles (HR Manager, System Manager,
	Administrator). Assertions check the real ``User.roles`` (Has Role), not
	just the API payload.
	"""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_manager_role()
		company = _company()

		cls.hr_manager_user = _make_user(f"{PREFIX}rolemgmt-hrmgr@example.com", ["Employee", "HR Manager"])
		cls.hr_manager2_user = _make_user(f"{PREFIX}rolemgmt-hrmgr2@example.com", ["Employee", "HR Manager"])
		cls.hr_user = _make_user(f"{PREFIX}rolemgmt-hr@example.com", ["Employee", "HR User"])
		cls.mgr_user = _make_user(f"{PREFIX}rolemgmt-mgr@example.com", ["Employee", "Manager"])
		cls.rep_user = _make_user(f"{PREFIX}rolemgmt-rep@example.com", ["Employee"])
		cls.bare_user = _make_user(f"{PREFIX}rolemgmt-bare@example.com", [])
		cls.sysmgr_user = _make_user(f"{PREFIX}rolemgmt-sysmgr@example.com", ["Employee", "System Manager"])

		cls.hr_manager = _make_employee(cls.hr_manager_user, company)
		cls.hr_manager2 = _make_employee(cls.hr_manager2_user, company)
		cls.rep = _make_employee(cls.rep_user, company)
		cls.bare = _make_employee(cls.bare_user, company)
		cls.sysmgr = _make_employee(cls.sysmgr_user, company)
		cls.admin_emp = _make_employee("Administrator", company)

		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc({"doctype": "Gender", "gender": "Other"}).insert(ignore_permissions=True)
		cls.no_user_emp = frappe.get_doc({
			"doctype": "Employee",
			"first_name": f"{PREFIX}rolemgmt-nouser",
			"company": company,
			"status": "Active",
			"gender": "Other",
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2015-01-01",
		}).insert(ignore_permissions=True).name

		frappe.db.commit()  # nosemgrep

	def tearDown(self):
		frappe.set_user("Administrator")

	@staticmethod
	def _explicit_roles(user):
		"""Explicitly assigned roles (excludes automatic All / Guest / Desk User)."""
		return _explicit_user_roles(user)

	# -- read ---------------------------------------------------------------

	def test_hr_manager_can_read_roles_of_visible_employee(self):
		frappe.set_user(self.hr_manager_user)
		result = get_employee_user_roles(self.rep)
		self.assertEqual(result["employee"], self.rep)
		self.assertEqual(result["user_id"], self.rep_user)
		self.assertTrue(result["has_user"])
		self.assertIn("Employee", result["roles"])
		self.assertIn("Employee", result["manageable_roles"])

	def test_hr_manager_cannot_read_out_of_scope_employee(self):
		frappe.set_user(self.hr_manager_user)
		with patch("hrms.api.security_utils._visible_employee_names", return_value=[]):
			with self.assertRaises(frappe.PermissionError):
				get_employee_user_roles(self.rep)

	def test_manager_cannot_use_role_management(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			get_employee_user_roles(self.rep)
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.rep, ["Employee", "Manager"])

	def test_employee_cannot_use_role_management(self):
		frappe.set_user(self.rep_user)
		with self.assertRaises(frappe.PermissionError):
			get_employee_user_roles(self.rep)
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.rep, ["Employee"])

	def test_hr_user_cannot_use_role_management(self):
		# The capability is reserved to HR Managers (plus Administrator).
		frappe.set_user(self.hr_user)
		with self.assertRaises(frappe.PermissionError):
			get_employee_user_roles(self.rep)
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.rep, ["Employee", "Manager"])

	# -- write: allowed -------------------------------------------------------

	def test_hr_manager_can_add_manager(self):
		frappe.set_user(self.hr_manager_user)
		desired = self._explicit_roles(self.rep_user) | {"Manager"}
		result = set_employee_user_roles(self.rep, sorted(desired))
		self.assertIn("Manager", result["roles"])
		self.assertIn("Manager", frappe.get_roles(self.rep_user))

	def test_hr_manager_can_remove_manager(self):
		frappe.set_user(self.hr_manager_user)
		desired = self._explicit_roles(self.rep_user) | {"Manager"}
		set_employee_user_roles(self.rep, sorted(desired))
		desired = self._explicit_roles(self.rep_user) - {"Manager"}
		result = set_employee_user_roles(self.rep, sorted(desired))
		self.assertNotIn("Manager", result["roles"])
		self.assertNotIn("Manager", frappe.get_roles(self.rep_user))

	def test_hr_manager_can_grant_employee_role(self):
		frappe.set_user(self.hr_manager_user)
		desired = self._explicit_roles(self.bare_user) | {"Employee"}
		result = set_employee_user_roles(self.bare, sorted(desired))
		self.assertIn("Employee", result["roles"])
		self.assertIn("Employee", frappe.get_roles(self.bare_user))

	def test_hr_manager_can_grant_hr_user(self):
		frappe.set_user(self.hr_manager_user)
		desired = self._explicit_roles(self.rep_user) | {"HR User"}
		result = set_employee_user_roles(self.rep, sorted(desired))
		self.assertIn("HR User", result["roles"])
		self.assertIn("HR User", frappe.get_roles(self.rep_user))
		# Leave the fixture clean for the other tests.
		desired = self._explicit_roles(self.rep_user) - {"HR User"}
		set_employee_user_roles(self.rep, sorted(desired))
		self.assertNotIn("HR User", frappe.get_roles(self.rep_user))

	def test_noop_returns_current_roles(self):
		frappe.set_user(self.hr_manager_user)
		desired = sorted(self._explicit_roles(self.rep_user))
		result = set_employee_user_roles(self.rep, desired)
		self.assertEqual(sorted(result["roles"]), desired)

	# -- write: privileged roles refused ---------------------------------------

	def test_hr_manager_cannot_add_hr_manager(self):
		frappe.set_user(self.hr_manager_user)
		desired = sorted(self._explicit_roles(self.rep_user) | {"HR Manager"})
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.rep, desired)
		self.assertNotIn("HR Manager", frappe.get_roles(self.rep_user))

	def test_hr_manager_cannot_remove_hr_manager(self):
		frappe.set_user(self.hr_manager_user)
		desired = sorted(self._explicit_roles(self.hr_manager2_user) - {"HR Manager"})
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.hr_manager2, desired)
		self.assertIn("HR Manager", frappe.get_roles(self.hr_manager2_user))

	def test_hr_manager_cannot_add_system_manager(self):
		frappe.set_user(self.hr_manager_user)
		desired = sorted(self._explicit_roles(self.rep_user) | {"System Manager"})
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.rep, desired)
		self.assertNotIn("System Manager", frappe.get_roles(self.rep_user))

	def test_hr_manager_cannot_remove_system_manager(self):
		frappe.set_user(self.hr_manager_user)
		desired = sorted(self._explicit_roles(self.sysmgr_user) - {"System Manager"})
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.sysmgr, desired)
		self.assertIn("System Manager", frappe.get_roles(self.sysmgr_user))

	def test_hr_manager_cannot_add_administrator_role(self):
		# Precondition: no lingering Administrator row (e.g. from a previous run).
		frappe.set_user("Administrator")
		desired = sorted(self._explicit_roles(self.rep_user) - {"Administrator"})
		set_employee_user_roles(self.rep, desired)
		frappe.set_user(self.hr_manager_user)
		desired = sorted(self._explicit_roles(self.rep_user) | {"Administrator"})
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.rep, desired)
		self.assertFalse(
			frappe.db.exists("Has Role", {"parent": self.rep_user, "role": "Administrator"})
		)

	def test_hr_manager_cannot_remove_administrator_role(self):
		admin_user = _make_user(f"{PREFIX}rolemgmt-wasadmin@example.com", ["Employee", "Administrator"])
		admin_emp = _make_employee(admin_user, _company())
		frappe.set_user(self.hr_manager_user)
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(admin_emp, ["Employee"])

	# -- write: self / privileged targets ---------------------------------------

	def test_hr_manager_cannot_modify_own_roles(self):
		frappe.set_user(self.hr_manager_user)
		desired = sorted(self._explicit_roles(self.hr_manager_user) | {"Manager"})
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.hr_manager, desired)

	def test_hr_manager_cannot_modify_administrator(self):
		frappe.set_user(self.hr_manager_user)
		with self.assertRaises(frappe.PermissionError):
			get_employee_user_roles(self.admin_emp)
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.admin_emp, ["Employee"])

	def test_hr_manager_cannot_modify_system_manager(self):
		frappe.set_user(self.hr_manager_user)
		with self.assertRaises(frappe.PermissionError):
			get_employee_user_roles(self.sysmgr)
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.sysmgr, ["Employee"])

	# -- write: administrator ----------------------------------------------------

	def test_administrator_can_manage_hr_manager(self):
		frappe.set_user("Administrator")
		desired = sorted(self._explicit_roles(self.rep_user) | {"HR Manager"})
		result = set_employee_user_roles(self.rep, desired)
		self.assertIn("HR Manager", frappe.get_roles(self.rep_user))
		desired = sorted(self._explicit_roles(self.rep_user) - {"HR Manager"})
		set_employee_user_roles(self.rep, desired)
		self.assertNotIn("HR Manager", frappe.get_roles(self.rep_user))

	def test_administrator_can_manage_system_manager(self):
		frappe.set_user("Administrator")
		desired = sorted(self._explicit_roles(self.rep_user) | {"System Manager"})
		result = set_employee_user_roles(self.rep, desired)
		self.assertIn("System Manager", frappe.get_roles(self.rep_user))
		desired = sorted(self._explicit_roles(self.rep_user) - {"System Manager"})
		set_employee_user_roles(self.rep, desired)
		self.assertNotIn("System Manager", frappe.get_roles(self.rep_user))

	def test_administrator_can_manage_administrator_role(self):
		# NOTE: frappe.get_roles() never reports "Administrator" (automatic
		# role), so assertions check the Has Role rows directly.
		frappe.set_user("Administrator")
		desired = sorted(self._explicit_roles(self.rep_user) | {"Administrator"})
		result = set_employee_user_roles(self.rep, desired)
		self.assertIn("Administrator", result["roles"])
		self.assertTrue(
			frappe.db.exists("Has Role", {"parent": self.rep_user, "role": "Administrator"})
		)
		desired = sorted(self._explicit_roles(self.rep_user) - {"Administrator"})
		set_employee_user_roles(self.rep, desired)
		self.assertFalse(
			frappe.db.exists("Has Role", {"parent": self.rep_user, "role": "Administrator"})
		)

	# -- payload validation ---------------------------------------------------------

	def test_employee_without_user_returns_clean_response(self):
		frappe.set_user(self.hr_manager_user)
		result = get_employee_user_roles(self.no_user_emp)
		self.assertFalse(result["has_user"])
		self.assertIsNone(result["user_id"])
		self.assertEqual(result["roles"], [])
		with self.assertRaises(frappe.ValidationError):
			set_employee_user_roles(self.no_user_emp, ["Employee"])

	def test_unknown_role_is_refused(self):
		frappe.set_user(self.hr_manager_user)
		desired = sorted(self._explicit_roles(self.rep_user) | {"NoSuchRoleZZZ"})
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.rep, desired)
		self.assertFalse(frappe.db.exists("Has Role", {"parent": self.rep_user, "role": "NoSuchRoleZZZ"}))

	def test_technical_role_is_refused(self):
		frappe.set_user(self.hr_manager_user)
		desired = sorted(self._explicit_roles(self.rep_user) | {"All"})
		with self.assertRaises(frappe.PermissionError):
			set_employee_user_roles(self.rep, desired)
		# "All" is automatic for every user — it must never gain an explicit row.
		self.assertFalse(frappe.db.exists("Has Role", {"parent": self.rep_user, "role": "All"}))

	def test_non_list_payload_is_refused(self):
		# Refused twice over: Frappe's typing_validations wrapper enforces the
		# `roles: list` annotation in request/test context (FrappeTypeError),
		# and the function body re-checks it (ValidationError) when the
		# wrapper is bypassed. Either refusal is valid depending on context.
		frappe.set_user(self.hr_manager_user)
		with self.assertRaises((frappe.ValidationError, frappe.FrappeTypeError)):
			set_employee_user_roles(self.rep, "Employee")

	# -- hooks compatibility ----------------------------------------------------------

	def test_hook_managed_approver_roles_survive(self):
		# Leave Approver (auto-added by employee_master hooks) must not be
		# stripped when HR manages other roles through the new endpoint.
		# It is granted directly (as the hooks would) since it sits outside
		# every allow-list.
		user_doc = frappe.get_doc("User", self.rep_user)
		user_doc.append("roles", {"role": "Leave Approver"})
		user_doc.save(ignore_permissions=True)
		frappe.set_user(self.hr_manager_user)
		desired = sorted(self._explicit_roles(self.rep_user) | {"Manager"})
		set_employee_user_roles(self.rep, desired)
		roles = frappe.get_roles(self.rep_user)
		self.assertIn("Leave Approver", roles)
		self.assertIn("Manager", roles)
		desired = sorted(self._explicit_roles(self.rep_user) - {"Manager"})
		set_employee_user_roles(self.rep, desired)
		roles = frappe.get_roles(self.rep_user)
		self.assertIn("Leave Approver", roles)
		self.assertNotIn("Manager", roles)


class TestExpenseClaimScope(FrappeTestCase):
	"""Expense Claim scope: self-service forcing + generic-endpoint guard.

	Two draft claims filed via the real self-service endpoint (as the
	employee, no receipts needed for drafts): one inside the Manager's team
	(approver = the manager), one outside it (approver = another user).
	"""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_manager_role()
		company = _company()
		ensure_expense_claim_setup(company)

		cls.mgr_user = _make_user(f"{PREFIX}exp-mgr@example.com", ["Employee", "Manager", "Expense Approver"])
		cls.rep_user = _make_user(f"{PREFIX}exp-rep@example.com", ["Employee"])
		cls.outsider_user = _make_user(f"{PREFIX}exp-outsider@example.com", ["Employee"])
		cls.approver_user = _make_user(f"{PREFIX}exp-approver@example.com", ["Employee", "Expense Approver"])
		cls.hr_user = _make_user(f"{PREFIX}exp-hr@example.com", ["Employee", "HR User"])
		cls.hr_manager_user = _make_user(f"{PREFIX}exp-hrmgr@example.com", ["Employee", "HR Manager"])

		cls.mgr = _make_employee(cls.mgr_user, company)
		cls.rep = _make_employee(cls.rep_user, company, reports_to=cls.mgr)
		cls.outsider = _make_employee(cls.outsider_user, company)
		cls.approver = _make_employee(cls.approver_user, company)
		cls.hr = _make_employee(cls.hr_user, company)
		cls.hr_manager = _make_employee(cls.hr_manager_user, company)

		# Employee creation auto-creates an Employee User Permission locking
		# frappe-level reads to one's own record. Managers, approvers and HR
		# need the app-level scope (not stock user permissions) to reach team
		# claims through the generic endpoints — same pattern as
		# TestDokosRHVisibility for its HR user. Owners keep theirs.
		for _user, _emp in (
			(cls.mgr_user, cls.mgr),
			(cls.approver_user, cls.approver),
			(cls.hr_user, cls.hr),
			(cls.hr_manager_user, cls.hr_manager),
		):
			if frappe.db.exists("User Permission", {"user": _user, "allow": "Employee", "for_value": _emp}):
				remove_user_permission("Employee", _emp, _user)

		# In-scope claim: filed by the report, approver = the manager (which
		# is also what creates the production docshare for the approver).
		cls.claim_in = cls._draft_claim(cls.rep_user, cls.mgr_user)
		# Assigned claim: filed by the outsider, approver = the approver user.
		cls.claim_assigned = cls._draft_claim(cls.outsider_user, cls.approver_user)
		# Out-of-scope claim: filed by the outsider, approver = someone else.
		cls.claim_out = cls._draft_claim(cls.outsider_user, cls.hr_manager_user)

		frappe.db.commit()  # nosemgrep

	@classmethod
	def _draft_claim(cls, employee_user: str, approver_user: str) -> str:
		"""A draft claim filed by ``employee_user`` via self-service, then
		assigned to ``approver_user`` with the production docshare."""
		frappe.set_user(employee_user)
		try:
			result = create_expense_claim_ex(
				expenses=[{"expense_date": "2026-09-01", "expense_type": "Travel", "amount": 100}],
				save_draft=True,
			)
		finally:
			frappe.set_user("Administrator")
		name = result["name"] if isinstance(result, dict) else result
		frappe.db.set_value("Expense Claim", name, "expense_approver", approver_user)
		frappe.share.add_docshare("Expense Claim", name, approver_user, submit=1)
		return name

	def tearDown(self):
		frappe.set_user("Administrator")

	# -- A. get_expense_claims self-service forcing -------------------------

	def test_self_service_returns_own_claims_only(self):
		frappe.set_user(self.rep_user)
		claims = get_expense_claims(self.rep)
		self.assertTrue(claims)
		for claim in claims:
			self.assertEqual(claim["employee"], self.rep)
		self.assertIn(self.claim_in, [c["name"] for c in claims])

	def test_self_service_ignores_other_employee_param(self):
		# Passing another employee must not leak their claims.
		frappe.set_user(self.rep_user)
		claims = get_expense_claims(self.outsider)
		for claim in claims:
			self.assertEqual(claim["employee"], self.rep)
		self.assertNotIn(self.claim_out, [c["name"] for c in claims])

	def test_approval_queue_preserved(self):
		# for_approval still serves the designated approver's queue.
		approver_emp = frappe.db.get_value("Employee", {"user_id": self.approver_user})
		frappe.set_user(self.approver_user)
		claims = get_expense_claims(approver_emp, approver_id=self.approver_user, for_approval=True)
		names = [c["name"] for c in claims]
		self.assertIn(self.claim_assigned, names)
		self.assertNotIn(self.claim_in, names)
		self.assertNotIn(self.claim_out, names)

	# -- B. generic-endpoint guard (read) ------------------------------------

	def test_manager_reads_in_scope_claim(self):
		frappe.set_user(self.mgr_user)
		result = get_record("Expense Claim", self.claim_in)
		self.assertEqual(result["name"], self.claim_in)

	def test_manager_blocked_out_of_scope_claim(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			get_record("Expense Claim", self.claim_out)

	def test_designated_approver_reads_assigned_claim(self):
		frappe.set_user(self.approver_user)
		result = get_record("Expense Claim", self.claim_assigned)
		self.assertEqual(result["name"], self.claim_assigned)

	def test_approver_blocked_unassigned_claim(self):
		frappe.set_user(self.approver_user)
		with self.assertRaises(frappe.PermissionError):
			get_record("Expense Claim", self.claim_in)

	def test_owner_reads_own_claim(self):
		frappe.set_user(self.rep_user)
		result = get_record("Expense Claim", self.claim_in)
		self.assertEqual(result["name"], self.claim_in)

	def test_employee_blocked_other_claim(self):
		frappe.set_user(self.rep_user)
		with self.assertRaises(frappe.PermissionError):
			get_record("Expense Claim", self.claim_out)

	def test_hr_manager_reads_all_claims(self):
		frappe.set_user(self.hr_manager_user)
		self.assertEqual(get_record("Expense Claim", self.claim_in)["name"], self.claim_in)
		self.assertEqual(get_record("Expense Claim", self.claim_out)["name"], self.claim_out)

	def test_hr_user_reads_all_claims(self):
		frappe.set_user(self.hr_user)
		self.assertEqual(get_record("Expense Claim", self.claim_in)["name"], self.claim_in)
		self.assertEqual(get_record("Expense Claim", self.claim_out)["name"], self.claim_out)

	def test_administrator_reads_all_claims(self):
		frappe.set_user("Administrator")
		self.assertEqual(get_record("Expense Claim", self.claim_in)["name"], self.claim_in)
		self.assertEqual(get_record("Expense Claim", self.claim_out)["name"], self.claim_out)

	# -- C. generic-endpoint guard (write) -------------------------------------

	def test_manager_cannot_modify_out_of_scope_claim(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			save_area_doc("Expense Claim", self.claim_out, {"remark": "HACKED"})

	def test_approver_cannot_modify_unassigned_claim(self):
		frappe.set_user(self.approver_user)
		with self.assertRaises(frappe.PermissionError):
			save_area_doc("Expense Claim", self.claim_in, {"remark": "HACKED"})

	def test_owner_cannot_force_status_via_generic_write(self):
		# approval_status is permlevel 1: the clamp silently ignores it while
		# ordinary fields still save — no status change outside the workflow.
		frappe.set_user(self.rep_user)
		save_area_doc(
			"Expense Claim", self.claim_in, {"remark": "scope-ok", "approval_status": "Approved"}
		)
		doc = frappe.get_doc("Expense Claim", self.claim_in)
		self.assertEqual(doc.remark, "scope-ok")
		self.assertEqual(doc.approval_status, "Draft")

	def test_hr_manager_keeps_write_access(self):
		frappe.set_user(self.hr_manager_user)
		result = save_area_doc("Expense Claim", self.claim_out, {"remark": "hr-ok"})
		self.assertEqual(result["name"], self.claim_out)
		self.assertEqual(frappe.db.get_value("Expense Claim", self.claim_out, "remark"), "hr-ok")

	# -- D. comments / figures share the same guard ----------------------------

	def test_comments_blocked_out_of_scope(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			get_record_comments("Expense Claim", self.claim_out)

	def test_comments_allowed_for_hr(self):
		frappe.set_user(self.hr_manager_user)
		self.assertIsInstance(get_record_comments("Expense Claim", self.claim_in), list)

	def test_figures_blocked_out_of_scope(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			get_record_figures("Expense Claim", self.claim_out)
