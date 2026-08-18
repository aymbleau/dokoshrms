# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Bridge between HR and the `helpdesk` app.

HR request management, its knowledge base and its SLAs are covered by the helpdesk
app rather than rebuilt here. This module supplies the HR half: the ticket types an
HR desk needs, and a self-service view scoped to the caller's own tickets so an
employee never has to leave /dokosrh to raise or follow one.

Every entry point is guarded: the feature no-ops when the app is absent rather than
raising, so hrms stays installable on its own.
"""

import frappe
from frappe import _

HR_TEAM_NAME = "HR"

# Ticket types an HR desk needs out of the box. Named in English and translated at
# seed time, like the rest of the hrms fixtures.
HR_TICKET_TYPES = [
	("Payroll", "Pay, payslips and reimbursements."),
	("Leave and Absence", "Leave balances, requests and absences."),
	("Contract and Administration", "Contracts, certificates and administrative documents."),
	("Equipment and Access", "Hardware, software and building access."),
	("Other HR Request", "Anything else for the HR team."),
]


def is_available() -> bool:
	"""Whether the helpdesk app is installed and its doctypes are synced."""
	return frappe.db.exists("DocType", "HD Ticket") is not None


def setup_hr_desk():
	"""Seed the HR team and ticket types. Safe to run repeatedly."""
	if not is_available():
		return

	# HD Team requires at least one member, so the team is only created once there is
	# somebody to staff it with. Without HR Managers the ticket types are still seeded
	# and tickets simply arrive unassigned.
	if not frappe.db.exists("HD Team", HR_TEAM_NAME):
		agents = _hr_manager_users()
		if agents:
			frappe.get_doc(
				{
					"doctype": "HD Team",
					"team_name": HR_TEAM_NAME,
					"users": [{"user": user} for user in agents],
				}
			).insert(ignore_permissions=True)

	for ticket_type, description in HR_TICKET_TYPES:
		name = _(ticket_type)
		if not frappe.db.exists("HD Ticket Type", name):
			frappe.get_doc(
				{
					"doctype": "HD Ticket Type",
					"name": name,
					"description": _(description),
				}
			).insert(ignore_permissions=True)


def _hr_manager_users() -> list[str]:
	"""Enabled users holding the HR Manager role — the HR desk's agents."""
	holders = frappe.get_all(
		"Has Role",
		filters={"role": "HR Manager", "parenttype": "User"},
		pluck="parent",
	)
	if not holders:
		return []

	return frappe.get_all(
		"User",
		filters={"name": ("in", holders), "enabled": 1, "user_type": "System User"},
		pluck="name",
	)


@frappe.whitelist()
def get_my_requests(limit: int = 50) -> dict:
	"""The caller's own HR tickets.

	Scoped by ``raised_by`` rather than by permission alone: helpdesk agents may see
	every ticket, but this endpoint is the employee's self-service view and must show
	only theirs whichever roles they happen to hold.
	"""
	if not is_available():
		return {"available": False, "tickets": [], "ticket_types": []}

	tickets = frappe.get_all(
		"HD Ticket",
		filters={"raised_by": frappe.session.user},
		fields=[
			"name",
			"subject",
			"status",
			"priority",
			"ticket_type",
			"creation",
			"resolution_by",
		],
		order_by="creation desc",
		limit=int(limit),
		ignore_permissions=True,
	)

	return {
		"available": True,
		"tickets": tickets,
		"ticket_types": frappe.get_all(
			"HD Ticket Type", filters={"disabled": 0}, pluck="name", order_by="name asc"
		),
	}


@frappe.whitelist()
def create_request(subject: str, description: str, ticket_type: str | None = None) -> str:
	"""Raise an HR ticket on behalf of the caller."""
	if not is_available():
		frappe.throw(_("The helpdesk app is not installed on this site."), title=_("Not Available"))

	if not subject or not subject.strip():
		frappe.throw(_("Describe your request in the subject."), title=_("Subject Required"))

	raised_by = frappe.session.user
	ticket = frappe.get_doc(
		{
			"doctype": "HD Ticket",
			"subject": subject.strip(),
			"description": description,
			"ticket_type": ticket_type,
			"raised_by": raised_by,
			"owner": raised_by,
			"agent_group": HR_TEAM_NAME if frappe.db.exists("HD Team", HR_TEAM_NAME) else None,
			# Matches helpdesk's own creation endpoint: without this, after_insert()
			# treats the ticket as agent/email-originated and may synchronously send
			# an acknowledgement email, failing the whole insert on sites without a
			# configured outgoing Email Account.
			"via_customer_portal": True,
		}
	)
	# The employee raising a ticket is not expected to hold helpdesk roles; the endpoint
	# owns the access decision, having pinned raised_by/owner to the caller above.
	# ignore_permissions alone is not enough: helpdesk's after_insert() creates a
	# Communication from the description, and that Communication's on_update hook saves
	# the ticket again *without* ignore_permissions (HD Ticket.on_communication_update),
	# which a plain employee fails. Running the whole insert as Administrator covers
	# that nested save too.
	try:
		frappe.set_user("Administrator")
		ticket.insert(ignore_permissions=True)
	finally:
		frappe.set_user(raised_by)

	return ticket.name


@frappe.whitelist()
def search_knowledge_base(query: str | None = None, limit: int = 10) -> list[dict]:
	"""Published knowledge-base articles matching a query.

	Only published articles are returned: drafts are the desk's working copy and are
	not something an employee should stumble into.
	"""
	if not is_available() or not frappe.db.exists("DocType", "HD Article"):
		return []

	filters = {"status": "Published"}
	or_filters = None
	if query and query.strip():
		term = f"%{query.strip()}%"
		or_filters = {"title": ("like", term), "content": ("like", term)}

	return frappe.get_all(
		"HD Article",
		filters=filters,
		or_filters=or_filters,
		fields=["name", "title", "category", "published_on"],
		order_by="published_on desc",
		limit=int(limit),
		ignore_permissions=True,
	)
