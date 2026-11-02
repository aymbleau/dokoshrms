# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Role management for users linked to employees."""

import frappe

from hrms.api.security_utils import _assert_can_manage_user_roles, _assert_can_view_employee, _explicit_user_roles


@frappe.whitelist()
def get_employee_user_roles(employee: str) -> dict:
	"""Roles of the User linked to the given Employee, for the Roles section.

	Returns ``{"employee", "user_id", "has_user", "roles", "manageable_roles"}``.
	``manageable_roles`` is the actor's closed assignable set; roles outside it
	are shown read-only. Employees without a linked User return ``has_user``
	False instead of an error.
	"""
	if not frappe.db.exists("Employee", employee):
		frappe.throw(frappe._("Employee {0} not found.").format(employee))

	user_id = frappe.db.get_value("Employee", employee, "user_id")
	if not user_id:
		return {
			"employee": employee,
			"user_id": None,
			"has_user": False,
			"roles": [],
			"manageable_roles": [],
		}

	_assert_can_view_employee(employee)
	assignable = _assert_can_manage_user_roles(user_id)

	return {
		"employee": employee,
		"user_id": user_id,
		"has_user": True,
		# Explicitly assigned roles only: frappe.get_roles() injects the
		# automatic All / Guest / Desk User roles, which DokosRH never manages.
		"roles": sorted(_explicit_user_roles(user_id)),
		"manageable_roles": sorted(assignable),
	}


@frappe.whitelist()
def set_employee_user_roles(employee: str, roles: list) -> dict:
	"""Replace the roles of the User linked to the given Employee.

	``roles`` is the full desired set — never trusted: every added AND every
	removed role must belong to the actor's closed assignable set. Writes go
	through the standard User document (so framework hooks still run); no
	arbitrary User field is ever touched.
	"""
	if not frappe.db.exists("Employee", employee):
		frappe.throw(frappe._("Employee {0} not found.").format(employee))

	user_id = frappe.db.get_value("Employee", employee, "user_id")
	if not user_id:
		frappe.throw(
			frappe._("Employee {0} has no linked user account.").format(employee),
		)

	if not isinstance(roles, list | tuple) or any(not isinstance(r, str) for r in roles):
		frappe.throw(frappe._("Roles must be provided as a list of role names."))

	_assert_can_view_employee(employee)
	assignable = _assert_can_manage_user_roles(user_id)

	desired = set(roles)
	for role in desired:
		if not frappe.db.exists("Role", role):
			frappe.throw(
				frappe._("You are not permitted to manage the role {0}.").format(role),
				frappe.PermissionError,
			)

	current = _explicit_user_roles(user_id)
	to_add = desired - current
	to_remove = current - desired
	for role in to_add | to_remove:
		if role not in assignable:
			frappe.throw(
				frappe._("You are not permitted to manage the role {0}.").format(role),
				frappe.PermissionError,
			)

	if not to_add and not to_remove:
		return {
			"employee": employee,
			"user_id": user_id,
			"roles": sorted(current),
		}

	user_doc = frappe.get_doc("User", user_id)
	for role in sorted(to_add):
		user_doc.append("roles", {"role": role})
	if to_remove:
		user_doc.roles = [r for r in user_doc.roles if r.role not in to_remove]
	# No ignore_permissions bypass here would be safe on its own: every guard
	# above (actor, self, privileged target, scope, closed allow-list) already
	# passed, and the actor holds no User write permission by design — hence
	# the explicit, guarded bypass below.
	user_doc.save(ignore_permissions=True)

	return {
		"employee": employee,
		"user_id": user_id,
		"roles": sorted(_explicit_user_roles(user_id)),
	}
