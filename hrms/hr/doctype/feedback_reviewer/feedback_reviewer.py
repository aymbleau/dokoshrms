# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from hrms.hr.doctype.feedback_campaign.privacy import (
	anonymize_reviewer_row_dict,
	is_launched_anonymous_campaign,
)


class FeedbackReviewer(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		feedback: DF.Link | None
		parent: DF.Data
		parentfield: DF.Data
		parenttype: DF.Data
		relationship: DF.Literal["Manager", "Peer", "Subordinate", "External"]
		reviewer: DF.Link
		reviewer_name: DF.Data | None
		status: DF.Literal["Pending", "Submitted"]
	# end: auto-generated types

	def as_dict(self, *args, **kwargs):
		"""Remove reviewer details from a directly serialized launched anonymous roster row."""
		data = super().as_dict(*args, **kwargs)
		if self.parenttype == "Feedback Campaign" and is_launched_anonymous_campaign(self.parent):
			return anonymize_reviewer_row_dict(data)
		return data

	pass
