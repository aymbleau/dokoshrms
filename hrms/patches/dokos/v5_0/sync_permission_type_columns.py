import frappe
from frappe.core.doctype.permission_type.permission_type import CUSTOM_FIELD_TARGET


def execute():
	"""@dokos: re-sync the permission tables when a Permission Type column is missing.

	A `Permission Type` (e.g. `user_impersonate`) adds a Custom Field such as `impersonate`
	to Custom DocPerm / DocPerm / DocShare. On sites where the Custom Field row was created
	but the matching ALTER TABLE never ran, the column is part of the doctype meta yet absent
	from the table, and every full save of one of those documents fails with
	`Unknown column '<ptype>' in 'SET'`. That breaks `User Type.on_update` and therefore
	several HR patches and the `after_migrate` hook.
	"""
	for doctype in CUSTOM_FIELD_TARGET:
		if not frappe.db.table_exists(doctype):
			continue

		# the column list is cached in redis and may predate the drift
		frappe.client_cache.delete_value(f"table_columns::tab{doctype}")

		fieldnames = frappe.get_all("Custom Field", filters={"dt": doctype}, pluck="fieldname")
		if any(not frappe.db.has_column(doctype, fieldname) for fieldname in fieldnames):
			frappe.clear_cache(doctype=doctype)
			frappe.db.updatedb(doctype)
