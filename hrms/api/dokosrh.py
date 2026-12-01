# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Aggregation endpoints for the Dokos RH (/dokosrh) web frontend.

This module hosts only the screen-shaped endpoints that have no clean single
source today (translations, dashboard, approvals inbox). Everything else reuses
the per-domain endpoints already in ``hrms.api`` (built for the mobile PWA) or
generic Frappe document/list resources.
"""

import mimetypes
import math
from zoneinfo import ZoneInfo

import frappe
from frappe.model.workflow import get_transitions, get_workflow, has_approval_access
from frappe.query_builder.functions import Count, IfNull
from frappe.utils import (
	add_days,
	add_months,
	cint,
	flt,
	get_datetime,
	getdate,
	get_system_timezone,
	now_datetime,
	nowdate,
	today,
)
from frappe.utils.file_manager import safe_b64decode, save_file

from erpnext.setup.utils import get_exchange_rate

from hrms.api import (
	get_attendance_requests,
	get_department_approvers,
	get_expense_claims,
	get_leave_applications,
	get_leave_balance_map,
	get_shift_requests,
	get_shifts,
)
from hrms.api.security_utils import (
	_FULL_ACCESS_ROLES,
	_APPROVAL_FIELDS,
	_APPROVER_FIELDS,
	_OWN_REQUEST_DOCTYPES,
	_APPROVABLE_DOCTYPES,
	_AREA_FORM_DOCTYPES,
	_AREA_SINGLE_DOCTYPES,
	_RECORD_EXTRA_GUARDS,
	_session_employee,
	_require_employee,
	_sees_all_employees,
	_visible_employee_names,
	_assert_can_view_employee,
	_assert_can_approve,
	_assert_area_doctype,
	_assert_hr_area,
	_assert_record_access,
	_assert_can_manage_user_roles,
	_can_access_assigned_feedback,
	_explicit_user_roles,
	_is_manager,
)
from hrms.hr.doctype.feedback_campaign.privacy import (
	FEEDBACK_IDENTITY_FIELDS,
	is_anonymous_feedback,
	is_launched_anonymous_campaign,
)
from hrms.hr.doctype.feedback_campaign.privacy import (
	FEEDBACK_IDENTITY_FIELDS,
	is_anonymous_feedback,
	is_launched_anonymous_campaign,
)
from hrms.hr.doctype.feedback_campaign.privacy import (
	FEEDBACK_IDENTITY_FIELDS,
	is_anonymous_feedback,
	is_launched_anonymous_campaign,
)
from hrms.hr.doctype.training_request.training_request import (
	decide as decide_training_request,
	get_awaiting_decision as get_training_requests_awaiting_decision,
)
from hrms.hr.doctype.leave_application.leave_application import get_employee_leave_approver
from hrms.integrations import lms


@frappe.whitelist()
def get_translations() -> dict:
	"""Return translated UI messages for the Dokos RH SPA."""
	return frappe.translate.get_translations_from_apps(frappe.local.lang, ["frappe", "erpnext", "hrms"])


def _configured_approvers(employee: str, fieldname: str, parentfield: str, default: str | None) -> set[str]:
	"""Return approvers configured directly or in the employee's department hierarchy."""
	direct, department = frappe.get_cached_value("Employee", employee, [fieldname, "department"])
	approvers = {row.name for row in get_department_approvers(department, parentfield)}
	if direct:
		approvers.add(direct)
	if default:
		approvers.add(default)
	return approvers


def _validate_requested_approver(
	employee: str,
	requested: str | None,
	fieldname: str,
	parentfield: str,
	default: str | None,
) -> str | None:
	"""Accept only configured approvers and always fall back to the server's configured default."""
	if requested and requested not in _configured_approvers(employee, fieldname, parentfield, default):
		frappe.throw(
			frappe._("The selected approver is not configured for this employee."),
			frappe.ValidationError,
		)
	return requested or default


# ---------------------------------------------------------------------------
# Request lifecycle
#
# In HRMS (without a custom workflow) a request is created as a DRAFT
# (docstatus 0) and the approver SUBMITS it after setting the decision status.
# That is exactly what hrms.api.get_filters(for_approval=True) matches, so the
# create / approve / reject helpers below stay consistent with the inbox query.
# ---------------------------------------------------------------------------


@frappe.whitelist()
def apply_leave(
	leave_type: str,
	from_date: str,
	to_date: str,
	half_day: int = 0,
	half_day_date: str | None = None,
	half_day_type: str | None = None,
	description: str | None = None,
	leave_approver: str | None = None,
) -> str:
	"""Create a draft Leave Application for the current employee (pending approval)."""
	employee = _require_employee()
	company = frappe.db.get_value("Employee", employee, "company")
	leave_approver = _validate_requested_approver(
		employee,
		leave_approver,
		"leave_approver",
		"leave_approvers",
		get_employee_leave_approver(employee),
	)
	half_day = cint(half_day)
	doc = frappe.get_doc(
		{
			"doctype": "Leave Application",
			"employee": employee,
			"leave_type": leave_type,
			"from_date": from_date,
			"to_date": to_date,
			"half_day": half_day,
			"half_day_date": half_day_date or (from_date if half_day else None),
			"half_day_type": half_day_type if half_day else None,
			"description": description,
			"leave_approver": leave_approver,
			"company": company,
			"status": "Open",
			"posting_date": today(),
		}
	)
	doc.insert()
	return doc.name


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
	expense_approver = _validate_expense_approver_or_throw(employee, expense_approver)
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


def _fe12_receipt_file_name(expense) -> str | None:
	if not expense.receipt:
		return None
	return frappe.db.get_value(
		"File",
		{
			"attached_to_doctype": "Expense",
			"attached_to_name": expense.name,
			"file_url": expense.receipt,
		},
		"file_name",
	)


def _fe12_log_receipt_change(claim, detail, row_index: int, old_name: str | None, new_name: str | None):
	"""Record receipt changes against the claim, whose activity sidebar is shown to employees."""
	version = frappe.get_doc(
		{
			"doctype": "Version",
			"ref_doctype": claim.doctype,
			"docname": claim.name,
			"data": frappe.as_json(
				{
					"row_changed": [
						[
							"expenses",
							row_index,
							detail.name,
							[["receipt", old_name or "", new_name or ""]],
						]
					]
				}
			),
		}
	)
	version.insert(ignore_permissions=True)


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
	expense.save(ignore_permissions=True)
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
		expense.save(ignore_permissions=True)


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
	expense.insert(ignore_permissions=True)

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
	if frappe.db.exists(
		"Expense Claim Detail", {"expense": expense_name, "docstatus": ("!=", 2)}
	):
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
			line.get("cost_center") is not None
			and (expense.cost_center or "") != (line["cost_center"] or "")
		)
		or (line.get("project") is not None and (expense.project or "") != (line["project"] or ""))
	)


def _fe12_claim_for_employee(name: str, employee: str):
	claim = frappe.get_doc("Expense Claim", name)
	if claim.employee != employee:
		frappe.throw(
			frappe._("You can only edit your own expense claims."), frappe.PermissionError
		)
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
		# The caller has already been scoped to this employee. Resolve their
		# department approver internally; employees need not have Department read
		# access merely to route their own expense claim for approval.
		expense_approver = frappe.db.get_value(
			"Department Approver",
			{"parent": department, "parentfield": "expense_approvers", "idx": 1},
			"approver",
		)

	return expense_approver


def _validate_expense_approver_or_throw(
	employee: str,
	requested: str | None = None,
	enforce_mandatory: bool = True,
) -> str | None:
	"""Validate that an expense approver can be resolved for the employee.

	If HR Settings require an approver and none can be resolved, throws a ValidationError.
	A client-supplied approver is accepted only if configured for the employee.
	"""
	default = _resolve_expense_approver(employee)
	approver = _validate_requested_approver(
		employee, requested, "expense_approver", "expense_approvers", default
	)

	mandatory = frappe.db.get_single_value("HR Settings", "expense_approver_mandatory_in_expense_claim")
	if enforce_mandatory and mandatory and not approver:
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

	# Resolve and validate the approver server-side; draft claims remain unassigned.
	if not save_draft:
		resolved_approver = _validate_expense_approver_or_throw(employee, expense_approver)
	else:
		if expense_approver:
			_validate_expense_approver_or_throw(employee, expense_approver, enforce_mandatory=False)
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


def _validate_receipts_or_throw(lines: list, indices: list[int] | None = None) -> None:
	"""Validate that every expense line has a receipt.

	Receipt can be provided as:
	- multipart file upload (handled by _fe12_receipt_upload, detected via request.files)
	- base64 {file_name, content} pair in the line's receipt field
	"""
	request = getattr(frappe.local, "request", None)
	uploaded_files = getattr(request, "files", None) or {}
	missing = []
	line_indices = indices if indices is not None else range(len(lines))
	for idx, line in zip(line_indices, lines):
		# Check for base64 receipt in line data
		has_base64_receipt = isinstance(line.get("receipt"), dict) and line["receipt"].get("file_name") and line["receipt"].get("content")
		# Check for multipart upload
		has_multipart_receipt = f"receipt_{idx}" in uploaded_files
		if not (has_base64_receipt or has_multipart_receipt):
			missing.append(str(idx + 1))

	if missing:
		if len(missing) == 1:
			msg = frappe._("Impossible d'envoyer la note de frais : un justificatif est manquant pour la ligne {0}.").format(
				missing[0]
			)
		else:
			msg = frappe._("Impossible d'envoyer la note de frais : des justificatifs sont manquants pour les lignes {0}.").format(
				", ".join(missing)
			)
		frappe.throw(msg, frappe.ValidationError)


@frappe.whitelist()
def get_expense_claim_lines(name: str) -> dict:
	"""Current lines of an Expense Claim, with the receipt URL of each Expense.

	Reads the receipt through the Expense Claim (owner, or anyone who may read
	the claim), never through a standalone Expense record page.
	"""
	_assert_record_access("Expense Claim", name, "read")
	claim = frappe.get_doc("Expense Claim", name)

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
				"sanctioned_amount": d.sanctioned_amount,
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
	_assert_record_access("Expense Claim", expense_claim, "read")
	claim = frappe.get_doc("Expense Claim", expense_claim)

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
	if claim.approval_status != "Draft" or claim.expense_approver:
		frappe.throw(frappe._("An expense claim awaiting approval cannot be edited."))
	if expense_approver is not None:
		validated_approver = _validate_expense_approver_or_throw(
			employee, expense_approver or None, enforce_mandatory=False
		)
	company = claim.company
	lines = _fe12_lines(expenses)

	# Validate receipts for new lines being added (those without a 'name' field)
	new_line_indices = [idx for idx, line in enumerate(lines) if not line.get("name")]
	new_lines = [lines[idx] for idx in new_line_indices]
	if new_lines:
		_validate_receipts_or_throw(new_lines, indices=new_line_indices)

	existing = {d.name: d for d in claim.get("expenses") or [] if d.name}
	kept: set[str] = set()
	receipt_changes = []

	for idx, line in enumerate(lines):
		detail_name = line.get("name")
		detail = existing.get(detail_name) if detail_name else None
		if detail_name and detail is None:
			frappe.throw(
				frappe._("Line {0} does not belong to this expense claim.").format(idx + 1)
			)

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
				frappe._("Line {0} is not linked to an expense and cannot be edited here.").format(
					idx + 1
				)
			)

		# Plain save on the draft Expense — no cancel, no resubmit. Only the
		# receipt change forces a write when the business fields are untouched.
		expense = frappe.get_doc("Expense", expense_name)
		if expense.employee != employee or expense.company != company or expense.docstatus != 0:
			frappe.throw(frappe._("This expense cannot be edited."), frappe.PermissionError)
		old_receipt_name = _fe12_receipt_file_name(expense)
		if _fe12_line_changed(expense, line):
			_fe12_apply_line(expense, line)
			expense.save(ignore_permissions=True)

		if receipt:
			_fe12_attach_receipt(expense, receipt[0], receipt[1], idx)
			receipt_changes.append((detail, idx, old_receipt_name, receipt[0]))
		elif line.get("remove_receipt"):
			_fe12_drop_receipt(expense)
			if old_receipt_name:
				receipt_changes.append((detail, idx, old_receipt_name, None))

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
		claim.expense_approver = validated_approver
	claim.save()
	for detail, idx, old_receipt_name, new_receipt_name in receipt_changes:
		_fe12_log_receipt_change(claim, detail, idx, old_receipt_name, new_receipt_name)

	# Only after the claim has saved and its dropped rows are gone from the DB:
	# Frappe deletes orphaned child rows inside db_update, in this transaction.
	for expense_name in dropped:
		_fe12_purge_expense(expense_name)

	return get_expense_claim_lines(claim.name)


@frappe.whitelist(methods=["POST"])
def submit_expense_claim_for_approval(name: str) -> str:
	"""Send an employee's complete draft to their expense approver."""
	claim = _fe12_claim_for_employee(name, _require_employee())
	if claim.approval_status != "Draft" or claim.expense_approver:
		frappe.throw(frappe._("This expense claim has already been sent for approval."))
	if not claim.expenses or any(
		not row.expense or not frappe.db.get_value("Expense", row.expense, "receipt")
		for row in claim.expenses
	):
		frappe.throw(frappe._("A receipt is required for every expense before submitting for approval."))
	approver = _resolve_expense_approver(claim.employee)
	if not approver:
		frappe.throw(frappe._("Please set an expense approver before submitting this claim."))
	claim.expense_approver = approver
	claim.save()
	return claim.name


@frappe.whitelist()
def withdraw_request(doctype: str, name: str) -> None:
	"""Withdraw the current employee's own pending request.

	Deletes a draft; cancels a submitted document.
	"""
	if doctype not in _OWN_REQUEST_DOCTYPES:
		frappe.throw(frappe._("Cannot withdraw {0}.").format(doctype))

	employee = _require_employee()
	doc = frappe.get_doc(doctype, name)
	if doc.get("employee") != employee:
		frappe.throw(frappe._("You can only withdraw your own requests."), frappe.PermissionError)

	if doctype == "Employee Checkin Correction Request":
		if doc.docstatus != 0 or doc.status != "Draft":
			frappe.throw(frappe._("Only a pending correction request can be withdrawn."))
		doc.delete(ignore_permissions=True)
		return

	if doctype == "Leave Application" and doc.docstatus == 0:
		# The Employee role has no delete right on Leave Application, so a plain
		# doc.delete() refuses every employee without a role that has it.
		# Ownership is checked above; only a request still awaiting a decision
		# can be withdrawn.
		if doc.status != "Open":
			frappe.throw(frappe._("Only a pending leave application can be withdrawn."))
		doc.delete(ignore_permissions=True)
		return

	if doc.docstatus == 1:
		doc.cancel()
	else:
		doc.delete()


@frappe.whitelist()
def approve_request(doctype: str, name: str) -> str:
	"""Approve a pending request (sets the decision status and submits it)."""
	return _decide_request(doctype, name, approve=True)


@frappe.whitelist()
def reject_request(doctype: str, name: str, reason: str | None = None) -> str:
	"""Reject a pending request (sets the decision status and submits it)."""
	return _decide_request(doctype, name, approve=False, reason=reason)


def _get_expense_claim_for_payment(name: str, lock: bool = False):
	if not _sees_all_employees():
		frappe.throw(frappe._("Only HR can record an expense claim payment."), frappe.PermissionError)
	if lock:
		frappe.db.get_value("Expense Claim", name, "name", for_update=True)
	claim = frappe.get_doc("Expense Claim", name)
	claim.check_permission("read")
	if claim.docstatus != 1 or claim.approval_status != "Approved" or claim.status not in (
		"Unpaid",
		"Partially Paid",
	):
		frappe.throw(frappe._("Only approved expense claims with an outstanding balance can be paid."))
	return claim


@frappe.whitelist()
def get_expense_payment_details(name: str) -> dict:
	from hrms.hr.doctype.expense_claim.expense_claim import get_outstanding_amount_for_claim

	claim = _get_expense_claim_for_payment(name)
	accounts = frappe.get_all("Mode of Payment Account", filters={"company": claim.company}, fields=["parent", "default_account"])
	modes = frappe.get_all("Mode of Payment", filters={"enabled": 1, "name": ["in", [a.parent for a in accounts if a.default_account]]}, pluck="name", order_by="name")
	return {"outstanding": get_outstanding_amount_for_claim(claim), "currency": claim.currency, "modes": modes}


@frappe.whitelist(methods=["POST"])
def pay_expense_claim(name: str, reference: str, payment_date: str, mode_of_payment: str, amount: float) -> str:
	"""Record a full or partial reimbursement using the selected payment method."""
	claim = _get_expense_claim_for_payment(name, lock=True)
	if not reference or not reference.strip() or not payment_date or not mode_of_payment:
		frappe.throw(frappe._("A payment date, method and reference are required."))
	from hrms.hr.doctype.expense_claim.expense_claim import get_outstanding_amount_for_claim

	amount = flt(amount)
	outstanding = get_outstanding_amount_for_claim(claim)
	precision = claim.precision("grand_total")
	if not math.isfinite(amount) or amount <= 0 or flt(amount, precision) != amount or amount > outstanding:
		frappe.throw(frappe._("The reimbursement amount must be positive and cannot exceed the outstanding balance."))
	if not frappe.db.exists("Mode of Payment", {"name": mode_of_payment, "enabled": 1}):
		frappe.throw(frappe._("Please select an enabled payment method."))
	account = frappe.db.get_value("Mode of Payment Account", {"parent": mode_of_payment, "company": claim.company}, "default_account")
	if not account:
		frappe.throw(frappe._("The payment method has no account configured for this company."))
	if frappe.get_cached_value("Account", claim.payable_account, "account_currency") != claim.currency:
		frappe.throw(frappe._("The payable account currency must match the expense claim currency."))

	from hrms.overrides.employee_payment_entry import get_grand_total_and_outstanding_amount, get_payment_entry_for_employee

	if not frappe.has_permission("Payment Entry", "read") or not frappe.has_permission("Account", "read", doc=account):
		frappe.throw(
			frappe._("Recording this payment requires access to Payment Entry and the payment account. Contact your administrator."),
			frappe.PermissionError,
		)
	payment = get_payment_entry_for_employee("Expense Claim", name, party_amount=amount, bank_account=account)
	if flt(payment.references[0].allocated_amount) <= 0:
		frappe.throw(frappe._("This expense claim has no outstanding balance."))
	grand_total, outstanding = get_grand_total_and_outstanding_amount(claim, None, claim.currency)
	payment.references[0].total_amount = grand_total
	payment.references[0].outstanding_amount = outstanding
	payment.reference_no = reference.strip()
	payment.reference_date = getdate(payment_date)
	payment.posting_date = getdate(payment_date)
	payment.mode_of_payment = mode_of_payment
	payment.source_exchange_rate = 0
	payment.target_exchange_rate = 0
	payment.set_exchange_rate()
	payment.set_amounts()
	payment.insert()
	payment.submit()
	return payment.name


@frappe.whitelist()
def get_checkin_status() -> dict:
	"""Whether web check-in is enabled and what the next punch should be."""
	allowed = bool(frappe.db.get_single_value("HR Settings", "allow_employee_checkin_from_mobile_app"))
	geolocation_required = bool(frappe.db.get_single_value("HR Settings", "allow_geolocation_tracking"))
	employee = _session_employee()
	last = None
	next_log_type = "IN"
	if employee:
		last = frappe.db.get_value(
			"Employee Checkin",
			{"employee": employee},
			["name", "log_type", "time"],
			order_by="time desc",
			as_dict=True,
		)
		if last:
			last.user_time = _format_datetime_for_user(last.time)
		if last and last.log_type == "IN":
			next_log_type = "OUT"

	return {
		"allowed": allowed,
		"geolocation_required": geolocation_required,
		"employee": employee,
		"last": last,
		"next_log_type": next_log_type,
	}


@frappe.whitelist()
def get_shift_assignment_checkins(assignment: str) -> list[dict]:
	"""Get an assignment's employee punches, formatted for the current user's timezone."""
	_assert_record_access("Shift Assignment", assignment, "read")
	shift_assignment = frappe.get_doc("Shift Assignment", assignment)
	filters = [
		["employee", "=", shift_assignment.employee],
		["time", ">=", f"{shift_assignment.start_date} 00:00:00"],
	]
	if shift_assignment.end_date:
		filters.append(["time", "<=", f"{shift_assignment.end_date} 23:59:59"])

	checkins = frappe.get_list(
		"Employee Checkin",
		filters=filters,
		fields=["name", "log_type", "time", "shift"],
		order_by="time desc",
		page_length=50,
	)
	for checkin in checkins:
		checkin.user_time = _format_datetime_for_user(checkin.time)
	return checkins


def _format_datetime_for_user(value) -> str | None:
	"""Format a system-timezone datetime for the logged-in user's timezone."""
	if not value:
		return None
	system_timezone = get_system_timezone()
	user_timezone = (
		frappe.get_cached_value("User", frappe.session.user, "time_zone") or system_timezone
	)
	if value.tzinfo is None:
		value = value.replace(tzinfo=ZoneInfo(system_timezone))
	return value.astimezone(ZoneInfo(user_timezone)).strftime("%Y-%m-%d %H:%M:%S")


@frappe.whitelist()
def employee_checkin(
	log_type: str, latitude: float | None = None, longitude: float | None = None
) -> dict:
	"""Record an Employee Checkin (IN/OUT) for the current employee."""
	if not frappe.db.get_single_value("HR Settings", "allow_employee_checkin_from_mobile_app"):
		frappe.throw(frappe._("Check-in is not enabled."))
	if log_type not in ("IN", "OUT"):
		frappe.throw(frappe._("Invalid check-in type."))
	employee = _require_employee()
	doc = frappe.get_doc(
		{
			"doctype": "Employee Checkin",
			"employee": employee,
			"log_type": log_type,
			"time": now_datetime(),
			"latitude": latitude,
			"longitude": longitude,
		}
	)
	doc.insert()
	return {"name": doc.name, "log_type": doc.log_type, "time": doc.time}


@frappe.whitelist()
def create_attendance_request(
	from_date: str,
	to_date: str,
	reason: str,
	explanation: str | None = None,
	half_day: int = 0,
	half_day_date: str | None = None,
	shift: str | None = None,
) -> str:
	"""Create a draft Attendance Request (Work From Home / On Duty) for the employee."""
	employee = _require_employee()
	company = frappe.db.get_value("Employee", employee, "company")
	half_day = cint(half_day)
	doc = frappe.get_doc(
		{
			"doctype": "Attendance Request",
			"employee": employee,
			"company": company,
			"from_date": from_date,
			"to_date": to_date,
			"reason": reason,
			"explanation": explanation,
			"half_day": half_day,
			"half_day_date": half_day_date or (from_date if half_day else None),
			"shift": shift,
		}
	)
	doc.insert()
	return doc.name


def _parse_user_datetime(value: str):
	"""Convert a browser-local datetime into the site's naive system datetime."""
	local_time = get_datetime(value)
	if local_time.tzinfo is None:
		user_timezone = frappe.get_cached_value("User", frappe.session.user, "time_zone") or get_system_timezone()
		local_time = local_time.replace(tzinfo=ZoneInfo(user_timezone))
	return local_time.astimezone(ZoneInfo(get_system_timezone())).replace(tzinfo=None)


@frappe.whitelist()
def get_my_employee_checkins(limit: int = 50) -> list[dict]:
	"""Return recent check-ins for the current employee to select for correction."""
	employee = _require_employee()
	rows = frappe.get_list(
		"Employee Checkin",
		filters={"employee": employee},
		fields=["name", "log_type", "time", "shift", "attendance"],
		order_by="time desc",
		limit=min(cint(limit) or 50, 100),
	)
	for row in rows:
		row.user_time = _format_datetime_for_user(row.time)
	return rows


@frappe.whitelist()
def get_my_checkin_correction_requests(limit: int = 20) -> list[dict]:
	"""Return correction requests and their decision history for the current employee."""
	employee = _require_employee()
	return frappe.get_list(
		"Employee Checkin Correction Request",
		filters={"employee": employee},
		fields=[
			"name", "correction_type", "employee_checkin", "log_type", "requested_time",
			"original_time", "status", "decision_by", "decision_on", "decision_comment",
			"applied_checkin", "creation", "docstatus",
		],
		order_by="creation desc",
		limit=min(cint(limit) or 20, 50),
	)


@frappe.whitelist(methods=["POST"])
def create_checkin_correction_request(
	correction_type: str,
	requested_time: str,
	explanation: str,
	employee_checkin: str | None = None,
	log_type: str | None = None,
) -> str:
	"""Create a pending correction request for the logged-in employee only."""
	employee = _require_employee()
	doc = frappe.get_doc(
		{
			"doctype": "Employee Checkin Correction Request",
			"employee": employee,
			"correction_type": correction_type,
			"employee_checkin": employee_checkin,
			"log_type": log_type,
			"requested_time": _parse_user_datetime(requested_time),
			"explanation": explanation,
		}
	)
	doc.insert()
	return doc.name


def _decide_request(doctype: str, name: str, approve: bool, reason: str | None = None) -> str:
	if doctype == "Training Request":
		return decide_training_request(name, approve, reason)

	if doctype not in _APPROVABLE_DOCTYPES:
		frappe.throw(frappe._("Cannot action {0}.").format(doctype))

	doc = frappe.get_doc(doctype, name)
	_assert_can_approve(doc)
	if doctype == "Employee Checkin Correction Request":
		if doc.docstatus != 0 or doc.status != "Draft":
			frappe.throw(frappe._("This check-in correction has already been decided."))
		doc.status = "Approved" if approve else "Rejected"
		doc.decision_by = frappe.session.user
		doc.decision_on = now_datetime()
		doc.decision_comment = (reason or "").strip()
		doc.flags.ignore_permissions = True
		doc.flags.ignore_permlevel_for_fields = [
			"status", "decision_by", "decision_on", "decision_comment"
		]
		doc.submit()
		return doc.status

	# `ExpenseClaim.validate_employee_scope()` refuses any caller who is neither the
	# claim's own employee nor holds write access through a non-self-service role
	# (`can_claim_for_others()`), and the "Manager" role holds no Expense Claim
	# DocPerm. A Manager deciding a team member's claim therefore used to die on
	# that business check with a 403 right after
	# `_assert_can_approve()` had just authorised the very same call.
	#
	# The flag is the narrow answer: it stands down that single business check, for
	# this document, after the authorisation above has passed. It is deliberately
	# NOT `flags.ignore_permissions`, which would silently disable every Frappe
	# permission check for the whole submit and throw away the distinction between
	# "the framework let this through" and "we decided this through is legitimate".
	# `_assert_can_approve()` above stays the only thing that may open a Manager's
	# decision workflow, and nothing else in the app sets this flag.
	doc.flags.ignore_employee_scope = True

	if doctype in _APPROVAL_FIELDS:
		field, approved_value, rejected_value = _APPROVAL_FIELDS[doctype]
		doc.set(field, approved_value if approve else rejected_value)

		# The decision field sits at permlevel 1 on both Expense Claim
		# (`approval_status`) and Leave Application (`status`), deliberately, so that
		# whoever files the request cannot approve it themselves. The Manager role
		# holds no permlevel-1 DocPerm, so `validate_higher_perm_levels()` used to
		# silently put the value straight back to its previous one, and the submit
		# then died on "Approval Status must be 'Approved' or 'Rejected'" -- a
		# half-applied fix that looks like a working save.
		#
		# `ignore_permlevel_for_fields` is Frappe's own switch for exactly this
		# (see erpnext's buying_controller/selling_controller) and unlike
		# `ignore_permissions` it only skips that silent reset: `check_permission()`
		# still runs, so the caller must genuinely hold submit on the document, which
		# they get through the approver share set by `share_doc_with_approver()`.
		doc.flags.ignore_permlevel_for_fields = [field]

		if doc.docstatus == 0:
			doc.submit()
		else:
			doc.save()
		if doctype == "Expense Claim" and not approve and reason and reason.strip():
			doc.add_comment("Comment", frappe._("Rejection reason: {0}").format(reason.strip()))
		return doc.get(field)

	# No decision field (e.g. Attendance Request): approve = submit, reject = cancel/delete.
	if approve:
		if doc.docstatus == 0:
			doc.submit()
		return "Approved"

	if doc.docstatus == 1:
		doc.cancel()
	else:
		doc.delete()
	return "Rejected"


@frappe.whitelist()
def get_dashboard() -> dict:
	"""One payload for the /dokosrh home screen.

	Assembled from the existing per-domain endpoints; every section is guarded so
	a user without an Employee, allocations or shifts still gets a usable page.
	"""
	employee = _session_employee()

	leave_balances = {}
	todays_shift = None
	recent_leaves = []
	recent_expenses = []

	if employee:
		leave_balances = get_leave_balance_map() or {}

		todays_shift = _todays_shift()

		try:
			recent_leaves = get_leave_applications(employee, limit=5) or []
		except Exception:
			recent_leaves = []

		try:
			recent_expenses = get_expense_claims(employee, limit=5) or []
		except Exception:
			recent_expenses = []

	approvals = get_approvals_inbox()

	return {
		"employee": employee,
		"leave_balances": leave_balances,
		"todays_shift": todays_shift,
		"recent_leaves": recent_leaves,
		"recent_expenses": recent_expenses,
		"pending_approvals_count": len(approvals["items"]),
		"team": _team_overview(),
	}


@frappe.whitelist()
def get_employee_planning(month_start: str, month_end: str) -> dict:
	"""Return leaves, shifts, and check-ins for the current employee in a month range.

	Used by the employee self-service planning view. Leaves, shifts and check-ins
	are limited to the session user's own Employee record — no employee id is
	accepted from the client, so there is no IDOR surface.
	"""
	employee = _require_employee()

	# Leaves: approved + open (pending) applications overlapping the month
	leaves = get_leave_applications(employee, limit=200) or []
	month_start_dt = getdate(month_start)
	month_end_dt = getdate(month_end)
	filtered_leaves = [
		l
		for l in leaves
		if getdate(l.from_date) <= month_end_dt and getdate(l.to_date) >= month_start_dt
	]

	# Shifts: active Shift Assignments overlapping the month
	shifts = get_shifts() or []
	filtered_shifts = [
		s
		for s in shifts
		if getdate(s.start_date) <= month_end_dt and (not s.end_date or getdate(s.end_date) >= month_start_dt)
	]

	# Expand by a day on both ends because stored datetimes use the system timezone,
	# while the planning calendar groups them in each user's timezone.
	checkins = frappe.get_all(
		"Employee Checkin",
		filters={
			"employee": employee,
			"time": [
				"between",
				[
					f"{add_days(month_start_dt, -1)} 00:00:00",
					f"{add_days(month_end_dt, 1)} 23:59:59",
				],
			],
		},
		fields=["name", "log_type", "time"],
		order_by="time asc",
		limit_page_length=2000,
	)
	for checkin in checkins:
		user_time = _format_datetime_for_user(checkin.time)
		checkin.user_date, checkin.user_time = user_time[:10], user_time[11:16]

	return {
		"leaves": filtered_leaves,
		"shifts": filtered_shifts,
		"checkins": checkins,
	}


def _team_overview() -> dict | None:
	"""Team-wide snapshot for the Home screen, scoped to who the caller may see.

	Shown to HR/Admin (who see every employee) and to any manager with at least one
	report. Returns ``None`` for a regular employee with no subtree, so they get no
	team block. Access is enforced by ``_visible_employee_names`` — the queries run
	with ``ignore_permissions`` because the visible set IS the access boundary.
	"""
	visible = _visible_employee_names()  # None == all (HR/Admin)
	if visible is not None and len(visible) <= 1:
		return None

	emp_filters = {"status": "Active"}
	leave_filters = {
		"status": "Approved",
		"from_date": ["<=", getdate(today())],
		"to_date": [">=", getdate(today())],
	}
	if visible is not None:
		emp_filters["name"] = ["in", visible]
		leave_filters["employee"] = ["in", visible]

	headcount = frappe.db.count("Employee", filters=emp_filters)
	on_leave_today = frappe.get_all(
		"Leave Application",
		fields=["employee", "employee_name", "leave_type", "from_date", "to_date"],
		filters=leave_filters,
		order_by="employee_name",
		limit=50,
		ignore_permissions=True,
	)

	return {
		"is_manager_view": True,
		"headcount": headcount,
		"on_leave_today": on_leave_today,
	}


def _todays_shift() -> dict | None:
	"""The employee's active shift covering today, if any."""
	t = getdate(today())
	for shift in get_shifts() or []:
		start = shift.get("start_date")
		end = shift.get("end_date")
		if start and getdate(start) <= t and (not end or getdate(end) >= t):
			return shift
	return None


# Decided (submitted or cancelled) requests for the /approvals tracking space
# (get_approvals_inbox with include_history=True), per doctype. A history row is
# legitimised ONLY by the approver field being equal to the session user — the
# DocShare that makes a document readable never proves approver legitimacy.
_APPROVAL_HISTORY_SPECS = (
	{
		"doctype": "Leave Application",
		"approver_field": "leave_approver",
		"title_field": "leave_type",
		"route_slug": "leave-application",
		"fields": (
			"name",
			"employee",
			"employee_name",
			"leave_type",
			"from_date",
			"to_date",
			"total_leave_days",
			"status",
			"creation",
		),
	},
	{
		"doctype": "Expense Claim",
		"approver_field": "expense_approver",
		"title_field": None,
		"route_slug": "expense-claim",
		"fields": (
			"name",
			"employee",
			"employee_name",
			"posting_date",
			"total_claimed_amount",
			"currency",
			"status",
			"approval_status",
			"creation",
		),
	},
	{
		"doctype": "Employee Checkin Correction Request",
		"approver_field": "approver",
		"title_field": "correction_type",
		"route_slug": "employee-checkin-correction-request",
		"fields": (
			"name", "employee", "employee_name", "correction_type", "requested_time", "status", "creation"
		),
	},
)


def _load_approval_category(category: str, loader, failed_categories: list[str]):
	"""Load one inbox category and record a safe identifier when it fails."""
	try:
		return loader()
	except Exception:
		frappe.logger("hrms.api.dokosrh").exception("Failed to load approvals category: %s", category)
		failed_categories.append(category)
		return []


def _approvals_history(employee: str, user: str, failed_categories: list[str]) -> list[dict]:
	"""Decided/cancelled requests this user was the DESIGNATED approver of.

	``docstatus in (1, 2)`` is the decided-or-cancelled state of both doctypes
	regardless of which workflow field drives the state, and it covers cancelled
	documents explicitly: they surface with their real status (Cancelled) and
	stay subject to the same Frappe read permissions as every other row — the
	permission-checked ``frappe.get_list`` (roles + DocShare) decides
	readability, the approver-field filter decides legitimacy.
	"""
	rows: list[dict] = []
	for spec in _APPROVAL_HISTORY_SPECS:
		category = f"{frappe.scrub(spec['doctype'])}_history"
		decided = _load_approval_category(
			category,
			lambda spec=spec: frappe.get_list(
				spec["doctype"],
				fields=list(spec["fields"]),
				filters=[
					[spec["approver_field"], "=", user],
					["employee", "!=", employee],
					["docstatus", "in", [1, 2]],
				],
				order_by="creation desc",
			),
			failed_categories,
		)
		for record in decided:
			rows.append(
				{
					"doctype": spec["doctype"],
					"name": record.get("name"),
					"employee": record.get("employee"),
					"employee_name": record.get("employee_name"),
					"title": record.get(spec["title_field"]) if spec["title_field"] else None,
					"from_date": record.get("from_date"),
					"to_date": record.get("to_date"),
					"posting_date": record.get("posting_date"),
					"status": record.get("status") or record.get("approval_status"),
					"approval_status": record.get("approval_status"),
					"total_leave_days": record.get("total_leave_days"),
					"total_claimed_amount": record.get("total_claimed_amount"),
					"currency": record.get("currency"),
					"creation": record.get("creation"),
					"route": f"/app/{spec['route_slug']}/{record.get('name')}",
					"pending": False,
				}
			)
	return rows


def _pending_checkin_correction_approvals(user: str, employee: str) -> list[dict]:
	"""Return only pending check-in correction requests this user may decide."""
	filters = {"docstatus": 0, "status": "Draft", "employee": ["!=", employee]}
	roles = set(frappe.get_roles(user))
	or_filters = None
	if user != "Administrator" and not roles & {"HR Manager", "System Manager"}:
		if _is_manager(user):
			visible = _visible_employee_names(user) or []
			or_filters = [["approver", "=", user], ["employee", "in", visible]]
		else:
			filters["approver"] = user
	return frappe.get_list(
		"Employee Checkin Correction Request",
		filters=filters,
		or_filters=or_filters,
		fields=["name", "employee", "employee_name", "correction_type", "requested_time", "status", "creation"],
		order_by="creation desc",
	)


@frappe.whitelist()
def get_approvals_inbox(include_history: bool = False) -> dict:
	"""Unified list of items pending the current user's approval.

	Spans Leave Application, Expense Claim, Shift Request and Attendance Request,
	reusing each domain's ``for_approval`` query (which already resolves the
	approver/workflow state). Returns a normalised, route-able shape.

	``include_history=True`` additionally returns the decided (submitted or
	cancelled) requests the caller was the designated approver of — the
	tracking space of /approvals. The access restriction stays entirely
	server-side: history rows require the approver field to equal the session
	user, exclude the caller's own requests, and go through the
	permission-checked ``frappe.get_list``. Rows flagged ``pending`` keep their
	action endpoint; decided rows are display-only — ``_decide_request`` still
	refuses to change an already-submitted document, so history can never
	become validable by being listed. Category errors are reported separately
	so the UI can retain successful results and warn about partial data.
	"""
	user = frappe.session.user
	include_history = cint(include_history)
	# Exclude the approver's own requests; "" is a harmless sentinel when the
	# approver has no Employee record of their own.
	employee = _session_employee() or ""
	items: list[dict] = []
	failed_categories: list[str] = []

	def add(rows, doctype, title_field, route_slug):
		for row in rows or []:
			item = {
				"doctype": doctype,
				"name": row.get("name"),
				"employee": row.get("employee"),
				"employee_name": row.get("employee_name"),
				"title": row.get(title_field),
				"from_date": row.get("from_date"),
				"to_date": row.get("to_date"),
				"posting_date": row.get("posting_date"),
				"total_leave_days": row.get("total_leave_days"),
				"total_claimed_amount": row.get("total_claimed_amount"),
				"currency": row.get("currency"),
				"approval_status": row.get("approval_status"),
				"status": row.get("status") or row.get("approval_status"),
				"creation": row.get("creation"),
				"route": f"/app/{route_slug}/{row.get('name')}",
			}
			if include_history:
				item["pending"] = True
			items.append(item)

	add(
		_load_approval_category(
			"leave_applications",
			lambda: get_leave_applications(employee, approver_id=user, for_approval=True),
			failed_categories,
		),
		"Leave Application",
		"leave_type",
		"leave-application",
	)
	add(
		_load_approval_category(
			"expense_claims",
			lambda: get_expense_claims(employee, approver_id=user, for_approval=True),
			failed_categories,
		),
		"Expense Claim",
		"employee_name",
		"expense-claim",
	)
	add(
		_load_approval_category(
			"shift_requests",
			lambda: get_shift_requests(employee, approver_id=user, for_approval=True),
			failed_categories,
		),
		"Shift Request",
		"shift_type",
		"shift-request",
	)
	add(
		_load_approval_category(
			"attendance_requests",
			lambda: get_attendance_requests(employee, for_approval=True),
			failed_categories,
		),
		"Attendance Request",
		"reason",
		"attendance-request",
	)
	add(
		_load_approval_category(
			"checkin_correction_requests",
			lambda: _pending_checkin_correction_approvals(user, employee),
			failed_categories,
		),
		"Employee Checkin Correction Request",
		"correction_type",
		"employee-checkin-correction-request",
	)
	training_requests = _load_approval_category(
		"training_requests", lambda: get_training_requests_awaiting_decision(user), failed_categories
	)
	for row in training_requests:
		items.append(
			{
				"doctype": "Training Request",
				"name": row.name,
				"employee": row.employee,
				"employee_name": row.employee_name,
				"title": row.training_program or row.linked_skill or row.training_need,
				"status": "Open",
				"creation": row.creation,
				"route": f"/app/training-request/{row.name}",
				**({"pending": True} if include_history else {}),
			}
		)

	if include_history:
		items.extend(_approvals_history(employee, user, failed_categories))

	# Most recent first…
	items.sort(key=lambda d: d.get("creation") or "", reverse=True)
	# …and, in tracking mode, whatever still awaits a decision first (stable
	# sort: the date order above is preserved within each group).
	if include_history:
		items.sort(key=lambda d: 0 if d.get("pending") else 1)
	return {
		"items": items,
		"complete": not failed_categories,
		"failed_categories": failed_categories,
	}


# ---------------------------------------------------------------------------
# Directory, org chart and subordinate drill-down
# ---------------------------------------------------------------------------

_DIRECTORY_FIELDS = (
	"name",
	"employee_name",
	"designation",
	"department",
	"company",
	"reports_to",
	"user_id",
	"image",
	"status",
)


@frappe.whitelist()
def get_employees(
	filters: dict | str | None = None, include_contract_hours: bool = False
) -> list[dict]:
	"""Employees visible to the session user, optionally narrowed by Employee filters."""
	if isinstance(filters, str):
		filters = frappe.parse_json(filters)

	if filters is None:
		filters = {}
	if not isinstance(filters, dict):
		frappe.throw("Invalid employee filters", frappe.PermissionError)

	filters = {key: value for key, value in filters.items() if value not in (None, "")}

	# Reuse the roster allow-list to reject unsupported Employee fields.
	from hrms.api.roster import _validate_employee_filters

	_validate_employee_filters(filters)

	visible = _visible_employee_names()
	query_filters = dict(filters)
	if visible is not None:
		query_filters["name"] = ["in", visible]

	employees = frappe.get_list(
		"Employee",
		fields=list(_DIRECTORY_FIELDS),
		filters=query_filters,
		limit=999999,
		ignore_permissions=True,  # access control is the visibility filter above
		order_by="employee_name asc",
	)
	if include_contract_hours:
		_add_contract_hours_by_weekday(employees)
	return employees


@frappe.whitelist()
def get_planning_employees(
	filters: dict | str | None = None, include_contract_hours: bool = False
) -> list[dict]:
	"""Employees available in Planning: self, modifiable team, or all for HR."""
	if isinstance(filters, str):
		filters = frappe.parse_json(filters)
	if filters is None:
		filters = {}
	if not isinstance(filters, dict):
		frappe.throw("Invalid employee filters", frappe.PermissionError)

	filters = {key: value for key, value in filters.items() if value not in (None, "")}
	from hrms.api.roster import _validate_employee_filters

	_validate_employee_filters(filters)
	visible = _visible_employee_names()
	if visible is None:
		return get_employees(filters, include_contract_hours)

	employee = _require_employee()
	visible = visible if _is_manager() else [employee]
	employees = frappe.get_list(
		"Employee",
		fields=list(_DIRECTORY_FIELDS),
		filters={**filters, "name": ["in", visible]},
		limit=999999,
		ignore_permissions=True,
		order_by="employee_name asc",
	)
	if include_contract_hours:
		_add_contract_hours_by_weekday(employees)
	return employees


def _add_contract_hours_by_weekday(employees: list[dict]) -> None:
	"""Attach current contract hours only to employees already in the visible result."""
	if not employees:
		return
	weekday_fields = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
	Contract = frappe.qb.DocType("Employment Contract")
	contracts = (
		frappe.qb.from_(Contract)
		.select(Contract.employee, *[getattr(Contract, field) for field in weekday_fields])
		.where(Contract.employee.isin([employee.name for employee in employees]))
		.where(Contract.date_of_joining <= nowdate())
		.where(IfNull(Contract.relieving_date, "3999-12-31") >= nowdate())
		.orderby(Contract.date_of_joining, order=frappe.qb.desc)
		.run(as_dict=True)
	)
	by_employee = {}
	for contract in contracts:
		by_employee.setdefault(
			contract.get("employee"),
			{field: contract.get(field) or 0 for field in weekday_fields},
		)
	for employee in employees:
		employee["contract_hours_by_weekday"] = by_employee.get(employee.name, {})


# @dokos: the Directory's org chart counts each node's active reports here. It used to import
# get_connections from the desk Organizational Chart page, which upstream rewrote without it
# (frappe/hrms#5535), so the count lives next to its only caller.
def _count_active_reports(employee: str, lft: int, rgt: int) -> int:
	"""Number of active employees below ``employee`` in the reporting tree."""
	Employee = frappe.qb.DocType("Employee")
	return (
		frappe.qb.from_(Employee)
		.select(Count(Employee.name))
		.where((Employee.lft > lft) & (Employee.rgt < rgt) & (Employee.status == "Active"))
	).run()[0][0]


_ORG_NODE_FIELDS = (
	"name as id",
	"employee_name as name",
	"designation as title",
	"image",
	"reports_to",
	"lft",
	"rgt",
)


@frappe.whitelist()
def get_org_children(parent: str | None = None) -> list[dict]:
	"""Org-chart nodes for the Directory, scoped to who the caller may see.

	With no ``parent`` we return the root level: for HR/Admin the org roots
	(employees with no ``reports_to``); for a manager, just themselves (the top
	of their own subtree). With a ``parent`` we return that employee's direct
	reports, restricted to the visible set.
	"""
	visible = _visible_employee_names()  # None == all

	if not parent:
		if visible is None:
			filters = [["status", "=", "Active"], ["reports_to", "in", ["", None]]]
		else:
			if not visible:
				return []
			filters = [["status", "=", "Active"], ["name", "=", _session_employee()]]
	else:
		_assert_can_view_employee(parent)
		filters = [["status", "=", "Active"], ["reports_to", "=", parent]]
		if visible is not None:
			filters.append(["name", "in", visible])

	nodes = frappe.get_all(
		"Employee",
		fields=list(_ORG_NODE_FIELDS),
		filters=filters,
		order_by="employee_name",
		ignore_permissions=True,
	)
	for node in nodes:
		node["connections"] = _count_active_reports(node["id"], node["lft"], node["rgt"])
		node["expandable"] = bool(node["connections"])
	return nodes


@frappe.whitelist()
def set_reports_to(employee: str, reports_to: str | None = None) -> dict:
	"""Reassign an employee's manager (``reports_to``) from the org chart.

	HR/Admin only — this is the write side of the dokosrh org-chart drag-and-drop.
	``reports_to`` may be empty to promote the employee to a top-level node. Cyclic
	moves (making the employee report to one of its own descendants) are rejected.
	Saving the Employee rebuilds the NestedSet ``lft``/``rgt`` so the tree stays
	consistent.
	"""
	if not _sees_all_employees():
		frappe.throw(
			frappe._("You are not permitted to change reporting relationships."),
			frappe.PermissionError,
		)

	reports_to = reports_to or None
	if reports_to == employee:
		frappe.throw(frappe._("An employee cannot report to themselves."))

	doc = frappe.get_doc("Employee", employee)
	if (doc.reports_to or None) == reports_to:
		return {"employee": employee, "reports_to": reports_to}

	if reports_to:
		if not frappe.db.exists("Employee", reports_to):
			frappe.throw(frappe._("Manager {0} does not exist.").format(reports_to))
		from frappe.utils.nestedset import get_descendants_of

		if reports_to in get_descendants_of("Employee", employee):
			frappe.throw(
				frappe._("Cannot make {0} report to one of its own reports.").format(doc.employee_name)
			)

	doc.reports_to = reports_to
	doc.save(ignore_permissions=True)  # access control is the HR/Admin gate above
	return {"employee": employee, "reports_to": reports_to}


# ---------------------------------------------------------------------------
# Employee file
#
# The one screen that recaps everything HR holds about a person. Two endpoints:
# a cheap manifest (identity + per-tab counts) and a per-tab loader, because
# fanning out over ~30 doctypes in a single payload would stall a page most
# people open to read one tab.
#
# _EMPLOYEE_FILE_TABS is the security boundary for the loader: the client names a
# TAB KEY, never a doctype and never a filter. Row-level access is
# _assert_can_view_employee (self + reports_to subtree, or everything for HR) —
# the dokosrh rule, which is why these lists cannot be built client-side from
# frappe.client.get_list: that would return rows for any employee an HR User can
# read, ignoring the hierarchy.
#
# Payroll is absent by construction: no Payroll doctype appears in any panel.
# ---------------------------------------------------------------------------


def _panel(doctype: str, label: str, fields: str, order_by: str, field: str = "employee") -> dict:
	"""One list on an employee-file tab. ``field`` is the Link back to Employee."""
	return {
		"doctype": doctype,
		"label": label,  # translated at render time, not at import time
		"fields": fields.split(","),
		"order_by": order_by,
		"field": field,
	}


_FILE_PANELS = {
	"contract": (
		_panel(
			"Employment Contract",
			"Contracts",
			"name,contract_type,designation,weekly_working_hours,date_of_joining,relieving_date",
			"date_of_joining desc",
		),
		_panel(
			"Employee Onboarding",
			"Onboarding",
			"name,date_of_joining,boarding_status,company",
			"date_of_joining desc",
		),
		_panel("Employee Promotion", "Promotions", "name,promotion_date,company", "promotion_date desc"),
		_panel(
			"Employee Transfer",
			"Transfers",
			"name,transfer_date,new_company,department",
			"transfer_date desc",
		),
		_panel(
			"Employee Separation",
			"Separation",
			"name,resignation_letter_date,boarding_status",
			"resignation_letter_date desc",
		),
		_panel("Exit Interview", "Exit interview", "name,date,status,employee_status", "date desc"),
		_panel(
			"Full and Final Statement",
			"Full & final",
			"name,transaction_date,status,total_payable_amount",
			"transaction_date desc",
		),
	),
	"leave": (
		_panel(
			"Leave Application",
			"Leave requests",
			"name,leave_type,from_date,to_date,total_leave_days,status",
			"from_date desc",
		),
		_panel(
			"Leave Allocation",
			"Allocations",
			"name,leave_type,from_date,to_date,total_leaves_allocated",
			"from_date desc",
		),
		_panel(
			"Leave Policy Assignment",
			"Policy assignments",
			"name,leave_policy,effective_from,effective_to",
			"effective_from desc",
		),
		_panel(
			"Compensatory Leave Request",
			"Compensatory requests",
			"name,leave_type,work_from_date,work_end_date",
			"work_from_date desc",
		),
		_panel(
			"Leave Encashment",
			"Encashments",
			"name,leave_type,encashment_date,encashment_amount,status",
			"encashment_date desc",
		),
	),
	"attendance": (
		_panel(
			"Attendance",
			"Attendance",
			"name,attendance_date,status,working_hours,shift",
			"attendance_date desc",
		),
		_panel(
			"Attendance Request",
			"Attendance requests",
			"name,from_date,to_date,reason,docstatus",
			"from_date desc",
		),
		_panel("Employee Checkin", "Check-ins", "name,log_type,time,shift", "time desc"),
		_panel(
			"Shift Assignment",
			"Shift assignments",
			"name,shift_type,start_date,end_date,status",
			"start_date desc",
		),
		_panel(
			"Shift Request", "Shift requests", "name,shift_type,from_date,to_date,status", "from_date desc"
		),
		_panel(
			"Overtime Slip",
			"Overtime",
			"name,posting_date,start_date,end_date,total_overtime_duration",
			"posting_date desc",
		),
		_panel("Timesheet", "Timesheets", "name,start_date,end_date,total_hours,status", "start_date desc"),
	),
	"expenses": (
		_panel(
			"Expense Claim",
			"Expense claims",
			"name,posting_date,total_claimed_amount,total_amount_reimbursed,approval_status,currency",
			"posting_date desc",
		),
		_panel(
			"Employee Advance",
			"Advances",
			"name,posting_date,purpose,advance_amount,claimed_amount,status,currency",
			"posting_date desc",
		),
		_panel("Travel Request", "Travel requests", "name,travel_type,purpose_of_travel", "creation desc"),
		_panel("Vehicle Log", "Vehicle logs", "name,date,license_plate,odometer", "date desc"),
	),
	"performance": (
		_panel(
			"Appraisal",
			"Appraisals",
			"name,appraisal_cycle,appraisal_type,total_score,self_score,final_score",
			"creation desc",
		),
		_panel("Goal", "Goals", "name,goal_name,start_date,end_date,progress,status", "end_date desc"),
		_panel(
			"Employee Performance Feedback",
			"Feedback received",
			"name,reviewer_name,reviewer_relationship,total_score,added_on",
			"added_on desc",
		),
		_panel(
			"Employee Performance Feedback",
			"Feedback given",
			"name,employee_name,total_score,added_on",
			"added_on desc",
			field="reviewer",
		),
		_panel(
			"Feedback Campaign", "360° campaigns", "name,appraisal_cycle,due_date,status", "due_date desc"
		),
	),
	"training": (
		_panel(
			"Training Request",
			"Training needs",
			"name,request_date,training_program,linked_skill,priority,status",
			"request_date desc",
		),
		_panel(
			"Training Feedback",
			"Session feedback",
			"name,event_name,course,trainer_name",
			"creation desc",
		),
	),
	"talent": (
		_panel(
			"Talent Review",
			"Nine-box reviews",
			"name,review_cycle,review_date,performance_rating,potential_rating,nine_box_cell,is_high_potential",
			"review_date desc",
		),
		_panel(
			"Succession Plan",
			"Key positions held",
			"name,job_profile,status,risk_of_loss,impact_of_loss",
			"creation desc",
			field="incumbent",
		),
	),
	"other": (
		_panel(
			"Employee Referral",
			"Referrals made",
			"name,full_name,for_designation,date,status",
			"date desc",
			field="referrer",
		),
		_panel(
			"Job Applicant",
			"Candidates sourced",
			"name,applicant_name,designation,status",
			"creation desc",
			field="source_name",
		),
		_panel(
			"Job Requisition",
			"Requisitions raised",
			"name,designation,no_of_positions,posting_date,status",
			"posting_date desc",
			field="requested_by",
		),
	),
	# Grievances are separated out because they are gated differently: see
	# _SELF_RESTRICTED_TABS below.
	"grievances": (
		_panel(
			"Employee Grievance",
			"Raised by this employee",
			"name,subject,grievance_type,date,status",
			"date desc",
			field="raised_by",
		),
		_panel(
			"Employee Grievance",
			"Naming this employee",
			"name,subject,grievance_type,date,status",
			"date desc",
			field="employee_responsible",
		),
	),
}

# Tabs an employee may not open about themselves. _assert_can_view_employee
# returns True for your OWN record, so without this a self-view would surface the
# grievances filed against you — which is exactly what the subject must not read.
_SELF_RESTRICTED_TABS = frozenset({"grievances"})

_FILE_TAB_LABELS = {
	"overview": "Overview",
	"contract": "Contract & tenure",
	"leave": "Leave",
	"attendance": "Attendance & time",
	"expenses": "Expenses & travel",
	"documents": "Documents",
	"performance": "Performance",
	"skills": "Skills",
	"training": "Training",
	"talent": "Career & succession",
	"other": "Recruitment",
	"grievances": "Grievances",
}

_FILE_PANEL_LIMIT = 20

# Employee fields the file never shows: payroll figures and the bank coordinates
# that exist to pay them. Frappe's permlevels already restrict some of these, but
# /dokosrh excludes payroll by product decision, not by permission accident.
# Employee's whole Salary tab is dropped from the file. Keyed on the Tab Break's
# FIELDNAME, not its label: "Salary" is translated ("Salaire"), and an earlier
# attempt that keyed on the section instead matched nothing and let the tab through.
_PAYROLL_EMPLOYEE_TABS = frozenset({"salary_information"})

_PAYROLL_EMPLOYEE_FIELDS = frozenset(
	{
		"ctc",
		"salary_currency",
		"salary_mode",
		"payroll_cost_center",
		"bank_name",
		"bank_ac_no",
		"iban",
	}
)


def _restricted_for(employee: str, tab: str) -> bool:
	"""True when the caller may see the employee but not THIS tab about them."""
	return tab in _SELF_RESTRICTED_TABS and not _sees_all_employees() and employee == _session_employee()


def _load_panels(employee: str, tab: str) -> list[dict]:
	"""Every panel of a tab. A failing panel degrades to empty, never to a 500.

	ignore_permissions is deliberate and safe here: _assert_can_view_employee has
	already run and IS the access control for these lists (see the module header).
	The one exception is Employee Vault Document, which has row-level rules of its own
	and therefore gets its own loader — see _file_tab_documents.
	"""
	panels = []
	for spec in _FILE_PANELS.get(tab, ()):
		try:
			rows = frappe.get_list(
				spec["doctype"],
				filters={spec["field"]: employee, "docstatus": ["!=", 2]},
				fields=spec["fields"],
				order_by=spec["order_by"],
				limit=_FILE_PANEL_LIMIT,
				ignore_permissions=True,
			)
			if spec["doctype"] == "Employee Performance Feedback" and spec["field"] == "employee":
				rows = _exclude_anonymous_feedback_rows(rows)
			columns = _panel_columns(spec)
		except Exception:
			# Doctype missing (app not installed) or a field renamed upstream.
			continue
		panels.append(
			{
				"key": f"{spec['doctype']}:{spec['field']}",
				"label": frappe._(spec["label"]),
				"doctype": spec["doctype"],
				"columns": columns,
				"rows": rows,
			}
		)
	return panels


def _exclude_anonymous_feedback_rows(rows: list[dict]) -> list[dict]:
	"""Do not expose individual responses from launched anonymous campaigns in employee files."""
	names = [row.name for row in rows]
	if not names:
		return rows
	feedback = frappe.get_all(
		"Employee Performance Feedback",
		filters={"name": ["in", names]},
		fields=["name", "feedback_campaign"],
	)
	campaigns = [row.feedback_campaign for row in feedback if row.feedback_campaign]
	private_campaigns = (
		set(
			frappe.get_all(
				"Feedback Campaign",
				filters={
					"name": ["in", campaigns],
					"is_anonymous": 1,
					"launched_on": ["is", "set"],
				},
				pluck="name",
			)
		)
		if campaigns
		else set()
	)
	private_feedback = {row.name for row in feedback if row.feedback_campaign in private_campaigns}
	return [row for row in rows if row.name not in private_feedback]


def _panel_columns(spec: dict) -> list[dict]:
	"""Column headers for a panel, from the doctype's own meta.

	Labels come from the schema rather than being humanised client-side, so a
	panel says "Date of Joining", not "date of joining", and stays translated.
	``name`` is the row identifier and is never rendered as a column.
	"""
	meta = frappe.get_meta(spec["doctype"])
	columns = []
	for fieldname in spec["fields"]:
		if fieldname in ("name", "docstatus"):
			continue
		df = meta.get_field(fieldname)
		columns.append(
			{
				"fieldname": fieldname,
				"label": (frappe._(df.label) if df and df.label else fieldname),
				"fieldtype": df.fieldtype if df else "Data",
				"options": df.options if df else None,
			}
		)
	return columns


def _file_tab_overview(employee: str) -> dict:
	"""The Employee document itself, grouped by its own Tab/Section Breaks.

	Reuses _record_sections so the overview edits exactly like a record page,
	minus the payroll block: /dokosrh does not do payroll, and salary and bank
	details are the fields people least expect a manager drill-down to reveal.
	Filtering by FIELDNAME rather than by section, because Employee's salary
	Section Break carries no fieldname — keying on the section silently matched
	nothing and let every one of these through.
	"""
	meta = frappe.get_meta("Employee")
	doc = frappe.get_doc("Employee", employee)
	sections = []
	for section in _record_sections(meta, doc):
		if section["tab_key"] in _PAYROLL_EMPLOYEE_TABS:
			continue
		fields = [f for f in section["fields"] if f["fieldname"] not in _PAYROLL_EMPLOYEE_FIELDS]
		if fields:
			sections.append({**section, "fields": fields})
	return {
		"sections": sections,
		"modified": str(doc.modified),
		"can_edit": frappe.has_permission("Employee", ptype="write", doc=doc),
	}


def _file_tab_leave(employee: str) -> dict:
	"""Leave panels plus the balance map — the most expensive call in the file, so
	it lives here and never in the manifest."""
	try:
		balances = get_leave_balance_map(employee) or {}
	except Exception:
		balances = {}
	return {"balances": balances, "panels": _load_panels(employee, "leave")}


def _file_tab_documents(employee: str) -> dict:
	"""The vault, permission-checked.

	NOT _load_panels: that passes ignore_permissions=True, which would bypass
	Employee Vault Document's get_permission_query_conditions and expose confidential
	files to a viewer who must not see them. frappe.get_list applies the query
	condition, so an HR User silently gets the non-confidential subset — which is
	the intended behaviour, and why no "N hidden" count is reported (that would
	leak the very thing the condition hides).
	"""
	documents = frappe.get_list(
		"Employee Vault Document",
		filters={"employee": employee},
		fields=[
			"name",
			"document_type",
			"side",
			"file",
			"valid_from",
			"valid_until",
			"is_confidential",
			"uploaded_by",
		],
		order_by="side asc, creation desc",
		limit=100,
	)
	try:
		from hrms.hr.doctype.employee_vault_document.employee_vault_document import (
			get_missing_mandatory_documents,
		)

		missing = get_missing_mandatory_documents(employee) or []
	except Exception:
		missing = []
	return {"documents": documents, "missing": missing}


def _file_tab_skills(employee: str) -> dict:
	"""The employee's skill map rows (the child table is the interesting part)."""
	name = frappe.db.get_value("Employee Skill Map", {"employee": employee}, "name")
	if not name:
		return {"skills": [], "trainings": []}
	doc = frappe.get_doc("Employee Skill Map", name)
	return {
		"name": name,
		"skills": [
			{
				"skill": row.skill,
				"proficiency": row.proficiency,
				"evaluation_date": row.evaluation_date,
			}
			for row in doc.employee_skills or []
		],
		"trainings": [
			{"training": row.training, "training_date": row.training_date} for row in doc.trainings or []
		],
	}


def _file_tab_panels_only(tab: str):
	return lambda employee: {"panels": _load_panels(employee, tab)}


# tab key -> loader. The allow-list IS the boundary: the client can name a key
# here and nothing else.
_EMPLOYEE_FILE_TABS = {
	"overview": _file_tab_overview,
	"contract": _file_tab_panels_only("contract"),
	"leave": _file_tab_leave,
	"attendance": _file_tab_panels_only("attendance"),
	"expenses": _file_tab_panels_only("expenses"),
	"documents": _file_tab_documents,
	"performance": _file_tab_panels_only("performance"),
	"skills": _file_tab_skills,
	"training": _file_tab_panels_only("training"),
	"talent": _file_tab_panels_only("talent"),
	"other": _file_tab_panels_only("other"),
	"grievances": _file_tab_panels_only("grievances"),
}

# Extra identity fields the file header shows beyond the directory set.
_FILE_HEADER_FIELDS = (
	"date_of_joining",
	"relieving_date",
	"employment_type",
	"grade",
	"branch",
	"holiday_list",
	"job_profile",
	"employee_number",
)


def _file_tab_count(employee: str, tab: str) -> int:
	"""Rows across a tab's panels. Counting is 1 indexed COUNT(*) per panel."""
	total = 0
	for spec in _FILE_PANELS.get(tab, ()):
		try:
			if spec["doctype"] == "Employee Performance Feedback" and spec["field"] == "employee":
				rows = frappe.get_all(
					"Employee Performance Feedback",
					filters={spec["field"]: employee, "docstatus": ["!=", 2]},
					fields=["name", "feedback_campaign"],
				)
				total += len(_exclude_anonymous_feedback_rows(rows))
				continue
			total += frappe.db.count(spec["doctype"], {spec["field"]: employee, "docstatus": ["!=", 2]})
		except Exception:
			continue
	return total


@frappe.whitelist()
def get_employee_file(employee: str) -> dict:
	"""Identity header and tab manifest for the Employee file. No document bodies."""
	_assert_can_view_employee(employee)

	# job_profile / employment_type / grade are HRMS custom fields on Employee; on a
	# site whose patches have not run they simply do not exist, and asking for a
	# missing column would 500 the whole page.
	meta = frappe.get_meta("Employee")
	fields = [f for f in (*_DIRECTORY_FIELDS, *_FILE_HEADER_FIELDS) if f == "name" or meta.has_field(f)]
	info = frappe.db.get_value("Employee", employee, fields, as_dict=True) or {}

	manager = None
	if info.get("reports_to"):
		manager = frappe.db.get_value(
			"Employee", info["reports_to"], ["name", "employee_name", "image", "designation"], as_dict=True
		)
	direct_reports = frappe.get_list(
		"Employee",
		filters={"reports_to": employee, "status": "Active"},
		fields=["name", "employee_name", "image", "designation"],
		order_by="employee_name asc",
		limit=50,
		ignore_permissions=True,
	)

	tabs = []
	for key in _EMPLOYEE_FILE_TABS:
		if _restricted_for(employee, key):
			continue  # not merely empty — the tab must not exist for the subject
		entry = {"key": key, "label": frappe._(_FILE_TAB_LABELS[key]), "count": None}
		if key in _FILE_PANELS:
			entry["count"] = _file_tab_count(employee, key)
		tabs.append(entry)

	return {
		"employee": info,
		"manager": manager,
		"direct_reports": direct_reports,
		"tabs": tabs,
		"can_edit": frappe.has_permission("Employee", ptype="write", doc=employee),
	}


@frappe.whitelist()
def get_employee_file_tab(employee: str, tab: str) -> dict:
	"""One tab's contents. ``tab`` must name a key in the allow-list."""
	_assert_can_view_employee(employee)
	loader = _EMPLOYEE_FILE_TABS.get(tab)
	if not loader:
		frappe.throw(frappe._("Unknown tab."), frappe.PermissionError)
	if _restricted_for(employee, tab):
		frappe.throw(frappe._("This information is visible to HR only."), frappe.PermissionError)
	return loader(employee)


# ---------------------------------------------------------------------------
# My Profile settings dialog
#
# The /dokosrh "My Profile" entry opens a tabbed settings dialog (Frappe CRM /
# Builder style): a curated "User" tab, then one tab per Employee Tab Break with
# every field the caller may read. Writable fields are editable, the rest are
# shown disabled. Both read and save operate ONLY on the session user's own User
# and Employee records (names are derived from frappe.session.user, never taken
# from the client) so there is no IDOR surface. Saves are clamped to the User
# allow-list and the permission-derived Employee writable set.
# ---------------------------------------------------------------------------

# Curated, self-editable User fields for the dialog's first tab (display order).
_USER_TAB_FIELDS = (
	"first_name",
	"last_name",
	"full_name",
	"email",
	"username",
	"language",
	"time_zone",
	"phone",
	"mobile_no",
	"gender",
	"birth_date",
	"location",
	"bio",
	"user_image",
)

# Rendered disabled: full_name is computed from first/last; email is the login.
_USER_READONLY = frozenset({"full_name", "email"})

# Employee fields that the session user may edit on their own Employee record,
# regardless of role permissions. This enables self-service for address, contact,
# and emergency details without granting global Employee write permission.
_EMPLOYEE_SELF_EDITABLE_FIELDS = frozenset(
	{
		# Address
		"current_address",
		"permanent_address",
		"current_accommodation_type",
		"permanent_accommodation_type",
		# Contact
		"cell_number",
		"company_email",
		"personal_email",
		"prefered_contact_email",
		# Emergency contact
		"emergency_phone_number",
"person_to_be_contacted",
	"relation",
	}
)

# Employee fields that should NOT appear in the self-service profile dialog.
# These are administrative fields that an employee should not see/edit.
_EMPLOYEE_SELF_EXCLUDE_FIELDS = frozenset({
	"holiday_list",
	"mode_of_payment",
	"salary_currency",
	"salutation",
	"user_id",
	"salary_mode",
	"bank_name",
	"bank_ac_no",
	"iban",
})

# Employee fields that should be displayed read-only (non-interactive) in the
# self-service profile dialog. These are professional fields that are useful to
# see but must not be interactive Links (no search_link).
_EMPLOYEE_DISPLAY_ONLY_FIELDS = frozenset({
	"company",
	"department",
	"designation",
	"reports_to",
	"branch",
})

# Fieldtypes the dialog can render/edit. Everything else (Table, Section/Column/
# Tab Break, HTML, Text Editor, Button, Geolocation, Signature, Code, Attach
# Image, …) is skipped — Attach Image (user_image) shows as the avatar, not as
# an editor.
_EDITABLE_FIELD_TYPES = frozenset(
	{
		"Data",
		"Phone",
		"Select",
		"Link",
		"Small Text",
		"Text",
		"Long Text",
		"Check",
		"Int",
		"Float",
		"Percent",
		"Currency",
		"Date",
		"Datetime",
		"Time",
		"Rating",
	}
)

# What a record PAGE may render. A superset of _EDITABLE_FIELD_TYPES: a page must
# show everything the reader would see in desk, including fieldtypes the SPA has
# no editor for (Rating, Attach, Text Editor, …). _EDITABLE_FIELD_TYPES stays the
# write clamp — these extra types are display-only, flagged `editable: False`.
_DISPLAY_FIELD_TYPES = _EDITABLE_FIELD_TYPES | frozenset(
	{
		"Percent",
		"Rating",
		"Color",
		"Duration",
		"Read Only",
		"Text Editor",
		"Markdown Editor",
		"HTML Editor",
		"Code",
		"Dynamic Link",
		"Table MultiSelect",
		"Attach",
		"Attach Image",
	}
)

# Layout-only fieldtypes. Never returned as fields; Section/Tab Breaks are what
# _record_sections groups on, Column Breaks are dropped (the SPA lays out its own
# responsive grid).
_LAYOUT_BREAKS = frozenset({"Section Break", "Column Break", "Tab Break"})


def _field_descriptor(df, value, writable: bool, *, extended: bool = False, display_only: bool = False) -> dict:
	"""A single form field for the settings dialog (metadata + current value).

	``extended`` adds the keys a record page needs (display/edit split, conditional
	display, precision). It defaults to False so the dialog endpoints
	(get_profile_settings / get_doctype_form_fields / get_single_settings) keep
	their existing payload shape exactly.

	``display_only`` marks fields that should be shown as non-interactive labels
	(e.g. professional Links like company, department). When True, the frontend
	will render a simple label instead of an interactive Link control.
	"""
	descriptor = {
		"fieldname": df.fieldname,
		"label": frappe._(df.label) if df.label else df.fieldname,
		"fieldtype": df.fieldtype,
		"options": df.options,
		"reqd": cint(df.reqd),
		"read_only": bool(cint(df.read_only) or not writable or display_only),
		"value": value,
		"default": df.default,
	}
	if extended:
		descriptor |= {
			# Display-only fieldtypes stay read-only even when the caller may write
			# the field: ProfileFieldControl has no renderer for Rating/Attach/….
			"editable": df.fieldtype in _EDITABLE_FIELD_TYPES and not display_only,
			"depends_on": df.depends_on,
			"mandatory_depends_on": df.mandatory_depends_on,
			"read_only_depends_on": df.read_only_depends_on,
			"precision": df.precision,
			"description": frappe._(df.description) if df.description else None,
			"default": df.default,
		}
	if display_only:
		descriptor["display_only"] = True
	return descriptor


def _employee_tabs(employee: str) -> list[dict]:
	"""Employee fields grouped by Tab Break, filtered to the caller's readable set."""
	meta = frappe.get_meta("Employee")
	doc = frappe.get_doc("Employee", employee)
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))
	writable = set(meta.get_permitted_fieldnames(permission_type="write")) | _EMPLOYEE_SELF_EDITABLE_FIELDS

	tabs: list[dict] = []
	current: dict | None = None
	for df in meta.fields:
		if df.fieldtype == "Tab Break":
			current = {"label": frappe._(df.label) if df.label else df.fieldname, "fields": []}
			tabs.append(current)
			continue
		if df.fieldtype not in _EDITABLE_FIELD_TYPES:  # skips Section/Column Break, Table, …
			continue
		if df.hidden or df.fieldname not in readable or df.fieldname in _EMPLOYEE_SELF_EXCLUDE_FIELDS:
			continue
		if current is None:  # fields appearing before the first Tab Break
			current = {"label": frappe._("Details"), "fields": []}
			tabs.append(current)
		display_only = df.fieldname in _EMPLOYEE_DISPLAY_ONLY_FIELDS
		current["fields"].append(_field_descriptor(df, doc.get(df.fieldname), df.fieldname in writable, display_only=display_only))

	return [tab for tab in tabs if tab["fields"]]  # drop empty tabs


@frappe.whitelist()
def get_profile_settings() -> dict:
	"""Field schema + current values for the My Profile settings dialog.

	Always the SESSION user's own User and Employee — no id is accepted from the
	client. ``employee_name`` is None (and ``employee_tabs`` empty) when the user
	is not linked to an Employee.
	"""
	user_name = frappe.session.user
	user_meta = frappe.get_meta("User")
	user_doc = frappe.get_doc("User", user_name)
	user_fields = []
	for fieldname in _USER_TAB_FIELDS:
		df = user_meta.get_field(fieldname)
		if not df:
			continue
		user_fields.append(_field_descriptor(df, user_doc.get(fieldname), fieldname not in _USER_READONLY))

	employee = _session_employee()
	return {
		"user": {"name": user_name, "label": frappe._("User"), "fields": user_fields},
		"employee_name": employee,
		"employee_tabs": _employee_tabs(employee) if employee else [],
	}


@frappe.whitelist()
def save_profile_settings(user_values: dict | None = None, employee_values: dict | None = None) -> dict:
	"""Persist edits to the session user's own User + Employee.

	Only fields the caller may write are applied; anything else in the payload is
	silently ignored. The endpoint owns access control, so it saves with
	ignore_permissions=True after clamping the payload.
	"""
	user_values = frappe.parse_json(user_values) if user_values else {}
	employee_values = frappe.parse_json(employee_values) if employee_values else {}

	# User: restrict to the curated, self-editable allow-list.
	allowed_user = set(_USER_TAB_FIELDS) - set(_USER_READONLY)
	user_doc = frappe.get_doc("User", frappe.session.user)
	changed = False
	for fieldname, value in user_values.items():
		if fieldname in allowed_user:
			user_doc.set(fieldname, value)
			changed = True
	if changed:
		user_doc.save(ignore_permissions=True)

	# Employee: restrict to permission-derived writable set + self-editable allow-list.
	employee = _session_employee()
	if employee and employee_values:
		emp_meta = frappe.get_meta("Employee")
		writable = set(emp_meta.get_permitted_fieldnames(permission_type="write")) | _EMPLOYEE_SELF_EDITABLE_FIELDS
		emp_doc = frappe.get_doc("Employee", employee)
		emp_changed = False
		for fieldname, value in employee_values.items():
			df = emp_meta.get_field(fieldname)
			if df and fieldname in writable and df.fieldtype in _EDITABLE_FIELD_TYPES:
				emp_doc.set(fieldname, value)
				emp_changed = True
		if emp_changed:
			emp_doc.save(ignore_permissions=True)

	return {"ok": True}


# ---------------------------------------------------------------------------
# Area pages: generic form schema + config-master / Single settings
#
# The /dokosrh area pages (Recruitment, Leaves, …) show transactions and core
# masters as TABS (listed/created/edited directly through generic Frappe
# document/list resources, which Frappe permission-checks). The "Setup" gear on
# each area edits Type/Category/Template config masters and Single settings via
# the dialogs below.
#
# The two generic, doctype-parameterised endpoints (``get_doctype_form_fields``
# and the Single-settings pair) are guarded two ways: the ``doctype`` argument
# must be in an explicit HRMS allow-list (no arbitrary-doctype introspection),
# AND the caller must hold the matching Frappe permission. They never use
# ignore_permissions.
def _form_field_descriptors(meta, doc=None) -> list[dict]:
	"""Editable, non-hidden scalar form fields for a create/edit dialog, in order.

	Reuses ``_field_descriptor``. ``doc`` (optional) seeds current values for edit;
	for a blank create form the values are None. Layout breaks, tables and other
	non-editable fieldtypes are skipped, mirroring the My Profile dialog.
	"""
	# Filter on `readable` too, not just `writable`: without it a permlevel-restricted
	# field's VALUE reaches the dialog (rendered read-only, but present in the JSON).
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))
	writable = set(meta.get_permitted_fieldnames(permission_type="write" if doc else "create"))
	fields = []
	for df in meta.fields:
		if df.fieldtype not in _EDITABLE_FIELD_TYPES and not (
			meta.name == "Appraisal" and df.fieldname == "reflections"
		):
			continue
		if df.hidden or df.fieldname not in readable:
			continue
		value = doc.get(df.fieldname) if doc else None
		is_editable = df.fieldname in writable
		if meta.name == "Shift Assignment" and doc and doc.docstatus == 1:
			is_editable = is_editable and bool(df.allow_on_submit)
		fields.append(_field_descriptor(df, value, is_editable))
	return fields


def _attach_field_descriptor(meta, doc=None) -> dict | None:
	"""The doctype's Attach field (fieldname, label, reqd), if any.

	Attach fields are excluded from _form_field_descriptors' generic list —
	they're rendered by the dialog's own uploader, not ProfileFieldControl —
	so the frontend needs this separately to know the real fieldname to fill.
	"""
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))
	writable = set(meta.get_permitted_fieldnames(permission_type="write" if doc else "create"))
	for df in meta.fields:
		if df.fieldtype != "Attach":
			continue
		if df.hidden or df.fieldname not in readable:
			continue
		return {
			"fieldname": df.fieldname,
			"label": df.label,
			"reqd": bool(df.reqd),
			"read_only": df.fieldname not in writable,
			"value": doc.get(df.fieldname) if doc else None,
		}
	return None


def _record_sections(
	meta, doc, readable_fields: set[str] | None = None, writable_fields: set[str] | None = None
) -> list[dict]:
	"""Readable fields grouped by Tab Break > Section Break, in meta order.

	Returns ``[{key, tab, label, collapsible, fields: [descriptor, …]}]``. The key
	is the Section Break's own fieldname so a client registry can address a section
	stably across upgrades; breaks without one get a positional fallback. Fields
	appearing before the first break land in a synthetic ``_main`` section, and
	sections left with no visible field are dropped so a permlevel-restricted caller
	never sees an empty heading.
	"""
	readable = (
		readable_fields
		if readable_fields is not None
		else set(meta.get_permitted_fieldnames(permission_type="read"))
	)
	writable = (
		writable_fields
		if writable_fields is not None
		else set(meta.get_permitted_fieldnames(permission_type="write"))
	)

	sections: list[dict] = []
	current: dict | None = None
	tab: str | None = None
	tab_key: str | None = None

	def start_section(df=None, index=0):
		section = {
			"key": (df.fieldname if df is not None and df.fieldname else f"_section_{index}"),
			# tab_key is the Tab Break's FIELDNAME: stable across upgrades and
			# languages, so callers can group or exclude a tab without matching on
			# its translated label.
			"tab_key": tab_key,
			"tab": tab,
			"label": frappe._(df.label) if df is not None and df.label else None,
			"collapsible": bool(cint(df.collapsible)) if df is not None else False,
			"fields": [],
		}
		sections.append(section)
		return section

	for index, df in enumerate(meta.fields):
		if df.fieldtype == "Tab Break":
			tab = frappe._(df.label) if df.label else df.fieldname
			tab_key = df.fieldname or f"_tab_{index}"
			current = None
			continue
		if df.fieldtype == "Section Break":
			current = start_section(df, index)
			continue
		if df.fieldtype in _LAYOUT_BREAKS:  # Column Break
			continue
		if df.fieldtype not in _DISPLAY_FIELD_TYPES:  # Table, Button, Geolocation, …
			continue
		if df.hidden or df.fieldname not in readable:
			continue
		# naming_series holds the pattern ("HR-LAP-.YYYY.-"), not the name. It is
		# consumed at insert and meaningless afterwards; desk hides it on saved docs
		# and a record page only ever shows saved docs.
		if df.fieldname == "naming_series":
			continue
		if current is None:
			current = start_section(None, index)
			if len(sections) == 1:  # fields before any break at all
				current["key"] = "_main"
		current["fields"].append(
			_field_descriptor(df, doc.get(df.fieldname), df.fieldname in writable, extended=True)
		)

	return [section for section in sections if section["fields"]]


def _record_title(meta, doc) -> str:
	"""The document's display title: its title_field value, falling back to name."""
	if meta.title_field:
		return str(doc.get(meta.title_field) or doc.name)
	return str(doc.name)


# DocTypes needing a row-level check beyond frappe.has_permission before a record
# page may read or write them.
#
def _participant_training_record(name: str) -> dict | None:
	"""Expose session details only to employees enrolled in this event."""
	employee = _session_employee()
	if not employee or not frappe.db.exists(
		"Training Event Employee",
		{"parent": name, "parenttype": "Training Event", "parentfield": "employees", "employee": employee},
	):
		return None
	doc = frappe.get_doc("Training Event", name)
	meta = frappe.get_meta("Training Event")
	fields = (
		"event_name", "training_program", "event_status", "has_certificate", "type", "level",
		"trainer_name", "trainer_email", "contact_number", "course", "location", "delivery_mode",
		"start_time", "end_time", "introduction",
	)
	return {
		"doctype": "Training Event", "name": doc.name, "title": _record_title(meta, doc),
		"docstatus": doc.docstatus, "is_submittable": True, "modified": str(doc.modified),
		"permissions": {"read": True, "write": False, "submit": False, "cancel": False, "delete": False},
		"participant_view": True,
		"sections": [{"key": "_main", "label": None, "fields": [
			_field_descriptor(meta.get_field(field), doc.get(field), False, extended=True)
			for field in fields if meta.get_field(field)
		]}],
		"child_tables": [],
	}


@frappe.whitelist()
def get_record(doctype: str, name: str) -> dict:
	"""Full read projection of one allow-listed document, for a record page.

	Distinct from ``get_doctype_form_fields``, which answers "what may a create
	dialog edit" (a flat, editable-only list). A page answers "what may this reader
	see", grouped the way the doctype lays itself out, so it returns sections and
	the wider _DISPLAY_FIELD_TYPES. ``modified`` is the optimistic-concurrency token
	the client hands back to ``save_area_doc``.
	"""
	if doctype == "Training Event" and not frappe.has_permission(doctype, ptype="read", doc=name):
		if record := _participant_training_record(name):
			return record
	_assert_record_access(doctype, name, "read")
	meta = frappe.get_meta(doctype)
	doc = frappe.get_doc(doctype, name)
	private_campaign = doctype == "Feedback Campaign" and is_launched_anonymous_campaign(doc.name)
	private_feedback = doctype == "Employee Performance Feedback" and is_anonymous_feedback(doc)
	approval_scope_read = doctype in _APPROVABLE_DOCTYPES and not frappe.has_permission(
		doctype, ptype="read", doc=doc
	)
	readable_fields = (
		{
			df.fieldname
			for df in meta.fields
			if df.fieldname and not df.hidden and not cint(df.permlevel)
		}
		if approval_scope_read
		else set(meta.get_permitted_fieldnames(permission_type="read")) - FEEDBACK_IDENTITY_FIELDS
		if private_feedback
		else None
	)
	self_appraisal = (
		doctype == "Appraisal"
		and not _sees_all_employees()
		and doc.employee == _session_employee()
	)
	self_appraisal_fields = {"self_ratings", "reflections"} if self_appraisal else None
	return {
		"doctype": doctype,
		"name": doc.name,
		"title": _record_title(meta, doc),
		"docstatus": doc.docstatus,
		"is_submittable": bool(meta.is_submittable),
		"modified": str(doc.modified),
		**({} if private_feedback else {"owner": doc.owner}),
		"creation": str(doc.creation),
		"permissions": {
			"read": True,  # implied by reaching here
			"write": (
				_can_access_assigned_feedback(name, "write")
				if doctype == "Employee Performance Feedback" and not _sees_all_employees()
				else not approval_scope_read and frappe.has_permission(doctype, ptype="write", doc=doc)
			),
			"submit": bool(meta.is_submittable)
			and (
				_can_access_assigned_feedback(name, "submit")
				if doctype == "Employee Performance Feedback" and not _sees_all_employees()
				else frappe.has_permission(doctype, ptype="submit", doc=doc)
			),
			"cancel": bool(meta.is_submittable) and frappe.has_permission(doctype, ptype="cancel", doc=doc),
			"delete": frappe.has_permission(doctype, ptype="delete", doc=doc),
		},
		"sections": _record_sections(
			meta,
			doc,
			readable_fields=readable_fields,
			writable_fields=set() if approval_scope_read else self_appraisal_fields,
		),
		"child_tables": (
			[] if private_campaign else _record_child_table_descriptors(doctype, meta, doc)
		),
	}


@frappe.whitelist()
def get_appraisal_workflow_actions(name: str) -> dict:
	"""Return workflow actions for a readable Appraisal, respecting its conditions."""
	_assert_record_access("Appraisal", name, "read")
	doc = frappe.get_doc("Appraisal", name)
	workflow = get_workflow("Appraisal", doc)
	transitions = get_transitions(doc, workflow) if workflow else []
	transitions = [
		transition
		for transition in transitions
		if has_approval_access(frappe.session.user, doc, transition)
	]
	return {
		"has_workflow": bool(workflow),
		"transitions": transitions,
	}


# ---------------------------------------------------------------------------
# Record page key figures
#
# Only for figures that need AGGREGATION — anything readable straight off the
# document is pulled from get_record's own sections by the client. Each callable
# is written against exactly one doctype and takes no client input beyond the
# record name, and every query inside goes through permission-checked
# frappe.get_list so a figure can never widen what the caller may see.
# ---------------------------------------------------------------------------


def _leave_application_figures(name: str) -> dict:
	row = frappe.db.get_value(
		"Leave Application", name, ["employee", "leave_type", "from_date", "to_date"], as_dict=True
	)
	if not row:
		return {}
	year = getdate(row.from_date).year
	taken = frappe.get_list(
		"Leave Application",
		filters={
			"employee": row.employee,
			"leave_type": row.leave_type,
			"status": "Approved",
			"docstatus": 1,
			"from_date": ["between", [f"{year}-01-01", f"{year}-12-31"]],
		},
		fields=["total_leave_days"],
		limit_page_length=0,
	)
	overlapping = frappe.get_list(
		"Leave Application",
		filters={
			"name": ["!=", name],
			"status": "Approved",
			"docstatus": 1,
			"from_date": ["<=", row.to_date],
			"to_date": [">=", row.from_date],
		},
		fields=["name"],
		limit_page_length=0,
	)
	return {
		"taken_this_year": flt(sum(flt(r.total_leave_days) for r in taken), 1),
		"others_away": len(overlapping),
	}


def _expense_claim_figures(name: str) -> dict:
	row = frappe.db.get_value("Expense Claim", name, ["employee", "posting_date"], as_dict=True)
	if not row:
		return {}
	year = getdate(row.posting_date).year
	claims = frappe.get_list(
		"Expense Claim",
		filters={
			"employee": row.employee,
			"docstatus": 1,
			"posting_date": ["between", [f"{year}-01-01", f"{year}-12-31"]],
		},
		fields=["total_claimed_amount", "total_amount_reimbursed"],
		limit_page_length=0,
	)
	return {
		"claimed_this_year": flt(sum(flt(r.total_claimed_amount) for r in claims), 2),
		"reimbursed_this_year": flt(sum(flt(r.total_amount_reimbursed) for r in claims), 2),
		"claims_this_year": len(claims),
	}


def _job_opening_figures(name: str) -> dict:
	posted_on = frappe.db.get_value("Job Opening", name, "posted_on")
	applicants = frappe.get_list(
		"Job Applicant", filters={"job_title": name}, fields=["name", "status"], limit_page_length=0
	)
	interviews = frappe.get_list(
		"Interview", filters={"job_opening": name}, fields=["name"], limit_page_length=0
	)
	return {
		"applicants": len(applicants),
		"shortlisted": sum(1 for a in applicants if a.status == "Shortlisted"),
		"interviews": len(interviews),
		"days_open": (getdate(today()) - getdate(posted_on)).days if posted_on else None,
	}


def _job_applicant_figures(name: str) -> dict:
	creation = frappe.db.get_value("Job Applicant", name, "creation")
	interviews = frappe.get_list(
		"Interview",
		filters={"job_applicant": name},
		fields=["name", "average_rating"],
		limit_page_length=0,
	)
	offers = frappe.get_list(
		"Job Offer", filters={"job_applicant": name}, fields=["name"], limit_page_length=0
	)
	rated = [flt(i.average_rating) for i in interviews if i.average_rating]
	return {
		"interviews": len(interviews),
		"offers": len(offers),
		"average_rating": flt(sum(rated) / len(rated), 2) if rated else None,
		"days_in_pipeline": (getdate(today()) - getdate(creation)).days if creation else None,
	}


def _job_profile_figures(name: str) -> dict:
	"""How real a job profile is: who holds it, and whether it is covered."""
	# Employee.job_profile is an HRMS custom field; on a site whose patches have not
	# run it does not exist and filtering on it would error.
	employees = (
		frappe.get_list(
			"Employee",
			filters={"job_profile": name, "status": "Active"},
			fields=["name"],
			limit_page_length=0,
		)
		if frappe.get_meta("Employee").has_field("job_profile")
		else []
	)
	plans = frappe.get_list(
		"Succession Plan",
		filters={"job_profile": name},
		fields=["name", "status"],
		limit_page_length=0,
	)
	return {
		"employees": len(employees),
		"succession_plans": len(plans),
		"active_plans": sum(1 for p in plans if p.status == "Active"),
	}


def _feedback_campaign_figures(name: str) -> dict:
	"""Reviewer progress. Read off the doc: reviewers are a child table."""
	doc = frappe.get_doc("Feedback Campaign", name)
	reviewers = doc.reviewers or []
	submitted = sum(1 for r in reviewers if r.status == "Submitted")
	return {
		"reviewers": len(reviewers),
		"submitted": submitted,
		"pending": len(reviewers) - submitted,
	}


def _appraisal_figures(name: str) -> dict:
	feedback = frappe.get_list(
		"Employee Performance Feedback",
		filters={"appraisal": name, "docstatus": 1},
		fields=["name"],
		limit_page_length=0,
	)
	row = frappe.db.get_value("Appraisal", name, ["employee", "appraisal_cycle"], as_dict=True)
	goals = (
		frappe.get_list(
			"Goal",
			filters={"employee": row.employee, "appraisal_cycle": row.appraisal_cycle},
			fields=["name", "status"],
			limit_page_length=0,
		)
		if row
		else []
	)
	return {
		"feedback_received": len(feedback),
		"goals": len(goals),
		"goals_completed": sum(1 for g in goals if g.status == "Completed"),
	}


_RECORD_FIGURES = {
	"Leave Application": _leave_application_figures,
	"Expense Claim": _expense_claim_figures,
	"Job Opening": _job_opening_figures,
	"Job Applicant": _job_applicant_figures,
	"Job Profile": _job_profile_figures,
	"Feedback Campaign": _feedback_campaign_figures,
	"Appraisal": _appraisal_figures,
}


@frappe.whitelist()
def get_record_figures(doctype: str, name: str) -> dict:
	"""Aggregated key figures for a record page. ``{}`` for uncurated doctypes."""
	_assert_record_access(doctype, name, "read")
	provider = _RECORD_FIGURES.get(doctype)
	return provider(name) if provider else {}


def _child_table_descriptors(meta, doc=None) -> list[dict]:
	"""Editable child-table (grid) specs for the form dialog.

	One entry per non-hidden Table field: its column descriptors (the child
	doctype's editable scalar fields) and, for edit, the current rows. Lets the
	generic dialog handle config/transactions that require child rows (Leave
	Policy details, Appraisal Template goals, …).
	"""
	# Table fields are NOT returned by get_permitted_fieldnames, so a child table's
	# writability is judged by its own read_only/permlevel (the caller's doctype-level
	# write permission is already checked by the endpoint).
	tables = []
	for df in meta.fields:
		if df.fieldtype != "Table" or df.hidden or not df.options:
			continue
		child_meta = frappe.get_meta(df.options)
		columns = [
			_field_descriptor(cdf, None, True)
			for cdf in child_meta.fields
			if cdf.fieldtype in _EDITABLE_FIELD_TYPES and not cdf.hidden
		]
		colnames = [c["fieldname"] for c in columns]
		rows = []
		if doc:
			for child in doc.get(df.fieldname) or []:
				rows.append({"name": child.name, **{fn: child.get(fn) for fn in colnames}})
		table_defaults = {}
		if meta.name == "Expense Claim Type" and df.fieldname == "accounts":
			company = frappe.defaults.get_user_default("Company")
			if company and frappe.has_permission("Company", ptype="read", doc=company):
				table_defaults["company"] = company
				default_account = frappe.db.get_value("Company", company, "default_expense_account")
				if default_account:
					table_defaults["default_account"] = default_account

		tables.append(
			{
				"fieldname": df.fieldname,
				"label": frappe._(df.label) if df.label else df.fieldname,
				"child_doctype": df.options,
				"reqd": cint(df.reqd),
				"read_only": bool(cint(df.read_only) or df.permlevel),
				"columns": columns,
				"rows": rows,
				"defaults": table_defaults,
			}
		)
	return tables


def _record_child_table_descriptors(doctype: str, meta, doc, tables=None) -> list[dict]:
	"""Keep project, task and time fields visible in Timesheet record rows."""
	tables = tables if tables is not None else _child_table_descriptors(meta, doc)
	if doctype != "Timesheet":
		return tables
	preferred = ("activity_type", "from_time", "to_time", "hours", "project", "task", "description")
	for table in tables:
		if table["child_doctype"] != "Timesheet Detail":
			continue
		columns = {column["fieldname"]: column for column in table["columns"]}
		selected = [columns[fieldname] for fieldname in preferred if fieldname in columns]
		table["columns"] = selected
		table["rows"] = [
			{column["fieldname"]: row.get(column["fieldname"]) for column in selected} for row in table["rows"]
		]
	return tables


@frappe.whitelist()
def get_expense_claim_type_account_settings() -> dict[str, list[dict]]:
	"""Return each readable expense type's accounting and tax setup by company."""
	_assert_area_doctype("Expense Claim Type", _AREA_FORM_DOCTYPES, "read")

	expense_types = frappe.get_list("Expense Claim Type", pluck="name")
	if not expense_types:
		return {}

	accounts = frappe.get_all(
		"Expense Claim Account",
		filters={
			"parenttype": "Expense Claim Type",
			"parentfield": "accounts",
			"parent": ["in", expense_types],
		},
		fields=["parent", "company", "default_account", "tax_template"],
		order_by="parent asc, company asc",
	)

	result = {expense_type: [] for expense_type in expense_types}
	for account in accounts:
		result[account.parent].append(
			{
				"company": account.company,
				"default_account": account.default_account,
				"tax_template": account.tax_template,
			}
		)
	return result


@frappe.whitelist()
def search_expense_claim_tax_templates(
	doctype: str, txt: str = "", filters: dict | str | None = None
) -> list[dict]:
	"""Search purchase-tax templates for a company from the HR expense-type editor.

	HR roles can write Expense Claim Type but do not have direct read permission on
	Purchase Taxes and Charges Template. Keep this narrow lookup behind the parent
	doctype's write permission and only return templates for the selected company.
	"""
	if doctype != "Purchase Taxes and Charges Template":
		raise frappe.PermissionError
	_assert_area_doctype("Expense Claim Type", _AREA_FORM_DOCTYPES, "write")
	if isinstance(filters, str):
		filters = frappe.parse_json(filters)
	company = filters.get("company") if isinstance(filters, dict) else None
	if not company or not frappe.has_permission("Company", ptype="read", doc=company):
		return []

	pattern = f"%{txt.strip()}%" if txt and txt.strip() else None
	query = {
		"filters": {"company": company, "disabled": 0},
		"fields": ["name", "title"],
		"order_by": "title asc",
		"limit": 50,
	}
	if pattern:
		query["or_filters"] = [
			["name", "like", pattern],
			["title", "like", pattern],
		]

	return [
		{"value": template.name, "description": template.title}
		for template in frappe.get_all("Purchase Taxes and Charges Template", **query)
	]


@frappe.whitelist()
def get_doctype_form_fields(doctype: str, name: str | None = None) -> dict:
	"""Field schema (and, for ``name``, current values) for an area create/edit dialog.

	Restricted to the HR/Recruitment ``_AREA_FORM_DOCTYPES`` allow-list and the
	caller's read permission. Used by the generic ResourceFormDialog for the long
	tail of simple masters; rich transactions use bespoke dialogs instead.
	"""
	# For edit (name given) the permission is checked against that record, so a
	# User-Permission-restricted caller cannot read another record's values.
	_assert_area_doctype(doctype, _AREA_FORM_DOCTYPES, "read", doc=name)
	meta = frappe.get_meta(doctype)
	doc = frappe.get_doc(doctype, name) if name else None
	private_campaign = bool(
		doc and doctype == "Feedback Campaign" and is_launched_anonymous_campaign(doc.name)
	)
	return {
		"doctype": doctype,
		"name": name,
		"title_field": meta.title_field or "name",
		"is_submittable": bool(meta.is_submittable),
		"docstatus": doc.docstatus if doc else 0,
		"fields": _form_field_descriptors(meta, doc),
		"child_tables": [] if private_campaign else _child_table_descriptors(meta, doc),
		"attach_field": _attach_field_descriptor(meta, doc),
	}


# What a list tab may filter and sort on. Wider than _EDITABLE_FIELD_TYPES on
# purpose — a computed Percent or a Read Only field is perfectly good to filter by
# even though no dialog will ever let you type into it. Only layout breaks, child
# tables and blobs (which have no meaningful comparison) are out.
_UNFILTERABLE_FIELD_TYPES = frozenset(
	{
		"Section Break",
		"Column Break",
		"Tab Break",
		"Table",
		"Table MultiSelect",
		"HTML",
		"Image",
		"Button",
		"Fold",
		"Heading",
		"Signature",
		"Geolocation",
		"Attach",
		"Attach Image",
		"Password",
		"Barcode",
	}
)

# Free-text search LIKEs every field it is given, so the set has to stay short:
# each extra column is another OR against an unindexed string on every keystroke.
_MAX_SEARCH_FIELDS = 6

# Standard columns every doctype carries. Offered last — useful ("created this
# month", "owned by me") but never what someone reaches for first.
_STANDARD_FILTER_FIELDS = (
	("name", "ID", "Data", None),
	("owner", "Created By", "Link", "User"),
	("creation", "Created On", "Datetime", None),
	("modified", "Last Modified On", "Datetime", None),
)


def _search_fieldnames(meta, readable: set) -> list[str]:
	"""The columns free-text search LIKEs across, best first.

	`name` and the title field are what people actually type; the doctype's own
	search_fields are the schema's opinion of the rest. Anything left is filled in
	from short text columns already shown in list view, so the box finds what the
	table displays.
	"""
	ordered = ["name"]
	if meta.title_field and meta.title_field in readable:
		ordered.append(meta.title_field)
	for fieldname in (meta.search_fields or "").split(","):
		fieldname = fieldname.strip()
		if fieldname and fieldname in readable:
			ordered.append(fieldname)
	for df in meta.fields:
		if len(ordered) >= _MAX_SEARCH_FIELDS:
			break
		if df.fieldtype not in ("Data", "Small Text", "Link", "Select"):
			continue
		if df.hidden or not df.in_list_view or df.fieldname not in readable:
			continue
		ordered.append(df.fieldname)
	# dict.fromkeys de-duplicates while keeping the priority order above.
	return list(dict.fromkeys(ordered))[:_MAX_SEARCH_FIELDS]


@frappe.whitelist()
def get_list_view_fields(doctype: str) -> dict:
	"""What a /dokosrh list tab may filter, sort and search on.

	Separate from get_doctype_form_fields because the two answer different
	questions: that one describes what may be WRITTEN, this one what may be
	QUERIED, and the second set is the wider of the two.

	Restricted to the same area allow-list, and to the caller's readable
	fieldnames — so a permlevel-restricted field can never be used to probe values
	the caller is not allowed to see.
	"""
	_assert_area_doctype(doctype, _AREA_FORM_DOCTYPES, "read")
	meta = frappe.get_meta(doctype)
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))

	fields = [
		{
			"fieldname": df.fieldname,
			"label": frappe._(df.label) if df.label else df.fieldname,
			"fieldtype": df.fieldtype,
			"options": df.options,
		}
		for df in meta.fields
		if df.fieldtype not in _UNFILTERABLE_FIELD_TYPES and not df.hidden and df.fieldname in readable
	]
	fields += [
		{"fieldname": fieldname, "label": frappe._(label), "fieldtype": fieldtype, "options": options}
		for fieldname, label, fieldtype, options in _STANDARD_FILTER_FIELDS
	]

	return {
		"doctype": doctype,
		"title_field": meta.title_field or "name",
		"fields": fields,
		"search_fields": _search_fieldnames(meta, readable),
	}


@frappe.whitelist()
def save_area_doc(
	doctype: str,
	name: str | None = None,
	values: dict | str | None = None,
	children: dict | str | None = None,
	modified: str | None = None,
) -> dict:
	"""Create or update an allow-listed area document, including its child tables.

	Loads the existing record on edit (so fields the dialog doesn't expose are
	preserved — a partial ``frappe.client.save`` would blank them) and clamps every
	scalar/child value to the caller's writable, editable-type fields. Permission is
	checked (write, against the record on edit); the normal insert/save then enforces
	Frappe's rules — no ignore_permissions.

	``modified`` is an optional optimistic-concurrency token. The record page edits
	one section at a time and sends only that section's changed fields, so two people
	editing two different sections would otherwise clobber each other silently. The
	create/edit dialog sends the whole form and omits the token, which stays valid.
	"""
	if name:
		_assert_record_access(doctype, name, "write")
	else:
		_assert_area_doctype(doctype, _AREA_FORM_DOCTYPES, "create")
	values = frappe.parse_json(values) if values else {}
	children = frappe.parse_json(children) if children else {}

	meta = frappe.get_meta(doctype)
	writable = set(meta.get_permitted_fieldnames(permission_type="write" if name else "create"))
	doc = frappe.get_doc(doctype, name) if name else frappe.new_doc(doctype)

	if name and modified and str(doc.modified) != str(modified):
		frappe.throw(
			frappe._("This record was changed by someone else. Reload the page and try again."),
			frappe.TimestampMismatchError,
		)

	for fieldname, value in values.items():
		# Approval decisions must use approve_request/reject_request so the
		# approval field and document lifecycle (docstatus) change atomically.
		if doctype == "Expense Claim" and fieldname == "approval_status":
			continue
		df = meta.get_field(fieldname)
		is_appraisal_reflection = doctype == "Appraisal" and fieldname == "reflections"
		if (
			df
			and fieldname in writable
			and not (
				doctype == "Shift Assignment"
				and doc.docstatus == 1
				and not df.allow_on_submit
			)
			and (df.fieldtype in _EDITABLE_FIELD_TYPES or df.fieldtype == "Attach" or is_appraisal_reflection)
		):
			doc.set(fieldname, value)

	for table_fieldname, rows in children.items():
		df = meta.get_field(table_fieldname)
		# Tables aren't in `writable`; gate on the table field's own read_only/permlevel.
		if not df or df.fieldtype != "Table" or cint(df.read_only) or df.permlevel:
			continue
		child_meta = frappe.get_meta(df.options)
		cleaned = []
		for row in rows or []:
			crow = {
				cfn: cval
				for cfn, cval in row.items()
				if child_meta.get_field(cfn) and child_meta.get_field(cfn).fieldtype in _EDITABLE_FIELD_TYPES
			}
			if crow:
				cleaned.append(crow)
		if doctype == "Expense Claim Type" and table_fieldname == "accounts":
			for row in cleaned:
				tax_template = row.get("tax_template")
				if not tax_template:
					continue
				template_company = frappe.db.get_value(
					"Purchase Taxes and Charges Template", tax_template, "company"
				)
				if template_company != row.get("company"):
					frappe.throw(
						frappe._("The tax template must belong to the same company as the expense account."),
						frappe.ValidationError,
					)
		doc.set(table_fieldname, cleaned)

	if name:
		doc.save()
	else:
		doc.insert()
	# The refreshed token lets the record page keep editing without a full refetch.
	return {"name": doc.name, "modified": str(doc.modified)}


@frappe.whitelist()
def get_record_comments(doctype: str, name: str) -> list[dict]:
	"""Comment timeline for a record page, oldest first.

	Leaner than ``frappe.desk.form.load.get_docinfo`` (which also bundles
	attachments, versions and assignments); posting reuses Frappe's own
	``frappe.desk.form.utils.add_comment`` instead of a dokosrh-local endpoint.
	"""
	_assert_record_access(doctype, name, "read")
	if _record_has_launched_anonymous_feedback(doctype, name):
		return []
	return frappe.get_all(
		"Comment",
		filters={"reference_doctype": doctype, "reference_name": name, "comment_type": "Comment"},
		fields=["name", "creation", "content", "owner", "comment_by"],
		order_by="creation asc",
	)


@frappe.whitelist()
def get_record_versions(doctype: str, name: str) -> list[dict]:
	"""Field-change summaries for an authorized record, without Version read access."""
	_assert_record_access(doctype, name, "read")
	if _record_has_launched_anonymous_feedback(doctype, name):
		return []
	meta = frappe.get_meta(doctype)
	child_metas = {}

	def field_label(fieldname: str, target_meta=None) -> str:
		if fieldname == "docstatus":
			return frappe._("Document Status")
		target_meta = target_meta or meta
		field = target_meta.get_field(fieldname)
		if field and field.label:
			return frappe._(field.label)
		return frappe._(fieldname.replace("_", " ").capitalize())

	record = frappe.db.get_value(doctype, name, ["creation", "owner"], as_dict=True)
	versions = frappe.get_all(
		"Version",
		filters={"ref_doctype": doctype, "docname": name},
		fields=["name", "creation", "owner", "data"],
		order_by="creation desc",
		limit_page_length=20,
	)
	result = [
		{
			"name": f"created-{doctype}-{name}",
			"creation": record.creation,
			"owner": record.owner,
			"action": "created",
		}
	]
	for version in versions:
		try:
			data = frappe.parse_json(version.data) if version.data else {}
		except (TypeError, ValueError):
			data = {}
		fields = []
		changed = data.get("changed")
		if isinstance(changed, dict):
			fields.extend(field_label(fieldname) for fieldname in changed)
		elif isinstance(changed, list):
			fields.extend(
				field_label(row[0]) for row in changed if isinstance(row, (list, tuple)) and row
			)
		for operation, label in (("added", "added"), ("removed", "removed")):
			rows = data.get(operation)
			if isinstance(rows, list):
				fields.extend(
					f"{field_label(row[0])} ({frappe._(label)})"
					for row in rows
					if isinstance(row, (list, tuple)) and row
				)
		for row_change in data.get("row_changed") or []:
			if not isinstance(row_change, (list, tuple)) or len(row_change) < 4:
				continue
			table_field = meta.get_field(row_change[0])
			child_meta = None
			if table_field and table_field.options:
				child_meta = child_metas.setdefault(
					table_field.options, frappe.get_meta(table_field.options)
				)
			fields.extend(
				f"{field_label(row_change[0])}: {field_label(change[0], child_meta)}"
				for change in row_change[3]
				if isinstance(change, (list, tuple)) and change
			)
		if fields:
			result.append(
				{
					"name": version.name,
					"creation": version.creation,
					"owner": version.owner,
					"fields": ", ".join(dict.fromkeys(fields)),
				}
			)
	return result


def _record_has_launched_anonymous_feedback(doctype: str, name: str) -> bool:
	"""Whether this campaign or feedback response belongs to a launched anonymous round."""
	if doctype == "Feedback Campaign":
		return is_launched_anonymous_campaign(name)
	if doctype == "Employee Performance Feedback":
		return is_anonymous_feedback(frappe.get_doc(doctype, name))
	return False


@frappe.whitelist()
def get_single_settings(doctype: str) -> dict:
	"""Field schema + current values for an allow-listed Single settings doctype."""
	_assert_area_doctype(doctype, _AREA_SINGLE_DOCTYPES, "read")
	meta = frappe.get_meta(doctype)
	doc = frappe.get_single(doctype)
	return {"doctype": doctype, "fields": _form_field_descriptors(meta, doc)}


@frappe.whitelist()
def save_single_settings(doctype: str, values: dict | str | None = None) -> dict:
	"""Persist edits to an allow-listed Single settings doctype.

	Clamps the payload to the caller's writable, editable-type fields; anything
	else is ignored. Requires write permission on the Single.
	"""
	_assert_area_doctype(doctype, _AREA_SINGLE_DOCTYPES, "write")
	values = frappe.parse_json(values) if values else {}

	meta = frappe.get_meta(doctype)
	writable = set(meta.get_permitted_fieldnames(permission_type="write"))
	doc = frappe.get_single(doctype)
	changed = False
	for fieldname, value in values.items():
		df = meta.get_field(fieldname)
		if df and fieldname in writable and df.fieldtype in _EDITABLE_FIELD_TYPES:
			doc.set(fieldname, value)
			changed = True
	if changed:
		doc.save()
	return {"ok": True}


# ---------------------------------------------------------------------------
# Recruitment area summary widgets
# ---------------------------------------------------------------------------


@frappe.whitelist()
@frappe.read_only()
def get_recruitment_summary() -> dict:
	"""Number-card figures for the Recruitment area header.

	Returns recruitment KPIs used by the SPA SummaryWidget cards.
	"""
	_assert_hr_area()

	month_start = getdate(today()).replace(day=1)
	next_week = add_days(today(), 7)

	open_openings = frappe.db.count("Job Opening", {"status": "Open"})

	applicants_this_month = frappe.db.count("Job Applicant", {"creation": [">=", month_start]})

	interviews_next_7_days = frappe.db.sql(
		"""
    SELECT COUNT(DISTINCT job_applicant)
    FROM `tabInterview`
    WHERE scheduled_on BETWEEN %s AND %s
    """,
		(today(), next_week),
	)[0][0]

	offers_awaiting_response = frappe.db.count("Job Offer", {"status": "Awaiting Response"})

	return {
		"open_openings": open_openings,
		"applicants_this_month": applicants_this_month,
		"interviews_next_7_days": interviews_next_7_days,
		"offers_awaiting_response": offers_awaiting_response,
	}


@frappe.whitelist()
def get_leaves_summary() -> dict:
	"""Number-card figures for the Leaves area header."""
	_assert_hr_area()
	t = getdate(today())
	month_start = t.replace(day=1)

	on_leave_today = frappe.db.count(
		"Leave Application",
		{"status": "Approved", "from_date": ["<=", t], "to_date": [">=", t], "docstatus": 1},
	)
	pending_applications = frappe.db.count("Leave Application", {"status": "Open", "docstatus": 0})
	allocations_this_month = frappe.db.count("Leave Allocation", {"creation": [">=", month_start]})
	encashments_this_month = frappe.db.count("Leave Encashment", {"creation": [">=", month_start]})

	return {
		"on_leave_today": on_leave_today,
		"pending_applications": pending_applications,
		"allocations_this_month": allocations_this_month,
		"encashments_this_month": encashments_this_month,
	}


@frappe.whitelist()
def get_attendance_summary() -> dict:
	"""Number-card figures for the Shift & Attendance area header."""
	_assert_hr_area()
	t = getdate(today())
	present_today = frappe.db.count("Attendance", {"attendance_date": t, "status": "Present", "docstatus": 1})
	absent_today = frappe.db.count("Attendance", {"attendance_date": t, "status": "Absent", "docstatus": 1})
	pending_requests = frappe.db.count("Attendance Request", {"docstatus": 0})
	checkins_today = frappe.db.count("Employee Checkin", {"time": [">=", t]})

	return {
		"present_today": present_today,
		"absent_today": absent_today,
		"pending_requests": pending_requests,
		"checkins_today": checkins_today,
	}


@frappe.whitelist()
def get_people_summary() -> dict:
	"""Number-card figures for the People (HR Setup) area header."""
	_assert_hr_area()
	t = getdate(today())
	year_start = t.replace(month=1, day=1)

	total_employees = frappe.db.count("Employee", {"status": "Active"})
	departments = frappe.db.count("Department")
	designations = frappe.db.count("Designation")
	new_this_year = frappe.db.count("Employee", {"date_of_joining": [">=", year_start]})

	return {
		"total_employees": total_employees,
		"departments": departments,
		"designations": designations,
		"new_this_year": new_this_year,
	}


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


@frappe.whitelist()
def get_expense_claims_admin(
	filters: list | dict | str | None = None,
	or_filters: list | dict | str | None = None,
	order_by: str | None = None,
	limit_start: int | str = 0,
	limit_page_length: int | str = 100,
) -> list[dict]:
	"""List all expense claims for the HR area, independent of row-level user permissions.

	The endpoint is restricted to HR roles and uses the same server-side filters and
	ordering as frappe.client.get_list. The generic list endpoint can silently scope
	claims to a user's company or employee permissions, while HR is expected to see
	them globally.
	"""
	_assert_hr_area()

	if isinstance(filters, str):
		filters = frappe.parse_json(filters)
	if isinstance(or_filters, str):
		or_filters = frappe.parse_json(or_filters)
	filters = filters or []
	or_filters = or_filters or []

	meta = frappe.get_meta("Expense Claim")
	valid_fields = {field.fieldname for field in meta.fields}
	valid_fields.update({"name", "owner", "creation", "modified", "docstatus", "idx"})

	def validate_filter_fields(filter_set: list | dict) -> None:
		if isinstance(filter_set, dict):
			fields = filter_set.keys()
		elif isinstance(filter_set, list):
			fields = [row[0] for row in filter_set if isinstance(row, (list, tuple)) and row]
		else:
			frappe.throw(frappe._("Invalid expense claim filters."), frappe.ValidationError)

		if any(field not in valid_fields for field in fields):
			frappe.throw(frappe._("Invalid expense claim filter field."), frappe.ValidationError)

	validate_filter_fields(filters)
	validate_filter_fields(or_filters)

	order_fields = {"employee_name", "posting_date", "total_claimed_amount", "status", "approval_status"}
	order_parts = (order_by or "posting_date desc").strip().split()
	order_field = order_parts[0].strip("`").split(".")[-1]
	order_direction = order_parts[1].lower() if len(order_parts) > 1 else "asc"
	if order_field not in order_fields or order_direction not in {"asc", "desc"}:
		order_field, order_direction = "posting_date", "desc"

	return frappe.get_all(
		"Expense Claim",
		fields=[
			"name",
			"employee",
			"employee_name",
			"posting_date",
			"total_claimed_amount",
			"currency",
			"status",
			"approval_status",
			"expense_approver",
			"docstatus",
		],
		filters=filters,
		or_filters=or_filters,
		order_by=f"`tabExpense Claim`.`{order_field}` {order_direction}",
		limit_start=max(0, cint(limit_start)),
		limit_page_length=min(500, max(1, cint(limit_page_length) or 100)),
	)


@frappe.whitelist()
def get_lifecycle_summary() -> dict:
	"""Number-card figures for the Lifecycle (Tenure) area header."""
	_assert_hr_area()
	t = getdate(today())
	year_start = t.replace(month=1, day=1)
	month_start = t.replace(day=1)

	new_hires_this_year = frappe.db.count("Employee", {"date_of_joining": [">=", year_start]})
	separations_this_year = frappe.db.count("Employee Separation", {"creation": [">=", year_start]})
	grievances_open = frappe.db.count("Employee Grievance", {"status": "Open"})
	trainings_this_month = frappe.db.count("Training Event", {"creation": [">=", month_start]})

	return {
		"new_hires_this_year": new_hires_this_year,
		"separations_this_year": separations_this_year,
		"grievances_open": grievances_open,
		"trainings_this_month": trainings_this_month,
	}


@frappe.whitelist()
def get_performance_summary() -> dict:
	"""Number-card figures for the Performance area header."""
	_assert_hr_area()
	t = getdate(today())
	month_start = t.replace(day=1)

	active_appraisals = _permission_count("Appraisal", {"docstatus": 0})
	goals_in_progress = _permission_count("Goal", {"status": "In Progress"})
	feedback_this_month = _permission_count("Employee Performance Feedback", {"creation": [">=", month_start]})
	appraisal_cycles = _permission_count("Appraisal Cycle")
	campaigns_in_progress = _permission_count("Feedback Campaign", {"status": "In Progress"})

	from hrms.hr.report.professional_reviews_due.professional_reviews_due import execute as reviews_due

	_columns, overdue_rows, *_rest = reviews_due(frappe._dict(overdue_only=1))

	return {
		"active_appraisals": active_appraisals,
		"goals_in_progress": goals_in_progress,
		"feedback_this_month": feedback_this_month,
		"appraisal_cycles": appraisal_cycles,
		"campaigns_in_progress": campaigns_in_progress,
		"professional_reviews_overdue": len(overdue_rows),
	}


def _permission_count(doctype: str, filters: dict | None = None) -> int:
	"""Count rows through get_list so DocType and User Permission filters apply."""
	rows = frappe.get_list(doctype, filters=filters or {}, fields=[{"COUNT": "*", "as": "count"}], limit=1)
	return cint(rows[0].count) if rows else 0


def _permission_names(doctype: str, filters: dict) -> list[str]:
	"""Read every matching name in pages while preserving Frappe row permissions."""
	names = []
	offset = 0
	while True:
		page = frappe.get_list(doctype, filters=filters, pluck="name", limit=1000, offset=offset)
		names.extend(page)
		if len(page) < 1000:
			return names
		offset += len(page)


@frappe.whitelist()
def get_performance_dashboard() -> dict:
	"""Actionable overview for the HR Performance landing page."""
	_assert_hr_area()
	today_date = getdate(today())

	from hrms.hr.report.professional_reviews_due.professional_reviews_due import execute as reviews_due

	_columns, review_rows, *_rest = reviews_due(frappe._dict(as_of=today_date, overdue_only=0))
	# The report returns plain dicts with a translated status: compare dates, not labels.
	due_soon_limit = add_days(today_date, 90)
	due_reviews = [row for row in review_rows if getdate(row["due_date"]) < due_soon_limit]
	overdue_reviews = [row for row in due_reviews if row["days_overdue"] > 0]

	campaigns = frappe.get_list(
		"Feedback Campaign",
		filters={"status": "In Progress"},
		fields=["name", "employee_name", "appraisal_cycle", "due_date", "status"],
		order_by="due_date asc, modified desc",
		limit_page_length=8,
	)
	if campaigns:
		progress = frappe.get_all(
			"Feedback Reviewer",
			filters={"parent": ["in", [campaign.name for campaign in campaigns]], "parenttype": "Feedback Campaign"},
			fields=["parent", "status"],
		)
		progress_by_campaign = {}
		for reviewer in progress:
			counts = progress_by_campaign.setdefault(reviewer.parent, {"expected": 0, "received": 0})
			counts["expected"] += 1
			counts["received"] += reviewer.status == "Submitted"
		for campaign in campaigns:
			campaign.update(progress_by_campaign.get(campaign.name, {"expected": 0, "received": 0}))

	goals = frappe.get_list(
		"Goal",
		filters={"status": ["in", ["Pending", "In Progress"]]},
		fields=["name", "goal_name", "employee_name", "progress", "end_date", "status"],
		order_by="end_date asc, modified desc",
		limit_page_length=8,
	)
	open_appraisals = frappe.get_list(
		"Appraisal",
		filters={"docstatus": 0},
		fields=["name", "employee_name", "appraisal_cycle", "appraisal_type", "modified"],
		order_by="modified desc",
		limit_page_length=8,
	)

	pending_feedback = len(
		frappe.get_list(
			"Employee Performance Feedback",
			filters={"docstatus": 0},
			fields=["name"],
			limit_page_length=0,
		)
	)

	return {
		"stats": {
			"open_appraisals": _permission_count("Appraisal", {"docstatus": 0}),
			"goals_in_progress": _permission_count("Goal", {"status": ["in", ["Pending", "In Progress"]]}),
			"pending_feedback": pending_feedback,
			"active_campaigns": _permission_count("Feedback Campaign", {"status": "In Progress"}),
			"professional_reviews_overdue": len(overdue_reviews),
			"professional_reviews_due": len(due_reviews),
		},
		"open_appraisals": open_appraisals,
		"goals": goals,
		"campaigns": campaigns,
		"professional_reviews": due_reviews[:8],
	}


@frappe.whitelist()
def get_my_performance_tasks() -> dict:
	"""Return only this employee's open self-appraisals and assigned feedback."""
	employee = _require_employee()
	appraisals = [
		task
		for task in frappe.get_list(
			"Appraisal",
			filters={"docstatus": 0},
			fields=[
				"name",
				"employee",
				"appraisal_cycle",
				"appraisal_type",
				"end_date",
				"modified",
				"self_score",
			],
			order_by="end_date asc, modified desc",
			limit_page_length=999999,
		)
		if task.employee == employee and not task.self_score
	]
	if not frappe.has_permission("Employee Performance Feedback", ptype="read"):
		raise frappe.PermissionError
	feedback = frappe.get_list(
		"Employee Performance Feedback",
		filters={"reviewer": employee, "docstatus": 0},
		fields=["name", "employee_name", "appraisal_cycle", "feedback_campaign", "added_on"],
		order_by="added_on desc",
		limit_page_length=999999,
	)
	for task in feedback:
		task["due_date"] = (
			frappe.db.get_value("Feedback Campaign", task.feedback_campaign, "due_date")
			if task.feedback_campaign
			else None
		)
	for task in appraisals + feedback:
		task["status"] = "Pending"
	return {"self_appraisals": appraisals, "reviewer_feedback": feedback}


def _validated_rating_updates(ratings: list | str, rows, label: str) -> dict[str, float]:
	"""Validate rating-only updates against the existing criteria rows."""
	ratings = frappe.parse_json(ratings) if isinstance(ratings, str) else ratings
	if not isinstance(ratings, list) or any(
		not isinstance(row, dict)
		or set(row) != {"name", "rating"}
		or not isinstance(row.get("rating"), (int, float))
		or not math.isfinite(row["rating"])
		or not 0 <= row["rating"] <= 1
		for row in ratings
	):
		frappe.throw(frappe._("Invalid {0} ratings.").format(label), frappe.ValidationError)
	existing = {row.name: row for row in rows}
	if len(ratings) != len(existing) or {row["name"] for row in ratings} != set(existing):
		frappe.throw(frappe._("The {0} criteria cannot be changed.").format(label), frappe.PermissionError)
	return {row["name"]: row["rating"] for row in ratings}


@frappe.whitelist()
def save_self_appraisal(name: str, ratings: list | str, reflections: str | None = None) -> dict:
	"""Save only the current employee's self-ratings and reflections."""
	_assert_record_access("Appraisal", name, "write")
	doc = frappe.get_doc("Appraisal", name)
	if doc.employee != _require_employee() or doc.docstatus or doc.self_score:
		frappe.throw(frappe._("This self-appraisal is no longer available."), frappe.PermissionError)
	for row_name, rating in _validated_rating_updates(ratings, doc.self_ratings, "self-appraisal").items():
		next(row for row in doc.self_ratings if row.name == row_name).rating = rating
	doc.reflections = reflections
	doc.save()
	return {"name": doc.name, "modified": str(doc.modified)}


@frappe.whitelist()
def save_assigned_feedback(name: str, ratings: list | str, feedback: str | None = None) -> dict:
	"""Save only the response fields of an open feedback task assigned to the caller."""
	_assert_record_access("Employee Performance Feedback", name, "write")
	doc = frappe.get_doc("Employee Performance Feedback", name)
	if doc.reviewer != _require_employee() or doc.docstatus:
		frappe.throw(frappe._("This feedback task is no longer available."), frappe.PermissionError)
	for row_name, rating in _validated_rating_updates(ratings, doc.feedback_ratings, "feedback").items():
		next(row for row in doc.feedback_ratings if row.name == row_name).rating = rating
	doc.feedback = feedback
	doc.save(ignore_permissions=True)
	return {"name": doc.name, "modified": str(doc.modified)}


@frappe.whitelist()
def submit_assigned_feedback(name: str) -> dict:
	"""Submit a draft feedback record only for its assigned reviewer."""
	_assert_record_access("Employee Performance Feedback", name, "submit")
	doc = frappe.get_doc("Employee Performance Feedback", name)
	if doc.reviewer != _require_employee() or doc.docstatus:
		frappe.throw(frappe._("This feedback task is no longer available."), frappe.PermissionError)
	doc.flags.ignore_permissions = True
	doc.submit()
	return {"name": doc.name, "docstatus": doc.docstatus}


@frappe.whitelist()
def get_skills_summary() -> dict:
	"""Number-card figures for the Skills area header.

	``employees_with_gaps`` runs the same comparison as the Skill Gap Analysis report
	rather than a second implementation of it, so the card and the report can never
	disagree.
	"""
	_assert_hr_area()

	from hrms.hr.report.skill_gap_analysis.skill_gap_analysis import execute as skill_gap

	_columns, gaps, *_rest = skill_gap(frappe._dict(only_gaps=1))

	return {
		"skills": frappe.db.count("Skill"),
		"job_profiles": frappe.db.count("Job Profile", {"is_active": 1}),
		"employees_with_gaps": len({row["employee"] for row in gaps}),
		"essential_gaps": sum(1 for row in gaps if row["is_essential"]),
	}


@frappe.whitelist()
def get_my_documents() -> dict:
	"""Return the session user's document vault and missing mandatory documents."""

	employee = _session_employee()

	if not employee:
		return {
			"employee": None,
			"documents": [],
			"missing_employee": [],
			"missing_employer": [],
		}

	from hrms.hr.doctype.employee_vault_document.employee_vault_document import (
		get_missing_mandatory_documents,
		get_my_missing_mandatory_documents,
	)

	documents = frappe.get_list(
		"Employee Vault Document",
		filters={"employee": employee},
		fields=[
			"name",
			"document_type",
			"side",
			"file",
			"valid_from",
			"valid_until",
			"uploaded_by",
			"creation",
		],
		order_by="side asc, creation desc",
	)

	missing_employee = get_my_missing_mandatory_documents()

	# Employer-side missing docs are only relevant for HR; self-service doesn't need them.
	missing_employer = []

	return {
		"employee": employee,
		"documents": documents,
		"missing_employee": missing_employee,
		"missing_employer": missing_employer,
	}


@frappe.whitelist()
def get_hr_documents_overview() -> dict:
	"""Org-wide view of missing mandatory documents, grouped by document type.

	Reuses the same per-employee rule as get_my_documents (get_missing_mandatory_
	documents) rather than re-deriving mandatory/side logic here — just aggregated
	the other way round: by document type instead of by employee.
	"""
	_assert_hr_area()

	from hrms.hr.doctype.employee_vault_document.employee_vault_document import (
		get_missing_mandatory_documents,
	)

	employees = frappe.get_all(
		"Employee",
		filters={"status": "Active"},
		fields=["name", "employee_name", "department", "designation"],
	)

	by_type = {}
	for emp in employees:
		for row in get_missing_mandatory_documents(emp.name):
			key = (row.get("document_type"), row.get("side"))
			by_type.setdefault(key, []).append(emp)

	groups = [
		{
			"document_type": doc_type,
			"side": side,
			"employees": emps,
		}
		for (doc_type, side), emps in by_type.items()
	]
	# Employee-side gaps (the person owes the document) surface before
	# Employer-side ones (HR owes it) — that's the actionable-for-HR order.
	groups.sort(key=lambda g: (g["side"] != "Employee", g["document_type"]))

	return {
		"employees_total": len(employees),
		"groups": groups,
	}


@frappe.whitelist()
def get_hr_documents() -> dict:
	_assert_hr_area()

	documents = frappe.get_all(
		"Employee Vault Document",
		fields=[
			"name",
			"employee",
			"employee_name",
			"document_type",
			"side",
			"file",
			"valid_until",
			"is_confidential",
			"creation",
			"modified",
		],
		order_by="modified desc",
		limit_page_length=1000,
	)

	return {
		"documents": documents,
		"total": len(documents),
	}


@frappe.whitelist()
def get_employee_document_type(document_type: str) -> dict:
	"""Return the rules attached to an Employee Document Type."""

	if not document_type:
		return {}

	if not frappe.db.exists("Employee Document Type", document_type):
		return {}

	doc = frappe.get_doc("Employee Document Type", document_type)

	return {
		"name": doc.name,
		"side": doc.side,
		"is_required": doc.is_required,
		"has_expiry": doc.has_expiry,
		"retention_months": doc.retention_months,
		"description": doc.description,
	}


@frappe.whitelist()
def get_training_summary() -> dict:
	"""Summary figures for the Training area header."""

	_assert_hr_area()

	now = now_datetime()

	# ---------------------------------------------------------
	# Training requests
	# ---------------------------------------------------------

	open_requests = frappe.db.count(
		"Training Request",
		{"status": "Open"},
	)

	approved_requests = frappe.db.count(
		"Training Request",
		{"status": "Approved"},
	)

	# ---------------------------------------------------------
	# Training events this year
	# ---------------------------------------------------------

	current_year = now.year

	training_events_this_year = frappe.db.count(
		"Training Event",
		{
			"start_time": [
				"between",
				[
					f"{current_year}-01-01 00:00:00",
					f"{current_year}-12-31 23:59:59",
				],
			],
		},
	)

	# ---------------------------------------------------------
	# Upcoming training events
	# ---------------------------------------------------------

	upcoming_events = frappe.get_all(
		"Training Event",
		filters={
			"event_status": "Scheduled",
			"start_time": (">=", now),
		},
		fields=["name"],
	)

	upcoming_event_names = [event.name for event in upcoming_events]

	# ---------------------------------------------------------
	# Participants on upcoming events
	# ---------------------------------------------------------

	upcoming_participants = 0
	mandatory_participants = 0

	if upcoming_event_names:
		participants = frappe.get_all(
			"Training Event Employee",
			filters={
				"parent": ["in", upcoming_event_names],
				"parenttype": "Training Event",
			},
			fields=["is_mandatory"],
		)

		upcoming_participants = len(participants)

		mandatory_participants = sum(1 for participant in participants if participant.is_mandatory)

	# ---------------------------------------------------------
	# Result
	# ---------------------------------------------------------

	return {
		"open_requests": open_requests,
		"approved_requests": approved_requests,
		"upcoming_events": len(upcoming_events),
		"training_events_this_year": training_events_this_year,
		"upcoming_participants": upcoming_participants,
		"mandatory_participants": mandatory_participants,
	}


@frappe.whitelist()
def get_training_dashboard() -> dict:
	"""Dashboard data for the Training area."""

	_assert_hr_area()

	now = now_datetime()

	# =========================================================
	# PROCHAINES SESSIONS
	# =========================================================

	events = frappe.get_all(
		"Training Event",
		filters={
			"start_time": (">=", now),
			"event_status": "Scheduled",
		},
		fields=[
			"name",
			"event_name",
			"training_program",
			"event_status",
			"type",
			"level",
			"location",
			"delivery_mode",
			"start_time",
			"end_time",
			"cost",
			"has_certificate",
		],
		order_by="start_time asc",
		limit_page_length=6,
	)

	upcoming_events = []

	for event in events:
		participants = frappe.get_all(
			"Training Event Employee",
			filters={
				"parent": event.name,
				"parenttype": "Training Event",
			},
			fields=[
				"employee",
				"employee_name",
				"status",
				"attendance",
				"is_mandatory",
			],
			order_by="idx asc",
		)

		participant_count = len(participants)

		mandatory_participants = [
			participant for participant in participants if cint(participant.is_mandatory)
		]

		upcoming_events.append(
			{
				**event,
				"participants": participants,
				"participant_count": participant_count,
				"mandatory_count": len(mandatory_participants),
			}
		)

	# =========================================================
	# DEMANDES À TRAITER
	# =========================================================

	requests = frappe.get_all(
		"Training Request",
		filters={
			"status": ["in", ["Open", "Approved"]],
		},
		fields=[
			"name",
			"employee",
			"employee_name",
			"department",
			"request_date",
			"source",
			"training_program",
			"priority",
			"estimated_cost",
			"status",
			"training_need",
			"justification",
		],
		order_by="request_date desc, creation desc",
		limit_page_length=8,
	)

	pending_requests = []

	for request in requests:
		pending_requests.append(
			{
				**request,
				"action_required": request.status == "Open",
			}
		)

	# =========================================================
	# STATISTIQUES
	# =========================================================

	upcoming_count = frappe.db.count(
		"Training Event",
		{
			"start_time": (">=", now),
			"event_status": "Scheduled",
		},
	)

	open_requests = frappe.db.count(
		"Training Request",
		{
			"status": "Open",
		},
	)

	approved_requests = frappe.db.count(
		"Training Request",
		{
			"status": "Approved",
		},
	)

	completed_requests = frappe.db.count(
		"Training Request",
		{
			"status": "Completed",
		},
	)

	# =========================================================
	# FORMATIONS CETTE ANNÉE
	# =========================================================

	training_events_this_year = frappe.db.count(
		"Training Event",
		{
			"start_time": [
				"between",
				[
					f"{now.year}-01-01 00:00:00",
					f"{now.year}-12-31 23:59:59",
				],
			],
		},
	)

	# =========================================================
	# BUDGET
	# =========================================================

	budget_row = frappe.db.get_all(
		"Training Plan",
		filters={
			"status": ["!=", "Cancelled"],
		},
		fields=[
			"total_budget",
			"committed_amount",
			"spent_amount",
			"remaining_budget",
			"currency",
		],
	)

	# Amounts are only summed into one figure with a currency when every plan uses it.
	budget_currencies = {row.currency for row in budget_row if row.currency}
	budget_currency = budget_currencies.pop() if len(budget_currencies) == 1 else None

	total_budget = sum(flt(row.total_budget) for row in budget_row)

	committed_amount = sum(flt(row.committed_amount) for row in budget_row)

	spent_amount = sum(flt(row.spent_amount) for row in budget_row)

	remaining_budget = sum(flt(row.remaining_budget) for row in budget_row)

	# =========================================================
	# PARTICIPANTS DES PROCHAINES SESSIONS
	# =========================================================

	upcoming_participant_count = sum(event["participant_count"] for event in upcoming_events)

	mandatory_participant_count = sum(event["mandatory_count"] for event in upcoming_events)

	# =========================================================
	# ALERTES — À SURVEILLER
	# =========================================================

	alerts = []

	# ---------------------------------------------------------
	# 1. DEMANDES OUVERTES DEPUIS 5 JOURS OU PLUS
	# ---------------------------------------------------------

	old_request_cutoff = add_days(now, -5)

	old_requests = frappe.get_all(
		"Training Request",
		filters={
			"status": "Open",
			"request_date": ("<=", old_request_cutoff.date()),
		},
		fields=[
			"name",
			"employee_name",
			"training_program",
			"request_date",
			"priority",
		],
		order_by="request_date asc",
		limit_page_length=20,
	)

	if old_requests:
		alerts.append(
			{
				"type": "warning",
				"icon": "clock",
				"title": f"{len(old_requests)} demande(s) en attente",
				"description": "Certaines demandes attendent depuis plus de 5 jours.",
				"count": len(old_requests),
				"route": "/training/requests",
			}
		)

	# ---------------------------------------------------------
	# 2. SESSIONS SANS PARTICIPANTS
	# ---------------------------------------------------------

	empty_events = [event for event in upcoming_events if event["participant_count"] == 0]

	if empty_events:
		first_empty_event = empty_events[0]

		alerts.append(
			{
				"type": "danger",
				"icon": "user-x",
				"title": first_empty_event["event_name"],
				"description": "Aucun participant n'est actuellement inscrit.",
				"count": len(empty_events),
				"event": first_empty_event["name"],
				"route": "/training/events",
			}
		)

	# ---------------------------------------------------------
	# 3. FORMATIONS AVEC PARTICIPANTS OBLIGATOIRES
	# ---------------------------------------------------------

	mandatory_events = [event for event in upcoming_events if event["mandatory_count"] > 0]

	if mandatory_events:
		first_mandatory_event = mandatory_events[0]

		alerts.append(
			{
				"type": "info",
				"icon": "shield",
				"title": first_mandatory_event["event_name"],
				"description": (
					f"{first_mandatory_event['mandatory_count']} " "participant(s) obligatoire(s)."
				),
				"count": first_mandatory_event["mandatory_count"],
				"event": first_mandatory_event["name"],
				"route": "/training/events",
			}
		)

	# =========================================================
	# RETOUR
	# =========================================================

	return {
		"upcoming_events": upcoming_events,
		"pending_requests": pending_requests,
		"alerts": alerts,
		"lms_available": lms.is_available(),
		"stats": {
			"upcoming_events": upcoming_count,
			"open_requests": open_requests,
			"approved_requests": approved_requests,
			"completed_requests": completed_requests,
			"training_events_this_year": training_events_this_year,
			"upcoming_participants": upcoming_participant_count,
			"mandatory_participants": mandatory_participant_count,
		},
		"budget": {
			"total_budget": total_budget,
			"committed_amount": committed_amount,
			"spent_amount": spent_amount,
			"remaining_budget": remaining_budget,
			"currency": budget_currency,
		},
	}


@frappe.whitelist()
def get_skill_gap(
	department: str | None = None,
	designation: str | None = None,
	job_profile: str | None = None,
	employee: str | None = None,
	essential_only: int | None = 0,
	limit: int | None = 200,
) -> dict:
	"""Skill gap rows for the Skills area, straight from the report.

	Delegating to the report keeps one implementation of the comparison. The result
	is capped because the area renders a table, not a paginated list — ``truncated``
	tells the UI to say so rather than silently showing a partial picture.
	"""
	_assert_hr_area()

	from hrms.hr.report.skill_gap_analysis.skill_gap_analysis import execute as skill_gap

	_columns, rows, _msg, _chart, summary = skill_gap(
		frappe._dict(
			department=department,
			designation=designation,
			job_profile=job_profile,
			employee=employee,
			essential_only=cint(essential_only),
			only_gaps=1,
		)
	)

	limit = cint(limit) or 200
	return {
		"rows": rows[:limit],
		"total": len(rows),
		"truncated": len(rows) > limit,
		"summary": summary,
	}


@frappe.whitelist()
def get_onboarding_dashboard():
	_assert_hr_area()
	onboardings = frappe.get_all(
		"Employee Onboarding",
		fields=[
			"name",
			"employee_name",
			"designation",
			"department",
			"boarding_status",
			"date_of_joining",
		],
		order_by="date_of_joining desc",
	)

	pipeline_counts = {}
	tasks_pending_total = 0

	for ob in onboardings:
		activities = frappe.get_all(
			"Employee Boarding Activity",
			filters={"parent": ob.name, "task": ["is", "set"]},
			pluck="task",
		)

		if not activities:
			ob["completed_tasks"] = 0
			ob["total_tasks"] = 0
		else:
			statuses = frappe.get_all("Task", filters={"name": ["in", activities]}, pluck="status")
			ob["total_tasks"] = len(statuses)
			ob["completed_tasks"] = len([s for s in statuses if s == "Completed"])
			tasks_pending_total += ob["total_tasks"] - ob["completed_tasks"]

		pipeline_counts[ob.boarding_status] = pipeline_counts.get(ob.boarding_status, 0) + 1

	pending_statuses = {"Pending", "In Process"}

	return {
		"new_joiners": len(onboardings),
		"pending": len([o for o in onboardings if o.boarding_status in pending_statuses]),
		"tasks_pending": tasks_pending_total,
		"completed": len([o for o in onboardings if o.boarding_status == "Completed"]),
		"pipeline": [{"status": k, "count": v} for k, v in pipeline_counts.items()],
		"onboardings": onboardings,
	}


@frappe.whitelist()
def get_recruitment_pipeline():
	_assert_hr_area()
	applicants = frappe.get_all(
		"Job Applicant",
		fields=[
			"name",
			"applicant_name",
			"job_title",
			"status",
			"email_id",
			"applicant_rating",
			"creation",
			"designation",
		],
		order_by="creation desc",
	)

	if not applicants:
		return {"pipeline": []}

	applicant_names = [applicant.name for applicant in applicants]

	# ------------------------------------------------------------------
	# Job Openings
	# ------------------------------------------------------------------

	job_opening_names = list({applicant.job_title for applicant in applicants if applicant.job_title})

	job_openings = {}

	if job_opening_names:
		openings = frappe.get_all(
			"Job Opening",
			filters={"name": ["in", job_opening_names]},
			fields=[
				"name",
				"job_title",
				"designation",
				"department",
				"location",
			],
		)

		job_openings = {opening.name: opening for opening in openings}

	# ------------------------------------------------------------------
	# Interviews
	# ------------------------------------------------------------------

	interview_rows = frappe.get_all(
		"Interview",
		filters={
			"job_applicant": ["in", applicant_names],
		},
		fields=[
			"name",
			"job_applicant",
			"interview_type",
			"status",
			"scheduled_on",
			"from_time",
			"to_time",
			"designation",
		],
		order_by="scheduled_on asc, from_time asc",
	)

	interviews_by_applicant = {}

	for interview in interview_rows:
		interviews_by_applicant.setdefault(
			interview.job_applicant,
			[],
		).append(interview)

	# ------------------------------------------------------------------
	# Job Offers
	# ------------------------------------------------------------------

	offer_rows = frappe.get_all(
		"Job Offer",
		filters={
			"job_applicant": ["in", applicant_names],
		},
		fields=[
			"name",
			"job_applicant",
			"status",
			"offer_date",
		],
		order_by="offer_date desc",
	)

	offers_by_applicant = {}

	for offer in offer_rows:
		# Keep the most recent offer only.
		if offer.job_applicant not in offers_by_applicant:
			offers_by_applicant[offer.job_applicant] = offer

	# ------------------------------------------------------------------
	# Employees
	# ------------------------------------------------------------------

	employee_rows = frappe.get_all(
		"Employee",
		filters={
			"job_applicant": ["in", applicant_names],
		},
		fields=[
			"name",
			"employee_name",
			"job_applicant",
		],
	)

	employees_by_applicant = {employee.job_applicant: employee for employee in employee_rows}

	# ------------------------------------------------------------------
	# Employee Onboarding
	# ------------------------------------------------------------------

	onboarding_rows = frappe.get_all(
		"Employee Onboarding",
		filters={
			"job_applicant": ["in", applicant_names],
			"docstatus": ["!=", 2],
		},
		fields=[
			"name",
			"job_applicant",
			"employee",
			"employee_name",
			"boarding_status",
			"date_of_joining",
			"boarding_begins_on",
		],
	)

	onboarding_by_applicant = {onboarding.job_applicant: onboarding for onboarding in onboarding_rows}

	# ------------------------------------------------------------------
	# Compute recruitment stage
	# ------------------------------------------------------------------

	def compute_stage(applicant):
		status = applicant.status
		applicant_interviews = interviews_by_applicant.get(
			applicant.name,
			[],
		)

		offer = offers_by_applicant.get(applicant.name)
		onboarding = onboarding_by_applicant.get(applicant.name)
		_employee = employees_by_applicant.get(applicant.name)

		# --------------------------------------------------------------
		# Terminal / transversal statuses
		# --------------------------------------------------------------

		if status == "Rejected":
			return "rejected", False

		if status == "Hold":
			return "hold", False

		# --------------------------------------------------------------
		# Initial qualification
		# --------------------------------------------------------------

		if status in ("Open", "Replied"):
			return "to_qualify", False

		# --------------------------------------------------------------
		# Accepted
		# --------------------------------------------------------------

		if status == "Accepted":
			if onboarding:
				return "onboarding", False

			return "offer_accepted", False

		# --------------------------------------------------------------
		# Shortlisted
		# --------------------------------------------------------------

		if status == "Shortlisted":
			# Cancelled interviews do not participate in the calculation.
			active_interviews = [
				interview for interview in applicant_interviews if interview.status != "Cancelled"
			]

			has_rejected_interview = any(interview.status == "Rejected" for interview in active_interviews)

			# No active interview means that an interview must be scheduled.
			if not active_interviews:
				return "interview_to_schedule", has_rejected_interview

			# Any Pending / Under Review means that the interview process
			# is still active.
			has_pending_interview = any(
				interview.status in ("Pending", "Under Review") for interview in active_interviews
			)

			if has_pending_interview:
				return "interviews_in_progress", has_rejected_interview

			# At this point there are no Pending / Under Review interviews.
			#
			# If all active interviews are Cleared, the candidate is ready
			# for an offer.
			all_cleared = all(interview.status == "Cleared" for interview in active_interviews)

			if all_cleared:
				if offer:
					return "offer_sent", has_rejected_interview

				return "ready_for_offer", has_rejected_interview

			# Defensive fallback.
			#
			# This protects the pipeline if HRMS introduces another
			# Interview status later that we do not know about yet.
			return "interviews_in_progress", has_rejected_interview

		# --------------------------------------------------------------
		# Unknown status
		# --------------------------------------------------------------

		return "to_qualify", False

	# ------------------------------------------------------------------
	# Build pipeline
	# ------------------------------------------------------------------

	pipeline = {}

	for applicant in applicants:
		job_opening = job_openings.get(applicant.job_title)
		offer = offers_by_applicant.get(applicant.name)
		employee = employees_by_applicant.get(applicant.name)
		onboarding = onboarding_by_applicant.get(applicant.name)

		stage, has_rejected_interview = compute_stage(applicant)

		applicant["job_opening"] = job_opening
		applicant["offer"] = offer
		applicant["employee"] = employee
		applicant["onboarding"] = onboarding

		applicant["interviews"] = interviews_by_applicant.get(
			applicant.name,
			[],
		)

		applicant["has_rejected_interview"] = has_rejected_interview
		applicant["recruitment_stage"] = stage

		pipeline.setdefault(stage, []).append(applicant)

	# ------------------------------------------------------------------
	# Fixed Kanban order
	# ------------------------------------------------------------------

	stage_order = [
		"to_qualify",
		"interview_to_schedule",
		"interviews_in_progress",
		"ready_for_offer",
		"offer_sent",
		"offer_accepted",
		"onboarding",
		"hold",
		"rejected",
	]

	return {
		"pipeline": [
			{
				"status": stage,
				"applicants": pipeline.get(stage, []),
			}
			for stage in stage_order
			if pipeline.get(stage)
		]
	}


@frappe.whitelist()
def get_job_openings(
	filters: dict | None = None,
	fields: list[str] | None = None,
	limit_start: int = 0,
	limit_page_length: int = 20,
) -> list[dict]:
	_assert_hr_area()
	if not filters:
		filters = {}

	if not fields:
		fields = [
			"name",
			"job_title",
			"designation",
			"department",
			"location",
			"status",
			"posted_on",
			"employment_type",
			"company",
		]

	job_openings = frappe.get_all(
		"Job Opening",
		filters=filters,
		fields=fields,
		limit_start=limit_start,
		limit_page_length=limit_page_length,
		order_by="posted_on desc",
	)

	if not job_openings:
		return []

	# Le Job Applicant est lié au Job Opening via son champ `job_title`.
	# Ici, `job_title` contient donc le nom de l'offre (name),
	# pas le titre affiché de l'offre.
	job_opening_names = list({opening.get("name") for opening in job_openings if opening.get("name")})

	applicant_counts = {}

	if job_opening_names:
		rows = frappe.db.sql(
			"""
            SELECT
                job_title,
                COUNT(*) AS applicants_count
            FROM `tabJob Applicant`
            WHERE job_title IN %(job_openings)s
            GROUP BY job_title
            """,
			{
				"job_openings": tuple(job_opening_names),
			},
			as_dict=True,
		)

		applicant_counts = {row["job_title"]: row["applicants_count"] for row in rows}

	for opening in job_openings:
		opening["applicants_count"] = applicant_counts.get(
			opening.get("name"),
			0,
		)

	return job_openings


@frappe.whitelist()
def get_hr_summary():
	_assert_hr_area()

	return {
		"active_employees": frappe.db.count(
			"Employee",
			{"status": "Active"},
		),
		"open_applicants": frappe.db.count(
			"Job Applicant",
			{
				"status": [
					"not in",
					["Rejected", "Withdrawn", "Accepted"],
				],
			},
		),
		"active_onboardings": frappe.db.count(
			"Employee Onboarding",
			{
				"docstatus": ["!=", 2],
				"boarding_status": ["!=", "Completed"],
			},
		),
		"pending_actions": frappe.db.count(
			"Task",
			{
				"status": [
					"not in",
					["Completed", "Cancelled"],
				],
			},
		),
		"overdue_actions": frappe.db.count(
			"Task",
			{
				"status": "Overdue",
			},
		),
	}


@frappe.whitelist()
def get_my_training() -> dict:
	"""Return the current employee's training journey."""

	employee = _require_employee()

	events = frappe.db.sql(
		"""
        SELECT
            te.name,
            te.event_name,
            te.training_program,
            te.event_status,
            te.has_certificate,
            te.type,
            te.level,
            te.location,
            te.delivery_mode,
            te.start_time,
            te.end_time,
            te.docstatus,

            tee.status AS participant_status,
            tee.attendance,
            tee.is_mandatory,
            EXISTS (
                SELECT 1
                FROM `tabTraining Feedback` tf
                WHERE tf.training_event = te.name
                    AND tf.employee = tee.employee
                    AND tf.docstatus = 1
            ) AS feedback_submitted

        FROM `tabTraining Event` te

        INNER JOIN `tabTraining Event Employee` tee
            ON tee.parent = te.name

        WHERE tee.employee = %(employee)s

        ORDER BY te.start_time DESC
        """,
		{
			"employee": employee,
		},
		as_dict=True,
	)

	now = now_datetime()
	current_year = now.year

	upcoming = []
	ongoing = []
	completed = []

	for event in events:
		start_time = event.start_time
		end_time = event.end_time

		# Session à venir
		if event.event_status == "Scheduled" and start_time and start_time > now:
			upcoming.append(event)

		# Session actuellement en cours
		elif event.event_status == "Scheduled" and start_time and end_time and start_time <= now <= end_time:
			ongoing.append(event)

		# Session officiellement terminée
		elif event.event_status == "Completed":
			completed.append(event)

		# Session planifiée dont la date est déjà passée mais jamais clôturée manuellement
		elif (
			event.event_status == "Scheduled"
			and start_time
			and start_time < now
			and (not end_time or end_time < now)
		):
			completed.append(event)

	this_year_events = [
		event for event in events if event.start_time and getdate(event.start_time).year == current_year
	]

	# Only SUBMITTED sessions are legally evaluatable: Training Feedback.validate()
	# rejects feedback on anything else ("Training Event must be submitted"), so a
	# draft event marked Completed must not surface as an action the employee can
	# take — otherwise To-evaluate offers a form that can never save.
	to_evaluate = [
		event
		for event in completed
		if event.participant_status != "Feedback Submitted"
		and event.attendance != "Absent"
		and not event.feedback_submitted
		and event.docstatus == 1
	]

	# Nombre de formations disponibles dans le catalogue
	catalog = frappe.db.count(
		"Training Program",
		{"status": "Scheduled"},
	)

	employee_doc = frappe.db.get_value(
		"Employee", employee, ["name", "employee_name"], as_dict=True
	)

	return {
		"employee": employee_doc,
		"upcoming": upcoming,
		"ongoing": ongoing,
		"completed": completed,
		"lms_available": lms.is_available(),
		"stats": {
			"this_year": len(this_year_events),
			"upcoming": len(upcoming),
			"to_evaluate": len(to_evaluate),
			"catalog": catalog,
		},
	}


@frappe.whitelist()
def submit_training_feedback(training_event: str, feedback: str) -> str:
	"""Submit feedback for the current employee's attended training event."""
	employee = _require_employee()
	feedback = (feedback or "").strip()
	if not feedback:
		frappe.throw(frappe._("Please enter your feedback."))

	event = frappe.get_doc("Training Event", training_event)
	if event.docstatus != 1:
		frappe.throw(frappe._("Training Event must be submitted."))
	now = now_datetime()
	event_has_ended = event.event_status == "Completed" or (
		event.event_status == "Scheduled"
		and event.start_time
		and event.start_time < now
		and (not event.end_time or event.end_time < now)
	)
	if not event_has_ended:
		frappe.throw(frappe._("Feedback can only be submitted after the training session."))

	participant = frappe.db.get_value(
		"Training Event Employee",
		{"parent": training_event, "parenttype": "Training Event", "employee": employee},
		["name", "attendance", "status"],
		as_dict=True,
	)
	if not participant:
		frappe.throw(frappe._("You did not participate in this training session."), frappe.PermissionError)
	if participant.attendance == "Absent":
		frappe.throw(frappe._("Feedback cannot be recorded for an absent Employee."))
	feedback_filters = {"training_event": training_event, "employee": employee}
	submitted_feedback = frappe.db.get_value(
		"Training Feedback", {**feedback_filters, "docstatus": 1}, "name"
	)
	if submitted_feedback:
		# The participant status can be stale on older records; returning the
		# existing submission makes a repeat click harmless and lets the client refresh.
		return submitted_feedback
	if participant.status == "Feedback Submitted":
		frappe.throw(frappe._("You have already submitted feedback for this training session."))

	draft_feedback = frappe.db.get_value(
		"Training Feedback", {**feedback_filters, "docstatus": 0}, "name"
	)
	if draft_feedback:
		doc = frappe.get_doc("Training Feedback", draft_feedback)
		doc.feedback = feedback
		doc.save()
	else:
		doc = frappe.get_doc(
			{
				"doctype": "Training Feedback",
				"employee": employee,
				"training_event": training_event,
				"feedback": feedback,
			}
		)
		doc.insert()
	doc.submit()
	return doc.name


@frappe.whitelist()
def get_training_catalogue(search: str | None = None) -> dict:
	"""Return scheduled programs with the current employee's request/enrollment state."""
	employee = _require_employee()

	filters = {
		"status": "Scheduled",
	}

	programs = frappe.get_all(
		"Training Program",
		filters=filters,
		fields=[
			"name",
			"training_program",
			"status",
			"company",
			"trainer_name",
			"trainer_email",
			"supplier",
			"description",
		],
		order_by="training_program asc",
	)

	if search:
		search = search.strip().lower()

		programs = [
			program
			for program in programs
			if search in (program.training_program or "").lower()
			or search in (program.description or "").lower()
			or search in (program.trainer_name or "").lower()
		]

	program_names = [program.name for program in programs]
	requests_by_program = {}
	enrolled_events_by_program = {}
	if program_names:
		requests = frappe.get_all(
			"Training Request",
			filters={
				"employee": employee,
				"training_program": ["in", program_names],
				"status": ["in", ["Open", "Approved", "Planned"]],
			},
			fields=["training_program", "training_event", "status", "modified"],
			order_by="modified desc",
		)
		for request in requests:
			requests_by_program.setdefault(request.training_program, []).append(request)

		enrolled_events = frappe.db.sql(
			"""
			SELECT te.training_program, te.name AS event
			FROM `tabTraining Event` te
			INNER JOIN `tabTraining Event Employee` tee ON tee.parent = te.name
			WHERE tee.employee = %(employee)s
				AND te.training_program IN %(programs)s
				AND te.event_status = 'Scheduled'
				AND COALESCE(te.end_time, te.start_time) >= %(now)s
				AND tee.status IN ('Open', 'Invited')
			""",
			{"employee": employee, "programs": tuple(program_names), "now": now_datetime()},
			as_dict=True,
		)
		for event in enrolled_events:
			enrolled_events_by_program.setdefault(event.training_program, set()).add(event.event)

	now = now_datetime()

	for program in programs:
		enrolled_events = enrolled_events_by_program.get(program.name, set())
		program_requests = requests_by_program.get(program.name, [])
		program["is_enrolled"] = bool(enrolled_events)
		program["request_status"] = next(
			(
				request.status
				for request in program_requests
				if not request.training_event or request.training_event not in enrolled_events
			),
			None,
		)

		upcoming_events = frappe.db.sql(
			"""
            SELECT
                name,
                event_name,
                event_status,
                type,
                level,
                location,
                delivery_mode,
                start_time,
                end_time,
                has_certificate
            FROM `tabTraining Event`
            WHERE
                training_program = %(training_program)s
                AND event_status = 'Scheduled'
                AND start_time >= %(now)s
            ORDER BY start_time ASC
            """,
			{
				"training_program": program.name,
				"now": now,
			},
			as_dict=True,
		)

		program["upcoming_events"] = upcoming_events
		program["next_event"] = upcoming_events[0] if upcoming_events else None

	return {
		"programs": programs,
	}


@frappe.whitelist()
def get_training_program_detail(training_program: str) -> dict:
	"""Return the employee-facing details of a training programme."""
	_require_employee()
	program = frappe.db.get_value(
		"Training Program",
		training_program,
		[
			"name",
			"training_program",
			"status",
			"company",
			"trainer_name",
			"trainer_email",
			"supplier",
			"description",
		],
		as_dict=True,
	)

	if not program:
		frappe.throw(frappe._("Training Program {0} not found.").format(training_program))

	events = frappe.db.sql(
		"""
                SELECT
                        name,
                        event_name,
                        event_status,
                        type,
                        level,
                        location,
                        delivery_mode,
                        start_time,
                        end_time,
                        has_certificate
                FROM `tabTraining Event`
                WHERE training_program = %(training_program)s
                  AND event_status = 'Scheduled'
                  AND start_time >= %(now)s
                ORDER BY start_time ASC
                """,
		{
			"training_program": training_program,
			"now": now_datetime(),
		},
		as_dict=True,
	)

	return {
		"program": program,
		"upcoming_events": events,
	}


@frappe.whitelist()
def request_training(training_program: str, training_event: str | None = None) -> str:
	"""Request a place in a session or join a programme's waiting list."""
	employee = _require_employee()
	program_status = frappe.db.get_value("Training Program", training_program, "status")
	if not program_status:
		frappe.throw(frappe._("Training programme {0} not found.").format(training_program))
	if program_status != "Scheduled":
		frappe.throw(frappe._("Only scheduled training programmes can be requested."))

	event = None
	if training_event:
		event = frappe.db.get_value(
			"Training Event",
			training_event,
			["name", "event_name", "training_program", "event_status", "start_time"],
			as_dict=True,
		)
		if not event:
			frappe.throw(frappe._("Training session {0} not found.").format(training_event))
		if event.training_program != training_program:
			frappe.throw(frappe._("This session does not belong to the selected training programme."))
		if event.event_status != "Scheduled" or not event.start_time or event.start_time < now_datetime():
			frappe.throw(frappe._("Only upcoming scheduled sessions can be requested."))

	company = frappe.db.get_value("Employee", employee, "company")

	# Avoid duplicate active requests or enrollment for the same session or waiting list.
	existing = frappe.db.exists(
		"Training Request",
		{
			"employee": employee,
			"training_program": training_program,
			"training_event": event.name if event else ("is", "not set"),
			"status": ("in", ["Open", "Approved", "Planned"]),
		},
	)

	if existing:
		return existing

	if event and frappe.db.exists(
		"Training Event Employee",
		{"parent": event.name, "parenttype": "Training Event", "employee": employee},
	):
		frappe.throw(frappe._("You are already enrolled in this session."))

	request = frappe.get_doc(
		{
			"doctype": "Training Request",
			"employee": employee,
			"company": company,
			"source": "Employee",
			"training_program": training_program,
			"training_event": event.name if event else None,
			"status": "Open",
			"priority": "Medium",
		}
	)

	request.insert()

	return request.name


# ---------------------------------------------------------------------------
# Employee-file user roles
#
# Lets HR Managers (non-privileged roles) and Administrators (all roles)
# grant or revoke roles on the User linked to a visible Employee, from the
# Employee file. The allow-list and every guard live server-side in
# security_utils; the SPA only renders what the read endpoint returns.
# ---------------------------------------------------------------------------


@frappe.whitelist()
def get_employee_user_roles(employee: str) -> dict:
	"""Roles of the User linked to the given Employee, for the Roles section.

	Returns ``{"employee", "user_id", "has_user", "roles", "manageable_roles"}``.
	``manageable_roles`` is the actor's closed assignable set; roles outside it
	are shown read-only. Employees without a linked User return ``has_user``
	False instead of an error.
	"""
	if not frappe.db.exists("Employee", employee):
		frappe.throw(frappe._("Employee {0} not found.").format(employee))

	user_id = frappe.db.get_value("Employee", employee, "user_id")
	if not user_id:
		return {
			"employee": employee,
			"user_id": None,
			"has_user": False,
			"roles": [],
			"manageable_roles": [],
		}

	_assert_can_view_employee(employee)
	assignable = _assert_can_manage_user_roles(user_id)

	return {
		"employee": employee,
		"user_id": user_id,
		"has_user": True,
		# Explicitly assigned roles only: frappe.get_roles() injects the
		# automatic All / Guest / Desk User roles, which DokosRH never manages.
		"roles": sorted(_explicit_user_roles(user_id)),
		"manageable_roles": sorted(assignable),
	}


@frappe.whitelist()
def set_employee_user_roles(employee: str, roles: list) -> dict:
	"""Replace the roles of the User linked to the given Employee.

	``roles`` is the full desired set — never trusted: every added AND every
	removed role must belong to the actor's closed assignable set. Writes go
	through the standard User document (so framework hooks still run); no
	arbitrary User field is ever touched.
	"""
	if not frappe.db.exists("Employee", employee):
		frappe.throw(frappe._("Employee {0} not found.").format(employee))

	user_id = frappe.db.get_value("Employee", employee, "user_id")
	if not user_id:
		frappe.throw(
			frappe._("Employee {0} has no linked user account.").format(employee),
		)

	if not isinstance(roles, (list, tuple)) or any(not isinstance(r, str) for r in roles):
		frappe.throw(frappe._("Roles must be provided as a list of role names."))

	_assert_can_view_employee(employee)
	assignable = _assert_can_manage_user_roles(user_id)

	desired = set(roles)
	for role in desired:
		if not frappe.db.exists("Role", role):
			frappe.throw(
				frappe._("You are not permitted to manage the role {0}.").format(role),
				frappe.PermissionError,
			)

	current = _explicit_user_roles(user_id)
	to_add = desired - current
	to_remove = current - desired
	for role in to_add | to_remove:
		if role not in assignable:
			frappe.throw(
				frappe._("You are not permitted to manage the role {0}.").format(role),
				frappe.PermissionError,
			)

	if not to_add and not to_remove:
		return {
			"employee": employee,
			"user_id": user_id,
			"roles": sorted(current),
		}

	user_doc = frappe.get_doc("User", user_id)
	for role in sorted(to_add):
		user_doc.append("roles", {"role": role})
	if to_remove:
		user_doc.roles = [r for r in user_doc.roles if r.role not in to_remove]
	# No ignore_permissions bypass here would be safe on its own: every guard
	# above (actor, self, privileged target, scope, closed allow-list) already
	# passed, and the actor holds no User write permission by design — hence
	# the explicit, guarded bypass below.
	user_doc.save(ignore_permissions=True)

	return {
		"employee": employee,
		"user_id": user_id,
		"roles": sorted(_explicit_user_roles(user_id)),
	}
