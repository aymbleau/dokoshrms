# Copyright (c) 2026, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt
"""FE-16 Manager Expense Claim approval tests.

Regression coverage for the HTTP 403 a Manager got on approve/reject of a team
member's Expense Claim, and for the two independent obstacles behind it:

1. ``ExpenseClaim.validate_employee_scope()`` only lets a caller touch a claim
   that belongs to them or that holds one of
   ``ROLES_ALLOWED_TO_CLAIM_FOR_OTHERS`` = {HR User, HR Manager, Expense Approver}.
   The ``Manager`` role is absent from that set, so a Manager that
   ``_assert_can_approve()`` had *just* authorised was refused one line later.
   Fixed by the ``ignore_employee_scope`` business flag, set only by
   ``_decide_request()``.

2. ``approval_status`` lives at permlevel 1 (so a filer cannot approve their own
   claim) and the Manager role holds no permlevel-1 DocPerm. Once (1) was fixed,
   ``validate_higher_perm_levels()`` silently put the decision back to its previous
   value and the submit died on "Approval Status must be 'Approved' or 'Rejected'".
   Fixed with Frappe's own ``ignore_permlevel_for_fields`` switch, which skips that
   silent reset without touching ``check_permission()``.

Both fixes live in the decision workflow, so ``_assert_can_approve()`` remains the
single thing that may open it, and no DocType permission is widened -- which is
what ``test_manager_role_holds_no_expense_claim_docperm`` guards.

Why these tests stop short of a submitted claim
-----------------------------------------------
Submitting an Expense Claim books GL entries, and that needs per-company
accounting configuration: an expense account on every row plus an Accounting
Journal Rule for the Expense Claim voucher type. This site has neither on the test
company, so the submit ends in ERPNext's "Please configure an accounting journal
for this transaction type and account: Expense Claim - ...". That is company setup,
not a permission problem, and it fails identically for Administrator, so it is not
worked around here. The permission layer is therefore asserted on its own, and
``test_*_reaches_the_accounting_layer`` pins the distinction explicitly: an
in-scope decision must never come back as the employee-scope error. Those two
tests also pass, with a real approval, on a company that has the configuration.

frappe.exceptions.PermissionError derives from Exception, not from the builtin
PermissionError (which derives from OSError), so the builtin must never be used.
"""

import frappe
from frappe.exceptions import PermissionError as FrappePermissionError
from frappe.tests.utils import FrappeTestCase

import base64

from hrms.api.dokosrh import approve_request, create_expense_claim_ex, reject_request
from hrms.tests.test_fe12_expense_claims import _employee, _line, _user, company_name

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _receipt(name="receipt.png", content=PNG, salt=b""):
    """A {file_name, content} pair, the non-multipart form of a receipt.

    A unique salt is appended to the content to avoid file hash collisions
    when the same receipt is used for multiple claims under different users.
    """
    unique_content = content + salt
    return {"file_name": name, "content": base64.b64encode(unique_content).decode()}

SCOPE_ERROR = "You are not allowed to create or modify an Expense Claim for Employee"
ACCOUNTING_ERROR = "accounting journal"

# Out-of-scope claims are addressed to an HR User rather than to the Manager under
# test: `_assert_can_approve()` returns on its first branch whenever the caller is
# the designated approver, which would skip the hierarchy guard this file exists to
# prove still works.
OUT_OF_SCOPE_APPROVER = "fe16_hr_user@expenseclaim.com"

IN_SCOPE_ROLES = ("HR User", "HR Manager", "Expense Approver")


def _under(manager: str, email: str, roles=("Employee",)) -> str:
	"""An employee of ``_Test Company 3`` reporting to ``manager``."""
	employee = _employee(email, roles)
	if frappe.db.get_value("Employee", employee, "reports_to") != manager:
		# Saved rather than db_set()'d: Employee is a NestedSet and a raw write
		# would leave the hierarchy stale, which is what _visible_employee_names()
		# walks. Idempotent, because setUpClass commits these fixtures.
		doc = frappe.get_doc("Employee", employee)
		doc.reports_to = manager
		doc.save()
	return employee


class TestFE16ManagerExpenseApproval(FrappeTestCase):
	"""FE-16: a Manager may decide a team member's Expense Claim, and nothing more."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")

		# "Employee" + "Manager" is the production profile reported for the bug.
		cls.manager_user = "fe16_expense_manager@expenseclaim.com"
		cls.report_user = "fe16_expense_report@expenseclaim.com"
		cls.outsider_user = "fe16_expense_outsider@expenseclaim.com"

		cls.manager_employee = _employee(cls.manager_user, ("Employee", "Manager"))
		# Actually below the manager: this is the reports_to subtree the guard allows.
		cls.report_employee = _under(cls.manager_employee, cls.report_user)
		# Same company, no reports_to link: outside the manager's subtree.
		cls.outsider_employee = _employee(cls.outsider_user)

		_user(OUT_OF_SCOPE_APPROVER, ("Employee", "HR User"))
		cls.hr_users = {
			role: _user(f"fe16_{role.replace(' ', '_').lower()}@expenseclaim.com", ("Employee", role))
			for role in IN_SCOPE_ROLES
		}

		# Ensure the "Travel" Expense Claim Type has an account for _Test Company 3
		# so that GL entries can be created and the test reaches the accounting journal error.
		company = company_name  # _Test Company 3
		expense_account = frappe.db.get_value(
			"Account", {"account_name": "Travel Expenses", "company": company, "is_group": 0}
		)
		if not expense_account:
			parent_account = frappe.db.get_value(
				"Account", {"account_name": "Indirect Expenses", "company": company, "is_group": 1}
			) or frappe.db.get_value(
				"Account", {"root_type": "Expense", "company": company, "is_group": 1}, order_by="lft"
			)
			if parent_account:
				expense_account = frappe.get_doc(
					{
						"doctype": "Account",
						"account_name": "Travel Expenses",
						"company": company,
						"parent_account": parent_account,
						"account_type": "Expense Account",
						"root_type": "Expense",
					}
				).insert(ignore_permissions=True).name

		if expense_account:
			if not frappe.db.exists("Expense Claim Type", {"expense_type": "Travel"}):
				ect = frappe.get_doc(
					{
						"doctype": "Expense Claim Type",
						"expense_type": "Travel",
					}
				)
				ect.insert(ignore_permissions=True)
			else:
				ect = frappe.get_doc("Expense Claim Type", {"expense_type": "Travel"})

			if not frappe.db.exists("Expense Claim Account", {"parent": ect.name, "company": company}):
				ect.append("accounts", {"company": company, "default_account": expense_account})
				ect.save(ignore_permissions=True)

		# Configure default_expense_claim_payable_account for _Test Company 3
		# so that ExpenseClaim.set_payable_account() finds a valid account during submit.
		company_doc = frappe.get_doc("Company", company_name)
		if not company_doc.default_expense_claim_payable_account:
			company_doc.default_expense_claim_payable_account = company_doc.default_payable_account
			company_doc.save(ignore_permissions=True)

		# Committed so the User/Employee fixtures outlive the per-test rollback,
		# exactly as the FE-15 suite does.
		frappe.db.commit()  # nosemgrep

	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	# ------------------------------------------------------------------
	# Fixtures
	# ------------------------------------------------------------------

	def _claim_for(self, employee: str, approver: str) -> str:
		"""A draft claim filed by ``employee``'s own user and assigned to ``approver``.

		Creation runs as the employee because that is the only caller
		validate_employee_scope() accepts unaided. Naming the manager as approver is
		what production does, and it is also what makes the share exist:
		share_doc_with_approver() grants the approver submit, which is where the
		Manager's permission on the document comes from -- the Manager role holds no
		Expense Claim DocPerm at all.

		Leaves the session on Administrator, so callers must build the claim BEFORE
		frappe.set_user(<the user under test>): doing it the other way round silently
		runs the assertion as Administrator, which holds every permission and makes
		the permlevel and scope assertions below vacuous.
		"""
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

	def _in_scope_claim(self) -> str:
		return self._claim_for(self.report_employee, self.manager_user)

	def _out_of_scope_claim(self) -> str:
		return self._claim_for(self.outsider_employee, OUT_OF_SCOPE_APPROVER)

	def assert_untouched(self, name: str):
		doc = frappe.get_doc("Expense Claim", name)
		self.assertEqual(doc.docstatus, 0, f"{name} must still be a draft")
		self.assertEqual(doc.approval_status, "Draft", f"{name} must still be Draft")

	# ------------------------------------------------------------------
	# 1. The decision workflow itself gets past both obstacles.
	# ------------------------------------------------------------------

	def test_manager_approve_reaches_the_accounting_layer(self):
		"""1. The 403 is gone: the decision is accepted and only accounting stops it.

		Tolerant on purpose. On a company without the journal configuration the
		submit ends in ERPNext's accounting error, and what matters here is *which*
		error it is; on a properly configured company the same call must simply
		approve. Either way the employee-scope PermissionError must never appear,
		because that was the bug.
		"""
		name = self._in_scope_claim()

		frappe.set_user(self.manager_user)
		try:
			result = approve_request("Expense Claim", name)
		except frappe.ValidationError as e:
			self.assertNotIn(SCOPE_ERROR, str(e), "the employee-scope 403 is back")
			self.assertIn(ACCOUNTING_ERROR, str(e), "only the accounting setup may stop an in-scope decision")
			return

		self.assertEqual(result, "Approved")
		doc = frappe.get_doc("Expense Claim", name)
		self.assertEqual(doc.docstatus, 1)
		self.assertEqual(doc.approval_status, "Approved")

	def test_manager_reject_reaches_the_accounting_layer(self):
		"""1b. Same for the refusal branch: a rejection is a submit too."""
		name = self._in_scope_claim()

		frappe.set_user(self.manager_user)
		try:
			result = reject_request("Expense Claim", name)
		except frappe.ValidationError as e:
			self.assertNotIn(SCOPE_ERROR, str(e))
			self.assertIn(ACCOUNTING_ERROR, str(e))
			return

		self.assertEqual(result, "Rejected")
		self.assertEqual(frappe.get_doc("Expense Claim", name).approval_status, "Rejected")

	def test_manager_get_permlevel_access_excludes_the_decision_field(self):
		"""The permlevel obstacle is real for this role, so the flag has something to fix."""
		name = self._in_scope_claim()
		frappe.set_user(self.manager_user)
		claim = frappe.get_doc("Expense Claim", name)
		self.assertNotIn(1, claim.get_permlevel_access())

	def test_decision_field_is_reset_without_the_permlevel_flag_and_kept_with_it(self):
		"""2. Both sides of the permlevel mechanism, asserted directly.

		approval_status is permlevel 1 and the Manager role reaches only permlevel 0,
		so Frappe's validate_higher_perm_levels() would silently undo the decision and
		the submit would then fail on on_submit() with "Approval Status must be
		'Approved' or 'Rejected'" -- a half-applied fix that looks like a working save.
		Called directly because the Manager holds no permlevel-0 write either (only
		the approver share, which is write=0), so save() would raise Frappe's own
		check_permission() first and the reset would never be reached.
		"""
		name = self._in_scope_claim()
		frappe.set_user(self.manager_user)
		claim = frappe.get_doc("Expense Claim", name)

		claim.set("approval_status", "Approved")
		claim.validate_higher_perm_levels()
		self.assertEqual(
			claim.approval_status,
			"Draft",
			"without the flag Frappe resets the permlevel-1 decision field",
		)

		claim.flags.ignore_permlevel_for_fields = ["approval_status"]
		claim.set("approval_status", "Approved")
		claim.validate_higher_perm_levels()
		self.assertEqual(
			claim.approval_status,
			"Approved",
			"the decision must survive when the workflow declares the field",
		)

	# ------------------------------------------------------------------
	# 2./5. The hierarchical scope still decides who may decide.
	# ------------------------------------------------------------------

	def test_manager_cannot_approve_claim_out_of_scope(self):
		name = self._out_of_scope_claim()

		frappe.set_user(self.manager_user)
		with self.assertRaises(FrappePermissionError):
			approve_request("Expense Claim", name)

		self.assert_untouched(name)

	def test_manager_cannot_reject_claim_out_of_scope(self):
		name = self._out_of_scope_claim()

		frappe.set_user(self.manager_user)
		with self.assertRaises(FrappePermissionError):
			reject_request("Expense Claim", name)

		self.assert_untouched(name)

	def test_out_of_scope_refusal_precedes_the_business_validation(self):
		"""The out-of-scope refusal comes from _assert_can_approve(), not from validate().

		Pins which guard fires. _assert_can_approve() runs before either flag is set,
		so its message is the authorisation one and never the employee-scope one: that
		ordering is the reason the Manager's scope cannot be widened from the DocType.
		"""
		name = self._out_of_scope_claim()

		frappe.set_user(self.manager_user)
		with self.assertRaises(FrappePermissionError) as ctx:
			approve_request("Expense Claim", name)

		self.assertNotIn(SCOPE_ERROR, str(ctx.exception))
		self.assert_untouched(name)

	# ------------------------------------------------------------------
	# 3. The Manager gains the decision, not general write access.
	# ------------------------------------------------------------------

	def test_manager_cannot_modify_a_teammates_claim_outside_the_decision_workflow(self):
		"""3. Even inside their own subtree, a plain edit is still refused."""
		name = self._in_scope_claim()

		frappe.set_user(self.manager_user)
		claim = frappe.get_doc("Expense Claim", name)
		with self.assertRaises(FrappePermissionError) as ctx:
			claim.validate_employee_scope()
		self.assertIn(SCOPE_ERROR, str(ctx.exception))

	def test_decision_flag_lifts_the_scope_check_on_an_existing_claim(self):
		"""The positive half of the flag, isolated from permissions and from GL.

		Proves the flag is what unblocks the 403, so a regression that drops it
		fails here and not only through the endpoint.
		"""
		name = self._in_scope_claim()

		frappe.set_user(self.manager_user)
		claim = frappe.get_doc("Expense Claim", name)
		claim.flags.ignore_employee_scope = True
		claim.validate_employee_scope()  # must not raise

	def test_decision_flag_never_authorises_creating_a_claim_for_someone_else(self):
		"""3. The safety rail: the flag is inert on a document that does not exist.

		`ignore_employee_scope` is honoured only when `not self.is_new()`, so no
		caller can ever use it to insert a claim on another employee's behalf, even
		if a future one sets it more carelessly than _decide_request() does.
		"""
		frappe.set_user(self.manager_user)
		# new_doc() marks the document as not yet persisted (__islocal = 1), exactly
		# as insert() does before validate() runs. get_doc({...}) leaves __islocal
		# unset, so it would misrepresent the insert path as an existing claim.
		claim = frappe.new_doc("Expense Claim")
		claim.employee = self.report_employee
		claim.company = company_name
		self.assertTrue(claim.is_new())
		claim.flags.ignore_employee_scope = True

		with self.assertRaises(FrappePermissionError) as ctx:
			claim.validate_employee_scope()
		self.assertIn(SCOPE_ERROR, str(ctx.exception))

	def test_manager_role_holds_no_expense_claim_docperm(self):
		"""No global permission was widened.

		The Manager's submit on an Expense Claim comes exclusively from the approver
		share created by share_doc_with_approver(); the role itself owns nothing here.
		Read from tabDocPerm rather than frappe.has_permission(), because the
		effective right is the union over every role the user holds and the Employee
		role alone already grants create/share/report/print/email.
		"""
		rows = frappe.get_all(
			"DocPerm",
			filters={"parent": "Expense Claim", "role": "Manager"},
			fields=["permlevel", "read", "write", "submit", "cancel", "create", "amend", "delete"],
		)
		self.assertEqual(rows, [], "the Manager role must hold no Expense Claim DocPerm")

	def test_expense_claim_role_list_is_unchanged(self):
		"""The roles that were already there are exactly the ones still there."""
		roles = frappe.get_all(
			"DocPerm",
			filters={"parent": "Expense Claim"},
			fields=["role"],
			pluck="role",
			distinct=True,
		)
		self.assertEqual(
			sorted(roles),
			["All", "Employee", "Expense Approver", "HR Manager", "HR User"],
			"the Expense Claim role list must be exactly what it was before",
		)

	# ------------------------------------------------------------------
	# 4. The roles that were already allowed keep behaving the same way.
	# ------------------------------------------------------------------

	def test_hr_roles_keep_modifying_other_peoples_claims_without_any_flag(self):
		"""4. HR User / HR Manager / Expense Approver still bypass the scope check.

		No flag involved: these three are the ones named in
		ROLES_ALLOWED_TO_CLAIM_FOR_OTHERS, so this is the branch that must survive
		the new condition sitting right above it.
		"""
		name = self._in_scope_claim()

		for role, user in self.hr_users.items():
			with self.subTest(role=role):
				frappe.set_user(user)
				claim = frappe.get_doc("Expense Claim", name)
				claim.validate_employee_scope()  # must not raise

	def test_employee_still_needs_no_flag_for_their_own_claim(self):
		"""4b. The filer keeps working on their own claim, with no flag at all."""
		name = self._in_scope_claim()
		frappe.set_user(self.report_user)
		claim = frappe.get_doc("Expense Claim", name)
		claim.validate_employee_scope()  # must not raise
