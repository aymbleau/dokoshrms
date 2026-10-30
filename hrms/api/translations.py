# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Translations used by the Dokos RH application."""

import frappe


@frappe.whitelist()
def get_translations() -> dict:
	"""Return translated UI messages for the Dokos RH SPA."""
	return frappe.translate.get_translations_from_apps(frappe.local.lang, ["frappe", "erpnext", "hrms"])
