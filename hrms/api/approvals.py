"""Request withdrawal and approval endpoints."""

import frappe

from hrms.api.security_utils import (
	_APPROVABLE_DOCTYPES,
	_APPROVAL_FIELDS,
	_OWN_REQUEST_DOCTYPES,
	_assert_can_approve,
	_require_employee,
)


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

	if doc.docstatus == 1:
		doc.cancel()
	else:
		doc.delete()


@frappe.whitelist()
def approve_request(doctype: str, name: str) -> str:
	"""Approve a pending request (sets the decision status and submits it)."""
	return _decide_request(doctype, name, approve=True)


@frappe.whitelist()
def reject_request(doctype: str, name: str) -> str:
	"""Reject a pending request (sets the decision status and submits it)."""
	return _decide_request(doctype, name, approve=False)


def _decide_request(doctype: str, name: str, approve: bool) -> str:
	if doctype not in _APPROVABLE_DOCTYPES:
		frappe.throw(frappe._("Cannot action {0}.").format(doctype))

	doc = frappe.get_doc(doctype, name)
	_assert_can_approve(doc)

	# `ExpenseClaim.validate_employee_scope()` refuses any caller who is neither the
	# claim's own employee nor holds a non-self-service role with write access on
	# Expense Claim (`can_claim_for_others()`), and the "Manager" role has none. A
	# Manager deciding a team member's claim therefore used to die on that business
	# check with a 403 right after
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


