# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Session identity endpoints shared by HR applications."""

import frappe

from hrms.api.security_utils import HR_ROLES


@frappe.whitelist()
def get_current_user_info() -> dict:
	current_user = frappe.session.user
	user = frappe.db.get_value(
		"User", current_user, ["name", "first_name", "full_name", "user_image"], as_dict=True
	)
	user["roles"] = frappe.get_roles(current_user)
	user["hr_roles"] = list(HR_ROLES)

	return user


@frappe.whitelist()
def get_current_employee_info() -> dict:
	current_user = frappe.session.user
	employee = frappe.db.get_value(
		"Employee",
		{"user_id": current_user, "status": "Active"},
		[
			"name",
			"first_name",
			"employee_name",
			"designation",
			"department",
			"company",
			"reports_to",
			"user_id",
		],
		as_dict=True,
	)
	# No active employee linked to this user — return an empty payload rather than
	# raising, so callers can cleanly distinguish "no employee" from a server error.
	if not employee:
		return {}

	employee["country"] = frappe.db.get_value("Company", employee.company, "country")
	return employee


