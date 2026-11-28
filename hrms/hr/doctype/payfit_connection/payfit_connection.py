# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

from urllib.parse import urlparse

import frappe
from frappe import _
from frappe.model.document import Document


class PayfitConnection(Document):
	def validate(self):
		self.validate_unique_rows("account_mappings", "payfit_account", _("PayFit account {0}"))
		self.validate_unique_rows("employee_mappings", "payfit_contract_id", _("PayFit contract {0}"))
		self.validate_unique_rows("absence_types", "payfit_type", _("Absence type {0}"))
		self.validate_pushed_leave_types()
		self.validate_accounts()
		self.validate_urls()

	def validate_unique_rows(self, table: str, fieldname: str, label: str):
		seen = set()
		for row in self.get(table):
			value = (row.get(fieldname) or "").strip()
			row.set(fieldname, value)
			if value in seen:
				frappe.throw(_("Row {0}: {1} is listed twice").format(row.idx, label.format(value)))
			seen.add(value)

	def validate_pushed_leave_types(self):
		# a leave is pushed with the one PayFit type its leave type is mapped to
		seen = {}
		for row in self.absence_types:
			if not row.push_to_payfit:
				continue
			if row.ignore or not row.leave_type:
				row.push_to_payfit = 0
				continue
			if row.leave_type in seen:
				frappe.throw(
					_("Row {0}: leave type {1} is already pushed to PayFit as {2}").format(
						row.idx, row.leave_type, seen[row.leave_type]
					)
				)
			seen[row.leave_type] = row.payfit_type

	def validate_accounts(self):
		for row in self.account_mappings:
			if row.account and frappe.get_cached_value("Account", row.account, "company") != self.company:
				frappe.throw(
					_("Row {0}: account {1} does not belong to {2}").format(
						row.idx, row.account, self.company
					)
				)

	def validate_urls(self):
		# The API key is sent to these URLs: only PayFit hosts may receive it.
		for fieldname in ("base_url", "introspect_url"):
			url = urlparse(self.get(fieldname) or "")
			host = url.hostname or ""
			if url.scheme != "https" or not (host == "payfit.com" or host.endswith(".payfit.com")):
				frappe.throw(
					_("{0} must be an https address on payfit.com").format(_(self.meta.get_label(fieldname)))
				)
