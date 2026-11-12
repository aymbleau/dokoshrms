# Copyright (c) 2018, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt


import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr, flt, get_datetime, get_link_to_form, getdate

from hrms.hr.utils import get_formatted_value, update_employee_work_history


class EmployeeTransfer(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from hrms.hr.doctype.employee_property_history.employee_property_history import (
			EmployeePropertyHistory,
		)

		amended_from: DF.Link | None
		company: DF.Link | None
		create_new_employee_id: DF.Check
		department: DF.Link | None
		employee: DF.Link
		employee_name: DF.Data | None
		new_company: DF.Link | None
		new_employee_id: DF.Link | None
		reallocate_leaves: DF.Check
		transfer_date: DF.Date
		transfer_details: DF.Table[EmployeePropertyHistory]
	# end: auto-generated types

	def before_submit(self):
		if getdate(self.transfer_date) > getdate():
			frappe.throw(
				_("Employee Transfer cannot be submitted before Transfer Date"),
				frappe.DocstatusTransitionError,
			)

	def on_submit(self):
		employee = frappe.get_doc("Employee", self.employee)
		if self.create_new_employee_id:
			new_employee = frappe.copy_doc(employee)
			new_employee.name = None
			new_employee.employee_number = None
			new_employee = update_employee_work_history(
				new_employee, self.transfer_details, date=self.transfer_date
			)
			if self.new_company and self.company != self.new_company:
				new_employee.internal_work_history = []
				new_employee.date_of_joining = self.transfer_date
				new_employee.company = self.new_company
			# move user_id to new employee before insert
			if employee.user_id and not self.validate_user_in_details():
				new_employee.user_id = employee.user_id
				employee.db_set("user_id", "")
			new_employee.insert()
			self.db_set("new_employee_id", new_employee.name)
			# relieve the old employee
			employee.db_set("relieving_date", self.transfer_date)
			employee.db_set("status", "Left")
		else:
			employee = update_employee_work_history(employee, self.transfer_details, date=self.transfer_date)
			if self.new_company and self.company != self.new_company:
				employee.company = self.new_company
				employee.date_of_joining = self.transfer_date
			employee.save()

	def on_cancel(self):
		employee = frappe.get_doc("Employee", self.employee)
		if self.create_new_employee_id:
			# @dokos: undo the transfer instead of asking to delete the new employee first. The deletion
			# was impossible: this submitted transfer links to the new employee.
			self.check_old_employee_unchanged(employee)
			user_id = self.remove_new_employee()
			if user_id:
				employee.user_id = user_id
			# mark the employee as active
			employee.status = "Active"
			employee.relieving_date = None  # @dokos
		else:
			self.check_transferred_values_unchanged(employee)  # @dokos
			employee = update_employee_work_history(
				employee, self.transfer_details, date=self.transfer_date, cancel=True
			)
		if self.new_company != self.company:
			employee.company = self.company
		employee.save()

	# @dokos: guards for the automatic undo on cancel.
	def check_transferred_values_unchanged(self, employee):
		"""Refuse the cancellation when an employee field no longer holds the value set by this transfer."""
		meta = frappe.get_meta("Employee")
		conflicts = []
		for item in self.transfer_details:
			field = meta.get_field(item.fieldname)
			if field and not is_same_value(employee.get(item.fieldname), item.new, field.fieldtype):
				conflicts.append(_(field.label or field.fieldname))
		if self.new_company and self.new_company != self.company and employee.company != self.new_company:
			conflicts.append(_(meta.get_label("company")))
		self.throw_if_conflicts(employee.name, conflicts)

	def check_old_employee_unchanged(self, employee):
		"""Refuse the cancellation when the relieved employee was changed after this transfer."""
		meta = frappe.get_meta("Employee")
		conflicts = []
		if employee.status != "Left":
			conflicts.append(_(meta.get_label("status")))
		if not employee.relieving_date or getdate(employee.relieving_date) != getdate(self.transfer_date):
			conflicts.append(_(meta.get_label("relieving_date")))
		self.throw_if_conflicts(employee.name, conflicts)

	def throw_if_conflicts(self, employee, conflicts):
		if conflicts:
			frappe.throw(
				_(
					"Employee {0} was changed after this transfer ({1}). Create a new transfer instead of cancelling this one."
				).format(employee, ", ".join(conflicts)),
				title=_("Cannot cancel the transfer"),
			)

	def remove_new_employee(self) -> str | None:
		"""Delete the employee created by this transfer, if it has no records yet.

		Returns the user moved to the new employee by this transfer, to give it back.
		"""
		if not self.new_employee_id or not frappe.db.exists("Employee", self.new_employee_id):
			return None

		new_employee = frappe.get_doc("Employee", self.new_employee_id)
		used_by = self.get_new_employee_records(new_employee)
		if used_by:
			frappe.throw(
				_(
					"Employee {0} is already used in: {1}. Create a transfer back instead of cancelling this one."
				).format(get_link_to_form("Employee", new_employee.name), ", ".join(used_by)),
				title=_("Cannot cancel the transfer"),
			)

		user_id = new_employee.user_id if not self.validate_user_in_details() else None

		self.db_set("new_employee_id", None)
		for user_permission in frappe.get_all(
			"User Permission", filters={"allow": "Employee", "for_value": new_employee.name}, pluck="name"
		):
			frappe.delete_doc("User Permission", user_permission, ignore_permissions=True)
		frappe.delete_doc("Employee", new_employee.name, ignore_permissions=True)
		return user_id

	def get_new_employee_records(self, new_employee) -> list[str]:
		"""Doctypes of the records linked to the new employee, apart from this transfer."""
		from frappe.model.delete_doc import get_dynamic_linked_docs, get_linked_docs

		ignored = {"User Permission"}
		doctypes = []
		for link in get_linked_docs(new_employee) + get_dynamic_linked_docs(new_employee):
			doctype = link["reference_doctype"]
			if doctype in ignored or (doctype == self.doctype and link["reference_docname"] == self.name):
				continue
			if _(doctype) not in doctypes:
				doctypes.append(_(doctype))
		return doctypes

	def validate_user_in_details(self):
		for item in self.transfer_details:
			if item.fieldname == "user_id" and item.new != item.current:
				return True
		return False


# @dokos
def is_same_value(current, expected, fieldtype) -> bool:
	"""Compare an employee value with a value stored as text in the transfer details."""
	expected = get_formatted_value(expected, fieldtype)
	if fieldtype == "Date":
		return (getdate(current) if current else None) == expected
	if fieldtype == "Datetime":
		return (get_datetime(current) if current else None) == expected
	if fieldtype in ("Currency", "Float", "Int", "Check", "Percent"):
		return flt(current) == flt(expected)
	return cstr(current) == cstr(expected)
