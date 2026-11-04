from frappe.permissions import add_permission, update_permission_property


def execute():
	for role in ("HR User", "HR Manager"):
		for doctype, permissions in {
			"Account": ("read", "select"),
			"Payment Entry": ("read", "write", "create", "submit"),
		}.items():
			add_permission(doctype, role)
			for permission in permissions:
				update_permission_property(doctype, role, 0, permission, 1)
