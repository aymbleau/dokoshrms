# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""@dokos: turn a PayFit payroll month into a journal entry and a payroll summary.

PayFit's ``accounting-v2`` export returns one line per employee x account. Party
accounts (Receivable/Payable, e.g. 421 net salaries) keep one journal entry line per
employee; every other account is aggregated. Each month is recorded in a
``Payfit Accounting Run`` so it cannot be generated twice and so the connection can
show what was booked.
"""

import datetime
from typing import TYPE_CHECKING

import frappe
from frappe import _
from frappe.utils import add_months, flt, get_first_day, get_last_day, getdate, today

from hrms.hr.doctype.hr_integration_log.hr_integration_log import record_run
from hrms.regional.france.integrations.payfit.client import PayfitClient
from hrms.regional.france.integrations.payfit.connection import PROVIDER
from hrms.regional.france.integrations.payfit.employees import (
	EmployeeIndex,
	get_contract_employees,
)

if TYPE_CHECKING:
	from erpnext.accounts.doctype.journal_entry.journal_entry import JournalEntry

	from hrms.hr.doctype.payfit_connection.payfit_connection import PayfitConnection

PARTY_ACCOUNT_TYPES = ("Receivable", "Payable")


def normalize_account_number(number) -> str:
	"""Canonical form of a French chart-of-accounts number.

	PayFit returns 7-digit numbers (``6411000``) while Dokos pads them with trailing
	zeros (``64110000000000000000``). Stripping trailing zeros gives a width-independent
	key (``6411``) that matches both.
	"""
	return str(number).rstrip("0") or "0"


def get_period_start(year: int, month: int) -> datetime.date:
	try:
		period_start = datetime.date(int(year), int(month), 1)
	except (TypeError, ValueError):
		frappe.throw(_("Invalid month {0}/{1}").format(month, year))
	if period_start > getdate(get_first_day(today())):
		frappe.throw(_("PayFit payroll cannot be generated for a future month"))
	return period_start


def get_active_run(company: str, period_start: datetime.date) -> str | None:
	return frappe.db.get_value(
		"Payfit Accounting Run",
		{"company": company, "period_start": period_start, "status": ("!=", "Cancelled")},
		"name",
	)


def create_accounting_run(connection: "PayfitConnection", year: int, month: int) -> str:
	"""Book the PayFit payroll of a month: draft journal entry, payroll summary and run."""
	period_start = get_period_start(year, month)
	if existing := get_active_run(connection.company, period_start):
		frappe.throw(
			_("The PayFit payroll of {0} has already been generated: {1}").format(
				period_start.strftime("%m/%Y"),
				frappe.utils.get_link_to_form("Payfit Accounting Run", existing),
			)
		)
	if not connection.cost_center:
		frappe.throw(_("Set the default cost center in the Accounting tab first"))

	entries = PayfitClient(connection).accounting(period_start.year, period_start.month)
	if not entries:
		frappe.throw(
			_("PayFit returned no accounting entries for {0}").format(period_start.strftime("%m/%Y"))
		)

	account_map = resolve_accounts(connection, entries)
	employee_map = resolve_employees(connection, entries, account_map)
	journal_entry = make_journal_entry(connection, period_start, entries, account_map, employee_map)
	payroll_summary = make_payroll_summary(journal_entry, period_start)

	run_name = frappe.db.get_value(
		"Payfit Accounting Run", {"company": connection.company, "period_start": period_start}
	)
	run = (
		frappe.get_doc("Payfit Accounting Run", run_name)
		if run_name
		else frappe.new_doc("Payfit Accounting Run")
	)
	run.update(
		{
			"company": connection.company,
			"period_start": period_start,
			"title": journal_entry.title,
			"status": "Draft",
			"journal_entry": journal_entry.name,
			"payroll_summary": payroll_summary,
			"total_debit": journal_entry.total_debit,
			"total_credit": journal_entry.total_credit,
			"payfit_entry_count": len(entries),
			"line_count": len(journal_entry.accounts),
			"employee_count": len({ref for entry in entries if (ref := employee_ref(entry))}),
		}
	)
	run.save()
	record_run(
		connection.company,
		PROVIDER,
		"Payroll",
		"Success",
		_("{0}: draft journal entry of {1} lines").format(journal_entry.title, len(journal_entry.accounts)),
		reference=("Journal Entry", journal_entry.name),
	)
	return run.name


def make_journal_entry(
	connection: "PayfitConnection",
	period_start: datetime.date,
	entries: list[dict],
	account_map: dict[str, dict],
	employee_map: dict[str, str],
) -> "JournalEntry":
	"""Insert the draft journal entry of the month, one line per group."""
	title = _("Payroll {0}").format(period_start.strftime("%m/%Y"))
	journal_entry = frappe.new_doc("Journal Entry")
	journal_entry.voucher_type = "Journal Entry"
	journal_entry.company = connection.company
	journal_entry.posting_date = get_last_day(period_start)
	journal_entry.title = title
	journal_entry.user_remark = _("PayFit payroll accounting — {0}").format(period_start.strftime("%m/%Y"))
	if connection.accounting_journal:
		journal_entry.accounting_journal = connection.accounting_journal

	precision = frappe.get_precision("Journal Entry Account", "debit_in_account_currency") or 2
	for group in group_entries(entries, account_map, employee_map).values():
		net = flt(group["debit"]) - flt(group["credit"])
		# A zero-net group would give a line with both sides at zero, which is rejected.
		if not flt(net, precision):
			continue
		line = {
			"account": group["account"],
			"cost_center": connection.cost_center,
			"debit_in_account_currency": net if net > 0 else 0,
			"credit_in_account_currency": -net if net < 0 else 0,
			"user_remark": group["remark"],
		}
		if group.get("party"):
			line["party_type"] = "Employee"
			line["party"] = group["party"]
		journal_entry.append("accounts", line)

	if not journal_entry.get("accounts"):
		frappe.throw(
			_(
				"PayFit accounting entries for {0} produced no postable lines (all balances net to zero)"
			).format(period_start.strftime("%m/%Y"))
		)

	journal_entry.insert()
	# Journal Entry.validate() overrides the title of new documents, so restore ours.
	journal_entry.db_set("title", title)
	return journal_entry


def make_payroll_summary(journal_entry: "JournalEntry", period_start: datetime.date) -> str | None:
	"""Declare the payroll liabilities of the month for the cash flow forecast."""
	from erpnext.accounts.doctype.payroll_summary.payroll_summary import get_lines_from_journal_entry

	lines = get_lines_from_journal_entry(journal_entry.name)
	if not lines:
		return None

	payroll_summary = frappe.new_doc("Payroll Summary")
	payroll_summary.update(
		{
			"company": journal_entry.company,
			"period_start": period_start,
			"payroll_provider": "PayFit",
			"journal_entry": journal_entry.name,
		}
	)
	for line in lines:
		payroll_summary.append("lines", line)
	payroll_summary.insert()
	return payroll_summary.name


# ---------------------------------------------------------------------------
# resolution
# ---------------------------------------------------------------------------


def resolve_accounts(connection: "PayfitConnection", entries: list[dict]) -> dict[str, dict]:
	"""Map PayFit account numbers to Dokos accounts through the mapping table only.

	Returns ``{payfit_account_id: {"name", "account_type"}}`` and throws, listing every
	unmapped number, when one is missing.
	"""
	mapped = {
		normalize_account_number(row.payfit_account): row.account
		for row in connection.account_mappings
		if row.payfit_account and row.account
	}

	mapping: dict[str, dict] = {}
	missing: set[str] = set()
	for entry in entries:
		account_id = str(entry.get("accountId") or "")
		if not account_id or account_id in mapping:
			continue
		target = mapped.get(normalize_account_number(account_id))
		row = (
			frappe.db.get_value("Account", target, ["name", "account_type"], as_dict=True) if target else None
		)
		if row:
			mapping[account_id] = {"name": row.name, "account_type": row.account_type}
		else:
			missing.add(account_id)

	if missing:
		frappe.throw(
			_(
				"These PayFit account numbers are not mapped to a Dokos account for {0}: {1}. "
				"Map them in the Accounting tab of the PayFit connection."
			).format(connection.company, ", ".join(sorted(missing)))
		)
	return mapping


def employee_ref(entry: dict) -> str | None:
	"""Stable employee key of a payroll line: the contract, else the name."""
	ref = entry.get("contractId") or entry.get("employeeFullName")
	return str(ref) if ref else None


def resolve_employees(
	connection: "PayfitConnection", entries: list[dict], account_map: dict[str, dict]
) -> dict[str, str]:
	"""Map the party lines to employees, keyed by :func:`employee_ref`.

	The contract links of the connection come first, then the PayFit name. Every line
	that cannot be resolved is reported in a single error.
	"""
	party_entries = [
		entry
		for entry in entries
		if account_map.get(str(entry.get("accountId")), {}).get("account_type") in PARTY_ACCOUNT_TYPES
	]
	if not party_entries:
		return {}

	contracts = get_contract_employees(connection)
	index = EmployeeIndex(connection.company)

	mapping: dict[str, str] = {}
	unresolved: dict[tuple, dict] = {}
	for entry in party_entries:
		contract_id = str(entry["contractId"]) if entry.get("contractId") else None
		employee_name = entry.get("employeeFullName")
		employee = contracts.get(contract_id) if contract_id else None
		if not employee and employee_name:
			employee, _method = index.match(name=employee_name)

		ref = employee_ref(entry)
		if employee and ref:
			mapping[ref] = employee
			continue

		account = account_map[str(entry.get("accountId"))]["name"]
		unresolved.setdefault(
			(account, contract_id, employee_name),
			{"account": account, "contract_id": contract_id, "employee_name": employee_name},
		)

	if unresolved:
		throw_unresolved_employees(connection.company, list(unresolved.values()))
	return mapping


def throw_unresolved_employees(company: str, unresolved: list[dict]) -> None:
	rows = []
	for item in unresolved:
		name = frappe.utils.escape_html(item["employee_name"] or _("(name absent)"))
		contract_id = frappe.utils.escape_html(item["contract_id"] or _("(absent)"))
		account = frappe.utils.escape_html(item["account"])
		rows.append(_("{0} — PayFit contract: {1} — account {2}").format(name, contract_id, account))

	frappe.throw(
		_(
			"These PayFit payroll lines could not be matched to an employee of {0}. "
			"Link their PayFit contract to an employee in the Employees tab of the PayFit connection, then retry:"
		).format(frappe.utils.escape_html(company))
		+ "<br><br>"
		+ "<br>".join(rows)
	)


def group_entries(
	entries: list[dict], account_map: dict[str, dict], employee_map: dict[str, str]
) -> dict[tuple, dict]:
	"""Aggregate PayFit lines per (account, employee) for party accounts, per account otherwise."""
	grouped: dict[tuple, dict] = {}
	for entry in entries:
		account = account_map[str(entry.get("accountId"))]
		is_party = account["account_type"] in PARTY_ACCOUNT_TYPES
		party = employee_map.get(employee_ref(entry)) if is_party else None

		group = grouped.setdefault(
			(account["name"], party),
			{"account": account["name"], "party": party, "debit": 0.0, "credit": 0.0, "remark": ""},
		)
		group["debit"] += flt(entry.get("debit"))
		group["credit"] += flt(entry.get("credit"))
		if not group["remark"]:
			group["remark"] = line_remark(entry, party_account=is_party)
	return grouped


def line_remark(entry: dict, party_account: bool = False) -> str:
	parts = []
	if party_account and entry.get("employeeFullName"):
		parts.append(entry["employeeFullName"])
	for code in entry.get("analyticCodes") or []:
		if value := code.get("value") or code.get("code"):
			parts.append(f"{code.get('type', '')}: {value}".strip(": "))
	return " | ".join(parts)


# ---------------------------------------------------------------------------
# setup helper
# ---------------------------------------------------------------------------


def load_accounts(connection: "PayfitConnection") -> dict:
	"""Add the accounts of the last closed PayFit payroll to the mapping table.

	New rows are pre-filled with the company account carrying the same number, when
	exactly one does; the user reviews them before saving.
	"""
	period = add_months(get_first_day(today()), -1)
	entries = PayfitClient(connection).accounting(period.year, period.month)
	if not entries:
		frappe.throw(_("PayFit returned no payroll for {0}").format(period.strftime("%m/%Y")))

	candidates: dict[str, list[str]] = {}
	for account in frappe.get_all(
		"Account",
		filters={"company": connection.company, "is_group": 0, "account_number": ("is", "set")},
		fields=["name", "account_number"],
	):
		candidates.setdefault(normalize_account_number(account.account_number), []).append(account.name)

	known = {normalize_account_number(row.payfit_account) for row in connection.account_mappings}
	added = 0
	for entry in entries:
		account_id = str(entry.get("accountId") or "")
		key = normalize_account_number(account_id)
		if not account_id or key in known:
			continue
		known.add(key)
		matches = candidates.get(key) or []
		connection.append(
			"account_mappings",
			{
				"payfit_account": account_id,
				"payfit_label": entry.get("accountLabel") or entry.get("accountName"),
				"account": matches[0] if len(matches) == 1 else None,
			},
		)
		added += 1

	connection.save()
	unmapped = sum(1 for row in connection.account_mappings if not row.account)
	return {"added": added, "total": len(connection.account_mappings), "unmapped": unmapped}


# ---------------------------------------------------------------------------
# journal entry events
# ---------------------------------------------------------------------------


def _get_run(journal_entry: str):
	name = frappe.db.get_value("Payfit Accounting Run", {"journal_entry": journal_entry}, "name")
	return frappe.get_doc("Payfit Accounting Run", name) if name else None


def on_journal_entry_submit(doc, method=None):
	if not (run := _get_run(doc.name)):
		return
	run.db_set("status", "Submitted")
	if run.payroll_summary and frappe.db.get_value("Payroll Summary", run.payroll_summary, "docstatus") == 0:
		payroll_summary = frappe.get_doc("Payroll Summary", run.payroll_summary)
		payroll_summary.flags.ignore_permissions = True
		payroll_summary.submit()


def on_journal_entry_cancel(doc, method=None):
	if not (run := _get_run(doc.name)):
		return
	run.db_set("status", "Cancelled")
	if run.payroll_summary and frappe.db.get_value("Payroll Summary", run.payroll_summary, "docstatus") == 1:
		payroll_summary = frappe.get_doc("Payroll Summary", run.payroll_summary)
		payroll_summary.flags.ignore_permissions = True
		payroll_summary.cancel()


def on_journal_entry_trash(doc, method=None):
	"""Release the month when its draft journal entry is deleted."""
	if not (run := _get_run(doc.name)):
		return
	payroll_summary = run.payroll_summary
	run.db_set({"status": "Cancelled", "journal_entry": None, "payroll_summary": None})
	if payroll_summary and frappe.db.get_value("Payroll Summary", payroll_summary, "docstatus") == 0:
		frappe.delete_doc("Payroll Summary", payroll_summary, ignore_permissions=True)
