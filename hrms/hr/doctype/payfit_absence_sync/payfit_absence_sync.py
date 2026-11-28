# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class PayfitAbsenceSync(Document):
	def autoname(self):
		abbr = frappe.get_cached_value("Company", self.company, "abbr")
		# a leave pushed from Dokos has no PayFit id until the job created the absence
		key = self.payfit_absence_id or f"DOKOS-{self.leave_application}"
		self.name = f"PAYFIT-{abbr}-{key}"
