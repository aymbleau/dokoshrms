# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from hrms.hr.utils import validate_active_employee


class ProfessionalReview(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		company: DF.Link | None
		department: DF.Link | None
		employee: DF.Link
		employee_name: DF.Data | None
		interviewer: DF.Link
		review_date: DF.Date
	# end: auto-generated types

	def validate(self):
		if self.is_new():
			validate_active_employee(self.employee)
			validate_active_employee(self.interviewer)

		employee = frappe.db.get_value(
			"Employee", self.employee, ["employee_name", "company", "department"], as_dict=True
		)
		self.employee_name = employee.employee_name
		self.company = employee.company
		self.department = employee.department
