# Copyright (c) 2026, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt
"""Approvals inbox history tests (issue #86 — the "Mes validations" space).

Covers get_approvals_inbox() with and without ``include_history``:

- the default payload (no parameter) is unchanged: pending items only, in the
  legacy row shape, with no ``pending`` key
- ``include_history=True`` adds the DECIDED (submitted or cancelled) requests
  the caller was the DESIGNATED approver of, flagged ``pending=False``, while
  pending rows are flagged ``pending=True`` and sorted first
- another approver's requests (pending or decided) never appear
- the caller's own requests never appear
- decided requests cannot be actioned: _decide_request refuses to change an
  already-submitted document and the document stays untouched — history can
  never become validable by being listed
- the pending set is identical between the two modes, so nothing disappears
  from the "Toutes" view

The approver fixture deliberately holds only the "Employee" role: legitimacy
must come from the approver field, never from a role or from the DocShare
(which merely makes a document readable).

frappe.exceptions.PermissionError derives from Exception, not from the builtin
PermissionError (which derives from OSError), so the builtin must never be used.
"""

import frappe

from hrms.api.dokosrh import (
	approve_request,
	create_expense_claim_ex,
	get_approvals_inbox,
	reject_request,
)
from hrms.hr.doctype.leave_application.test_leave_application import make_allocation_record
from hrms.tests.test_fe12_expense_claims import _employee, _line, company_name
from hrms.tests.test_fe16_manager_expense_approval import _receipt
from hrms.tests.test_utils import ensure_expense_claim_setup
from hrms.tests.utils import HRMSTestSuite

LEAVE_TYPE = "_Test Leave Type"
FROM_DATE = "2026-05-04"
TO_DATE = "2026-05-06"

# The exact legacy row shape of get_approvals_inbox() without include_history.
LEGACY_KEYS = {
	"doctype",
	"name",
	"employee",
	"employee_name",
	"title",
	"from_date",
	"to_date",
	"status",
	"creation",
	"route",
}


class TestApprovalsInboxHistory(HRMSTestSuite):
	"""get_approvals_inbox(include_history=True) serves the caller's own
	decided history — and nothing beyond their approver perimeter."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")

		if not frappe.db.exists("Leave Type", LEAVE_TYPE):
			frappe.get_doc(
				{"doctype": "Leave Type", "leave_type_name": LEAVE_TYPE, "include_holiday": True}
			).insert(ignore_permissions=True)

		# Everyone is an employee of _Test Company 3 so that the SAME approver
		# covers both Leave Applications and Expense Claims (the inbox derives
		# its own-employee exclusion from a single Employee record).
		cls.approver_employee = _employee("inbox_hist_approver@example.com")
		cls.filer_employee = _employee("inbox_hist_filer@example.com")
		cls.other_filer_employee = _employee("inbox_hist_other_filer@example.com")
		cls.approver_user = frappe.db.get_value("Employee", cls.approver_employee, "user_id")
		cls.filer_user = frappe.db.get_value("Employee", cls.filer_employee, "user_id")
		cls.other_filer_user = frappe.db.get_value(
			"Employee", cls.other_filer_employee, "user_id"
		)
		# A second designated approver: their requests must never surface in the
		# main approver's inbox.
		cls.other_approver_user = frappe.db.exists("User", "inbox_hist_other_approver@example.com")
		if not cls.other_approver_user:
			cls.other_approver_user = (
				frappe.get_doc(
					{
						"doctype": "User",
						"email": "inbox_hist_other_approver@example.com",
						"first_name": "inbox_hist_other_approver",
						"send_welcome_email": 0,
					}
				)
				.insert(ignore_permissions=True)
				.name
			)

		for employee in (
			cls.approver_employee,
			cls.filer_employee,
			cls.other_filer_employee,
		):
			make_allocation_record(
				employee=employee,
				leave_type=LEAVE_TYPE,
				from_date="2026-01-01",
				to_date="2026-12-31",
				leaves=30,
			)

		# Real accounting configuration so an Expense Claim can actually be
		# submitted (approved) — same pattern as the FE-16 suite.
		ensure_expense_claim_setup(company_name)

		# Fixtures must outlive the per-test rollback.
		frappe.db.commit()  # nosemgrep

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	# ------------------------------------------------------------------
	# Fixtures
	# ------------------------------------------------------------------

	def make_leave(self, employee: str, approver: str) -> str:
		"""A draft Leave Application awaiting ``approver``."""
		doc = frappe.get_doc(
			{
				"doctype": "Leave Application",
				"employee": employee,
				"leave_type": LEAVE_TYPE,
				"from_date": FROM_DATE,
				"to_date": TO_DATE,
				"description": "approvals inbox history",
				"status": "Open",
				"company": company_name,
				"leave_approver": approver,
			}
		)
		doc.insert()
		return doc.name

	def decide_leave(self, name: str, approve: bool) -> None:
		"""Run the decision as the designated approver, back on Administrator."""
		frappe.set_user(self.approver_user)
		try:
			(approve_request if approve else reject_request)("Leave Application", name)
		finally:
			frappe.set_user("Administrator")

	def make_claim(self, employee: str, approver: str) -> str:
		"""A draft Expense Claim filed by ``employee``'s user, assigned to ``approver``."""
		user = frappe.db.get_value("Employee", employee, "user_id")
		cost_center = frappe.db.get_value("Company", company_name, "cost_center")
		frappe.set_user(user)
		try:
			return create_expense_claim_ex(
				expenses=[_line(100, cost_center=cost_center, receipt=_receipt(salt=user.encode()))],
				expense_approver=approver,
				cost_center=cost_center,
			)["name"]
		finally:
			frappe.set_user("Administrator")

	def decide_claim(self, name: str, approve: bool) -> None:
		frappe.set_user(self.approver_user)
		try:
			(approve_request if approve else reject_request)("Expense Claim", name)
		finally:
			frappe.set_user("Administrator")

	def inbox(self, **kwargs) -> list[dict]:
		frappe.set_user(self.approver_user)
		try:
			return get_approvals_inbox(**kwargs)
		finally:
			frappe.set_user("Administrator")

	def rows_by_name(self, items: list[dict]) -> dict[str, dict]:
		return {item["name"]: item for item in items}

	# ------------------------------------------------------------------
	# Default behaviour is unchanged.
	# ------------------------------------------------------------------

	def test_default_inbox_payload_unchanged(self):
		"""No parameter: pending only, legacy shape, no ``pending`` key."""
		pending_leave = self.make_leave(self.filer_employee, self.approver_user)
		decided_leave = self.make_leave(self.filer_employee, self.approver_user)
		self.decide_leave(decided_leave, approve=True)

		items = self.inbox()
		names = {item["name"] for item in items}

		self.assertIn(pending_leave, names)
		self.assertNotIn(decided_leave, names, "history must not leak without include_history")
		for item in items:
			self.assertEqual(set(item.keys()), LEGACY_KEYS, f"legacy row shape changed: {item}")

	# ------------------------------------------------------------------
	# include_history=True.
	# ------------------------------------------------------------------

	def test_history_included_and_flagged(self):
		"""Decided leave + claim surface with their real decision, pending=False."""
		pending_leave = self.make_leave(self.filer_employee, self.approver_user)
		decided_leave = self.make_leave(self.filer_employee, self.approver_user)
		self.decide_leave(decided_leave, approve=False)

		pending_claim = self.make_claim(self.filer_employee, self.approver_user)
		decided_claim = self.make_claim(self.filer_employee, self.approver_user)
		self.decide_claim(decided_claim, approve=True)

		rows = self.rows_by_name(self.inbox(include_history=True))

		self.assertTrue(rows[pending_leave]["pending"])
		self.assertEqual(rows[pending_leave]["status"], "Open")

		self.assertFalse(rows[decided_leave]["pending"])
		self.assertEqual(rows[decided_leave]["status"], "Rejected")

		self.assertTrue(rows[pending_claim]["pending"])
		self.assertEqual(rows[pending_claim]["approval_status"], "Draft")

		self.assertFalse(rows[decided_claim]["pending"])
		self.assertEqual(rows[decided_claim]["approval_status"], "Approved")

	def test_pending_rows_identical_between_modes(self):
		"""The "Toutes" view loses nothing: the pending set is the same."""
		self.make_leave(self.filer_employee, self.approver_user)
		self.make_claim(self.filer_employee, self.approver_user)
		decided = self.make_leave(self.filer_employee, self.approver_user)
		self.decide_leave(decided, approve=True)

		default_items = self.inbox()
		history_items = self.inbox(include_history=True)

		default_pending = {(i["doctype"], i["name"]) for i in default_items}
		history_pending = {
			(i["doctype"], i["name"]) for i in history_items if i.get("pending")
		}
		self.assertEqual(default_pending, history_pending)

		# The doctypes the inbox already serves are still there in "Toutes".
		self.assertLessEqual(
			{doctype for doctype, _ in default_pending},
			{"Leave Application", "Expense Claim", "Shift Request", "Attendance Request"},
		)
		self.assertIn("Leave Application", {doctype for doctype, _ in history_pending})
		self.assertIn("Expense Claim", {doctype for doctype, _ in history_pending})

	def test_pending_sorted_first(self):
		"""Pending rows lead even when a decided row is more recent."""
		pending = self.make_leave(self.filer_employee, self.approver_user)
		decided = self.make_leave(self.filer_employee, self.approver_user)
		self.decide_leave(decided, approve=True)

		items = self.inbox(include_history=True)
		names = [item["name"] for item in items]

		self.assertIn(pending, names)
		self.assertIn(decided, names)
		self.assertLess(names.index(pending), names.index(decided))

	# ------------------------------------------------------------------
	# Perimeter: nobody else's requests, never the caller's own.
	# ------------------------------------------------------------------

	def test_other_approver_requests_excluded(self):
		"""Requests designated to another approver never appear."""
		other_pending = self.make_leave(self.other_filer_employee, self.other_approver_user)
		other_decided = self.make_leave(self.other_filer_employee, self.other_approver_user)
		frappe.set_user(self.other_approver_user)
		try:
			approve_request("Leave Application", other_decided)
		finally:
			frappe.set_user("Administrator")
		other_claim = self.make_claim(self.other_filer_employee, self.other_approver_user)

		names = {item["name"] for item in self.inbox(include_history=True)}

		self.assertNotIn(other_pending, names)
		self.assertNotIn(other_decided, names)
		self.assertNotIn(other_claim, names)

	def test_own_requests_excluded(self):
		"""The approver's own leave (self-filed) never appears, pending or decided."""
		own = frappe.get_doc(
			{
				"doctype": "Leave Application",
				"employee": self.approver_employee,
				"leave_type": LEAVE_TYPE,
				"from_date": FROM_DATE,
				"to_date": TO_DATE,
				"status": "Open",
				"company": company_name,
				"leave_approver": "Administrator",
			}
		)
		own.insert()

		names = {item["name"] for item in self.inbox(include_history=True)}
		self.assertNotIn(own.name, names)

	def test_cancelled_history_included_with_real_status(self):
		"""A cancelled request shows up as Cancelled, display-only."""
		name = self.make_leave(self.filer_employee, self.approver_user)
		doc = frappe.get_doc("Leave Application", name)
		doc.cancel()

		rows = self.rows_by_name(self.inbox(include_history=True))

		self.assertIn(name, rows)
		self.assertFalse(rows[name]["pending"])
		self.assertEqual(rows[name]["status"], "Cancelled")

	# ------------------------------------------------------------------
	# History is never validable again.
	# ------------------------------------------------------------------

	def test_decided_leave_cannot_be_actioned(self):
		"""Cross-deciding a submitted leave is refused; the doc stays untouched."""
		rejected = self.make_leave(self.filer_employee, self.approver_user)
		self.decide_leave(rejected, approve=False)

		frappe.set_user(self.approver_user)
		try:
			with self.assertRaises(frappe.ValidationError):
				approve_request("Leave Application", rejected)
		finally:
			frappe.set_user("Administrator")

		doc = frappe.get_doc("Leave Application", rejected)
		self.assertEqual(doc.status, "Rejected", "history must never flip back to Approved")
		self.assertEqual(doc.docstatus, 1)

		approved = self.make_leave(self.filer_employee, self.approver_user)
		self.decide_leave(approved, approve=True)

		frappe.set_user(self.approver_user)
		try:
			with self.assertRaises(frappe.ValidationError):
				reject_request("Leave Application", approved)
		finally:
			frappe.set_user("Administrator")

		doc = frappe.get_doc("Leave Application", approved)
		self.assertEqual(doc.status, "Approved")
		self.assertEqual(doc.docstatus, 1)

	def test_decided_claim_cannot_be_actioned(self):
		"""Same guarantee for Expense Claim's approval_status."""
		approved = self.make_claim(self.filer_employee, self.approver_user)
		self.decide_claim(approved, approve=True)

		frappe.set_user(self.approver_user)
		try:
			with self.assertRaises(frappe.ValidationError):
				reject_request("Expense Claim", approved)
		finally:
			frappe.set_user("Administrator")

		doc = frappe.get_doc("Expense Claim", approved)
		self.assertEqual(doc.approval_status, "Approved")
		self.assertEqual(doc.docstatus, 1)
