import frappe


def execute():
	"""Move the dokos document vault out of the way of upstream's Employee Document.

	Upstream ships a child table named Employee Document. The dokos vault used that
	name for a standalone doctype. Rename the vault before the model sync, so the
	sync creates the child table next to it and does not convert the vault table.
	"""
	if not frappe.db.exists("DocType", "Employee Document"):
		return

	if frappe.db.exists("DocType", "Employee Vault Document"):
		return

	if frappe.db.get_value("DocType", "Employee Document", "istable"):
		return

	frappe.rename_doc("DocType", "Employee Document", "Employee Vault Document", force=True)
