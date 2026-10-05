# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""@dokos: desk endpoints of the PayFit connection form."""

import datetime

import frappe
from frappe import _
from frappe.utils import getdate

from hrms.regional.france.integrations.payfit import absences, accounting, connection, employees


def get_connection(company: str, ptype: str = "write"):
	doc = frappe.get_doc("Payfit Connection", company)
	doc.check_permission(ptype)
	return doc


@frappe.whitelist()
def test_connection(company: str) -> dict:
	return connection.test_connection(get_connection(company))


@frappe.whitelist()
def load_accounts(company: str) -> dict:
	return accounting.load_accounts(get_connection(company))


@frappe.whitelist()
def fetch_employees(company: str) -> dict:
	return employees.fetch_employees(get_connection(company))


@frappe.whitelist()
def fetch_absence_types(company: str) -> dict:
	return absences.fetch_absence_types(get_connection(company))


@frappe.whitelist()
def get_overview(company: str) -> dict:
	return connection.get_overview(get_connection(company, "read"))


@frappe.whitelist()
def get_runs(company: str, year: int) -> dict:
	"""The runs of a year, keyed by month number, for the month picker."""
	get_connection(company, "read")
	year = int(year)
	runs = connection.get_runs(company, datetime.date(year, 1, 1), datetime.date(year, 12, 1))
	by_month = {}
	for run in sorted(runs, key=lambda run: run.creation):
		# a month regenerated after a cancellation keeps its latest run
		by_month[getdate(run.period_start).month] = run
	return by_month


@frappe.whitelist(methods=["POST"])
def create_accounting_run(company: str, year: int, month: int) -> str:
	frappe.has_permission("Payfit Accounting Run", "create", throw=True)
	return accounting.create_accounting_run(get_connection(company, "read"), int(year), int(month))


@frappe.whitelist(methods=["POST"])
def sync_leaves(company: str, from_date: str | None = None, to_date: str | None = None) -> None:
	doc = get_connection(company)
	# the job submits leave applications on the user's behalf
	frappe.has_permission("Leave Application", "submit", throw=True)
	if not doc.company_id:
		frappe.throw(_("Test the PayFit connection first"))
	if from_date and to_date and getdate(from_date) > getdate(to_date):
		frappe.throw(_("The start date must be before the end date"))

	frappe.enqueue(
		run_leave_sync,
		queue="long",
		job_id=f"payfit_leave_sync::{company}",
		deduplicate=True,
		company=company,
		from_date=from_date,
		to_date=to_date,
		user=frappe.session.user,
	)


def run_leave_sync(company: str, from_date: str | None, to_date: str | None, user: str) -> None:
	try:
		summary = absences.sync_absences(frappe.get_doc("Payfit Connection", company), from_date, to_date)
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title=f"PayFit leave synchronisation failed for {company}")
		frappe.publish_realtime(
			"payfit_leave_sync", {"company": company, "error": _("The synchronisation failed")}, user=user
		)
		return

	frappe.publish_realtime(
		"payfit_leave_sync",
		{"company": company, "summary": summary, "message": absences.format_summary(summary)},
		user=user,
		after_commit=True,
	)


@frappe.whitelist(methods=["POST"])
def submit_journal_entry(run: str) -> None:
	run_doc = frappe.get_doc("Payfit Accounting Run", run)
	run_doc.check_permission("read")
	journal_entry = run_doc.journal_entry
	if not journal_entry:
		frappe.throw(_("This run has no journal entry"))
	frappe.get_doc("Journal Entry", journal_entry).submit()
