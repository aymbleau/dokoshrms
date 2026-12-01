# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Shared request approval and approver-validation mechanisms for DokosRH."""

import frappe
from frappe.utils import now_datetime

from hrms.api import get_department_approvers
from hrms.api.security_utils import _APPROVABLE_DOCTYPES, _APPROVAL_FIELDS, _assert_can_approve
from hrms.hr.doctype.training_request.training_request import decide as decide_training_request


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
