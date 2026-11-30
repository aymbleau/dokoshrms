import frappe

UPSTREAM_PATCH = "hrms.patches.v16_0.hide_org_chart_from_employees_on_existing_sites"
FIELD = "show_org_chart_to_all_employees"


def execute():
	"""Tick "Show Organizational Chart to All Employees" again where the upstream patch unticked it.

	Before Dokos made it a no-op, the upstream patch set the setting to 0 on sites that migrated.
	HR Settings tracks changes, and that patch wrote the value without a Version. So if the value
	is still 0 and no Version of HR Settings since the patch touches this field, the 0 comes from
	the patch, not from HR, and the setting goes back to its default.
	"""
	ran_on = frappe.db.get_value("Patch Log", {"patch": UPSTREAM_PATCH}, "creation")
	if not ran_on:
		return

	if frappe.db.get_single_value("HR Settings", FIELD):
		return

	if changed_by_a_user_since(ran_on):
		return

	frappe.db.set_single_value("HR Settings", FIELD, 1)


def changed_by_a_user_since(ran_on) -> bool:
	return bool(
		frappe.get_all(
			"Version",
			filters={
				"ref_doctype": "HR Settings",
				"docname": "HR Settings",
				"creation": (">=", ran_on),
				"data": ("like", f"%{FIELD}%"),
			},
			limit=1,
		)
	)
