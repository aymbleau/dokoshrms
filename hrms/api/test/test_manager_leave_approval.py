# Copyright (c) 2026, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt
"""FE-15 Manager Leave Approval tests.

Coverage of the manager approval/refusal flow for Leave Applications:
- an in-scope manager approves/rejects a report's request through the native
  doc.submit(), which needs both the permlevel-0 ``submit`` right and the
  permlevel-1 ``write`` right on ``status``
- an out-of-scope manager is still refused by _assert_can_approve()
- the approvals inbox returns pending requests
- the Manager role holds the approve-only permission pair, and nothing else

The class must inherit from HRMSTestSuite (or any Frappe test base), otherwise
unittest never collects it and the whole file runs nowhere.

The manager fixture also carries the "Employee" role because that is the
production profile: Employee supplies the permlevel-0 ``write`` right, which is
why the failure used to surface on check_permission("submit") instead of on the
earlier check_permission("write", "save") in Document._save(). It is also why the
permission test below asserts against the Manager DocPerm rows rather than
frappe.has_permission(): the effective permission is the union over all roles,
and the Employee role already grants create/share/report/print/email.

frappe.exceptions.PermissionError derives from Exception, not from the builtin
PermissionError (which derives from OSError), so the builtin must never be used.
"""

import frappe
from frappe.exceptions import PermissionError as FrappePermissionError

from hrms.api.dokosrh import approve_request, get_approvals_inbox, reject_request
from hrms.hr.doctype.leave_application.test_leave_application import make_allocation_record
from hrms.api.test._manager_approval_test_helpers import create_employee_for_user, make_user_with_roles
from hrms.tests.utils import HRMSTestSuite

LEAVE_TYPE = "_Test Leave Type"
FROM_DATE = "2026-01-01"
TO_DATE = "2026-12-31"

# Every fixture request is addressed to Administrator on purpose: if the manager
# were the designated approver, _assert_can_approve() would return on its first
# branch and the hierarchy guard would never be exercised.
REQUEST_APPROVER = "Administrator"

MANAGER_FORBIDDEN_PTYPES = ("create", "cancel", "amend", "delete", "share", "report", "print", "email")


class TestManagerLeaveApproval(HRMSTestSuite):
	"""FE-15: approve_request()/reject_request() must let a Manager decide a
	report's Leave Application through the native doc.submit(), while leaving the
	hierarchical scope guard in charge of everything outside that subtree.
	"""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")

		# Ensure the test leave type exists (parallel CI shards may run this
		# before TestLeaveApplication.setUp() which normally creates it).
		if not frappe.db.exists("Leave Type", LEAVE_TYPE):
			frappe.get_doc(
				{"doctype": "Leave Type", "leave_type_name": LEAVE_TYPE, "include_holiday": True}
			).insert(ignore_permissions=True)

		# "Employee" + "Manager" is the production profile reported for the bug.
		cls.manager_user = "fe15_approval_manager@example.com"
		cls.report_user = "fe15_approval_report@example.com"
		cls.outsider_user = "fe15_approval_outsider@example.com"
		make_user_with_roles(cls.manager_user, "Employee", "Manager")
		make_user_with_roles(cls.report_user, "Employee")
		make_user_with_roles(cls.outsider_user, "Employee")

		cls.manager_employee = create_employee_for_user(cls.manager_user)
		# Actually below the manager: this is the reports_to subtree the guard allows.
		cls.report_employee = create_employee_for_user(cls.report_user, reports_to=cls.manager_employee)
		# Same company, no reports_to link: outside the manager's subtree.
		cls.outsider_employee = create_employee_for_user(cls.outsider_user)

		# LeaveApplication.validate_balance_leaves() refuses to insert a draft
		# without balance, so every employee needs an allocation covering the dates.
		# Clean up any existing allocations for these employees/leave_type/dates
		# to make setUpClass idempotent across multiple runs (fixtures are committed).
		for employee in (cls.report_employee, cls.outsider_employee):
			existing = frappe.get_all(
				"Leave Allocation",
				filters={
					"employee": employee,
					"leave_type": LEAVE_TYPE,
					"from_date": FROM_DATE,
					"to_date": TO_DATE,
				},
				pluck="name",
			)
			for name in existing:
				alloc = frappe.get_doc("Leave Allocation", name)
				if alloc.docstatus == 1:
					alloc.cancel()
				frappe.delete_doc("Leave Allocation", name, force=True, ignore_permissions=True)

		for employee in (cls.report_employee, cls.outsider_employee):
			make_allocation_record(
				employee=employee,
				leave_type=LEAVE_TYPE,
				from_date=FROM_DATE,
				to_date=TO_DATE,
				leaves=30,
			)

		# ERPNextTestSuite.tearDown() ends each test with frappe.db.rollback(),
		# which would discard the User/Employee/Leave Allocation fixtures created
		# above. Commit the shared fixtures so they outlive the per-test transaction.
		frappe.db.commit()  # nosemgrep

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def make_leave_application(self, employee: str, status: str = "Open") -> str:
		"""Draft Leave Application awaiting a decision."""
		doc = frappe.get_doc(
			{
				"doctype": "Leave Application",
				"employee": employee,
				"leave_type": LEAVE_TYPE,
				"from_date": "2026-03-02",
				"to_date": "2026-03-04",
				"description": "FE-15 manager approval",
				"status": status,
				"company": "_Test Company",
				"leave_approver": REQUEST_APPROVER,
			}
		)
		doc.insert()
		return doc.name

	def assert_untouched(self, name: str):
		doc = frappe.get_doc("Leave Application", name)
		self.assertEqual(doc.docstatus, 0, f"{name} should still be a draft")
		self.assertEqual(doc.status, "Open", f"{name} should still be Open")

	# ------------------------------------------------------------------
	# The two operations that were returning HTTP 403.
	# ------------------------------------------------------------------

	def test_manager_can_approve_leave_in_scope(self):
		"""Manager approves a report's request: doc.submit() must succeed.

		Regression guard for the production 403. Both the permlevel-0 submit right
		and the permlevel-1 write on `status` are required: with only `submit`,
		Document.validate_higher_perm_levels() silently puts `status` back to "Open",
		so the status assertion below is what catches a half-applied fix.
		"""
		name = self.make_leave_application(self.report_employee)

		frappe.set_user(self.manager_user)
		self.assertEqual(approve_request("Leave Application", name), "Approved")

		doc = frappe.get_doc("Leave Application", name)
		self.assertEqual(doc.docstatus, 1, "Leave Application must be submitted")
		self.assertEqual(doc.status, "Approved", "status is permlevel 1 and must persist")

	def test_manager_can_reject_leave_in_scope(self):
		"""Manager rejects a report's request: reject() submits too, it does not cancel."""
		name = self.make_leave_application(self.report_employee)

		frappe.set_user(self.manager_user)
		self.assertEqual(reject_request("Leave Application", name), "Rejected")

		doc = frappe.get_doc("Leave Application", name)
		self.assertEqual(doc.docstatus, 1, "a rejection is a submit, not a cancel")
		self.assertEqual(doc.status, "Rejected", "status is permlevel 1 and must persist")

	# ------------------------------------------------------------------
	# The business guard must survive the DocPerm addition: adding submit/write to
	# the Manager role is doctype-wide, so _assert_can_approve() is now the only
	# thing keeping a Manager inside their subtree.
	# ------------------------------------------------------------------

	def test_manager_cannot_approve_leave_out_of_scope(self):
		name = self.make_leave_application(self.outsider_employee)

		frappe.set_user(self.manager_user)
		with self.assertRaises(FrappePermissionError):
			approve_request("Leave Application", name)

		self.assert_untouched(name)

	def test_manager_cannot_reject_leave_out_of_scope(self):
		name = self.make_leave_application(self.outsider_employee)

		frappe.set_user(self.manager_user)
		with self.assertRaises(FrappePermissionError):
			reject_request("Leave Application", name)

		self.assert_untouched(name)

	# ------------------------------------------------------------------
	# Approvals inbox
	# ------------------------------------------------------------------

	def test_approvals_inbox_returns_pending_leave(self):
		name = self.make_leave_application(self.report_employee)
		# The inbox filters on the designated approver, so point the request at the
		# manager: scope alone is what the calendar grid uses, not this list.
		frappe.set_user("Administrator")
		frappe.get_doc("Leave Application", name).db_set("leave_approver", self.manager_user)

		frappe.set_user(self.manager_user)
		names = {
			item["name"]
			for item in get_approvals_inbox()["items"]
			if item.get("doctype") == "Leave Application"
		}

		self.assertIn(name, names)

	# ------------------------------------------------------------------
	# Security: the Manager role must hold the approve-only pair, and nothing else.
	# ------------------------------------------------------------------

	def get_manager_doc_perms(self) -> dict[int, frappe._dict]:
		rows = frappe.get_all(
			"DocPerm",
			filters={"parent": "Leave Application", "role": "Manager"},
			fields=["permlevel", *MANAGER_FORBIDDEN_PTYPES, "read", "write", "submit"],
		)
		return {int(row.permlevel): row for row in rows}

	def test_manager_role_holds_only_the_approve_pair(self):
		"""No create/cancel/delete/amend leaked into the Manager role.

		       Reads the Manager DocPerm rows instead of calling frappe.has_permission():
		       effective permissions are the union over every role the user holds, and the
		Employee role already grants create/share/report/print/email on this DocType,
		so has_permission() could never prove anything about the Manager role alone.
		"""
		perms = self.get_manager_doc_perms()
		self.assertEqual(sorted(perms), [0, 1], "Manager must have exactly permlevel 0 and 1 rows")

		for ptype in ("read", "write", "submit"):
			self.assertEqual(perms[0][ptype], 1, f"Manager permlevel 0 must hold '{ptype}'")

		self.assertEqual(perms[1]["read"], 1, "status is permlevel 1, Manager must be able to read it")
		self.assertEqual(perms[1]["write"], 1, "status is permlevel 1, Manager must be able to set it")
		self.assertEqual(perms[1]["submit"], 0, "Manager must not hold submit on permlevel 1")

		for permlevel, row in perms.items():
			for ptype in MANAGER_FORBIDDEN_PTYPES:
				self.assertEqual(row[ptype], 0, f"Manager must not hold '{ptype}' on permlevel {permlevel}")

	def test_manager_effective_submit_is_propagated(self):
		"""The DocPerm rows must reach tabDocPerm, not just the DocType JSON.

		       A JSON edit alone changes nothing at runtime: Frappe only re-imports it on
		migrate/sync. Asserting the effective right here is what proves the model
		sync actually landed, which is the difference between a fixed and an
		unfixed site.
		"""
		frappe.set_user(self.manager_user)

		self.assertTrue(frappe.has_permission("Leave Application", "read"))
		self.assertTrue(frappe.has_permission("Leave Application", "write"))
		self.assertTrue(frappe.has_permission("Leave Application", "submit"))

		# Employee does not grant these, so their absence here is meaningful.
		for ptype in ("cancel", "delete", "amend"):
			self.assertFalse(
				frappe.has_permission("Leave Application", ptype),
				f"Manager must not hold '{ptype}' on Leave Application",
			)
