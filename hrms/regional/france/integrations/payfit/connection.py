# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""@dokos: connection health, setup checklist and overview of a PayFit connection."""

from typing import TYPE_CHECKING

import frappe
from frappe import _
from frappe.utils import add_days, add_months, get_first_day, getdate, now_datetime, pretty_date, today

from hrms.regional.france.integrations.payfit.client import PayfitClient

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
		return {"status": "Error", "message": connection.last_health_message}

	message = _("Connected — scopes: {0}").format(data.get("scope") or "-")
	connection.db_set(
		{
			"company_id": data["company_id"],
			"last_health_status": "OK",
			"last_health_check": now_datetime(),
			"last_health_message": message,
		}
	)
	return {"status": "OK", "message": message, "company_id": data["company_id"]}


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


def get_overview(connection: "PayfitConnection") -> dict:
	company = connection.company
	this_month = getdate(get_first_day(today()))
	runs = get_runs(company, add_months(this_month, -11), this_month)

	year_start = this_month.replace(month=1)
	booked = [run for run in runs if run.status != "Cancelled"]
	ytd_total = sum(run.total_debit or 0 for run in booked if getdate(run.period_start) >= year_start)

	synced_recently = frappe.db.count(
		"Payfit Absence Sync",
		{"company": company, "status": "Synced", "last_synced_at": (">=", add_days(today(), -30))},
	)
	failures = frappe.get_all(
		"Payfit Absence Sync",
		filters={"company": company, "status": "Failed"},
		fields=["name", "employee", "employee_name", "payfit_type", "from_date", "to_date", "error"],
		order_by="from_date desc",
		limit=10,
	)
	failed_count = frappe.db.count("Payfit Absence Sync", {"company": company, "status": "Failed"})

	return {
		"setup": get_setup_status(connection),
		"currency": frappe.get_cached_value("Company", company, "default_currency"),
		"kpis": {
			"last_run": booked[0] if booked else None,
			"ytd_total": ytd_total,
			"leaves_synced": synced_recently,
			"absences_failed": failed_count,
		},
		"runs": runs,
		"failures": failures,
		"leave_sync_enabled": connection.enable_leave_sync,
		"last_leave_sync": connection.last_leave_sync,
	}
