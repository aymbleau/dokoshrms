"""Request withdrawal and approval endpoints."""

import frappe
from frappe.utils import cint

from hrms.api import get_attendance_requests, get_expense_claims, get_shift_requests
from hrms.api.leave import get_leave_applications

from hrms.api.security_utils import (
	_APPROVABLE_DOCTYPES,
	_APPROVAL_FIELDS,
	_OWN_REQUEST_DOCTYPES,
	_assert_can_approve,
	_require_employee,
	_session_employee,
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
)


def _approvals_history(employee: str, user: str) -> list[dict]:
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
		decided = frappe.get_list(
			spec["doctype"],
			fields=list(spec["fields"]),
			filters=[
				[spec["approver_field"], "=", user],
				["employee", "!=", employee],
				["docstatus", "in", [1, 2]],
			],
			order_by="creation desc",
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


@frappe.whitelist()
def get_approvals_inbox(include_history: bool = False) -> list[dict]:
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
	become validable by being listed. The default (False) payload is unchanged.
	"""
	user = frappe.session.user
	include_history = cint(include_history)
	# Exclude the approver's own requests; "" is a harmless sentinel when the
	# approver has no Employee record of their own.
	employee = _session_employee() or ""
	items: list[dict] = []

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
				"status": row.get("status") or row.get("approval_status"),
				"creation": row.get("creation"),
				"route": f"/app/{route_slug}/{row.get('name')}",
			}
			if include_history:
				item["pending"] = True
			items.append(item)

	try:
		add(
			get_leave_applications(employee, approver_id=user, for_approval=True),
			"Leave Application",
			"leave_type",
			"leave-application",
		)
	except Exception:
		pass

	try:
		add(
			get_expense_claims(employee, approver_id=user, for_approval=True),
			"Expense Claim",
			"employee_name",
			"expense-claim",
		)
	except Exception:
		pass

	try:
		add(
			get_shift_requests(employee, approver_id=user, for_approval=True),
			"Shift Request",
			"shift_type",
			"shift-request",
		)
	except Exception:
		pass

	try:
		add(
			get_attendance_requests(employee, for_approval=True),
			"Attendance Request",
			"reason",
			"attendance-request",
		)
	except Exception:
		pass

	if include_history:
		items.extend(_approvals_history(employee, user))

	# Most recent first…
	items.sort(key=lambda d: d.get("creation") or "", reverse=True)
	# …and, in tracking mode, whatever still awaits a decision first (stable
	# sort: the date order above is preserved within each group).
	if include_history:
		items.sort(key=lambda d: 0 if d.get("pending") else 1)
	return items
