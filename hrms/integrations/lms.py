# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe


def is_available() -> bool:
	"""Whether the lms app is installed and its doctypes are synced."""
	return frappe.db.exists("DocType", "LMS Course") is not None
