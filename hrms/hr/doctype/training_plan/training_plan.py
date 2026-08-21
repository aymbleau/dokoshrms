# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate


class TrainingPlan(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from hrms.hr.doctype.training_plan_item.training_plan_item import TrainingPlanItem

		budget_utilisation: DF.Percent
		committed_amount: DF.Currency
		company: DF.Link
		currency: DF.Link | None
		fiscal_year: DF.Link | None
		from_date: DF.Date
		items: DF.Table[TrainingPlanItem]
		plan_name: DF.Data
		remaining_budget: DF.Currency
		spent_amount: DF.Currency
		status: DF.Literal["Draft", "Active", "Closed"]
		to_date: DF.Date
		total_budget: DF.Currency
	# end: auto-generated types

	def validate(self):
		self.validate_period()
		self.calculate_budget()

	def validate_period(self):
		if getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(_("To Date cannot be before From Date."), title=_("Invalid Period"))

	def calculate_budget(self):
		"""Roll the plan lines up into the budget figures.

		Cancelled lines consume nothing. Committed and spent are tracked separately
		because a line is committed when it is planned and spent only once it has
		actually been delivered — the remaining envelope has to respect both, so it
		is measured against whichever is larger rather than their sum, which would
		double-count a delivered line.
		"""
		live_items = [item for item in self.items if item.status != "Cancelled"]

		self.committed_amount = sum(flt(item.estimated_cost) for item in live_items)
		self.spent_amount = sum(flt(item.actual_cost) for item in live_items)

		consumed = max(flt(self.committed_amount), flt(self.spent_amount))
		self.remaining_budget = flt(self.total_budget) - consumed
		self.budget_utilisation = (consumed / flt(self.total_budget)) * 100 if flt(self.total_budget) else 0

	def on_update(self):
		self.sync_linked_requests()

	def sync_linked_requests(self):
		"""Stamp the plan onto the requests it takes on, and move them to Planned.

		Uses db_set rather than a full save: `status` sits at permlevel 1 so an HR User
		editing the plan would otherwise be blocked from advancing the request.
		"""
		linked = {item.training_request for item in self.items if item.training_request}
		if not linked:
			return

		for request in linked:
			doc = frappe.get_doc("Training Request", request)
			if doc.training_plan != self.name:
				doc.db_set("training_plan", self.name, update_modified=False)
			if doc.status == "Approved":
				doc.db_set("status", "Planned", update_modified=False)
