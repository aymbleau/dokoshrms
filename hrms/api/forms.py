# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Form field projections and Single settings."""

import frappe
from frappe.utils import cint

from hrms.api.security_utils import _AREA_FORM_DOCTYPES, _AREA_SINGLE_DOCTYPES, _assert_area_doctype, _assert_record_access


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


def _attach_field_descriptor(meta, doc=None) -> dict | None:
	"""The doctype's Attach field (fieldname, label, reqd), if any.

	Attach fields are excluded from _form_field_descriptors' generic list —
	they're rendered by the dialog's own uploader, not ProfileFieldControl —
	so the frontend needs this separately to know the real fieldname to fill.
	"""
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))
	writable = set(meta.get_permitted_fieldnames(permission_type="write" if doc else "create"))
	for df in meta.fields:
		if df.fieldtype != "Attach":
			continue
		if df.hidden or df.fieldname not in readable:
			continue
		return {
			"fieldname": df.fieldname,
			"label": df.label,
			"reqd": bool(df.reqd),
			"read_only": df.fieldname not in writable,
			"value": doc.get(df.fieldname) if doc else None,
		}
	return None


def _child_table_descriptors(meta, doc=None) -> list[dict]:
	"""Editable child-table (grid) specs for the form dialog.

	One entry per non-hidden Table field: its column descriptors (the child
	doctype's editable scalar fields) and, for edit, the current rows. Lets the
	generic dialog handle config/transactions that require child rows (Leave
	Policy details, Appraisal Template goals, …).
	"""
	# Table fields are NOT returned by get_permitted_fieldnames, so a child table's
	# writability is judged by its own read_only/permlevel (the caller's doctype-level
	# write permission is already checked by the endpoint).
	tables = []
	for df in meta.fields:
		if df.fieldtype != "Table" or df.hidden or not df.options:
			continue
		child_meta = frappe.get_meta(df.options)
		columns = [
			_field_descriptor(cdf, None, True)
			for cdf in child_meta.fields
			if cdf.fieldtype in _EDITABLE_FIELD_TYPES and not cdf.hidden
		]
		colnames = [c["fieldname"] for c in columns]
		rows = []
		if doc:
			for child in doc.get(df.fieldname) or []:
				rows.append({fn: child.get(fn) for fn in colnames})
		tables.append(
			{
				"fieldname": df.fieldname,
				"label": frappe._(df.label) if df.label else df.fieldname,
				"child_doctype": df.options,
				"reqd": cint(df.reqd),
				"read_only": bool(cint(df.read_only) or df.permlevel),
				"columns": columns,
				"rows": rows,
			}
		)
	return tables


@frappe.whitelist()
def get_doctype_form_fields(doctype: str, name: str | None = None) -> dict:
	"""Field schema (and, for ``name``, current values) for an area create/edit dialog.

	Restricted to the HR/Recruitment ``_AREA_FORM_DOCTYPES`` allow-list and the
	caller's read permission. Used by the generic ResourceFormDialog for the long
	tail of simple masters; rich transactions use bespoke dialogs instead.
	"""
	# For edit (name given) the permission is checked against that record, so a
	# User-Permission-restricted caller cannot read another record's values.
	_assert_area_doctype(doctype, _AREA_FORM_DOCTYPES, "read", doc=name)
	meta = frappe.get_meta(doctype)
	doc = frappe.get_doc(doctype, name) if name else None
	return {
		"doctype": doctype,
		"name": name,
		"title_field": meta.title_field or "name",
		"is_submittable": bool(meta.is_submittable),
		"docstatus": doc.docstatus if doc else 0,
		"fields": _form_field_descriptors(meta, doc),
		"child_tables": _child_table_descriptors(meta, doc),
		"attach_field": _attach_field_descriptor(meta, doc),
	}


_UNFILTERABLE_FIELD_TYPES = frozenset(
	{
		"Section Break",
		"Column Break",
		"Tab Break",
		"Table",
		"Table MultiSelect",
		"HTML",
		"Image",
		"Button",
		"Fold",
		"Heading",
		"Signature",
		"Geolocation",
		"Attach",
		"Attach Image",
		"Password",
		"Barcode",
	}
)


_MAX_SEARCH_FIELDS = 6


_STANDARD_FILTER_FIELDS = (
	("name", "ID", "Data", None),
	("owner", "Created By", "Link", "User"),
	("creation", "Created On", "Datetime", None),
	("modified", "Last Modified On", "Datetime", None),
)


def _search_fieldnames(meta, readable: set) -> list[str]:
	"""The columns free-text search LIKEs across, best first.

	`name` and the title field are what people actually type; the doctype's own
	search_fields are the schema's opinion of the rest. Anything left is filled in
	from short text columns already shown in list view, so the box finds what the
	table displays.
	"""
	ordered = ["name"]
	if meta.title_field and meta.title_field in readable:
		ordered.append(meta.title_field)
	for fieldname in (meta.search_fields or "").split(","):
		fieldname = fieldname.strip()
		if fieldname and fieldname in readable:
			ordered.append(fieldname)
	for df in meta.fields:
		if len(ordered) >= _MAX_SEARCH_FIELDS:
			break
		if df.fieldtype not in ("Data", "Small Text", "Link", "Select"):
			continue
		if df.hidden or not df.in_list_view or df.fieldname not in readable:
			continue
		ordered.append(df.fieldname)
	# dict.fromkeys de-duplicates while keeping the priority order above.
	return list(dict.fromkeys(ordered))[:_MAX_SEARCH_FIELDS]


@frappe.whitelist()
def get_list_view_fields(doctype: str) -> dict:
	"""What a /dokosrh list tab may filter, sort and search on.

	Separate from get_doctype_form_fields because the two answer different
	questions: that one describes what may be WRITTEN, this one what may be
	QUERIED, and the second set is the wider of the two.

	Restricted to the same area allow-list, and to the caller's readable
	fieldnames — so a permlevel-restricted field can never be used to probe values
	the caller is not allowed to see.
	"""
	_assert_area_doctype(doctype, _AREA_FORM_DOCTYPES, "read")
	meta = frappe.get_meta(doctype)
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))

	fields = [
		{
			"fieldname": df.fieldname,
			"label": frappe._(df.label) if df.label else df.fieldname,
			"fieldtype": df.fieldtype,
			"options": df.options,
		}
		for df in meta.fields
		if df.fieldtype not in _UNFILTERABLE_FIELD_TYPES and not df.hidden and df.fieldname in readable
	]
	fields += [
		{"fieldname": fieldname, "label": frappe._(label), "fieldtype": fieldtype, "options": options}
		for fieldname, label, fieldtype, options in _STANDARD_FILTER_FIELDS
	]

	return {
		"doctype": doctype,
		"title_field": meta.title_field or "name",
		"fields": fields,
		"search_fields": _search_fieldnames(meta, readable),
	}


@frappe.whitelist()
def save_area_doc(
	doctype: str,
	name: str | None = None,
	values: dict | str | None = None,
	children: dict | str | None = None,
	modified: str | None = None,
) -> dict:
	"""Create or update an allow-listed area document, including its child tables.

	Loads the existing record on edit (so fields the dialog doesn't expose are
	preserved — a partial ``frappe.client.save`` would blank them) and clamps every
	scalar/child value to the caller's writable, editable-type fields. Permission is
	checked (write, against the record on edit); the normal insert/save then enforces
	Frappe's rules — no ignore_permissions.

	``modified`` is an optional optimistic-concurrency token. The record page edits
	one section at a time and sends only that section's changed fields, so two people
	editing two different sections would otherwise clobber each other silently. The
	create/edit dialog sends the whole form and omits the token, which stays valid.
	"""
	if name:
		_assert_record_access(doctype, name, "write")
	else:
		_assert_area_doctype(doctype, _AREA_FORM_DOCTYPES, "create")
	values = frappe.parse_json(values) if values else {}
	children = frappe.parse_json(children) if children else {}

	meta = frappe.get_meta(doctype)
	writable = set(meta.get_permitted_fieldnames(permission_type="write" if name else "create"))
	doc = frappe.get_doc(doctype, name) if name else frappe.new_doc(doctype)

	if name and modified and str(doc.modified) != str(modified):
		frappe.throw(
			frappe._("This record was changed by someone else. Reload the page and try again."),
			frappe.TimestampMismatchError,
		)

	for fieldname, value in values.items():
		df = meta.get_field(fieldname)
		if (
			df
			and fieldname in writable
			and (df.fieldtype in _EDITABLE_FIELD_TYPES or df.fieldtype == "Attach")
		):
			doc.set(fieldname, value)

	for table_fieldname, rows in children.items():
		df = meta.get_field(table_fieldname)
		# Tables aren't in `writable`; gate on the table field's own read_only/permlevel.
		if not df or df.fieldtype != "Table" or cint(df.read_only) or df.permlevel:
			continue
		child_meta = frappe.get_meta(df.options)
		cleaned = []
		for row in rows or []:
			crow = {
				cfn: cval
				for cfn, cval in row.items()
				if child_meta.get_field(cfn) and child_meta.get_field(cfn).fieldtype in _EDITABLE_FIELD_TYPES
			}
			if crow:
				cleaned.append(crow)
		doc.set(table_fieldname, cleaned)

	if name:
		doc.save()
	else:
		doc.insert()
	# The refreshed token lets the record page keep editing without a full refetch.
	return {"name": doc.name, "modified": str(doc.modified)}
