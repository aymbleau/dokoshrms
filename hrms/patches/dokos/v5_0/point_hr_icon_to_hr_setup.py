import frappe


def execute():
	"""Point the Dokos HR desktop icon at the HR Setup workspace.

	The People workspace was renamed to HR Setup, but the icon kept linking to
	/desk/people. Sites that never had the transient People workspace (e.g. a v4
	to v5 upgrade) got a "Page people not found" when opening the HR app.
	"""
	if frappe.db.get_value("Desktop Icon", "Dokos HR", "link") == "/desk/people":
		frappe.db.set_value("Desktop Icon", "Dokos HR", "link", "/desk/hr-setup")
		# frappe.db.set_value bypasses DesktopIcon.on_update, which would evict the boot cache
		frappe.cache.delete_key("desktop_icons")
		frappe.cache.delete_key("bootinfo")
