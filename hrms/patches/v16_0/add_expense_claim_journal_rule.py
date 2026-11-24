# @dokos: route existing companies' Expense Claims to their purchase journal.
# Only future GL entries get the journal: past entries keep theirs, because they may
# already be part of a closed period or a filed FEC.
import frappe

from hrms.overrides.company import add_expense_claim_journal_rule


def execute():
	for company in frappe.get_all("Company", pluck="name"):
		add_expense_claim_journal_rule(company)
