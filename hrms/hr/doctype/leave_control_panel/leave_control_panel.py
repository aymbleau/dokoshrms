# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt


import frappe
from frappe import _, msgprint
from frappe.model.document import Document
from frappe.utils import cint, comma_and, cstr, flt


class LeaveControlPanel(Document):
	def validate_fields(self, employees: list):
		fields = []
		if self.dates_based_on == "Leave Period":
			fields.append("leave_period")
		elif self.dates_based_on == "Joining Date":
			fields.append("to_date")
		else:
			self.validate_from_to_dates("from_date", "to_date")
			fields.extend(["from_date", "to_date"])

		if self.allocate_based_on_leave_policy:
			fields.append("leave_policy")
		else:
			fields.extend(["leave_type", "no_of_days"])

		for f in fields:
			if not self.get(f):
				frappe.throw(_("{0} is required").format(self.meta.get_label(f)))
		if not employees:
			frappe.throw(_("No employee(s) selected"))

	@frappe.whitelist()
	def allocate_leave(self, employees: list):
		self.validate_fields(employees)
		if self.allocate_based_on_leave_policy:
			return self.create_leave_policy_assignments(employees)
		return self.create_leave_allocations(employees)

	def create_leave_allocations(self, employees: list) -> dict:
		from_date, to_date = self.get_from_to_date()
		failure = []
		success = []
		savepoint = "before_allocation_submission"

		for employee in employees:
			try:
				frappe.db.savepoint(savepoint)
				allocation = frappe.new_doc("Leave Allocation")
				allocation.employee = employee
				allocation.leave_type = self.leave_type
				allocation.from_date = from_date or frappe.db.get_value(
					"Employee", employee, "date_of_joining"
				)
				allocation.to_date = to_date
				allocation.carry_forward = cint(self.carry_forward)
				allocation.new_leaves_allocated = flt(self.no_of_days)
				allocation.insert()
				allocation.submit()
				success.append(employee)
			except Exception as e:
				frappe.db.rollback(save_point=savepoint)
				allocation.log_error(f"Leave Allocation failed for employee {employee}")
				failure.append(employee)

		self.notify_status("Leave Allocation", failure, success)
		return {"failed": failure, "success": success}

	def create_leave_policy_assignments(self, employees: list) -> dict:
		from_date, to_date = self.get_from_to_date()
		assignment_based_on = None if self.dates_based_on == "Custom Range" else self.dates_based_on
		failure = []
		success = []
		savepoint = "before_assignment_submission"

		for employee in employees:
			try:
				frappe.db.savepoint(savepoint)
				assignment = frappe.new_doc("Leave Policy Assignment")
				assignment.employee = employee
				assignment.assignment_based_on = assignment_based_on
				assignment.leave_policy = self.leave_policy
				assignment.effective_from = from_date or frappe.db.get_value(
					"Employee", employee, "date_of_joining"
				)
				assignment.effective_to = to_date
				assignment.leave_period = self.get("leave_period")
				assignment.carry_forward = self.carry_forward
				assignment.save()
				assignment.submit()
				success.append(employee)
			except Exception:
				frappe.db.rollback(save_point=savepoint)
				assignment.log_error(f"Leave Policy Assignment failed for employee {employee}")
				failure.append(employee)

		self.notify_status("Leave Policy Assignment", failure, success)
		return {"failed": failure, "success": success}

	def get_from_to_date(self):
		if self.dates_based_on == "Joining Date":
			return None, self.to_date
		elif self.dates_based_on == "Leave Period" and self.leave_period:
			return frappe.db.get_value("Leave Period", self.leave_period, ["from_date", "to_date"])
		else:
			return self.from_date, self.to_date

	def notify_status(self, doctype: str, failure: list, success: list) -> None:
		frappe.clear_messages()

		msg = ""
		title = ""
		if failure:
			msg += _("Failed to create/submit {0} for employees:").format(doctype)
			msg += " " + comma_and(failure, False) + "<hr>"
			msg += (
				_("Check {0} for more details")
				.format("<a href='/app/List/Error Log?reference_doctype={0}'>{1}</a>")
				.format(doctype, _("Error Log"))
			)

			if success:
				title = _("Partial Success")
				msg += "<hr>"
			else:
				title = _("Creation Failed")
		else:
			title = _("Success")

		if success:
			msg += _("Successfully created {0} records for:").format(doctype)
			msg += " " + comma_and(success, False)

		if failure:
			indicator = "orange" if success else "red"
		else:
			indicator = "green"

		msgprint(
			msg,
			indicator=indicator,
			title=title,
			is_minimizable=True,
		)

	@frappe.whitelist()
	def get_employees(self, advanced_filters: list) -> list:
		from_date, to_date = self.get_from_to_date()

		if to_date and (from_date or self.dates_based_on == "Joining Date"):
			if all_employees := frappe.get_list(
				"Employee",
				filters=self.get_filters() + advanced_filters,
				fields=["name", "employee", "employee_name", "company", "department", "date_of_joining"],
			):
				return self.get_employees_without_allocations(all_employees, from_date, to_date)

		return []

	def get_employees_without_allocations(
		self, all_employees: list, from_date: str, to_date: str
	) -> list:
		Allocation = frappe.qb.DocType("Leave Allocation")
		Employee = frappe.qb.DocType("Employee")

				values.append(self.get(field))

		condition_str = " and " + " and ".join(conditions) if len(conditions) else ""

		e = frappe.db.sql(
			"select name from tabEmployee where status='Active' {condition}".format(
				condition=condition_str
			),
			tuple(values),
		)

		return e

	def validate_values(self):
		for f in ["from_date", "to_date", "leave_type", "no_of_days"]:
			if not self.get(f):
				frappe.throw(_("{0} is required").format(self.meta.get_label(f)))
		self.validate_from_to_dates("from_date", "to_date")

	@frappe.whitelist()
	def allocate_leave(self):
		self.validate_values()
		leave_allocated_for = []
		employees = self.get_employees()
		if not employees:
			frappe.throw(_("No employee found"))

		for d in self.get_employees():
			try:
				la = frappe.new_doc("Leave Allocation")
				la.set("__islocal", 1)
				la.employee = cstr(d[0])
				la.employee_name = frappe.db.get_value("Employee", cstr(d[0]), "employee_name")
				la.leave_type = self.leave_type
				la.from_date = self.from_date
				la.to_date = self.to_date
				la.carry_forward = cint(self.carry_forward)
				la.new_leaves_allocated = flt(self.no_of_days)
				la.docstatus = 1
				la.save()
				leave_allocated_for.append(d[0])
			except Exception:
				pass
		if leave_allocated_for:
			msgprint(_("Leaves Allocated Successfully for {0}").format(comma_and(leave_allocated_for)))
