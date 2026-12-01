# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""@dokos: connection health, setup checklist and overview of a PayFit connection."""

from typing import TYPE_CHECKING

import frappe
from frappe import _
from frappe.utils import now_datetime, pretty_date

from hrms.hr.doctype.hr_integration_log.hr_integration_log import record_run
from hrms.regional.france.integrations.payfit.client import PayfitClient

PROVIDER = "PayFit"
WRITE_SCOPE = "time:write"

if TYPE_CHECKING:
	from hrms.hr.doctype.payfit_connection.payfit_connection import PayfitConnection


def test_connection(connection: "PayfitConnection") -> dict:
	"""Introspect the API key, store the PayFit company and the outcome."""
	try:
		data = PayfitClient(connection).introspect()
		if not data.get("active", True):
			frappe.throw(_("PayFit reports this API key as inactive"))
		if not data.get("company_id"):
			frappe.throw(_("PayFit did not return the company of this API key"))
	except frappe.ValidationError as e:
		frappe.clear_messages()
		connection.db_set(
			{
				"last_health_status": "Error",
				"last_health_check": now_datetime(),
				"last_health_message": frappe.utils.strip_html(str(e)),
			}
		)
		record_run(connection.company, PROVIDER, "Connection", "Failed", connection.last_health_message)
		return {"status": "Error", "message": connection.last_health_message}

	scopes = get_scopes(data)
	message = _("Connected — scopes: {0}").format(", ".join(scopes) or "-")
	connection.db_set(
		{
			"company_id": data["company_id"],
			"last_health_status": "OK",
			"last_health_check": now_datetime(),
			"last_health_message": message,
			"has_write_scope": int(WRITE_SCOPE in scopes),
		}
	)
	record_run(connection.company, PROVIDER, "Connection", "Success", message)
	return {"status": "OK", "message": message, "company_id": data["company_id"]}


def get_scopes(introspection: dict) -> list[str]:
	"""The key's scopes: OAuth introspection gives them space-separated."""
	scope = introspection.get("scope") or introspection.get("scopes") or []
	if isinstance(scope, str):
		scope = scope.replace(",", " ").split()
	return sorted(str(item) for item in scope)


def get_setup_status(connection: "PayfitConnection") -> list[dict]:
	"""The four setup steps with their state: done, todo, warning or optional."""
	return [
		_connection_step(connection),
		_accounting_step(connection),
		_employees_step(connection),
		_leaves_step(connection),
	]


def _step(key: str, label: str, status: str, detail: str | None = None) -> dict:
	return {"key": key, "label": label, "status": status, "detail": detail, "tab": f"{key}_tab"}


def _connection_step(connection: "PayfitConnection") -> dict:
	label = _("Connect to PayFit")
	if connection.company_id and connection.last_health_status == "OK":
		return _step("connection", label, "done", _checked_at(connection))
	if connection.last_health_status == "Error":
		return _step("connection", label, "warning", connection.last_health_message)
	return _step("connection", label, "todo", _("Enter the API key and test the connection"))


def _checked_at(connection: "PayfitConnection") -> str | None:
	# the stored message lists every scope of the key, too long for a step
	if connection.last_health_check:
		return _("Checked {0}").format(pretty_date(connection.last_health_check))


def _accounting_step(connection: "PayfitConnection") -> dict:
	label = _("Map the chart of accounts")
	accounts = connection.account_mappings
	if not accounts or not connection.cost_center:
		return _step("accounting", label, "todo", _("Set the cost center and load the accounts from PayFit"))
	mapped = sum(1 for row in accounts if row.account)
	return _step(
		"accounting",
		label,
		"done" if mapped == len(accounts) else "warning",
		_("{0} of {1} accounts mapped").format(mapped, len(accounts)),
	)


def _employees_step(connection: "PayfitConnection") -> dict:
	label = _("Link employees")
	employees = connection.employee_mappings
	if not employees:
		return _step("employees", label, "todo", _("Fetch the employees from PayFit"))
	linked = sum(1 for row in employees if row.employee)
	return _step(
		"employees",
		label,
		"done" if linked == len(employees) else "warning",
		_("{0} of {1} contracts linked").format(linked, len(employees)),
	)


def _leaves_step(connection: "PayfitConnection") -> dict:
	label = _("Synchronise leaves")
	if not connection.enable_leave_sync:
		return _step("leaves", label, "optional", _("Not enabled"))
	types = connection.absence_types
	if not types:
		return _step("leaves", label, "warning", _("Fetch the absence types"))
	unmapped = sum(1 for row in types if not row.leave_type and not row.ignore)
	if unmapped:
		return _step("leaves", label, "warning", _("{0} absence types to map").format(unmapped))
	if connection.enable_leave_push and not connection.has_write_scope:
		return _step(
			"leaves",
			label,
			"warning",
			_("The API key cannot create absences (scope {0}): test the connection again").format(
				WRITE_SCOPE
			),
		)
	if not connection.last_leave_sync:
		return _step("leaves", label, "todo", _("Waiting for the first synchronisation"))
	return _step("leaves", label, "done", connection.last_leave_sync_summary)


def get_runs(company: str, from_date, to_date) -> list[dict]:
	runs = frappe.get_all(
		"Payfit Accounting Run",
		filters={"company": company, "period_start": ("between", [from_date, to_date])},
		fields=[
			"name",
			"title",
			"period_start",
			"status",
			"journal_entry",
			"payroll_summary",
			"total_debit",
			"line_count",
			"employee_count",
			"owner",
			"creation",
		],
		order_by="period_start desc",
	)
	payroll_summaries = {
		row.name: row.docstatus
		for row in frappe.get_all(
			"Payroll Summary",
			filters={"name": ("in", [run.payroll_summary for run in runs if run.payroll_summary])},
			fields=["name", "docstatus"],
		)
	}
	for run in runs:
		run.payroll_summary_docstatus = payroll_summaries.get(run.payroll_summary)
		run.owner_name = frappe.utils.get_fullname(run.owner)
	return runs
