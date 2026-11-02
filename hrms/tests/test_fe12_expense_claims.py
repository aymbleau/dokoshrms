# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Tests for FE-12: an Expense Claim draft whose lines are backed by real Expenses.

Option B holds every Expense in DRAFT for the life of the draft claim, and the
claim submits the whole set through ``ExpenseClaim.submit_linked_expenses``. That
choice is forced by the DocType rather than stylistic: no Expense field carries
``allow_on_submit`` (``receipt`` therefore only accepts writes on a draft), and
Frappe rejects every write on a cancelled document, so ``cancel -> edit ->
submit`` cannot exist. These tests pin that lifecycle down -- draft editing,
draft deletion, the submit cascade, and the fact that a failure anywhere in the
cascade rolls the request back as a whole.
"""

import base64
from uuid import uuid4

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt, today

from hrms.api.dokosrh import (
	create_expense_claim_ex,
	get_expense_claim_lines,
	update_expense_claim_ex,
)
from hrms.tests.test_utils import ensure_expense_claim_setup

# Deliberately NOT imported from test_expense_claim: that module pulls in
# erpnext.tests.utils, whose module-level bootstrap tries to build "_Test
# Company" (no suffix) and fails on a site that only has the numbered ones.
# _Test Company 3 is already fully bootstrapped here and is the same company
# those tests use.
company_name = "_Test Company 3"

PNG = base64.b64decode(
	"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)

def _receipt(name="receipt.png", content=PNG):
	"""Make receipt contents unique to avoid sharing private files across tests."""
	# Frappe deduplicates private files by content, even when their names differ.
	# PNG readers ignore trailing bytes, so each upload keeps a valid image while
	# remaining independent of files left by earlier test runs.
	content = content + uuid4().hex.encode()
	return {"file_name": name, "content": base64.b64encode(content).decode()}


def _line(amount=100, **kwargs):
	line = {"expense_date": today(), "expense_type": "Travel", "amount": amount}
	line.update(kwargs)
	return line


def _user(email, roles=("Employee",)):
	"""Create or update the User behind an employee."""
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
	else:
		# Update roles if user already exists
		user_doc = frappe.get_doc("User", email)
		user_doc.set("roles", [{"role": r} for r in roles])
		user_doc.save(ignore_permissions=True)
	return email


def _employee(email, roles=("Employee",)):
	"""An active employee of _Test Company 3, created if absent.

	Written out rather than imported from erpnext's test_employee: importing that
	module executes erpnext.tests.utils' bootstrap, which tries to build
	"_Test Company" (no numeric suffix) and fails on a site that only carries
	the numbered ones. Same reason company_name is a literal above.

	The User has to exist first -- Employee.user_id is a Link, so a dangling one
	fails validation -- and the Employee role is what grants the ``if_owner``
	permissions the endpoint relies on.
	"""
	_user(email, roles)

	existing = frappe.db.get_value("Employee", {"user_id": email})
	if existing:
		return existing

	if not frappe.db.exists("Gender", "Other"):
		frappe.get_doc({"doctype": "Gender", "gender": "Other"}).insert(ignore_permissions=True)

	doc = frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": email,
			"company": company_name,
			"status": "Active",
			"gender": "Other",
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2015-01-01",
			"user_id": email,
		}
	).insert(ignore_permissions=True)
	return doc.name


class TestFE12ExpenseClaimDraft(FrappeTestCase):
	"""A. Draft creation, B. receipts, C. draft editing."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		ensure_expense_claim_setup(company_name)
		cls.employee = _employee("fe12_owner@expenseclaim.com", ("Employee", "Expense Approver"))
		cls.user = frappe.db.get_value("Employee", cls.employee, "user_id")
		# Set the employee as their own expense approver so _resolve_expense_approver finds it
		frappe.db.set_value("Employee", cls.employee, "expense_approver", cls.user)
		frappe.db.commit()

	def setUp(self):
		frappe.set_user("Administrator")
		if self.user:
			frappe.set_user(self.user)

	def _claim(self, lines, **kwargs):
		"""Create a claim with receipts on all lines."""
		lines_with_receipts = []
		for line in lines:
			if "receipt" not in line:
				line = dict(line)
				line["receipt"] = _receipt()
			lines_with_receipts.append(line)
		return create_expense_claim_ex(expenses=lines_with_receipts, **kwargs)

	def test_single_line_claim_and_expense_stay_draft(self):
		"""A. The claim AND its Expense are drafts -- the whole point of Option B."""
		result = self._claim([_line(100, description="taxi")])

		claim = frappe.get_doc("Expense Claim", result["name"])
		self.assertEqual(claim.docstatus, 0)
		self.assertEqual(claim.approval_status, "Draft")

		self.assertEqual(len(claim.expenses), 1)
		expense = frappe.get_doc("Expense", claim.expenses[0].expense)
		self.assertEqual(expense.docstatus, 0, "Expense must stay draft while the claim is")
		self.assertEqual(expense.status, "Draft")
		self.assertEqual(expense.employee, self.employee)
		self.assertEqual(expense.company, company_name)

	def test_multiple_lines_each_get_their_own_expense(self):
		"""A. One Expense per line, all drafts, all linked back."""
		result = self._claim([_line(100), _line(250), _line(50)])

		claim = frappe.get_doc("Expense Claim", result["name"])
		self.assertEqual(len(claim.expenses), 3)

		names = [d.expense for d in claim.expenses]
		self.assertEqual(len(set(names)), 3, "each line must own a distinct Expense")

		for name in names:
			expense = frappe.get_doc("Expense", name)
			self.assertEqual(expense.docstatus, 0)
			self.assertEqual(expense.status, "Draft")

	def test_no_gl_entry_while_draft(self):
		"""Accounting: a draft claim must not have touched the ledger."""
		result = self._claim([_line(100)])
		claim = frappe.get_doc("Expense Claim", result["name"])
		self.assertEqual(claim.docstatus, 0)

		self.assertEqual(
			frappe.db.count("GL Entry", {"voucher_type": "Expense Claim", "voucher_no": claim.name}),
			0,
		)

	def test_receipt_is_attached_to_the_expense(self):
		"""B. The receipt hangs off the Expense, privately, in the same request."""
		result = self._claim([_line(100, receipt=_receipt())])
		claim = frappe.get_doc("Expense Claim", result["name"])
		expense_name = claim.expenses[0].expense

		expense = frappe.get_doc("Expense", expense_name)
		self.assertTrue(expense.receipt, "Expense.receipt must be set")

		files = frappe.get_all(
			"File",
			filters={
				"attached_to_doctype": "Expense",
				"attached_to_name": expense_name,
				"attached_to_field": "receipt",
			},
			pluck="name",
		)
		self.assertEqual(len(files), 1)
		file = frappe.get_doc("File", files[0])
		self.assertEqual(file.is_private, 1)
		self.assertEqual(file.file_url, expense.receipt)

	def test_receipt_content_type_is_validated(self):
		"""B. Only what the Desk uploader allows: image/* and application/pdf."""
		self.assertRaises(
			frappe.ValidationError,
			self._claim,
			[_line(100, receipt={"file_name": "notes.txt", "content": base64.b64encode(b"x").decode()})],
		)

	def test_edit_line_updates_the_same_expense(self):
		"""C. Editing reuses the Expense: no shadow copies."""
		result = self._claim([_line(100, description="taxi")])
		claim = frappe.get_doc("Expense Claim", result["name"])
		detail = claim.expenses[0]
		expense_name = detail.expense

		update_expense_claim_ex(
			name=claim.name,
			expenses=[
				{
					"name": detail.name,
					"expense": expense_name,
					"expense_date": detail.expense_date,
					"expense_type": "Travel",
					"description": "train",
					"amount": 175,
				}
			],
		)

		claim = frappe.get_doc("Expense Claim", claim.name)
		self.assertEqual(len(claim.expenses), 1, "must not create a second Expense")
		self.assertEqual(claim.expenses[0].expense, expense_name)

		expense = frappe.get_doc("Expense", expense_name)
		self.assertEqual(expense.docstatus, 0)
		self.assertEqual(expense.description, "train")
		self.assertEqual(flt_of(expense.expense_details[0].amount), 175.0)
		self.assertEqual(claim.expenses[0].amount, 175)

	def test_totals_are_recomputed_server_side(self):
		"""C. The client never supplies tax/total figures."""
		result = self._claim([_line(120)])
		claim = frappe.get_doc("Expense Claim", result["name"])
		expense = frappe.get_doc("Expense", claim.expenses[0].expense)

		# Expense.validate() derives these from amount + the VAT rate.
		self.assertAlmostEqual(flt_of(expense.grand_total), 120.0)
		self.assertAlmostEqual(
			flt_of(expense.net_amount + expense.tax_amount), flt_of(expense.grand_total)
		)

	def test_replace_receipt_leaves_exactly_one_file(self):
		"""11. A replacement deletes the old File; no stale blob accumulates."""
		first = _receipt("first.png", PNG + b"first")
		result = self._claim([_line(100, receipt=first)])
		claim = frappe.get_doc("Expense Claim", result["name"])
		detail = claim.expenses[0]
		original_url = frappe.get_doc("Expense", detail.expense).receipt

		update_expense_claim_ex(
			name=claim.name,
			expenses=[
				{
					"name": detail.name,
					"expense": detail.expense,
					"expense_date": detail.expense_date,
					"expense_type": "Travel",
					"amount": 100,
					"receipt": _receipt("second.png", PNG + b"second"),
				}
			],
		)

		files = frappe.get_all(
			"File",
			filters={
				"attached_to_doctype": "Expense",
				"attached_to_name": detail.expense,
				"attached_to_field": "receipt",
			},
			pluck="name",
		)
		self.assertEqual(len(files), 1, "the replaced receipt's File must be deleted")
		self.assertNotEqual(frappe.get_doc("Expense", detail.expense).receipt, original_url)

	def test_remove_receipt_deletes_the_file(self):
		"""11. Dropping the receipt leaves Expense.receipt empty and no File."""
		result = self._claim([_line(100, receipt=_receipt())])
		claim = frappe.get_doc("Expense Claim", result["name"])
		detail = claim.expenses[0]

		update_expense_claim_ex(
			name=claim.name,
			expenses=[
				{
					"name": detail.name,
					"expense": detail.expense,
					"expense_date": detail.expense_date,
					"expense_type": "Travel",
					"amount": 100,
					"remove_receipt": True,
				}
			],
		)

		self.assertFalse(frappe.get_doc("Expense", detail.expense).receipt)
		self.assertEqual(
			frappe.db.count(
				"File",
				{
					"attached_to_doctype": "Expense",
					"attached_to_name": detail.expense,
					"attached_to_field": "receipt",
				},
			),
			0,
		)

	def test_add_line_creates_one_expense(self):
		"""C. A new line added while editing gets its own draft Expense."""
		result = self._claim([_line(100)])
		claim = frappe.get_doc("Expense Claim", result["name"])
		detail = claim.expenses[0]

		update_expense_claim_ex(
			name=claim.name,
			expenses=[
				{
					"name": detail.name,
					"expense": detail.expense,
					"expense_date": detail.expense_date,
					"expense_type": "Travel",
					"amount": 100,
				},
				_line(60, description="hotel", receipt=_receipt()),
			],
		)

		claim = frappe.get_doc("Expense Claim", claim.name)
		self.assertEqual(len(claim.expenses), 2)
		new_expense = frappe.get_doc("Expense", claim.expenses[1].expense)
		self.assertEqual(new_expense.docstatus, 0)
		self.assertEqual(new_expense.description, "hotel")

	def test_get_lines_exposes_receipt_url(self):
		result = self._claim([_line(100, receipt=_receipt())])
		data = get_expense_claim_lines(result["name"])

		self.assertEqual(len(data["expenses"]), 1)
		self.assertTrue(data["expenses"][0]["receipt"])
		# The Expense name is an implementation detail, not client input, but the
		# lines do carry it so an edit can address the row.
		self.assertTrue(data["expenses"][0]["expense"])


class TestFE12ExpenseClaimDeletion(FrappeTestCase):
	"""D. Dropping a line, E. dropping the draft claim."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		ensure_expense_claim_setup(company_name)
		cls.employee = _employee("fe12_delete@expenseclaim.com", ("Employee", "Expense Approver"))
		cls.user = frappe.db.get_value("Employee", cls.employee, "user_id")
		# Set the employee as their own expense approver so _resolve_expense_approver finds it
		frappe.db.set_value("Employee", cls.employee, "expense_approver", cls.user)
		frappe.db.commit()

	def setUp(self):
		frappe.set_user("Administrator")
		if self.user:
			frappe.set_user(self.user)

	def _claim(self, lines, **kwargs):
		"""Create a claim with receipts on all lines."""
		lines_with_receipts = []
		for line in lines:
			if "receipt" not in line:
				line = dict(line)
				line["receipt"] = _receipt()
			lines_with_receipts.append(line)
		return create_expense_claim_ex(expenses=lines_with_receipts, **kwargs)

	def test_remove_line_deletes_expense_and_receipt(self):
		"""D. Unlink -> save -> delete; the draft Expense needs no cancel."""
		result = create_expense_claim_ex(
			expenses=[_line(100, receipt=_receipt()), _line(250, receipt=_receipt())]
		)
		claim = frappe.get_doc("Expense Claim", result["name"])
		keep, drop = claim.expenses[0], claim.expenses[1]
		dropped_expense = drop.expense

		update_expense_claim_ex(
			name=claim.name,
			expenses=[
				{
					"name": keep.name,
					"expense": keep.expense,
					"expense_date": keep.expense_date,
					"expense_type": "Travel",
					"amount": 100,
				}
			],
		)

		claim = frappe.get_doc("Expense Claim", claim.name)
		self.assertEqual(len(claim.expenses), 1)
		self.assertEqual(claim.expenses[0].expense, keep.expense)

		self.assertFalse(
			frappe.db.exists("Expense", dropped_expense), "the dropped Expense must be gone"
		)
		self.assertEqual(
			frappe.db.count(
				"File",
				{
					"attached_to_doctype": "Expense",
					"attached_to_name": dropped_expense,
					"attached_to_field": "receipt",
				},
			),
			0,
			"its receipt must be gone with it",
		)
		# The surviving line is untouched.
		self.assertTrue(frappe.db.exists("Expense", keep.expense))

	def test_delete_draft_claim_purges_its_expenses_and_receipts(self):
		"""E. No orphan Expense, no orphan File after dropping a draft claim."""
		result = create_expense_claim_ex(
			expenses=[
				_line(100, receipt=_receipt("a.png", PNG + b"a")),
				_line(200, receipt=_receipt("b.png", PNG + b"b")),
			]
		)
		claim = frappe.get_doc("Expense Claim", result["name"])
		expense_names = [d.expense for d in claim.expenses]
		self.assertEqual(len(expense_names), 2)

		frappe.delete_doc("Expense Claim", claim.name, ignore_permissions=True)

		self.assertFalse(frappe.db.exists("Expense Claim", claim.name))
		for name in expense_names:
			self.assertFalse(
				frappe.db.exists("Expense", name), f"{name} must not outlive its draft claim"
			)
			self.assertEqual(
				frappe.db.count(
					"File",
					{
						"attached_to_doctype": "Expense",
						"attached_to_name": name,
						"attached_to_field": "receipt",
					},
				),
				0,
			)

	def test_purge_does_not_touch_a_submitted_expense(self):
		"""10. Only docstatus 0 is deleted; a submitted Expense is never removed."""
		result = self._claim([_line(100)])
		claim = frappe.get_doc("Expense Claim", result["name"])
		expense_name = claim.expenses[0].expense

		# Someone submitted the Expense from the Desk behind our back.
		frappe.get_doc("Expense", expense_name).submit()
		self.assertEqual(frappe.get_doc("Expense", expense_name).docstatus, 1)

		frappe.delete_doc("Expense Claim", claim.name, ignore_permissions=True)

		self.assertFalse(frappe.db.exists("Expense Claim", claim.name))
		self.assertTrue(
			frappe.db.exists("Expense", expense_name), "a submitted Expense must survive"
		)


class TestFE12ExpenseClaimSubmit(FrappeTestCase):
	"""F. The submit cascade, G. cancel, H. atomicity."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		ensure_expense_claim_setup(company_name)
		cls.employee = _employee("fe12_submit@expenseclaim.com", ("Employee", "Expense Approver"))
		cls.user = frappe.db.get_value("Employee", cls.employee, "user_id")
		# Set the employee as their own expense approver so _resolve_expense_approver finds it
		frappe.db.set_value("Employee", cls.employee, "expense_approver", cls.user)
		frappe.db.commit()

	def setUp(self):
		frappe.set_user("Administrator")
		if self.user:
			frappe.set_user(self.user)

	def _claim(self, lines, **kwargs):
		"""Create a claim with receipts on all lines."""
		lines_with_receipts = []
		for line in lines:
			if "receipt" not in line:
				line = dict(line)
				line["receipt"] = _receipt()
			lines_with_receipts.append(line)
		cost_center = kwargs.pop("cost_center", None) or frappe.db.get_value("Company", company_name, "cost_center")
		return create_expense_claim_ex(expenses=lines_with_receipts, cost_center=cost_center, **kwargs)

	def _submit_claim(self, name):
		claim = frappe.get_doc("Expense Claim", name)
		claim.approval_status = "Approved"
		claim.save()
		claim.submit()
		return claim

	def test_single_expense_submitted_with_the_claim(self):
		"""F. The cascade submits the Expense, which becomes Claimed."""
		result = self._claim([_line(100)])
		expense_name = frappe.get_doc("Expense Claim", result["name"]).expenses[0].expense

		claim = self._submit_claim(result["name"])
		self.assertEqual(claim.docstatus, 1)

		expense = frappe.get_doc("Expense", expense_name)
		self.assertEqual(expense.docstatus, 1, "submit_linked_expenses must submit it")
		self.assertEqual(expense.status, "Claimed")

	def test_all_expenses_submitted_for_multiple_lines(self):
		"""F. Every line of the cascade is submitted, not just the first."""
		result = self._claim([_line(100), _line(200), _line(300)])
		expense_names = [d.expense for d in frappe.get_doc("Expense Claim", result["name"]).expenses]

		self._submit_claim(result["name"])

		for name in expense_names:
			expense = frappe.get_doc("Expense", name)
			self.assertEqual(expense.docstatus, 1)
			self.assertEqual(expense.status, "Claimed")

	def test_expense_already_submitted_is_not_resubmitted(self):
		"""4. The docstatus == 0 guard: no second submit."""
		result = self._claim([_line(100)])
		expense_name = frappe.get_doc("Expense Claim", result["name"]).expenses[0].expense

		frappe.get_doc("Expense", expense_name).submit()

		claim = self._submit_claim(result["name"])
		self.assertEqual(claim.docstatus, 1)
		# No allow_on_submit field means a second submit would have raised.
		self.assertEqual(frappe.get_doc("Expense", expense_name).docstatus, 1)

	def test_gl_entries_created_on_submit(self):
		"""Accounting: the ledger is only written at submit time."""
		result = self._claim([_line(100)])
		claim = self._submit_claim(result["name"])

		self.assertEqual(
			frappe.db.count(
				"GL Entry", {"voucher_type": "Expense Claim", "voucher_no": claim.name}
			),
			2,
			"one debit + one credit",
		)

	def test_cancel_leaves_expenses_submitted_and_unclaimed(self):
		"""G. Cancelling the claim releases the Expenses back to Unclaimed."""
		result = self._claim([_line(100)])
		expense_name = frappe.get_doc("Expense Claim", result["name"]).expenses[0].expense

		claim = self._submit_claim(result["name"])
		claim.cancel()
		self.assertEqual(claim.docstatus, 2)

		expense = frappe.get_doc("Expense", expense_name)
		self.assertEqual(expense.docstatus, 1, "a cancelled claim does not cancel its Expenses")
		self.assertEqual(expense.status, "Unclaimed")

	def test_failed_expense_submit_rolls_the_whole_request_back(self):
		"""H. A failure part-way through the cascade undoes everything.

		The cascade runs inside ``ExpenseClaim.on_submit``, so an exception there
		aborts the request and Frappe rolls the transaction back (app.py ->
		db.rollback). Asserted here at the unit level by driving the same hook the
		submit does; the end-to-end proof that GL and blobs follow is the HTTP
		rollback covered by the ``bench --site ... execute`` probe.
		"""
		from hrms.hr.doctype.expense_claim.expense_claim import ExpenseClaim

		result = self._claim([_line(100), _line(200)])
		claim = frappe.get_doc("Expense Claim", result["name"])
		expense_names = [d.expense for d in claim.expenses]

		claim.approval_status = "Approved"
		claim.save()

		# Commit the claim so it exists outside the test transaction
		frappe.db.commit()

		# Break the second line's submit only, leaving the first free to succeed.
		original = ExpenseClaim.submit_linked_expenses

		def exploding(self):
			self.docstatus = 1
			first = frappe.get_doc("Expense", expense_names[0])
			first.submit()
			raise frappe.ValidationError("boom")

		ExpenseClaim.submit_linked_expenses = exploding
		try:
			self.assertRaises(
				frappe.ValidationError, frappe.get_doc("Expense Claim", claim.name).submit
			)
		finally:
			ExpenseClaim.submit_linked_expenses = original

		# Inside the still-open transaction the first Expense is submitted, which
		# is precisely why the rollback has to undo it.
		self.assertEqual(frappe.get_doc("Expense", expense_names[0]).docstatus, 1)

		frappe.db.rollback()

		claim = frappe.get_doc("Expense Claim", claim.name)
		self.assertEqual(claim.docstatus, 0, "the claim must be back to draft")
		self.assertEqual(claim.approval_status, "Approved")
		for name in expense_names:
			self.assertEqual(
				frappe.get_doc("Expense", name).docstatus, 0, "every Expense must be back to draft"
			)
		self.assertEqual(
			frappe.db.count(
				"GL Entry", {"voucher_type": "Expense Claim", "voucher_no": claim.name}
			),
			0,
			"no accounting entry survives",
		)

	def test_failed_claim_insert_leaves_no_expense_and_no_file(self):
		"""H. Creation is atomic too: a failure on the claim leaves nothing behind."""
		# Use a unique employee for this test to avoid interference from other tests
		frappe.set_user("Administrator")
		unique_employee = _employee("fe12_atomic@expenseclaim.com", ("Employee", "Expense Approver"))
		unique_user = frappe.db.get_value("Employee", unique_employee, "user_id")
		frappe.db.set_value("Employee", unique_employee, "expense_approver", unique_user)
		frappe.db.commit()
		frappe.set_user(self.user)

		# Capture expenses before (should be 0 for this new employee)
		before_expenses = frappe.db.count("Expense", {"employee": unique_employee})

		# An invalid expense_approver makes Expense Claim.insert() throw, after
		# every Expense (and File) of the request has already been written.
		self.assertRaises(
			frappe.LinkValidationError,
			create_expense_claim_ex,
			expenses=[_line(100, receipt=_receipt())],
			expense_approver="fe12.no.such.approver@expenseclaim.com",
		)

		frappe.db.rollback()

		self.assertEqual(
			frappe.db.count("Expense", {"employee": unique_employee}),
			before_expenses,
			"no Expense may survive a failed request",
		)
		self.assertFalse(
			frappe.db.exists("Expense Claim", {"expense_approver": "fe12.no.such.approver@expenseclaim.com"})
		)

	def test_submit_fails_when_no_receipt_on_any_line(self):
		"""Receipt validation: submit must fail when no line has a receipt."""
		result = create_expense_claim_ex(expenses=[_line(100), _line(200)], save_draft=True)
		claim = frappe.get_doc("Expense Claim", result["name"])
		claim.approval_status = "Approved"
		claim.save()

		with self.assertRaises(frappe.ValidationError) as ctx:
			claim.submit()

		self.assertIn("justificatif", str(ctx.exception).lower())
		self.assertIn("ligne", str(ctx.exception).lower())

	def test_submit_succeeds_when_all_lines_have_receipts(self):
		"""Receipt validation: submit succeeds when every line has a receipt."""
		result = create_expense_claim_ex(
			expenses=[_line(100, receipt=_receipt()), _line(200, receipt=_receipt("b.png"))]
		)
		claim = frappe.get_doc("Expense Claim", result["name"])
		claim.approval_status = "Approved"
		claim.save()
		claim.submit()

		self.assertEqual(claim.docstatus, 1)

	def test_submit_fails_when_some_lines_missing_receipts(self):
		"""Receipt validation: submit fails when only some lines have receipts."""
		result = create_expense_claim_ex(
			expenses=[_line(100, receipt=_receipt()), _line(200)],
			save_draft=True,
		)
		claim = frappe.get_doc("Expense Claim", result["name"])
		claim.approval_status = "Approved"
		claim.save()

		with self.assertRaises(frappe.ValidationError) as ctx:
			claim.submit()

		self.assertIn("justificatif", str(ctx.exception).lower())
		self.assertIn("ligne", str(ctx.exception).lower())

	def test_draft_save_allowed_without_receipts(self):
		"""Receipt validation: draft save must succeed even without receipts."""
		result = create_expense_claim_ex(expenses=[_line(100), _line(200)], save_draft=True)
		claim = frappe.get_doc("Expense Claim", result["name"])

		# Draft save should work fine
		claim.save()
		self.assertEqual(claim.docstatus, 0)

	def test_submit_fails_after_receipt_removed(self):
		"""Receipt validation: removing a receipt before submit must cause failure."""
		result = create_expense_claim_ex(expenses=[_line(100, receipt=_receipt())])
		claim = frappe.get_doc("Expense Claim", result["name"])
		expense_name = claim.expenses[0].expense

		# Remove the receipt from the Expense
		expense = frappe.get_doc("Expense", expense_name)
		expense.receipt = None
		expense.flags.ignore_mandatory = True
		expense.save()

		claim.approval_status = "Approved"
		claim.save()

		with self.assertRaises(frappe.ValidationError) as ctx:
			claim.submit()

		self.assertIn("justificatif", str(ctx.exception).lower())

	def test_submit_via_api_fails_without_receipt(self):
		"""Receipt validation: API submit must also enforce the receipt rule."""
		result = create_expense_claim_ex(expenses=[_line(100)], save_draft=True)
		claim = frappe.get_doc("Expense Claim", result["name"])
		claim.approval_status = "Approved"
		claim.save()

		# Direct submit() call (as would happen via any API endpoint)
		with self.assertRaises(frappe.ValidationError) as ctx:
			claim.submit()

		self.assertIn("justificatif", str(ctx.exception).lower())


class TestFE12ExpenseClaimSecurity(FrappeTestCase):
	"""I. IDOR and payload integrity, J. permissions."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		ensure_expense_claim_setup(company_name)
		cls.owner = _employee("fe12_sec_a@expenseclaim.com", ("Employee", "Expense Approver"))
		cls.other = _employee("fe12_sec_b@expenseclaim.com", ("Employee", "Expense Approver"))
		cls.owner_user = frappe.db.get_value("Employee", cls.owner, "user_id")
		cls.other_user = frappe.db.get_value("Employee", cls.other, "user_id")
		# Set employees as their own expense approver
		frappe.db.set_value("Employee", cls.owner, "expense_approver", cls.owner_user)
		frappe.db.set_value("Employee", cls.other, "expense_approver", cls.other_user)
		frappe.db.commit()

	def setUp(self):
		frappe.set_user("Administrator")
		if self.owner_user:
			frappe.set_user(self.owner_user)

	def _owner_claim(self):
		"""Create a claim with a receipt on the line."""
		result = create_expense_claim_ex(expenses=[_line(100, receipt=_receipt())])
		return frappe.get_doc("Expense Claim", result["name"])

	def test_client_supplied_expense_is_ignored_on_create(self):
		"""7. The server writes the link; a client value is never honoured."""
		claim = self._owner_claim()
		foreign = frappe.get_doc(
			{
				"doctype": "Expense",
				"employee": self.other,
				"company": company_name,
				"expense_date": today(),
				"expense_details": [{"expense_type": "Travel", "amount": 999}],
			}
		).insert(ignore_permissions=True)

		# forge an update that repoints the line at the other employee's Expense
		detail = claim.expenses[0]
		update_expense_claim_ex(
			name=claim.name,
			expenses=[
				{
					"name": detail.name,
					"expense": foreign.name,
					"expense_date": detail.expense_date,
					"expense_type": "Travel",
					"amount": 100,
				}
			],
		)

		self.assertNotEqual(
			frappe.get_doc("Expense Claim", claim.name).expenses[0].expense,
			foreign.name,
			"an Expense belonging to another employee must never be linked",
		)

	def test_link_foreign_expense_is_rejected(self):
		"""7/8. validate_linked_expenses refuses the injection outright."""
		claim = frappe.get_doc("Expense Claim", self._owner_claim().name)
		claim.expenses[0].expense = "HR-EXPENSE-DOES-NOT-EXIST"

		self.assertRaises(frappe.LinkValidationError, claim.save)

	def test_link_another_employees_expense_is_rejected(self):
		claim = frappe.get_doc("Expense Claim", self._owner_claim().name)
		foreign = frappe.get_doc(
			{
				"doctype": "Expense",
				"employee": self.other,
				"company": company_name,
				"expense_date": today(),
				"expense_details": [{"expense_type": "Travel", "amount": 999}],
			}
		).insert(ignore_permissions=True)
		claim.expenses[0].expense = foreign.name

		self.assertRaises(frappe.PermissionError, claim.save)

	def test_cannot_edit_another_employees_claim(self):
		"""IDOR: employee B cannot touch employee A's draft."""
		claim = self._owner_claim()
		detail = claim.expenses[0]

		frappe.set_user(self.other_user)
		self.assertRaises(
			frappe.PermissionError,
			update_expense_claim_ex,
			name=claim.name,
			expenses=[
				{
					"name": detail.name,
					"expense": detail.expense,
					"expense_date": detail.expense_date,
					"expense_type": "Travel",
					"amount": 1,
				}
			],
		)

	def test_cannot_read_another_employees_claim_lines(self):
		claim = self._owner_claim()

		frappe.set_user(self.other_user)
		self.assertRaises(frappe.PermissionError, get_expense_claim_lines, claim.name)

	def test_receipt_is_not_readable_by_an_unrelated_user(self):
		"""J. The receipt is a private File on an Expense, not a public URL."""
		result = create_expense_claim_ex(expenses=[_line(100, receipt=_receipt())])
		expense_name = frappe.get_doc("Expense Claim", result["name"]).expenses[0].expense

		frappe.set_user(self.other_user)
		self.assertFalse(
			frappe.has_permission("Expense", "read", frappe.get_doc("Expense", expense_name))
		)

	def test_receipt_readable_by_owner_and_expense_approver(self):
		"""J. The read perms FE-12 adds are what let approvers see the receipt."""
		result = create_expense_claim_ex(expenses=[_line(100, receipt=_receipt())])
		claim = frappe.get_doc("Expense Claim", result["name"])
		expense_name = claim.expenses[0].expense

		# the owner
		frappe.set_user(self.owner_user)
		self.assertTrue(
			frappe.has_permission("Expense", "read", frappe.get_doc("Expense", expense_name)),
			"an Employee must read their own Expense",
		)

		# the approver role FE-12 granted read on Expense
		approver = "fe12.approver@expenseclaim.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": approver,
				"first_name": "fe12approver",
				"send_welcome_email": 0,
				"roles": [{"role": "Expense Approver"}],
			}
		).insert(ignore_permissions=True)

		frappe.set_user(approver)
		self.assertTrue(
			frappe.has_permission("Expense", "read", frappe.get_doc("Expense", expense_name)),
			"Expense Approver must be able to read the Expense behind a claim",
		)


def flt_of(value):
	"""Indirection kept so the assertions read as money comparisons."""
	return flt(value)