# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Permission-checked record endpoints."""

import frappe

from hrms.api.security_utils import _assert_record_access


@frappe.whitelist()
def get_record_comments(doctype: str, name: str) -> list[dict]:
	"""Comment timeline for a record page, oldest first.

	Leaner than ``frappe.desk.form.load.get_docinfo`` (which also bundles
	attachments, versions and assignments); posting reuses Frappe's own
	``frappe.desk.form.utils.add_comment`` instead of a dokosrh-local endpoint.
	"""
	_assert_record_access(doctype, name, "read")
	return frappe.get_all(
		"Comment",
		filters={"reference_doctype": doctype, "reference_name": name, "comment_type": "Comment"},
		fields=["name", "creation", "content", "owner", "comment_by"],
		order_by="creation asc",
	)
