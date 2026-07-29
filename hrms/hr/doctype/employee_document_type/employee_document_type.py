# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class EmployeeDocumentType(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		description: DF.SmallText | None
		document_type: DF.Data
		has_expiry: DF.Check
		is_mandatory: DF.Check
		retention_months: DF.Int
		side: DF.Literal["Employee", "Employer"]
	# end: auto-generated types

	pass
