# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Session user's profile settings."""

import frappe

from hrms.api.forms import _EDITABLE_FIELD_TYPES, _field_descriptor
from hrms.api.security_utils import _session_employee


_USER_TAB_FIELDS = (
	"first_name",
	"last_name",
	"full_name",
	"email",
	"username",
	"language",
	"time_zone",
	"phone",
	"mobile_no",
	"gender",
	"birth_date",
	"location",
	"bio",
	"user_image",
)


_USER_READONLY = frozenset({"full_name", "email"})


_EMPLOYEE_SELF_EDITABLE_FIELDS = frozenset(
	{
		# Address
		"current_address",
		"permanent_address",
		"current_accommodation_type",
		"permanent_accommodation_type",
		# Contact
		"cell_number",
		"company_email",
		"personal_email",
		"prefered_contact_email",
		# Emergency contact
		"emergency_phone_number",
		"person_to_be_contacted",
		"relation",
	}
)


_EMPLOYEE_SELF_EXCLUDE_FIELDS = frozenset(
	{
		"holiday_list",
		"mode_of_payment",
		"salary_currency",
		"salutation",
		"user_id",
		"salary_mode",
		"bank_name",
		"bank_ac_no",
		"iban",
	}
)


_EMPLOYEE_DISPLAY_ONLY_FIELDS = frozenset(
	{
		"company",
		"department",
		"designation",
		"reports_to",
		"branch",
	}
)


def _employee_tabs(employee: str) -> list[dict]:
	"""Employee fields grouped by Tab Break, filtered to the caller's readable set."""
	meta = frappe.get_meta("Employee")
	doc = frappe.get_doc("Employee", employee)
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))
	writable = set(meta.get_permitted_fieldnames(permission_type="write")) | _EMPLOYEE_SELF_EDITABLE_FIELDS

	tabs: list[dict] = []
	current: dict | None = None
	for df in meta.fields:
		if df.fieldtype == "Tab Break":
			current = {"label": frappe._(df.label) if df.label else df.fieldname, "fields": []}
			tabs.append(current)
			continue
		if df.fieldtype not in _EDITABLE_FIELD_TYPES:  # skips Section/Column Break, Table, …
			continue
		if df.hidden or df.fieldname not in readable or df.fieldname in _EMPLOYEE_SELF_EXCLUDE_FIELDS:
			continue
		if current is None:  # fields appearing before the first Tab Break
			current = {"label": frappe._("Details"), "fields": []}
			tabs.append(current)
		display_only = df.fieldname in _EMPLOYEE_DISPLAY_ONLY_FIELDS
		current["fields"].append(
			_field_descriptor(df, doc.get(df.fieldname), df.fieldname in writable, display_only=display_only)
		)

	return [tab for tab in tabs if tab["fields"]]  # drop empty tabs


@frappe.whitelist()
def get_profile_settings() -> dict:
	"""Field schema + current values for the My Profile settings dialog.

	Always the SESSION user's own User and Employee — no id is accepted from the
	client. ``employee_name`` is None (and ``employee_tabs`` empty) when the user
	is not linked to an Employee.
	"""
	user_name = frappe.session.user
	user_meta = frappe.get_meta("User")
	user_doc = frappe.get_doc("User", user_name)
	user_fields = []
	for fieldname in _USER_TAB_FIELDS:
		df = user_meta.get_field(fieldname)
		if not df:
			continue
		user_fields.append(_field_descriptor(df, user_doc.get(fieldname), fieldname not in _USER_READONLY))

	employee = _session_employee()
	return {
		"user": {"name": user_name, "label": frappe._("User"), "fields": user_fields},
		"employee_name": employee,
		"employee_tabs": _employee_tabs(employee) if employee else [],
	}


@frappe.whitelist()
def save_profile_settings(user_values: dict | None = None, employee_values: dict | None = None) -> dict:
	"""Persist edits to the session user's own User + Employee.

	Only fields the caller may write are applied; anything else in the payload is
	silently ignored. The endpoint owns access control, so it saves with
	ignore_permissions=True after clamping the payload.
	"""
	user_values = frappe.parse_json(user_values) if user_values else {}
	employee_values = frappe.parse_json(employee_values) if employee_values else {}

	# User: restrict to the curated, self-editable allow-list.
	allowed_user = set(_USER_TAB_FIELDS) - set(_USER_READONLY)
	user_doc = frappe.get_doc("User", frappe.session.user)
	changed = False
	for fieldname, value in user_values.items():
		if fieldname in allowed_user:
			user_doc.set(fieldname, value)
			changed = True
	if changed:
		user_doc.save(ignore_permissions=True)

	# Employee: restrict to permission-derived writable set + self-editable allow-list.
	employee = _session_employee()
	if employee and employee_values:
		emp_meta = frappe.get_meta("Employee")
		writable = (
			set(emp_meta.get_permitted_fieldnames(permission_type="write")) | _EMPLOYEE_SELF_EDITABLE_FIELDS
		)
		emp_doc = frappe.get_doc("Employee", employee)
		emp_changed = False
		for fieldname, value in employee_values.items():
			df = emp_meta.get_field(fieldname)
			if df and fieldname in writable and df.fieldtype in _EDITABLE_FIELD_TYPES:
				emp_doc.set(fieldname, value)
				emp_changed = True
		if emp_changed:
			emp_doc.save(ignore_permissions=True)

	return {"ok": True}
