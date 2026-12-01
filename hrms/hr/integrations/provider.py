# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""@dokos: what an HR integration gives the HR Integrations page.

The page never names a provider. Each one is a subclass listed in the
``hr_integration_providers`` hook, and the page reads it through
:mod:`hrms.hr.integrations.api`. The base class is the one of the Accounting
integrations page in ERPNext; only the hook and the log differ.
"""

import frappe
from frappe import _

from erpnext.regional.france.integrations.provider import AccountingIntegrationProvider, action

from hrms.hr.doctype.hr_integration_log.hr_integration_log import last_run

HOOK = "hr_integration_providers"

__all__ = [
	"HRIntegrationProvider",
	"action",
	"attention",
	"exchange",
	"get_provider",
	"get_providers",
	"period",
	"period_action",
]


def get_providers(company: str) -> list["HRIntegrationProvider"]:
	return [frappe.get_attr(path)(company) for path in frappe.get_hooks(HOOK)]


def get_provider(company: str, name: str) -> "HRIntegrationProvider":
	for provider in get_providers(company):
		if provider.name == name:
			return provider
	frappe.throw(_("Unknown HR integration: {0}").format(frappe.utils.escape_html(name)))


class HRIntegrationProvider(AccountingIntegrationProvider):
	def last_run(self, exchange: str, whole_runs_only: bool = False) -> dict | None:
		run = last_run(self.company, self.label, exchange, whole_runs_only=whole_runs_only)
		return run and {"status": run.status, "summary": run.summary, "at": run.started_at}


def schedule(enabled, every=None, off=None) -> tuple[str, bool]:
	"""The card's badge: how often it runs by itself, or that it does not."""
	if enabled:
		return every or _("Daily"), True
	return off or _("Manual"), False


def exchange(key, log_exchange, label, runs, last, metric=None, details=(), actions=()) -> dict:
	"""One card of the page."""
	return {
		"id": key,
		"exchange": log_exchange,
		"label": label,
		"schedule": runs[0],
		"scheduled": runs[1],
		"last_run": last,
		"metric": metric and {"value": metric[0], "label": metric[1]},
		"details": [{"label": key, "value": value} for key, value in details],
		"actions": list(actions),
	}


def period_action(key, label, periods=(), effects=(), **options) -> dict:
	"""A button whose dialog asks for a period.

	``periods`` replace the dialog's own ones, the default first, and ``effects`` are the
	sentences that say what the action does.
	"""
	return action(key, label, args="period", **options) | {
		"periods": list(periods),
		"effects": list(effects),
	}


def period(key, label, from_date, to_date) -> dict:
	return {"value": key, "label": label, "from": str(from_date), "to": str(to_date)}


def attention(key, text, action=None) -> dict:
	return {"id": key, "message": text, "action": action}


def setup_row(key, label, description, action=None, status=None) -> dict:
	return {"id": key, "label": label, "description": description, "action": action, "status": status}
