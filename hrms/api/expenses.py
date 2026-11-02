# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Expense claim and receipt endpoints for Dokos RH."""

import mimetypes

import frappe
from hrms.api.security_utils import _assert_hr_area
from frappe.utils import flt, getdate, today
from frappe.utils.file_manager import safe_b64decode, save_file

from erpnext.setup.utils import get_exchange_rate

from hrms.api.security_utils import _require_employee, _session_employee


@frappe.whitelist()
def create_expense_claim(
	expenses: list | str,
	expense_approver: str | None = None,
	cost_center: str | None = None,
	payable_account: str | None = None,
) -> str:
	"""Create a draft Expense Claim for the current employee (pending approval).

	`expenses` is a list of {expense_date, expense_type, description, amount}.
	"""
	employee = _require_employee()
	company = frappe.db.get_value("Employee", employee, "company")
	if isinstance(expenses, str):
		expenses = frappe.parse_json(expenses)

	# currency/exchange_rate are mandatory on Expense Claim but only filled by the
	# Desk form (fetch_from + set_exchange_rate JS). Replicate both server-side:
	# the claim currency is the employee's salary currency and the rate defaults
	# to 1 against the company currency.
	company_currency = frappe.db.get_value("Company", company, "default_currency")
	currency = frappe.db.get_value("Employee", employee, "salary_currency") or company_currency

	doc = frappe.get_doc(
		{
			"doctype": "Expense Claim",
			"employee": employee,
			"company": company,
			"currency": currency,
			"exchange_rate": get_exchange_rate(currency, company_currency),
			"posting_date": today(),
			"expense_approver": expense_approver,
			"cost_center": cost_center,
			"payable_account": payable_account,
			"approval_status": "Draft",
			"expenses": [
				{
					"expense_date": e.get("expense_date") or today(),
					"expense_type": e.get("expense_type"),
					"description": e.get("description"),
					"amount": e.get("amount"),
					"sanctioned_amount": e.get("amount"),
				}
				for e in (expenses or [])
			],
		}
	)
	doc.insert()
	return doc.name


# ---------------------------------------------------------------------------
# FE-12 — expense claims backed by real Expense documents
#
# ``Expense`` stays the technical owner of each line's receipt and is never
# exposed as a DokosRH record: every read and write below goes through the
# Expense Claim plus its ownership guard. The claim (Expense + receipt +
# Expense Claim) is written in ONE request so the standard Frappe transaction
# rolls everything back together — a receipt is stored with ``save_file`` in the
# same transaction, never through a separate ``upload_file`` HTTP call, which
# would leave a committed orphan File if a later step failed.
# ---------------------------------------------------------------------------

# Mirrors the Desk uploader restrictions (expense.js: allowed_file_types).
FE12_RECEIPT_CONTENT_TYPES = ("application/pdf", "image/")


def _fe12_lines(expenses) -> list[dict]:
	"""Normalise and minimally validate the incoming claim lines."""
	if isinstance(expenses, str):
		expenses = frappe.parse_json(expenses)
	expenses = expenses or []
	if not expenses:
		frappe.throw(frappe._("An expense claim needs at least one line."))
	for idx, line in enumerate(expenses):
		if not line.get("expense_type"):
			frappe.throw(frappe._("Line {0}: expense type is required.").format(idx + 1))
		if not flt(line.get("amount")) > 0:
			frappe.throw(frappe._("Line {0}: amount must be greater than zero.").format(idx + 1))
	return expenses


def _fe12_receipt_upload(idx: int, line: dict) -> tuple[str, bytes] | None:
	"""Return ``(file_name, content)`` for the receipt of line ``idx``, or None.

	Multipart ``receipt_<idx>`` is what the SPA sends. The base64 form keeps the
	endpoint callable from tests and other clients without a second request.

	Existing receipt URLs (strings starting with http://, https://, or /) are
	not new uploads; they are returned as-is by the frontend and should be
	ignored here.
	"""
	request = getattr(frappe.local, "request", None)
	upload = (getattr(request, "files", None) or {}).get(f"receipt_{idx}")
	if upload:
		return upload.filename, upload.stream.read()

	raw = line.get("receipt")
	if not raw:
		return None

	# If it's a string that looks like a URL, it's an existing receipt, not a new upload
	if isinstance(raw, str):
		if raw.startswith(("http://", "https://", "/")):
			return None
		file_name, _, encoded = raw.partition("|")
		content = encoded or ""
	else:
		file_name = raw.get("file_name")
		content = raw.get("content") or ""

	if not file_name or not content:
		frappe.throw(frappe._("Line {0}: receipt is empty.").format(idx + 1))

	# JSON carries the base64 as str; safe_b64decode concatenates onto b"===".
	if isinstance(content, str):
		content = content.encode()
	return file_name, safe_b64decode(content)


def _fe12_check_receipt(file_name: str, idx: int) -> None:
	content_type = mimetypes.guess_type(file_name)[0] or ""
	if not content_type.startswith(FE12_RECEIPT_CONTENT_TYPES):
		frappe.throw(
			frappe._("Line {0}: the receipt must be an image or a PDF.").format(idx + 1),
			title=frappe._("Unsupported receipt"),
		)


def _fe12_receipt_files(expense) -> list[str]:
	"""Names of the Files attached to ``Expense.receipt``.

	Filtered on the attachment coordinates only, never on ``file_url``: an
	Expense with no receipt must not match Files whose ``file_url`` is NULL, and
	``on_file_deletion`` is deliberately not reused (it compares ``File.name``
	against a URL, so it never matches, and it writes ``amount`` /
	``expense_type``, which no longer exist on Expense).
	"""
	return frappe.get_all(
		"File",
		filters={
			"attached_to_doctype": "Expense",
			"attached_to_name": expense.name,
			"attached_to_field": "receipt",
		},
		pluck="name",
	)


def _fe12_attach_receipt(expense, file_name: str, content: bytes, idx: int):
	"""Attach a receipt to a DRAFT Expense and return the File document.

	Any previous receipt is deleted first, so ``Expense.receipt`` always points
	at exactly one live File -- otherwise a replacement would leave the old
	blob behind. The Expense must still be docstatus 0: ``receipt`` is not
	allow_on_submit, so Frappe rejects the write once submitted. Under FE-12 it
	is always a draft here, which is what makes editing possible at all.
	"""
	_fe12_check_receipt(file_name, idx)
	_fe12_drop_receipt(expense, save=False)
	file_doc = save_file(file_name, content, "Expense", expense.name, is_private=1, df="receipt")
	expense.receipt = file_doc.file_url
	expense.save()
	return file_doc


def _fe12_drop_receipt(expense, save: bool = True) -> None:
	"""Detach and delete every File backing ``Expense.receipt``.

	Deletion goes through Frappe's File doctype so the blob is removed with it
	(``delete_doc`` -> ``remove_all``), in the same transaction as the caller.
	"""
	expense.receipt = None
	# Clear the stored link first: File deletion refuses while an Attach field
	# still references the file, even when the caller saves the Expense later.
	if expense.name:
		frappe.db.set_value("Expense", expense.name, "receipt", None, update_modified=False)
	for name in _fe12_receipt_files(expense):
		frappe.delete_doc("File", name, ignore_permissions=True)
	if save:
		expense.save()


def _fe12_apply_line(expense, line: dict) -> None:
	"""Write a claim line's business fields onto its DRAFT Expense.

	Amounts and tax rates are never taken from the client as truth: only
	``expense_type`` and ``amount`` are written, and ``Expense.validate()``
	recomputes tax_rate / net_amount / tax_amount / grand_total server-side on
	the save that follows.

	There is deliberately no cancel/resubmit path: under FE-12 the Expense is a
	draft, which is the only docstatus that accepts these writes (no Expense
	field is allow_on_submit, and Frappe rejects every write on a cancelled
	document).
	"""
	expense.expense_date = getdate(line.get("expense_date") or today())
	expense.description = line.get("description")
	if line.get("cost_center") is not None:
		expense.cost_center = line["cost_center"] or None
	if line.get("project") is not None:
		expense.project = line["project"] or None

	# Empty then append, not a plain list assignment: a child table has to hold
	# Document objects, and assigning dicts makes the next save() fail on them.
	expense.expense_details = []
	expense.append(
		"expense_details",
		{"expense_type": line.get("expense_type"), "amount": flt(line.get("amount"))},
	)


def _fe12_make_expense(employee: str, company: str, line: dict, idx: int):
	"""Create one DRAFT Expense — the technical owner of a claim line.

	Left in docstatus 0 on purpose. ``ExpenseClaim.submit_linked_expenses``
	submits it when the claim is submitted, and holding it as a draft is what
	keeps the line editable and removable until then.
	"""
	expense = frappe.get_doc(
		{
			"doctype": "Expense",
			"employee": employee,
			"company": company,
			"expense_date": getdate(line.get("expense_date") or today()),
			"description": line.get("description"),
			"cost_center": line.get("cost_center") or None,
			"project": line.get("project") or None,
			"expense_details": [
				{
					"expense_type": line.get("expense_type"),
					"amount": flt(line.get("amount")),
				}
			],
		}
	)
	expense.insert()

	receipt = _fe12_receipt_upload(idx, line)
	if receipt:
		_fe12_attach_receipt(expense, receipt[0], receipt[1], idx)

	return expense


def _fe12_purge_expense(expense_name: str) -> bool:
	"""Delete a DRAFT Expense that no longer belongs to any claim line.

	Frappe refuses to delete a document still referenced by a Link, so the caller
	must have removed (and saved) the Expense Claim Detail row first. No cancel
	precedes the delete: under FE-12 the Expense is a draft, the only docstatus
	``delete_doc`` accepts. The ``ignore_permissions`` flag covers the HR roles,
	which hold read-only access to Expense by design; ownership is what actually
	bounds this call.

	Returns True only when the Expense was actually removed.
	"""
	if frappe.db.exists("Expense Claim Detail", {"expense": expense_name, "docstatus": ("!=", 2)}):
		return False
	if frappe.db.get_value("Expense", expense_name, "docstatus") != 0:
		return False
	frappe.delete_doc("Expense", expense_name, ignore_permissions=True)
	return True


def _fe12_line_changed(expense, line: dict) -> bool:
	detail = expense.expense_details[0] if expense.expense_details else None
	return (
		getdate(expense.expense_date) != getdate(line.get("expense_date") or today())
		or (expense.description or "") != (line.get("description") or "")
		or not detail
		or detail.expense_type != line.get("expense_type")
		or flt(detail.amount) != flt(line.get("amount"))
		or (
			line.get("cost_center") is not None and (expense.cost_center or "") != (line["cost_center"] or "")
		)
		or (line.get("project") is not None and (expense.project or "") != (line["project"] or ""))
	)


def _fe12_claim_for_employee(name: str, employee: str):
	claim = frappe.get_doc("Expense Claim", name)
	if claim.employee != employee:
		frappe.throw(frappe._("You can only edit your own expense claims."), frappe.PermissionError)
	if claim.docstatus != 0:
		frappe.throw(frappe._("Only a draft expense claim can be edited."))
	return claim


def _fe12_claim_head(claim, expense_approver: str | None) -> dict:
	"""The Expense Claim parent fields, identical for create and update."""
	company = claim.company
	company_currency = frappe.db.get_value("Company", company, "default_currency")
	currency = frappe.db.get_value("Employee", claim.employee, "salary_currency") or company_currency
	return {
		"currency": currency,
		"exchange_rate": get_exchange_rate(currency, company_currency),
		"posting_date": today(),
		"expense_approver": expense_approver,
		"approval_status": "Draft",
	}


def _resolve_expense_approver(employee: str) -> str | None:
	"""Resolve the expense approver for an employee.

	Returns the approver user ID if found, otherwise None.
	Checks in order:
	1. Employee's direct expense_approver
	2. Department's first expense_approver
	"""
	expense_approver, department = frappe.get_cached_value(
		"Employee", employee, ["expense_approver", "department"]
	)

	if not expense_approver and department:
		frappe.has_permission("Department", "read", department, throw=True)
		expense_approver = frappe.db.get_value(
			"Department Approver",
			{"parent": department, "parentfield": "expense_approvers", "idx": 1},
			"approver",
		)

	return expense_approver


def _validate_expense_approver_or_throw(employee: str) -> str:
	"""Validate that an expense approver can be resolved for the employee.

	If HR Settings require an approver and none can be resolved, throws a ValidationError.
	Returns the resolved approver user ID.
	"""
	approver = _resolve_expense_approver(employee)

	mandatory = frappe.db.get_single_value("HR Settings", "expense_approver_mandatory_in_expense_claim")
	if mandatory and not approver:
		frappe.throw(
			frappe._("Aucun approbateur de notes de frais n'est défini pour cet employé ni son département."),
			frappe.ValidationError,
		)

	return approver


@frappe.whitelist()
def create_expense_claim_ex(
	expenses: list | str,
	expense_approver: str | None = None,
	cost_center: str | None = None,
	payable_account: str | None = None,
	save_draft: bool = False,
) -> dict:
	"""Create a draft Expense Claim whose lines are backed by real Expenses.

	`expenses` is a list of {expense_date, expense_type, description, amount,
	receipt}. `receipt` is either a multipart ``receipt_<index>`` upload or a
	base64 {file_name, content} pair.

	Each Expense is inserted in DRAFT and stays that way: the claim is what gets
	submitted, and ``ExpenseClaim.submit_linked_expenses`` submits the whole set
	at that point. Holding the Expenses in draft for the life of the draft claim
	is what makes the lines editable and removable — no Expense field is
	``allow_on_submit``, and Frappe rejects all writes on a cancelled document,
	so cancel -> edit -> submit does not exist.

	Documents, Files and blobs are all written in this one transaction: a failure
	on any line leaves no Expense, no File and no blob behind.

	``Expense Claim Detail.expense`` is written by the server from the Expense it
	just created; a client-supplied ``expense`` is ignored.

	If `save_draft` is True, creates a draft without validating receipts and without
	setting an approver (the claim stays in the employee's drafts and is not
	visible in the manager's approval queue).

	Validation:
	- If HR Settings require an approver and not saving as draft, one must be resolvable.
	- If not saving as draft, every expense line must have a receipt attached.
	"""
	employee = _require_employee()
	company = frappe.db.get_value("Employee", employee, "company")
	lines = _fe12_lines(expenses)

	# Resolve approver if not saving as draft.
	# An explicitly provided approver satisfies the mandatory requirement on its
	# own, so the HR Settings validation must only run when no approver was
	# given (lazy `or`): validating unconditionally first would throw even
	# though the caller already supplied one.
	if not save_draft:
		resolved_approver = expense_approver or _validate_expense_approver_or_throw(employee)
	else:
		resolved_approver = None

	# Validate receipts only if not saving as draft
	if not save_draft:
		_validate_receipts_or_throw(lines)

	# Ensure each line has a cost_center for the Expense
	for line in lines:
		if not line.get("cost_center"):
			line["cost_center"] = cost_center or frappe.db.get_value("Company", company, "cost_center")

	rows = []
	for idx, line in enumerate(lines):
		expense = _fe12_make_expense(employee, company, line, idx)
		rows.append(
			{
				"expense_date": expense.expense_date,
				"expense_type": line.get("expense_type"),
				"description": expense.description,
				"amount": flt(line.get("amount")),
				"sanctioned_amount": flt(line.get("amount")),
				"cost_center": expense.cost_center,
				"project": expense.project,
				"expense": expense.name,
			}
		)

	doc = frappe.get_doc({"doctype": "Expense Claim", "employee": employee, "company": company})
	doc.update(_fe12_claim_head(doc, resolved_approver))
	doc.cost_center = cost_center
	doc.payable_account = payable_account
	for row in rows:
		doc.append("expenses", row)
	doc.insert()

	return {"name": doc.name, "expenses": rows}


def _validate_receipts_or_throw(lines: list) -> None:
	"""Validate that every expense line has a receipt.

	Receipt can be provided as:
	- multipart file upload (handled by _fe12_receipt_upload, detected via request.files)
	- base64 {file_name, content} pair in the line's receipt field
	"""
	request = getattr(frappe.local, "request", None)
	uploaded_files = getattr(request, "files", None) or {}
	missing = []
	for idx, line in enumerate(lines):
		# Check for base64 receipt in line data
		has_base64_receipt = (
			isinstance(line.get("receipt"), dict)
			and line["receipt"].get("file_name")
			and line["receipt"].get("content")
		)
		# Check for multipart upload
		has_multipart_receipt = f"receipt_{idx}" in uploaded_files
		if not (has_base64_receipt or has_multipart_receipt):
			missing.append(str(idx + 1))

	if missing:
		if len(missing) == 1:
			msg = frappe._(
				"Impossible d'envoyer la note de frais : un justificatif est manquant pour la ligne {0}."
			).format(missing[0])
		else:
			msg = frappe._(
				"Impossible d'envoyer la note de frais : des justificatifs sont manquants pour les lignes {0}."
			).format(", ".join(missing))
		frappe.throw(msg, frappe.ValidationError)


@frappe.whitelist()
def get_expense_claim_lines(name: str) -> dict:
	"""Current lines of a draft Expense Claim, with the receipt URL of each Expense.

	Reads the receipt through the Expense Claim (owner, or anyone who may read
	the claim), never through a standalone Expense record page.
	"""
	claim = frappe.get_doc("Expense Claim", name)
	session_employee = _session_employee()
	if claim.employee != session_employee and not frappe.has_permission(
		"Expense Claim", ptype="read", doc=claim
	):
		frappe.throw(frappe._("Not permitted."), frappe.PermissionError)

	lines = []
	for d in claim.get("expenses") or []:
		receipt_url = frappe.db.get_value("Expense", d.expense, "receipt") if d.expense else None
		receipt_file = None
		if receipt_url:
			receipt_file = frappe.db.get_value(
				"File",
				{"attached_to_doctype": "Expense", "attached_to_name": d.expense, "file_url": receipt_url},
				["name", "file_name", "file_url", "is_private"],
				as_dict=True,
			)
		lines.append(
			{
				"name": d.name,
				"expense": d.expense,
				"expense_date": d.expense_date,
				"expense_type": d.expense_type,
				"description": d.description,
				"amount": d.amount,
				"receipt": receipt_url,
				"receipt_file": receipt_file,
			}
		)
	return {
		"name": claim.name,
		"cost_center": claim.cost_center,
		"expense_approver": claim.expense_approver,
		"expenses": lines,
	}


@frappe.whitelist()
def get_expense_receipt(expense_claim: str, expense_detail: str) -> dict:
	"""Serve a private receipt file for an authorized user.

	The user must be either:
	- The employee who owns the claim
	- A manager/approver with read access to the Expense Claim
	"""
	claim = frappe.get_doc("Expense Claim", expense_claim)
	session_employee = _session_employee()

	# Check permission: employee owner or has read access to claim
	if claim.employee != session_employee and not frappe.has_permission(
		"Expense Claim", ptype="read", doc=claim
	):
		frappe.throw(frappe._("Not permitted."), frappe.PermissionError)

	# Find the expense detail line
	detail = None
	for d in claim.get("expenses") or []:
		if d.name == expense_detail:
			detail = d
			break

	if not detail or not detail.expense:
		frappe.throw(frappe._("Expense detail not found."), frappe.DoesNotExistError)

	# Get the receipt file attached to the Expense
	receipt_url = frappe.db.get_value("Expense", detail.expense, "receipt")
	if not receipt_url:
		frappe.throw(frappe._("No receipt found for this expense."), frappe.DoesNotExistError)

	file_doc = frappe.get_doc(
		"File",
		{"attached_to_doctype": "Expense", "attached_to_name": detail.expense, "file_url": receipt_url},
	)

	# Verify the file is actually attached to this expense
	if file_doc.attached_to_doctype != "Expense" or file_doc.attached_to_name != detail.expense:
		frappe.throw(frappe._("Invalid receipt file."), frappe.ValidationError)

	# Serve the file
	frappe.local.response.filename = file_doc.file_name
	frappe.local.response.filecontent = file_doc.get_content()
	frappe.local.response.type = "download"
	return {"file_name": file_doc.file_name}


@frappe.whitelist()
def update_expense_claim_ex(
	name: str,
	expenses: list | str,
	expense_approver: str | None = None,
) -> dict:
	"""Edit a draft Expense Claim: add, change, re-receipt or drop lines.

	The Expense documents are reused, never shadow-copied, so successive edits
	cannot pile up orphan Expenses. Each one is still a draft here, so a changed
	line is a plain ``save()``: there is no cancel/resubmit cycle, which Frappe
	would reject anyway.

	A dropped line is unlinked first (saving the claim deletes the row) and only
	then deleted, because Frappe rejects deleting a document still referenced by
	a Link. The Expense draft needs no cancel first, and ``remove_all`` takes
	its receipt with it.
	"""
	employee = _require_employee()
	claim = _fe12_claim_for_employee(name, employee)
	company = claim.company
	lines = _fe12_lines(expenses)

	# Validate receipts for new lines being added (those without a 'name' field)
	new_lines = [line for line in lines if not line.get("name")]
	if new_lines:
		_validate_receipts_or_throw(new_lines)

	existing = {d.name: d for d in claim.get("expenses") or [] if d.name}
	kept: set[str] = set()

	for idx, line in enumerate(lines):
		detail_name = line.get("name")
		detail = existing.get(detail_name) if detail_name else None
		if detail_name and detail is None:
			frappe.throw(frappe._("Line {0} does not belong to this expense claim.").format(idx + 1))

		if detail is None:
			expense = _fe12_make_expense(employee, company, line, idx)
			row = {
				"expense_date": expense.expense_date,
				"expense_type": line.get("expense_type"),
				"description": expense.description,
				"amount": flt(line.get("amount")),
				"sanctioned_amount": flt(line.get("amount")),
				"cost_center": expense.cost_center,
				"project": expense.project,
				"expense": expense.name,
			}
			claim.append("expenses", row)
			kept.add(claim.expenses[-1].name)
			continue

		kept.add(detail.name)
		receipt = _fe12_receipt_upload(idx, line)
		expense_name = detail.expense

		if not expense_name:
			# A Desk-created line has no Expense behind it. FE-12 only ever writes
			# its own, so this means the link was dropped elsewhere; refuse rather
			# than editing a child row that no technical document backs.
			frappe.throw(
				frappe._("Line {0} is not linked to an expense and cannot be edited here.").format(idx + 1)
			)

		# Plain save on the draft Expense — no cancel, no resubmit. Only the
		# receipt change forces a write when the business fields are untouched.
		expense = frappe.get_doc("Expense", expense_name)
		if _fe12_line_changed(expense, line):
			_fe12_apply_line(expense, line)
			expense.save()

		if receipt:
			_fe12_attach_receipt(expense, receipt[0], receipt[1], idx)
		elif line.get("remove_receipt"):
			_fe12_drop_receipt(expense)

		detail.expense_date = getdate(line.get("expense_date") or today())
		detail.expense_type = line.get("expense_type")
		detail.description = line.get("description")
		detail.amount = flt(line.get("amount"))
		detail.sanctioned_amount = flt(line.get("amount"))
		if line.get("cost_center") is not None:
			detail.cost_center = line["cost_center"] or None
		if line.get("project") is not None:
			detail.project = line["project"] or None

	dropped = []
	for detail in list(claim.get("expenses") or []):
		if detail.name and detail.name not in kept:
			if detail.expense:
				dropped.append(detail.expense)
			claim.remove(detail)

	if expense_approver is not None:
		claim.expense_approver = expense_approver or None
	claim.save()

	# Only after the claim has saved and its dropped rows are gone from the DB:
	# Frappe deletes orphaned child rows inside db_update, in this transaction.
	for expense_name in dropped:
		_fe12_purge_expense(expense_name)

	return get_expense_claim_lines(claim.name)


@frappe.whitelist()
def get_expenses_summary() -> dict:
	"""Number-card figures for the Expenses area header."""
	_assert_hr_area()
	month_start = getdate(today()).replace(day=1)

	pending_claims = frappe.db.count("Expense Claim", {"approval_status": "Draft", "docstatus": 0})
	approved_this_month = frappe.db.count(
		"Expense Claim", {"approval_status": "Approved", "posting_date": [">=", month_start]}
	)
	advances_this_month = frappe.db.count("Employee Advance", {"creation": [">=", month_start]})
	travel_pending = frappe.db.count("Travel Request", {"docstatus": 0})

	return {
		"pending_claims": pending_claims,
		"approved_this_month": approved_this_month,
		"advances_this_month": advances_this_month,
		"travel_pending": travel_pending,
	}
