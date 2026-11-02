# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Form field projections and Single settings."""

import frappe
from frappe.utils import cint

from hrms.api.security_utils import _AREA_SINGLE_DOCTYPES, _assert_area_doctype


_EDITABLE_FIELD_TYPES = frozenset(
	{
		"Data",
		"Phone",
		"Select",
		"Link",
		"Small Text",
		"Text",
		"Long Text",
		"Check",
		"Int",
		"Float",
		"Currency",
		"Date",
		"Datetime",
		"Time",
		"Rating",
	}
)


def _field_descriptor(
	df, value, writable: bool, *, extended: bool = False, display_only: bool = False
) -> dict:
	"""A single form field for the settings dialog (metadata + current value).

	``extended`` adds the keys a record page needs (display/edit split, conditional
	display, precision). It defaults to False so the dialog endpoints
	(get_profile_settings / get_doctype_form_fields / get_single_settings) keep
	their existing payload shape exactly.

	``display_only`` marks fields that should be shown as non-interactive labels
	(e.g. professional Links like company, department). When True, the frontend
	will render a simple label instead of an interactive Link control.
	"""
	descriptor = {
		"fieldname": df.fieldname,
		"label": frappe._(df.label) if df.label else df.fieldname,
		"fieldtype": df.fieldtype,
		"options": df.options,
		"reqd": cint(df.reqd),
		"read_only": bool(cint(df.read_only) or not writable or display_only),
		"value": value,
	}
	if extended:
		descriptor |= {
			# Display-only fieldtypes stay read-only even when the caller may write
			# the field: ProfileFieldControl has no renderer for Rating/Attach/….
			"editable": df.fieldtype in _EDITABLE_FIELD_TYPES and not display_only,
			"depends_on": df.depends_on,
			"mandatory_depends_on": df.mandatory_depends_on,
			"read_only_depends_on": df.read_only_depends_on,
			"precision": df.precision,
			"description": frappe._(df.description) if df.description else None,
			"default": df.default,
		}
	if display_only:
		descriptor["display_only"] = True
	return descriptor


def _form_field_descriptors(meta, doc=None) -> list[dict]:
	"""Editable, non-hidden scalar form fields for a create/edit dialog, in order.

	Reuses ``_field_descriptor``. ``doc`` (optional) seeds current values for edit;
	for a blank create form the values are None. Layout breaks, tables and other
	non-editable fieldtypes are skipped, mirroring the My Profile dialog.
	"""
	# Filter on `readable` too, not just `writable`: without it a permlevel-restricted
	# field's VALUE reaches the dialog (rendered read-only, but present in the JSON).
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))
	writable = set(meta.get_permitted_fieldnames(permission_type="write" if doc else "create"))
	fields = []
	for df in meta.fields:
		if df.fieldtype not in _EDITABLE_FIELD_TYPES:
			continue
		if df.hidden or df.fieldname not in readable:
			continue
		value = doc.get(df.fieldname) if doc else None
		fields.append(_field_descriptor(df, value, df.fieldname in writable))
	return fields


@frappe.whitelist()
def get_single_settings(doctype: str) -> dict:
	"""Field schema + current values for an allow-listed Single settings doctype."""
	_assert_area_doctype(doctype, _AREA_SINGLE_DOCTYPES, "read")
	meta = frappe.get_meta(doctype)
	doc = frappe.get_single(doctype)
	return {"doctype": doctype, "fields": _form_field_descriptors(meta, doc)}


@frappe.whitelist()
def save_single_settings(doctype: str, values: dict | str | None = None) -> dict:
	"""Persist edits to an allow-listed Single settings doctype.

	Clamps the payload to the caller's writable, editable-type fields; anything
	else is ignored. Requires write permission on the Single.
	"""
	_assert_area_doctype(doctype, _AREA_SINGLE_DOCTYPES, "write")
	values = frappe.parse_json(values) if values else {}

	meta = frappe.get_meta(doctype)
	writable = set(meta.get_permitted_fieldnames(permission_type="write"))
	doc = frappe.get_single(doctype)
	changed = False
	for fieldname, value in values.items():
		df = meta.get_field(fieldname)
		if df and fieldname in writable and df.fieldtype in _EDITABLE_FIELD_TYPES:
			doc.set(fieldname, value)
			changed = True
	if changed:
		doc.save()
	return {"ok": True}
