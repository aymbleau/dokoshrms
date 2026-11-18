import frappe
from frappe.model.utils.rename_field import rename_field


def execute():
	"""Align the dokos Employee Document Type with upstream's fields.

	Upstream renames Identification Document Type to Employee Document Type, but
	its patch skips sites that already have Employee Document Type, which is the
	case on every dokos site. Copy the identification types here instead.
	"""
	rename_field("Employee Document Type", "is_mandatory", "is_required")
	merge_identification_document_types()


def merge_identification_document_types():
	if not frappe.db.table_exists("Identification Document Type"):
		return

	identification_type = frappe.qb.DocType("Identification Document Type")
	names = frappe.qb.from_(identification_type).select(identification_type.name).run(pluck=True)

	for name in names:
		if frappe.db.exists("Employee Document Type", name):
			frappe.db.set_value("Employee Document Type", name, "has_number", 1)
			continue

		frappe.get_doc(
			{
				"doctype": "Employee Document Type",
				"document_type": name,
				"side": "Employee",
				"has_number": 1,
			}
		).insert(ignore_permissions=True)
