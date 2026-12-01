# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt


from itertools import groupby

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.mapper import get_mapped_doc
from frappe.model.workflow import get_workflow_name
from frappe.query_builder.functions import Sum
from frappe.utils import cstr, flt, get_link_to_form, today

import erpnext
from erpnext.accounts.doctype.repost_accounting_ledger.repost_accounting_ledger import (
	validate_docs_for_voucher_types,
)
from erpnext.accounts.doctype.sales_invoice.services.pos import get_bank_cash_account
from erpnext.accounts.general_ledger import (
	make_gl_entries,
	make_reverse_gl_entries,  # @dokos: reverse_gl_entries() reverses what was actually posted
)
from erpnext.accounts.utils import (
	create_gain_loss_journal,
	unlink_ref_doc_from_payment_entries,
)
from erpnext.controllers.accounts_controller import AccountsController

import hrms
from hrms.hr.utils import set_employee_name, share_doc_with_approver, validate_active_employee
from hrms.mixins.pwa_notifications import PWANotificationsMixin


class InvalidExpenseApproverError(frappe.ValidationError):
	pass


class ExpenseApproverIdentityError(frappe.ValidationError):
	pass


SELF_SERVICE_ROLES = {"Employee", "Employee Self Service"}


class MismatchError(frappe.ValidationError):
	pass


class ExpenseClaim(AccountsController, PWANotificationsMixin):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from hrms.hr.doctype.expense_claim_advance.expense_claim_advance import ExpenseClaimAdvance
		from hrms.hr.doctype.expense_claim_detail.expense_claim_detail import ExpenseClaimDetail
		from hrms.hr.doctype.expense_taxes_and_charges.expense_taxes_and_charges import ExpenseTaxesandCharges

		advances: DF.Table[ExpenseClaimAdvance]
		amended_from: DF.Link | None
		approval_status: DF.Literal["Draft", "Approved", "Rejected", "Cancelled"]
		bank_or_cash_account: DF.Link | None
		base_grand_total: DF.Currency
		base_total_advance_amount: DF.Currency
		base_total_claimed_amount: DF.Currency
		base_total_sanctioned_amount: DF.Currency
		base_total_taxes_and_charges: DF.Currency
		clearance_date: DF.Date | None
		company: DF.Link
		cost_center: DF.Link | None
		currency: DF.Link
		delivery_trip: DF.Link | None
		department: DF.Link | None
		employee: DF.Link
		employee_name: DF.Data | None
		exchange_rate: DF.Float
		expense_approver: DF.Link | None
		expenses: DF.Table[ExpenseClaimDetail]
		gain_loss_account: DF.Link | None
		grand_total: DF.Currency
		is_paid: DF.Check
		mode_of_payment: DF.Link | None
		naming_series: DF.Literal["HR-EXP-.YYYY.-"]
		payable_account: DF.Link | None
		posting_date: DF.Date
		project: DF.Link | None
		remark: DF.SmallText | None
		status: DF.Literal["Draft", "Paid", "Partially Paid", "Unpaid", "Rejected", "Submitted", "Cancelled"]
		task: DF.Link | None
		taxes: DF.Table[ExpenseTaxesandCharges]
		total_advance_amount: DF.Currency
		total_amount_reimbursed: DF.Currency
		total_claimed_amount: DF.Currency
		total_exchange_gain_loss: DF.Currency
		total_sanctioned_amount: DF.Currency
		total_taxes_and_charges: DF.Currency
		vehicle_log: DF.Link | None
	# end: auto-generated types

	def onload(self):
		self.set_onload(
			"self_expense_approval_not_allowed",
			frappe.db.get_single_value("HR Settings", "prevent_self_expense_approval"),
		)

	def after_insert(self):
		self.notify_approver()

	def validate(self):
		validate_active_employee(self.employee)
		self.validate_employee_scope()
		set_employee_name(self)
		self.set_company_currency_if_multi_currency_disabled()
		self.validate_sanctioned_amount()
		self.validate_linked_expenses()  # @dokos
		self.calculate_total_amount()
		self.validate_advances()
		self.set_expense_account(validate=True)
		self.set_payable_account()  # @dokos
		self.set_cost_center()  # @dokos
		self.set_default_accounting_dimension()
		self.calculate_taxes()
		self.set_status()
		self.validate_company_and_department()
		if self.task and not self.project:
			self.project = frappe.db.get_value("Task", self.task, "project")

		if flt(self.grand_total) > 0 and self.total_advance_amount:
			self.is_paid = 0

	def set_status(self, update=False):
		status = {"0": "Draft", "1": "Submitted", "2": "Cancelled"}[cstr(self.docstatus or 0)]

		precision = self.precision("grand_total")

		if self.docstatus == 1:
			if self.approval_status == "Approved":
				if (
					# set as paid
					self.is_paid
					or (
						flt(self.total_sanctioned_amount) > 0
						and (
							# grand total is reimbursed
							(flt(self.grand_total, precision) == flt(self.total_amount_reimbursed, precision))
							# grand total (to be paid) is 0 since linked advances already cover the claimed amount
							or (flt(self.grand_total, precision) == 0)
						)
					)
				):
					status = "Paid"
				elif flt(self.total_sanctioned_amount) > 0:
					if flt(self.total_amount_reimbursed, precision) > 0:
						status = "Partially Paid"
					else:
						status = "Unpaid"
			elif self.approval_status == "Rejected":
				status = "Rejected"

		if update:
			self.db_set("status", status)
			self.publish_update()
			self.notify_update()
		else:
			self.status = status

	def validate_employee_scope(self):
		if not self.employee:
			return

		employee_company, employee_user = frappe.db.get_value(
			"Employee", self.employee, ["company", "user_id"]
		)
		if not self.company:
			self.company = employee_company
		elif self.company != employee_company:
			frappe.throw(
				_("Employee {0} does not belong to company: {1}").format(self.employee, self.company),
				exc=MismatchError,
			)

		if self.flags.ignore_permissions:
			return

		# @dokos: decision workflow only. `_decide_request()` (hrms/api/dokosrh_workflows.py) runs
		# `_assert_can_approve()` first, which authorises the caller against the employee's
		# hierarchy scope, and only then sets this flag. The "Manager" role holds no write
		# DocPerm on Expense Claim, so without this a Manager deciding a team member's claim
		# dies with a 403 right after being authorised (FE-16, origin f472bcc61).
		#
		# `not self.is_new()` is the safety rail: the flag can only apply to a claim that
		# already exists, so it can never insert a claim on somebody else's behalf.
		if self.flags.ignore_employee_scope and not self.is_new():
			return

		if employee_user != frappe.session.user and not self.can_claim_for_others():
			frappe.throw(
				_("You are not allowed to create or modify an Expense Claim for Employee {0}").format(
					self.employee
				),
				frappe.PermissionError,
			)

	def can_claim_for_others(self):
		# write access from self-service roles is meant for the employee's own claims only
		roles_with_write = {
			perm.role
			for perm in frappe.get_meta(self.doctype).permissions
			if perm.write and not perm.permlevel
		}
		return bool((roles_with_write - SELF_SERVICE_ROLES) & set(frappe.get_roles()))

	def validate_company_and_department(self):
		if self.department:
			company = frappe.db.get_value("Department", self.department, "company")
			if company and self.company != company:
				frappe.throw(
					_("Department {0} does not belong to company: {1}").format(self.department, self.company),
					exc=MismatchError,
				)

	def validate_for_self_approval(self):
		self_expense_approval_not_allowed = frappe.db.get_single_value(
			"HR Settings", "prevent_self_expense_approval"
		)
		employee_user = frappe.db.get_value("Employee", self.employee, "user_id")
		if (
			self_expense_approval_not_allowed
			and employee_user == frappe.session.user
			and not get_workflow_name("Expense Claim")
		):
			frappe.throw(_("Self-approval for Expense Claims is not allowed"))

	def on_update(self):
		share_doc_with_approver(self, self.expense_approver)
		self.publish_update()
		self.notify_approval_status()
		self.update_linked_expenses()

	def on_trash(self):
		# @dokos FE-12: capture the Expenses before the child rows go away. They
		# are unreachable afterwards, and Expense refuses deletion while a Link
		# still points at it. A submitted claim is rejected by delete_doc before
		# reaching on_trash at all; the check keeps a cancelled one from claiming
		# Expenses it must keep.
		self.flags.fe12_expenses = (
			[d.expense for d in self.get("expenses") or [] if d.expense] if self.docstatus == 0 else []
		)

	def after_delete(self):
		self.publish_update()
		self.purge_linked_expenses()  # @dokos

	def on_discard(self):
		self.db_set("status", "Cancelled")
		self.db_set("approval_status", "Cancelled")

	def before_submit(self):
		self.validate_for_self_approval()
		self.validate_expense_receipts()

	def validate_expense_receipts(self):
		"""Validate that every expense line backed by an Expense has a receipt attached.

		This runs in before_submit so it applies regardless of how the claim is submitted
		(UI, API, direct .submit() call, etc.). The receipt lives on the Expense document,
		not on the Expense Claim Detail, because FE-12 creates one Expense per line.
		"""
		missing_lines = []
		for detail in self.get("expenses") or []:
			if not detail.expense:
				continue

			expense_receipt = frappe.db.get_value("Expense", detail.expense, "receipt")
			if not expense_receipt:
				missing_lines.append(str(detail.idx))

		if missing_lines:
			if len(missing_lines) == 1:
				msg = _("Cannot submit the expense claim: a receipt is missing for row {0}.").format(
					missing_lines[0]
				)
			else:
				msg = _("Cannot submit the expense claim: receipts are missing for rows {0}.").format(
					", ".join(missing_lines)
				)
			frappe.throw(msg, exc=frappe.ValidationError)

	def publish_update(self):
		employee_user = frappe.db.get_value("Employee", self.employee, "user_id", cache=True)
		hrms.refetch_resource("hrms:my_claims", employee_user)
		hrms.refetch_resource("hrms:team_claims")

	def set_payable_account(self):
		if self.is_paid:
			return

		company_account = frappe.get_cached_value(
			"Company", self.company, "default_expense_claim_payable_account"
		)
		# payable_account fetches the company default before validate runs: on a new claim, the
		# employee's own account replaces it.
		if self.is_new() and self.payable_account in (None, "", company_account):
			if employee_account := get_employee_payable_account(self.employee, self.company):
				self.payable_account = employee_account
				return

		if not self.payable_account:
			self.payable_account = company_account

	def set_cost_center(self):
		if not self.cost_center:
			self.cost_center = frappe.get_cached_value("Company", self.company, "cost_center")

	def on_submit(self):
		if self.approval_status == "Draft":
			frappe.throw(_("""Approval Status must be 'Approved' or 'Rejected'"""))

		# @dokos FE-12: first, so a bad line rolls the request back before any GL.
		self.submit_linked_expenses()
		self.update_task_and_project()
		self.make_gl_entries()
		update_reimbursed_amount(self)
		self.update_claimed_amount_in_employee_advance()
		self.create_exchange_gain_loss_je()
		self.update_unreconciled_amount()  # @dokos

	def update_unreconciled_amount(self):
		self.db_set(
			"unreconciled_amount", self.total_sanctioned_amount if self.is_paid else 0, update_modified=False
		)

	def on_update_after_submit(self):
		if self.check_if_fields_updated([], {"taxes": ("account_head",), "expenses": ()}):
			validate_docs_for_voucher_types(["Expense Claim"])
			self.repost_accounting_entries()

	def on_cancel(self):
		self.update_task_and_project()
		self.ignore_linked_doctypes = (
			"GL Entry",
			"Stock Ledger Entry",
			"Payment Ledger Entry",
			"Advance Payment Ledger Entry",
		)
		if self.payable_account:
			self.make_gl_entries(cancel=True)

		update_reimbursed_amount(self)

		self.update_claimed_amount_in_employee_advance()
		self.update_linked_expenses()
		self.publish_update()
		unlink_ref_doc_from_payment_entries(self)

	def update_linked_expenses(self):  # @dokos
		for expense in self.expenses:
			if expense.expense:
				frappe.get_doc("Expense", expense.expense).run_method("set_status")

	def submit_linked_expenses(self):  # @dokos
		"""Submit the Expense documents backing this claim's lines.

		FE-12 holds every Expense in DRAFT for as long as the claim is a draft.
		That is forced by the DocType, not a style choice: no Expense field
		carries ``allow_on_submit`` (so ``receipt`` can only be written on a
		draft), and Frappe rejects any write on a cancelled document
		("Cannot edit cancelled document"), which makes cancel -> edit -> submit
		impossible. The cascade therefore starts here, at submit time.

		Called first in ``on_submit`` so that a failing line aborts the request
		before ``make_gl_entries`` produces any accounting side effect.

		The ``docstatus == 0`` guard keeps an Expense submitted behind our back --
		the Desk lets its owner submit it -- from being submitted a second time,
		which would degrade into an update-after-submit and fail, no field being
		allow_on_submit.
		"""
		for d in self.get("expenses") or []:
			if not d.expense:
				continue

			expense = frappe.get_doc("Expense", d.expense)
			if expense.employee != self.employee or expense.company != self.company:
				frappe.throw(
					_("Row #{0}: Expense {1} does not belong to this employee or company.").format(
						d.idx, d.expense
					),
					exc=frappe.PermissionError,
				)

			if expense.docstatus == 0:
				# Document.submit() takes no keyword argument (`def submit(self)`),
				# so `submit(ignore_permissions=True)` raised TypeError on every
				# single claim submission. save() does accept it; submit() does not,
				# hence the flag.
				expense.flags.ignore_permissions = True
				expense.submit()

	def update_claimed_amount_in_employee_advance(self):
		for d in self.get("advances"):
			frappe.get_doc("Employee Advance", d.employee_advance).update_claimed_amount()

	def update_task_and_project(self):
		if self.task:
			task = frappe.get_doc("Task", self.task)

			ExpenseClaim = frappe.qb.DocType("Expense Claim")
			task.total_expense_claim = (
				frappe.qb.from_(ExpenseClaim)
				.select(Sum(ExpenseClaim.total_sanctioned_amount))
				.where(
					(ExpenseClaim.docstatus == 1)
					& (ExpenseClaim.project == self.project)
					& (ExpenseClaim.task == self.task)
				)
			).run()[0][0]

			task.save()

		for project in self.get_linked_projects():
			frappe.get_doc("Project", project).update_project()

	def get_linked_projects(self):
		projects = set()
		if self.project:
			projects.add(self.project)
		projects.update(expense.project for expense in self.expenses if expense.project)
		return projects

	def make_gl_entries(self, cancel=False):
		if cancel:  # @dokos
			self.reverse_gl_entries()
			return

		if flt(self.total_sanctioned_amount) > 0:
			expense_gl_entries = self.get_expense_gl_entries()  # @dokos
			make_gl_entries(expense_gl_entries)  # @dokos

			if self.is_paid and self.grand_total:  # @dokos
				bank_gl_entries = self.get_bank_gl_entries()  # @dokos
				make_gl_entries(bank_gl_entries)  # @dokos

	def reverse_gl_entries(self):  # @dokos
		"""Reverse what was actually posted, not what the current code would post today.

		Rebuilding the map on cancellation makes the reversal reflect the posting logic in
		force *now*, so any change between submission and cancellation yields a reversal that
		does not mirror its original. That is how the cancellation of an expense claim carrying
		included VAT ended up 8.16 EUR out of balance.

		Reverse one accounting entry number at a time so each source voucher keeps its own
		reversal voucher instead of the whole claim collapsing into a single one.
		"""
		gl_entry = frappe.qb.DocType("GL Entry")
		gl_entries = (
			frappe.qb.from_(gl_entry)
			.select("*")
			.where(gl_entry.voucher_type == self.doctype)
			.where(gl_entry.voucher_no == self.name)
			.where(gl_entry.is_cancelled == 0)
			.orderby(gl_entry.accounting_entry_number)
			.orderby(gl_entry.creation)
			.for_update()
		).run(as_dict=1)

		for _number, entries in groupby(gl_entries, key=lambda entry: entry.accounting_entry_number):
			make_reverse_gl_entries(gl_entries=list(entries))

	def get_gl_entries(self):  # @dokos for retro-compatibility
		return self.get_expense_gl_entries()

	def get_expense_gl_entries(self):  # @dokos
		gl_entry = []
		self.validate_account_details()

		# payable entry
		if self.grand_total:
			gl_entry.append(
				self.get_gl_dict(
					{
						"account": self.payable_account,
						"credit": self.base_grand_total,
						"credit_in_account_currency": self.grand_total,
						"credit_in_transaction_currency": self.grand_total,
						"against": ",".join([d.default_account for d in self.expenses]),
						"party_type": "Employee",
						"party": self.employee,
						"against_voucher_type": self.doctype,
						"against_voucher": self.name,
						"cost_center": self.cost_center,
						"project": self.project,
						"transaction_exchange_rate": self.exchange_rate,
					},
					account_currency=self.currency,
					item=self,
				)
			)

		# expense entries
		for data in self.expenses:
			# @dokos: when the tax is included in the sanctioned amount, the expense account
			# takes the net and the tax accounts take the rest (see add_tax_gl_entries).
			# Debiting the gross here would double-count the tax and unbalance the entry.
			# net_expense_amount is initialised to the sanctioned amount in calculate_taxes,
			# so it only differs when an included tax applies; the fallback covers documents
			# submitted before the field existed.
			net_amount = flt(data.net_expense_amount) or flt(data.sanctioned_amount)
			base_net_amount = flt(data.base_net_expense_amount) or flt(data.base_sanctioned_amount)

			gl_entry.append(
				self.get_gl_dict(
					{
						"account": data.default_account,
						"debit": base_net_amount,
						"debit_in_account_currency": net_amount,
						"debit_in_transaction_currency": net_amount,
						"against": self.employee,
						"cost_center": data.cost_center or self.cost_center,
						"project": data.project or self.project,
						"transaction_exchange_rate": self.exchange_rate,
					},
					account_currency=self.currency,
					item=data,
				)
			)

		# gl entry against advance
		for data in self.advances:
			if data.allocated_amount:
				gl_entry.append(
					self.get_gl_dict(
						{
							"account": data.advance_account,
							"credit": data.base_allocated_amount,
							"credit_in_account_currency": data.allocated_amount,
							"credit_in_transaction_currency": data.allocated_amount,
							"against": ",".join([d.default_account for d in self.expenses]),
							"party_type": "Employee",
							"party": self.employee,
							"against_voucher_type": data.reference_type,
							"against_voucher": data.reference_name,
							"advance_voucher_type": data.reference_type,
							"advance_voucher_no": data.reference_name,
							"transaction_exchange_rate": self.exchange_rate,
							"cost_center": self.cost_center,
							"project": self.project,
						},
						account_currency=self.currency,
					)
				)

		self.add_tax_gl_entries(gl_entry)
		return gl_entry

	def get_bank_gl_entries(self):  # @dokos
		gl_entry = []

		if self.is_paid and self.grand_total:
			# payment entry
			payment_account = get_bank_cash_account(self.mode_of_payment, self.company).get("account")
			gl_entry.append(
				self.get_gl_dict(
					{
						"account": payment_account,
						"credit": self.base_grand_total,
						"credit_in_account_currency": self.grand_total,
						"credit_in_transaction_currency": self.grand_total,
						"against": self.employee,
						"transaction_exchange_rate": self.exchange_rate,
						"cost_center": self.cost_center,
						"project": self.project,
					},
					account_currency=self.currency,
					item=self,
				)
			)

			gl_entry.append(
				self.get_gl_dict(
					{
						"account": self.payable_account,
						"party_type": "Employee",
						"party": self.employee,
						"against": payment_account,
						"debit": self.base_grand_total,
						"debit_in_account_currency": self.grand_total,
						"debit_in_transaction_currency": self.grand_total,
						"against_voucher": self.name,
						"against_voucher_type": self.doctype,
						"transaction_exchange_rate": self.exchange_rate,
						"cost_center": self.cost_center,
						"project": self.project,
					},
					account_currency=self.currency,
					item=self,
				)
			)

		return gl_entry

	def add_tax_gl_entries(self, gl_entries):
		# tax table gl entries
		for tax in self.get("taxes"):
			gl_entries.append(
				self.get_gl_dict(
					{
						"account": tax.account_head,
						"debit": tax.base_tax_amount,
						"debit_in_account_currency": tax.tax_amount,
						"debit_in_transaction_currency": tax.tax_amount,
						"against": self.employee,
						"cost_center": tax.cost_center or self.cost_center,
						"project": tax.project or self.project,
						"against_voucher_type": self.doctype,
						"against_voucher": self.name,
						"transaction_exchange_rate": self.exchange_rate,
					},
					account_currency=self.currency,
					item=tax,
				)
			)

	def set_default_accounting_dimension(self):
		from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
			get_checks_for_pl_and_bs_accounts,
		)

		for dim in get_checks_for_pl_and_bs_accounts():
			if dim.company != self.company:
				continue

			field = frappe.scrub(dim.fieldname)

			if self.meta.get_field(field):
				if not self.get(field) and dim.mandatory_for_bs:
					self.set(field, dim.default_dimension)

			for row in self.get("expenses") or []:
				if row.meta.get_field(field):
					if not row.get(field) and dim.mandatory_for_pl:
						row.set(field, dim.default_dimension)

	def create_exchange_gain_loss_je(self):
		if not self.advances:
			return

		per_advance_gain_loss = 0
		total_advance_exchange_gain_loss = 0
		for advance in self.advances:
			if advance.exchange_rate and advance.base_allocated_amount and self.base_total_advance_amount:
				allocated_amount_in_adv_exchange_rate = flt(advance.allocated_amount) * flt(
					advance.exchange_rate
				)
				per_advance_gain_loss += flt(
					(advance.base_allocated_amount - allocated_amount_in_adv_exchange_rate),
					self.precision("total_exchange_gain_loss"),
				)

				if per_advance_gain_loss:
					advance.db_set("exchange_gain_loss", per_advance_gain_loss)
					total_advance_exchange_gain_loss += per_advance_gain_loss
		if total_advance_exchange_gain_loss:
			gain_loss_account = frappe.get_cached_value("Company", self.company, "exchange_gain_loss_account")
			self.db_set(
				{
					"total_exchange_gain_loss": total_advance_exchange_gain_loss,
					"gain_loss_account": gain_loss_account,
				}
			)
			dr_or_cr = "credit" if self.total_exchange_gain_loss > 0 else "debit"
			reverse_dr_or_cr = "debit" if dr_or_cr == "credit" else "credit"

			je = create_gain_loss_journal(
				company=self.company,
				posting_date=today(),
				party_type="Employee",
				party=self.employee,
				party_account=self.payable_account,
				gain_loss_account=self.gain_loss_account,
				exc_gain_loss=self.total_exchange_gain_loss,
				dr_or_cr=dr_or_cr,
				reverse_dr_or_cr=reverse_dr_or_cr,
				ref1_dt=self.doctype,
				ref1_dn=self.name,
				ref1_detail_no=1,
				ref2_dt=self.doctype,
				ref2_dn=self.name,
				ref2_detail_no=1,
				cost_center=self.cost_center,
				dimensions={},
			)
			frappe.msgprint(
				_("All Exchange Gain/Loss amount of {0} has been booked through {1}").format(
					self.name,
					get_link_to_form("Journal Entry", je),
				)
			)

	def validate_account_details(self):
		for data in self.expenses:
			if not data.cost_center:
				frappe.throw(
					_("Row {0}: {1} is required in the expenses table to book an expense claim.").format(
						data.idx, frappe.bold(_("Cost Center"))
					)
				)

		for data in self.advances:
			self.validate_advance_linkage(data)

		if self.is_paid:
			if not self.mode_of_payment:
				frappe.throw(_("Mode of payment is required to make a payment").format(self.employee))

	def set_company_currency_if_multi_currency_disabled(self):
		if frappe.db.get_single_value("HR Settings", "enable_multi_currency_expense_claim"):
			return

		self.currency = erpnext.get_company_currency(self.company)
		self.exchange_rate = 1.0
		for advance in self.get("advances"):
			advance.exchange_rate = 1.0

	def calculate_total_amount(self):
		self.total_claimed_amount = 0
		self.total_sanctioned_amount = 0

		for d in self.get("expenses"):
			self.round_floats_in(d)

			if self.approval_status == "Rejected":
				d.sanctioned_amount = 0.0

			self.total_claimed_amount += flt(d.amount)
			self.total_sanctioned_amount += flt(d.sanctioned_amount)
			self.set_base_fields_amount(d, ["amount", "sanctioned_amount"])

		self.set_base_fields_amount(self, ["total_sanctioned_amount", "total_claimed_amount"])

	def set_base_fields_amount(self, doc, fields, exchange_rate=None):
		"""set values in base currency"""
		for f in fields:
			val = flt(
				flt(doc.get(f), doc.precision(f))
				* flt(exchange_rate if exchange_rate else self.exchange_rate),
				doc.precision("base_" + f),
			)
			doc.set("base_" + f, val)

	@frappe.whitelist()
	def calculate_taxes(self):
		# Initialize net expense amount based on sanctioned amount
		for d in self.expenses:
			d.net_expense_amount = d.sanctioned_amount

		self.total_taxes_and_charges = 0
		if self.set_taxes_manually:
			self.calculate_manual_taxes()
		else:
			self.auto_set_taxes()

		# @dokos: the net amount is what gets debited to the expense account when the tax is
		# included in the sanctioned amount, so it needs its company-currency counterpart.
		for d in self.expenses:
			self.set_base_fields_amount(d, ["net_expense_amount"])

		# @dokos: add_tax_gl_entries debits base_tax_amount, which auto_set_taxes never set --
		# the tax lines posted as zero and the entry went out of balance by the whole tax.
		# calculate_manual_taxes already does this; doing it here covers both paths.
		for tax in self.taxes:
			self.set_base_fields_amount(tax, ["tax_amount", "total"])

		self.calculate_total_claimed_amount()
		self.round_floats_in(self, ["total_taxes_and_charges"])

		if self.set_taxes_manually and self.tax_included:
			self.grand_total = flt(self.total_sanctioned_amount) - flt(self.total_advance_amount)
		elif self.taxes:
			self.grand_total = max(
				flt(self.total_sanctioned_amount), sum(tax.total for tax in self.taxes)
			) - flt(self.total_advance_amount)
		else:
			self.grand_total = (
				flt(self.total_sanctioned_amount)
				+ flt(self.total_taxes_and_charges)
				- flt(self.total_advance_amount)
			)

		self.round_floats_in(self, ["grand_total"])
		self.set_base_fields_amount(self, ["grand_total"])

	def calculate_total_claimed_amount(self):
		"""Include applicable taxes in the employee's claimed total."""
		claimed_total = 0

		if self.set_taxes_manually:
			tax_rate = sum(flt(tax.rate) for tax in self.taxes)
			for expense in self.expenses:
				claimed_total += flt(expense.amount)
				if not self.tax_included:
					claimed_total += flt(expense.amount) * tax_rate / 100
		else:
			for expense in self.expenses:
				amount = flt(expense.amount)
				claimed_total += amount
				if not expense.tax_template:
					continue

				tax_template = frappe.get_cached_doc(
					"Purchase Taxes and Charges Template", expense.tax_template
				)
				for tax in tax_template.taxes:
					if not tax.included_in_print_rate:
						claimed_total += amount * flt(tax.rate) / 100

		self.total_claimed_amount = flt(claimed_total, self.precision("total_claimed_amount"))
		self.set_base_fields_amount(self, ["total_claimed_amount"])

	def calculate_manual_taxes(self):
		for tax in self.taxes:
			self.round_floats_in(tax)

			if tax.rate:
				precision = self.get_tax_precision(tax)  # @dokos
				if self.tax_included:
					tax.tax_amount = flt(
						flt(self.total_sanctioned_amount)
						- (flt(self.total_sanctioned_amount) / (1 + flt(tax.rate / 100.0))),
						precision,
					)
					for d in self.expenses:
						d.net_expense_amount = flt(
							flt(d.sanctioned_amount) / (1 + flt(tax.rate / 100.0)),
							precision,
						)

					# @dokos: the expense lines debit the rounded nets, so the tax takes the
					# rest. Rounding it on its own left the entry unbalanced by a cent.
					if self.rounds_amounts_to_cents():
						tax.tax_amount = flt(
							flt(self.total_sanctioned_amount)
							- sum(flt(d.net_expense_amount) for d in self.expenses),
							precision,
						)

				else:
					tax.tax_amount = flt(flt(self.total_sanctioned_amount) * flt(tax.rate / 100), precision)

			self.total_taxes_and_charges += flt(tax.tax_amount)
			self.set_base_fields_amount(tax, ["tax_amount", "total"])

			tax.total = (
				flt(self.total_sanctioned_amount)
				if self.tax_included
				else self.total_taxes_and_charges + self.total_sanctioned_amount
			)

		self.grand_total = (
			flt(self.total_sanctioned_amount)
			+ flt(self.total_taxes_and_charges)
			- flt(self.total_advance_amount)
		)
		self.round_floats_in(self, ["grand_total"])
		self.set_base_fields_amount(self, ["grand_total"])

	def auto_set_taxes(self):  # @dokos
		self.set("taxes", [])
		for expense in self.expenses:
			if expense.tax_template:
				tax_template = frappe.get_cached_doc(
					"Purchase Taxes and Charges Template", expense.tax_template
				)
				for row in tax_template.taxes:
					if row.account_head not in [tax.account_head for tax in self.taxes]:
						self.append(
							"taxes",
							{
								"account_head": row.account_head,
								"rate": row.rate or 0.0,
								"tax_amount": row.tax_amount or 0.0,
								"cost_center": row.cost_center,
								"description": row.description,
								"total": 0.0,
							},
						)

					precision = self.get_tax_precision(row)  # @dokos
					if row.included_in_print_rate and row.rate:
						tax_amount = flt(
							(expense.sanctioned_amount or 0.0)
							- (expense.sanctioned_amount or 0.0) / (1 + (row.rate or 0.0) / 100.0),
							precision,
						)

						expense.net_expense_amount = flt(
							(expense.sanctioned_amount or 0.0) / (1 + row.rate / 100.0),
							precision,
						)

						# @dokos: net + tax must give back the sanctioned amount exactly.
						if self.rounds_amounts_to_cents():
							tax_amount = flt(
								(expense.sanctioned_amount or 0.0) - expense.net_expense_amount, precision
							)

						total = expense.sanctioned_amount or 0.0

					else:
						tax_amount = flt(expense.sanctioned_amount * row.rate / 100, precision)

						total = tax_amount + expense.sanctioned_amount

					for tax in self.taxes:
						if tax.account_head == row.account_head:
							tax.tax_amount += tax_amount
							tax.total += total

		# @dokos: summing per-expense amounts leaves float noise (53.550000000001).
		if self.rounds_amounts_to_cents():
			for tax in self.taxes:
				tax.tax_amount = flt(tax.tax_amount, 2)
				tax.total = flt(tax.total, 2)

		self.total_taxes_and_charges = sum(tax.tax_amount for tax in self.taxes)

	def rounds_amounts_to_cents(self) -> bool:  # @dokos
		"""French books are kept to the cent: the FEC and the accounting connectors
		(MyUnisoft) reject an entry whose lines carry a third decimal, even when it balances."""
		return erpnext.get_region(self.company) == "France"

	def get_tax_precision(self, tax_row) -> int:  # @dokos
		return 2 if self.rounds_amounts_to_cents() else tax_row.precision("tax_amount")

	def validate_advances(self):
		self.total_advance_amount = 0
		precision = self.precision("total_advance_amount")

		for d in self.get("advances"):
			self.validate_advance_row(d, precision)

			self.total_advance_amount += flt(d.allocated_amount)
			self.set_base_fields_amount(d, ["advance_paid", "unclaimed_amount"], d.exchange_rate)
			self.set_base_fields_amount(d, ["allocated_amount"])

		if self.total_advance_amount:
			self.validate_total_advance_amount(precision)

	def validate_advance_row(self, d, precision):
		advance_details = frappe.db.get_value(
			"Employee Advance",
			d.employee_advance,
			["employee", "currency", "advance_account", "paid_amount"],
			as_dict=True,
		)
		if not advance_details or self.employee != advance_details.employee:
			frappe.throw(_("Selected employee advance is not of employee {}").format(self.employee))

		validate_employee_advance_currency_and_account(self, d.employee_advance, advance_details)
		self.validate_advance_linkage(d)

		self.round_floats_in(d)
		if d.allocated_amount and flt(d.allocated_amount) > flt(
			flt(d.unclaimed_amount) - flt(d.return_amount), precision
		):
			frappe.throw(
				_("Row {0}# Allocated amount {1} cannot be greater than unclaimed amount {2}").format(
					d.idx, d.allocated_amount, d.unclaimed_amount
				)
			)

	def validate_advance_linkage(self, d):
		# advance_account and the payment reference are set by get_advances; a row added
		# without them cannot book its accounting entry against the advance
		if d.allocated_amount and not (d.advance_account and d.reference_type and d.reference_name):
			frappe.throw(
				_("Row {0}: {1}, {2} and {3} are required against advance {4}.").format(
					d.idx,
					frappe.bold(_("Advance Account")),
					frappe.bold(_("Reference Type")),
					frappe.bold(_("Reference Name")),
					frappe.bold(d.employee_advance),
				)
			)

	def validate_total_advance_amount(self, precision):
		self.round_floats_in(self, ["total_advance_amount"])
		amount_with_taxes = flt(
			(flt(self.total_sanctioned_amount, precision) + flt(self.total_taxes_and_charges, precision)),
			precision,
		)
		self.set_base_fields_amount(self, ["total_advance_amount"])

		if flt(self.total_advance_amount, precision) > amount_with_taxes:
			frappe.throw(_("Total advance amount cannot be greater than total sanctioned amount"))

	def validate_sanctioned_amount(self):
		for d in self.get("expenses"):
			if flt(d.sanctioned_amount) > flt(d.amount):
				frappe.throw(
					_("Sanctioned Amount cannot be greater than Claim Amount in Row {0}.").format(d.idx)
				)

	def validate_linked_expenses(self):  # @dokos
		"""Server-side boundary on ``Expense Claim Detail.expense`` (FE-12).

		The field is read_only in the DocType, but the generic SPA form dialog
		sends Link columns back (``save_area_doc`` only filters on editable
		fieldtype), so this is what stops a client from attaching another
		employee's Expense — or an Expense already claimed elsewhere — to this
		claim. Desk rows without a link are unaffected.
		"""
		for d in self.get("expenses"):
			if not d.expense:
				continue

			expense = frappe.db.get_value("Expense", d.expense, ["employee", "company"], as_dict=True)
			if not expense:
				frappe.throw(
					_("Row #{0}: Expense {1} does not exist.").format(d.idx, d.expense),
					exc=frappe.LinkValidationError,
				)

			if expense.employee != self.employee or expense.company != self.company:
				frappe.throw(
					_("Row #{0}: Expense {1} does not belong to this employee or company.").format(
						d.idx, d.expense
					),
					exc=frappe.PermissionError,
				)

			if not self.name:
				continue

			already_used = frappe.db.exists(
				"Expense Claim Detail",
				{
					"expense": d.expense,
					"parenttype": "Expense Claim",
					"parent": ("!=", self.name),
					"docstatus": ("!=", 2),
				},
			)
			if already_used:
				frappe.throw(
					_("Row #{0}: Expense {1} is already used by another expense claim.").format(
						d.idx, d.expense
					)
				)

	def purge_linked_expenses(self):  # @dokos
		"""Delete the DRAFT Expenses backing a DELETED DRAFT claim, receipts included.

		``after_delete`` used to clean up nothing, so dropping a draft left its
		Expenses -- and their private receipt blobs -- behind. Only docstatus 0 is
		removed, and that is not a shortcut: it is the state FE-12 holds them in,
		it is the only state ``delete_doc`` accepts without a cancel first, and a
		submitted Expense belongs to real accounting history.

		Anything still referenced by another line, or no longer a draft, is left
		untouched, so this can never remove an Expense it does not exclusively own.
		"""
		for expense_name in self.flags.pop("fe12_expenses", None) or []:
			if frappe.db.exists("Expense Claim Detail", {"expense": expense_name, "docstatus": ("!=", 2)}):
				continue
			if frappe.db.get_value("Expense", expense_name, "docstatus") != 0:
				continue
			frappe.delete_doc("Expense", expense_name, ignore_permissions=True)

	def set_expense_account(self, validate=False):
		for expense in self.expenses:
			if not expense.default_account or not validate:
				expense.default_account = get_expense_claim_account(expense.expense_type, self.company)[
					"account"
				]

			if not expense.tax_template or not validate:  # @dokos
				expense.tax_template = get_tax_template(expense.expense_type, self.company)


def update_reimbursed_amount(doc):
	total_amount_reimbursed = get_total_reimbursed_amount(doc)

	doc.total_amount_reimbursed = total_amount_reimbursed
	frappe.db.set_value("Expense Claim", doc.name, "total_amount_reimbursed", total_amount_reimbursed)

	doc.set_status(update=True)


def get_total_reimbursed_amount(doc):
	if doc.is_paid:
		# No need to check for cancelled state here as it will anyways update status as cancelled
		return doc.grand_total
	else:
		JournalEntryAccount = frappe.qb.DocType("Journal Entry Account")
		amount_via_jv = frappe.db.get_value(
			"Journal Entry Account",
			{"reference_name": doc.name, "docstatus": 1},
			Sum(
				JournalEntryAccount.debit_in_account_currency - JournalEntryAccount.credit_in_account_currency
			),
		)

		amount_via_payment_entry = frappe.db.get_value(
			"Payment Entry Reference",
			{
				"reference_name": doc.name,
				"advance_voucher_type": None,
				"docstatus": 1,
			},
			[{"SUM": "allocated_amount"}],
		)

		return flt(amount_via_jv) + flt(amount_via_payment_entry)


def get_outstanding_amount_for_claim(claim):
	precision = frappe.get_precision("Expense Claim", "grand_total")

	if isinstance(claim, str):
		claim = frappe.db.get_value(
			"Expense Claim",
			claim,
			(
				"total_sanctioned_amount",
				"total_taxes_and_charges",
				"total_amount_reimbursed",
				"total_advance_amount",
				"grand_total",
			),
			as_dict=True,
		)

	outstanding_amt = (
		flt(claim.total_sanctioned_amount)
		+ (
			flt(claim.total_taxes_and_charges)
			if (flt(claim.total_sanctioned_amount) != flt(claim.grand_total))
			else 0.0
		)
		- flt(claim.total_amount_reimbursed)
		- flt(claim.total_advance_amount)
	)

	return flt(outstanding_amt, precision)


@frappe.whitelist()
def get_expense_claim_account_and_cost_center(expense_claim_type: str, company: str) -> dict:
	data = get_expense_claim_account(expense_claim_type, company)
	cost_center = erpnext.get_default_cost_center(company)

	return {"account": data.get("account"), "cost_center": cost_center}


@frappe.whitelist()
def get_expense_claim_account(expense_claim_type: str, company: str) -> dict:
	account = frappe.db.get_value(
		"Expense Claim Account", {"parent": expense_claim_type, "company": company}, "default_account"
	)
	if not account:
		frappe.throw(
			_("Set the default account for the {0} {1}").format(
				frappe.bold(_("Expense Claim Type")),
				get_link_to_form("Expense Claim Type", expense_claim_type),
			)
		)

	return {"account": account}


def get_tax_template(expense_claim_type, company):
	return frappe.db.get_value(
		"Expense Claim Account", {"parent": expense_claim_type, "company": company}, "tax_template"
	)


# @dokos
@frappe.whitelist()
def get_expense_claim_tax_account(expense_claim_type: str, company: str) -> dict:
	template = frappe.db.get_value(
		"Expense Claim Account", {"parent": expense_claim_type, "company": company}, "tax_template"
	)
	if not template:
		frappe.throw(
			_("Set a default tax template for the {0} {1}").format(
				frappe.bold(_("Expense Claim Type")),
				get_link_to_form("Expense Claim Type", expense_claim_type),
			)
		)

	doc = frappe.get_cached_doc("Purchase Taxes and Charges Template", template)
	accounts = [(row.account_head, row.rate) for row in doc.taxes]

	return {"accounts": accounts}


# @dokos


def validate_employee_advance_currency_and_account(
	expense_claim: Document, employee_advance: str, advance_details: dict | None = None
) -> None:
	if advance_details is None:
		advance_details = frappe.db.get_value(
			"Employee Advance",
			{"name": employee_advance, "employee": expense_claim.employee},
			["currency", "advance_account", "paid_amount"],
			as_dict=True,
		)
	if not advance_details:
		return

	if expense_claim.currency and advance_details.currency != expense_claim.currency:
		frappe.throw(
			_(
				"Employee Advance {0} is in currency {1} and can only be claimed in an Expense Claim of the same currency. This Expense Claim is in {2}."
			).format(
				frappe.bold(employee_advance),
				frappe.bold(advance_details.currency),
				frappe.bold(expense_claim.currency),
			)
		)

	paid_amount = flt(advance_details.paid_amount)
	redo_payment_msg = _(
		"Cancel the Payment Entry made against it, correct the advance account to be of type Receivable, and create a new Payment Entry."
	)

	account_type = frappe.db.get_value("Account", advance_details.advance_account, "account_type")
	if account_type != "Receivable":
		if paid_amount:
			frappe.throw(
				_(
					"Employee Advance {0} is linked to account {1}, which is not of type Receivable. {2}"
				).format(
					frappe.bold(employee_advance),
					frappe.bold(advance_details.advance_account),
					redo_payment_msg,
				)
			)
		frappe.throw(
			_(
				"Employee Advance {0} is linked to account {1}, which is not of type Receivable. Please correct the account type before making a payment against it."
			).format(frappe.bold(employee_advance), frappe.bold(advance_details.advance_account))
		)

	# the account may have been switched back to Receivable after the payment was made
	# while it was Payable, that entry is still recorded with a negative amount
	if paid_amount and not frappe.db.exists(
		"Advance Payment Ledger Entry",
		{
			"against_voucher_type": "Employee Advance",
			"against_voucher_no": employee_advance,
			"event": "Submit",
			"delinked": 0,
			"amount": (">", 0),
		},
	):
		frappe.throw(
			_(
				"Employee Advance {0}'s payment does not match its Receivable account. This can happen if the account's type was changed after the payment was made. {1}"
			).format(frappe.bold(employee_advance), redo_payment_msg)
		)


@frappe.whitelist()
def get_advances(expense_claim: str | dict | Document, advance_id: str | None = None):
	import json

	if isinstance(expense_claim, str):
		expense_claim = frappe._dict(json.loads(expense_claim))
	expense_claim_doc = frappe.get_doc(expense_claim)
	frappe.has_permission("Employee", "read", expense_claim_doc.employee, throw=True)
	expense_claim_doc.advances = []

	advance = frappe.qb.DocType("Employee Advance")

	query = frappe.qb.from_(advance).select(
		advance.name,
		advance.purpose,
		advance.posting_date,
		advance.paid_amount,
		advance.claimed_amount,
		advance.return_amount,
		advance.advance_account,
		advance.currency,
	)

	if not advance_id:
		query = query.where(
			(advance.docstatus == 1)
			& (advance.employee == expense_claim_doc.employee)
			& (advance.paid_amount > 0)
			& (advance.status.notin(["Claimed", "Returned", "Partly Claimed and Returned"]))
		)
		# advance can only be adjusted in its own currency
		if expense_claim_doc.currency:
			query = query.where(advance.currency == expense_claim_doc.currency)
	else:
		query = query.where((advance.name == advance_id) & (advance.employee == expense_claim_doc.employee))
		validate_employee_advance_currency_and_account(expense_claim_doc, advance_id)

	advances = query.run(as_dict=True)

	for advance in advances:
		get_expense_claim_advances(expense_claim_doc, advance)
	return expense_claim_doc.advances


@frappe.whitelist()
def get_expense_claim(employee_advance: str | dict) -> Document:
	frappe.has_permission("Employee Advance", "read", employee_advance, throw=True)
	if isinstance(employee_advance, str):
		employee_advance = frappe.get_doc("Employee Advance", employee_advance)

	company = employee_advance.company
	default_cost_center = frappe.get_cached_value("Company", company, "cost_center")

	expense_claim = frappe.new_doc("Expense Claim")
	expense_claim.company = company
	expense_claim.currency = employee_advance.currency
	expense_claim.employee = employee_advance.employee
	expense_claim.payable_account = (
		get_default_payable_account(company, employee_advance.employee)
		if employee_advance.currency == erpnext.get_company_currency(company)
		else None
	)
	expense_claim.cost_center = default_cost_center
	expense_claim.is_paid = 1 if flt(employee_advance.paid_amount) else 0
	get_expense_claim_advances(expense_claim, employee_advance)
	return expense_claim


@frappe.whitelist()
def get_default_payable_account(company: str, employee: str | None = None) -> str | None:
	frappe.has_permission("Company", "read", company, throw=True)
	if employee and not frappe.has_permission("Employee", "read", employee):
		employee = None

	return (
		get_employee_payable_account(employee, company)
		or frappe.get_cached_value("Company", company, "default_expense_claim_payable_account")
		or frappe.get_cached_value("Company", company, "default_payroll_payable_account")
	)


def get_employee_payable_account(employee: str | None, company: str) -> str | None:
	"""Return the employee's own expense claim payable account, if it belongs to `company`."""
	if not employee:
		return None

	account = frappe.db.get_value("Employee", employee, "expense_claim_payable_account")
	if account and frappe.get_cached_value("Account", account, "company") == company:
		return account


def get_expense_claim_advances(expense_claim, employee_advance):
	advance_payments = frappe.get_all(
		"Advance Payment Ledger Entry",
		filters={
			"company": expense_claim.company,
			"against_voucher_type": "Employee Advance",
			"against_voucher_no": employee_advance.name,
			"event": "Submit",
			"delinked": False,
			"amount": [">", 0],
		},
		fields=["voucher_type", "voucher_no", "amount", "base_amount", "exchange_rate", "creation"],
	)

	if not advance_payments:
		return

	advance_payments.sort(key=lambda x: x.get("creation"))
	advance_payment_voucher_nos = [payment["voucher_no"] for payment in advance_payments]

	# one payment voucher can pay several advances, so count only claims against this advance
	ec = frappe.qb.DocType("Expense Claim")
	eca = frappe.qb.DocType("Expense Claim Advance")
	claimed_payments = (
		frappe.qb.from_(ec)
		.join(eca)
		.on(ec.name == eca.parent)
		.select(eca.reference_type, eca.reference_name, Sum(eca.allocated_amount).as_("claimed_amount"))
		.where(
			(eca.employee_advance == employee_advance.name)
			& (eca.reference_name.isin(advance_payment_voucher_nos))
			& (ec.approval_status == "Approved")
			& (ec.docstatus == 1)
		)
		.groupby(eca.reference_type, eca.reference_name)
	).run(as_dict=True)

	claimed_map = {(d.reference_type, d.reference_name): flt(d.claimed_amount) for d in claimed_payments}

	for advance in advance_payments:
		paid_amount = flt(advance["amount"])
		claimed_amount = claimed_map.get((advance["voucher_type"], advance["voucher_no"]), 0)
		unclaimed_amount = paid_amount - claimed_amount
		return_amount = flt(employee_advance.return_amount)
		allocated_amount = get_allocation_amount(
			paid_amount=(paid_amount), claimed_amount=(claimed_amount), return_amount=(return_amount)
		)

		expense_claim.append(
			"advances",
			{
				"advance_account": employee_advance.advance_account,
				"employee_advance": employee_advance.name,
				"posting_date": employee_advance.posting_date,
				"advance_paid": paid_amount,
				"base_advance_paid": flt(advance["base_amount"]),
				"unclaimed_amount": unclaimed_amount,
				"allocated_amount": allocated_amount,
				"return_amount": return_amount,
				"exchange_rate": advance["exchange_rate"],
				"reference_type": advance["voucher_type"],
				"reference_name": advance["voucher_no"],
			},
		)


def update_payment_for_expense_claim(doc, method=None):
	"""
	Updates payment/reimbursed amount in Expense Claim
	on Payment Entry/Journal Entry cancellation/submission
	"""
	if doc.doctype == "Payment Entry" and not (doc.payment_type == "Pay" and doc.party):
		return

	doctype_field_map = {
		"Journal Entry": ["accounts", "reference_type"],
		"Payment Entry": ["references", "reference_doctype"],
		"Unreconcile Payment": ["allocations", "reference_doctype"],
	}

	payment_table, doctype_field = doctype_field_map[doc.doctype]

	for d in doc.get(payment_table):
		if d.get(doctype_field) == "Expense Claim" and d.reference_name:
			expense_claim = frappe.get_doc("Expense Claim", d.reference_name)
			update_reimbursed_amount(expense_claim)

			if doc.doctype == "Payment Entry":
				update_outstanding_amount_in_payment_entry(expense_claim, d.name)


def update_outstanding_amount_in_payment_entry(expense_claim: dict, pe_reference: str):
	"""updates outstanding amount back in Payment Entry reference"""
	# TODO: refactor convoluted code after erpnext payment entry becomes extensible
	outstanding_amount = get_outstanding_amount_for_claim(expense_claim)
	frappe.db.set_value("Payment Entry Reference", pe_reference, "outstanding_amount", outstanding_amount)


def validate_expense_claim_in_jv(doc, method=None):
	"""Validates Expense Claim amount in Journal Entry"""
	if doc.voucher_type == "Exchange Gain Or Loss":
		return

	for d in doc.accounts:
		if d.reference_type == "Expense Claim":
			outstanding_amt = get_outstanding_amount_for_claim(d.reference_name)
			if d.debit and (d.debit > outstanding_amt):
				frappe.throw(
					_(
						"Row No {0}: Amount cannot be greater than the Outstanding Amount against Expense Claim {1}. Outstanding Amount is {2}"
					).format(d.idx, d.reference_name, outstanding_amt)
				)


@frappe.whitelist()
def make_expense_claim_for_delivery_trip(
	source_name: str, target_doc: str | Document | None = None
) -> Document:
	doc = get_mapped_doc(
		"Delivery Trip",
		source_name,
		{"Delivery Trip": {"doctype": "Expense Claim", "field_map": {"name": "delivery_trip"}}},
		target_doc,
	)

	return doc


@frappe.whitelist()
def get_allocation_amount(
	paid_amount: str | float | None = None,
	claimed_amount: str | float | None = None,
	return_amount: str | float | None = None,
	unclaimed_amount: str | float | None = None,
) -> float | None:
	if unclaimed_amount is not None and return_amount is not None:
		return flt(unclaimed_amount) - flt(return_amount)
	elif paid_amount is not None and claimed_amount is not None and return_amount is not None:
		return flt(paid_amount) - (flt(claimed_amount) + flt(return_amount))
	else:
		frappe.throw(_("Invalid parameters provided. Please pass the required arguments."))
