import frappe


def execute():
	usertype = frappe.get_all("User Type", filters={"name": "Employee Self Service"})
	if not usertype:
		return

	# @dokos: the Employee Self Service user type is deprecated and removed by
	# hrms.patches.v15_0.remove_employee_self_service as soon as no user relies on it.
	# On those sites, skip rewriting every Custom DocPerm of the ESS role.
	if not frappe.db.exists("User", dict(user_type="Employee Self Service")):
		return

	doc = frappe.get_doc("User Type", "Employee Self Service")

	existing = {d.document_type for d in doc.user_doctypes}

	if "Leave Type" not in existing:
		doc.append(
			"user_doctypes",
			{
				"document_type": "Leave Type",
				"read": 1,
			},
		)
		doc.flags.ignore_links = True
		doc.save()
