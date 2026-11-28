# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""@dokos: the HR Integrations page's only API.

Reading needs read permission on a provider's connection doctype. Running an action or
saving settings needs write permission.
"""

import frappe
from frappe import _

from hrms.hr.integrations.provider import get_provider, get_providers

LOG = "HR Integration Log"
#: Activity filter -> statuses, for the page's "Needs action" chip.
ISSUE_STATUSES = ("Failed", "Partial", "To Review")


@frappe.whitelist()
def get_overview(company: str) -> dict:
	"""Every provider the user can see, with what the page shows for it."""
	frappe.has_permission("Company", "read", doc=company, throw=True)
	providers = [p for p in get_providers(company) if p.coming_soon or p.can("read")]
	if not providers:
		frappe.throw(_("You are not allowed to see HR integrations."), frappe.PermissionError)
	return {"company": company, "providers": [provider.overview() for provider in providers]}


@frappe.whitelist(methods=["POST"])
def run_action(company: str, provider: str, action: str, args: dict | str | None = None):
	integration = checked_provider(company, provider, "write")
	return integration.run(action, frappe.parse_json(args or {}))


@frappe.whitelist()
def get_settings(company: str, provider: str) -> list[dict]:
	return settings_provider(company, provider, "read").get_settings()


@frappe.whitelist(methods=["POST"])
def save_settings(company: str, provider: str, values: dict | str) -> list[dict]:
	integration = settings_provider(company, provider, "write")
	integration.save_settings(frappe.parse_json(values))
	return integration.get_settings()


@frappe.whitelist()
def get_activity(
	company: str,
	provider: str,
	exchange: str | None = None,
	issues_only: bool | str = False,
	limit: int = 20,
) -> list[dict]:
	integration = checked_provider(company, provider, "read")
	filters = {"company": company, "provider": integration.label}
	if exchange:
		filters["exchange"] = exchange
	if frappe.utils.sbool(issues_only):
		filters["status"] = ("in", ISSUE_STATUSES)
	# the page shows what the connection's readers may see, even without access to the log
	return frappe.get_all(
		LOG,
		filters=filters,
		fields=["name", "exchange", "status", "summary", "started_at", "reference_doctype", "reference_name"],
		order_by="creation desc",
		limit=min(int(limit), 100),
	)


def settings_provider(company: str, name: str, ptype: str):
	"""The provider whose settings the dialog shows: without a connection, the dialog creates it."""
	frappe.has_permission("Company", "read", doc=company, throw=True)
	integration = get_provider(company, name)
	if integration.coming_soon or not integration.connection_doctype:
		frappe.throw(_("You are not allowed to do this."), frappe.PermissionError)
	if integration.connection_name():
		return checked_provider(company, name, ptype)
	frappe.has_permission(integration.connection_doctype, "create", throw=True)
	return integration


def checked_provider(company: str, name: str, ptype: str):
	frappe.has_permission("Company", "read", doc=company, throw=True)
	integration = get_provider(company, name)
	if integration.coming_soon or not integration.can(ptype):
		frappe.throw(_("You are not allowed to do this."), frappe.PermissionError)
	if not integration.connection_name():
		frappe.throw(_("{0} is not set up for company {1}.").format(integration.label, company))
	return integration
