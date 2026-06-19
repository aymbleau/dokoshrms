import frappe


def execute():
	"""Remove redundant/orphaned Dokos HR desktop icons.

	These were saved with an invalid ``link_type`` ("Workspace") or as a broken
	duplicate ("HR Expenses"), so the desk could not resolve a route for them and
	reported the icons as misconfigured. Their fixtures have been dropped; this
	patch removes the records that linger on existing sites (the older
	``delete_old_workspaces`` patch already ran and won't run again).
	"""
	for icon in ("HR Expenses", "Salary Payout", "Employee Lifecycle"):
		if frappe.db.exists("Desktop Icon", icon):
			frappe.delete_doc("Desktop Icon", icon, force=True, ignore_missing=True)

	# "Expenses" used the invalid link_type "Workspace"; the desk only supports
	# "Workspace Sidebar"/"External". Fixture sync skips updating it (timestamp gated),
	# so correct the lingering record here. Its label matches the "Expenses" sidebar.
	if frappe.db.get_value("Desktop Icon", "Expenses", "link_type") == "Workspace":
		frappe.db.set_value("Desktop Icon", "Expenses", "link_type", "Workspace Sidebar")
