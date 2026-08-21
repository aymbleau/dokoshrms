# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class TrainingPlanItem(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		actual_cost: DF.Currency
		employee: DF.Link | None
		employee_name: DF.Data | None
		estimated_cost: DF.Currency
		parent: DF.Data
		parentfield: DF.Data
		parenttype: DF.Data
		status: DF.Literal["Planned", "Scheduled", "Completed", "Cancelled"]
		training_event: DF.Link | None
		training_program: DF.Link | None
		training_request: DF.Link | None
	# end: auto-generated types

	pass
