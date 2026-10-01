# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""@dokos: scheduled PayFit jobs."""

import frappe

from hrms.regional.france.integrations.payfit.absences import sync_absences


def sync_all_leaves():
	"""Nightly leave synchronisation of every enabled connection.

	Each company runs on its own, so one broken connection cannot stop the others.
	"""
	connections = frappe.get_all(
		"Payfit Connection",
		filters={"enabled": 1, "enable_leave_sync": 1, "company_id": ("is", "set")},
		pluck="name",
	)
	for name in connections:
		try:
			sync_absences(frappe.get_doc("Payfit Connection", name))
			frappe.db.commit()
		except Exception:
			frappe.db.rollback()
			frappe.log_error(title=f"PayFit leave synchronisation failed for {name}")
