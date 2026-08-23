# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class TalentPool(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from hrms.hr.doctype.talent_pool_member.talent_pool_member import TalentPoolMember

		description: DF.SmallText | None
		designation: DF.Link | None
		is_active: DF.Check
		job_family: DF.Data | None
		members: DF.Table[TalentPoolMember]
		pool_name: DF.Data
	# end: auto-generated types

	def validate(self):
		self.validate_duplicate_members()

	def validate_duplicate_members(self):
		seen = set()
		for row in self.members:
			if row.job_applicant in seen:
				frappe.throw(
					_("Candidate {0} is already a member of this pool.").format(
						frappe.bold(row.applicant_name or row.job_applicant)
					),
					title=_("Duplicate Member"),
				)
			seen.add(row.job_applicant)
