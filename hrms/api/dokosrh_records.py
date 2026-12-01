# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Generic DokosRH record projections, metadata and persistence APIs."""

import frappe
from frappe.model.workflow import get_transitions, get_workflow, has_approval_access
from frappe.utils import cint, flt, getdate, today

from hrms.api.security_utils import (
	_APPROVABLE_DOCTYPES,
	_AREA_FORM_DOCTYPES,
	_AREA_SINGLE_DOCTYPES,
	_assert_area_doctype,
	_assert_record_access,
	_can_access_assigned_feedback,
	_sees_all_employees,
	_session_employee,
)
from hrms.hr.doctype.feedback_campaign.privacy import (
	FEEDBACK_IDENTITY_FIELDS,
	is_anonymous_feedback,
	is_launched_anonymous_campaign,
)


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
		"Percent",
		"Currency",
		"Date",
		"Datetime",
		"Time",
		"Rating",
	}
)

_DISPLAY_FIELD_TYPES = _EDITABLE_FIELD_TYPES | frozenset(
	{
		"Percent",
		"Rating",
		"Color",
		"Duration",
		"Read Only",
		"Text Editor",
		"Markdown Editor",
		"HTML Editor",
		"Code",
		"Dynamic Link",
		"Table MultiSelect",
		"Attach",
		"Attach Image",
	}
)

_LAYOUT_BREAKS = frozenset({"Section Break", "Column Break", "Tab Break"})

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
		"default": df.default,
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
		if df.fieldtype not in _EDITABLE_FIELD_TYPES and not (
			meta.name == "Appraisal" and df.fieldname == "reflections"
		):
			continue
		if df.hidden or df.fieldname not in readable:
			continue
		value = doc.get(df.fieldname) if doc else None
		is_editable = df.fieldname in writable
		if meta.name == "Shift Assignment" and doc and doc.docstatus == 1:
			is_editable = is_editable and bool(df.allow_on_submit)
		fields.append(_field_descriptor(df, value, is_editable))
	return fields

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

def _record_sections(
	meta, doc, readable_fields: set[str] | None = None, writable_fields: set[str] | None = None
) -> list[dict]:
	"""Readable fields grouped by Tab Break > Section Break, in meta order.

	Returns ``[{key, tab, label, collapsible, fields: [descriptor, …]}]``. The key
	is the Section Break's own fieldname so a client registry can address a section
	stably across upgrades; breaks without one get a positional fallback. Fields
	appearing before the first break land in a synthetic ``_main`` section, and
	sections left with no visible field are dropped so a permlevel-restricted caller
	never sees an empty heading.
	"""
	readable = (
		readable_fields
		if readable_fields is not None
		else set(meta.get_permitted_fieldnames(permission_type="read"))
	)
	writable = (
		writable_fields
		if writable_fields is not None
		else set(meta.get_permitted_fieldnames(permission_type="write"))
	)

	sections: list[dict] = []
	current: dict | None = None
	tab: str | None = None
	tab_key: str | None = None

	def start_section(df=None, index=0):
		section = {
			"key": (df.fieldname if df is not None and df.fieldname else f"_section_{index}"),
			# tab_key is the Tab Break's FIELDNAME: stable across upgrades and
			# languages, so callers can group or exclude a tab without matching on
			# its translated label.
			"tab_key": tab_key,
			"tab": tab,
			"label": frappe._(df.label) if df is not None and df.label else None,
			"collapsible": bool(cint(df.collapsible)) if df is not None else False,
			"fields": [],
		}
		sections.append(section)
		return section

	for index, df in enumerate(meta.fields):
		if df.fieldtype == "Tab Break":
			tab = frappe._(df.label) if df.label else df.fieldname
			tab_key = df.fieldname or f"_tab_{index}"
			current = None
			continue
		if df.fieldtype == "Section Break":
			current = start_section(df, index)
			continue
		if df.fieldtype in _LAYOUT_BREAKS:  # Column Break
			continue
		if df.fieldtype not in _DISPLAY_FIELD_TYPES:  # Table, Button, Geolocation, …
			continue
		if df.hidden or df.fieldname not in readable:
			continue
		# naming_series holds the pattern ("HR-LAP-.YYYY.-"), not the name. It is
		# consumed at insert and meaningless afterwards; desk hides it on saved docs
		# and a record page only ever shows saved docs.
		if df.fieldname == "naming_series":
			continue
		if current is None:
			current = start_section(None, index)
			if len(sections) == 1:  # fields before any break at all
				current["key"] = "_main"
		current["fields"].append(
			_field_descriptor(df, doc.get(df.fieldname), df.fieldname in writable, extended=True)
		)

	return [section for section in sections if section["fields"]]

def _record_title(meta, doc) -> str:
	"""The document's display title: its title_field value, falling back to name."""
	if meta.title_field:
		return str(doc.get(meta.title_field) or doc.name)
	return str(doc.name)

def _participant_training_record(name: str) -> dict | None:
	"""Expose session details only to employees enrolled in this event."""
	employee = _session_employee()
	if not employee or not frappe.db.exists(
		"Training Event Employee",
		{"parent": name, "parenttype": "Training Event", "parentfield": "employees", "employee": employee},
	):
		return None
	doc = frappe.get_doc("Training Event", name)
	meta = frappe.get_meta("Training Event")
	fields = (
		"event_name",
		"training_program",
		"event_status",
		"has_certificate",
		"type",
		"level",
		"trainer_name",
		"trainer_email",
		"contact_number",
		"course",
		"location",
		"delivery_mode",
		"start_time",
		"end_time",
		"introduction",
	)
	return {
		"doctype": "Training Event",
		"name": doc.name,
		"title": _record_title(meta, doc),
		"docstatus": doc.docstatus,
		"is_submittable": True,
		"modified": str(doc.modified),
		"permissions": {"read": True, "write": False, "submit": False, "cancel": False, "delete": False},
		"participant_view": True,
		"sections": [
			{
				"key": "_main",
				"label": None,
				"fields": [
					_field_descriptor(meta.get_field(field), doc.get(field), False, extended=True)
					for field in fields
					if meta.get_field(field)
				],
			}
		],
		"child_tables": [],
	}

def get_record(doctype: str, name: str) -> dict:
	"""Full read projection of one allow-listed document, for a record page.

	Distinct from ``get_doctype_form_fields``, which answers "what may a create
	dialog edit" (a flat, editable-only list). A page answers "what may this reader
	see", grouped the way the doctype lays itself out, so it returns sections and
	the wider _DISPLAY_FIELD_TYPES. ``modified`` is the optimistic-concurrency token
	the client hands back to ``save_area_doc``.
	"""
	if doctype == "Training Event" and not frappe.has_permission(doctype, ptype="read", doc=name):
		if record := _participant_training_record(name):
			return record
	_assert_record_access(doctype, name, "read")
	meta = frappe.get_meta(doctype)
	doc = frappe.get_doc(doctype, name)
	private_campaign = doctype == "Feedback Campaign" and is_launched_anonymous_campaign(doc.name)
	private_feedback = doctype == "Employee Performance Feedback" and is_anonymous_feedback(doc)
	# This predicate only narrows the returned fields; access is enforced above.
	approval_scope_read = doctype in _APPROVABLE_DOCTYPES and not (
		frappe.has_permission(  # nosemgrep: frappe-semgrep-rules.rules.unchecked-frappe-permission-call
			doctype, ptype="read", doc=doc
		)
	)
	readable_fields = (
		{
			df.fieldname
			for df in meta.fields
			if df.fieldname and not df.hidden and not cint(df.permlevel)
		}
		if approval_scope_read
		else set(meta.get_permitted_fieldnames(permission_type="read")) - FEEDBACK_IDENTITY_FIELDS
		if private_feedback
		else None
	)
	self_appraisal = (
		doctype == "Appraisal"
		and not _sees_all_employees()
		and doc.employee == _session_employee()
	)
	self_appraisal_fields = {"self_ratings", "reflections"} if self_appraisal else None
	return {
		"doctype": doctype,
		"name": doc.name,
		"title": _record_title(meta, doc),
		"docstatus": doc.docstatus,
		"is_submittable": bool(meta.is_submittable),
		"modified": str(doc.modified),
		**({} if private_feedback else {"owner": doc.owner}),
		"creation": str(doc.creation),
		"permissions": {
			"read": True,  # implied by reaching here
			"write": (
				_can_access_assigned_feedback(name, "write")
				if doctype == "Employee Performance Feedback" and not _sees_all_employees()
				else not approval_scope_read and frappe.has_permission(doctype, ptype="write", doc=doc)
			),
			"submit": bool(meta.is_submittable)
			and (
				_can_access_assigned_feedback(name, "submit")
				if doctype == "Employee Performance Feedback" and not _sees_all_employees()
				else frappe.has_permission(doctype, ptype="submit", doc=doc)
			),
			"cancel": bool(meta.is_submittable) and frappe.has_permission(doctype, ptype="cancel", doc=doc),
			"delete": frappe.has_permission(doctype, ptype="delete", doc=doc),
		},
		"sections": _record_sections(
			meta,
			doc,
			readable_fields=readable_fields,
			writable_fields=set() if approval_scope_read else self_appraisal_fields,
		),
		"child_tables": (
			[] if private_campaign else _record_child_table_descriptors(doctype, meta, doc)
		),
	}

def get_appraisal_workflow_actions(name: str) -> dict:
	"""Return workflow actions for a readable Appraisal, respecting its conditions."""
	_assert_record_access("Appraisal", name, "read")
	doc = frappe.get_doc("Appraisal", name)
	workflow = get_workflow("Appraisal", doc)
	transitions = get_transitions(doc, workflow) if workflow else []
	transitions = [
		transition
		for transition in transitions
		if has_approval_access(frappe.session.user, doc, transition)
	]
	return {
		"has_workflow": bool(workflow),
		"transitions": transitions,
	}

def _leave_application_figures(name: str) -> dict:
	row = frappe.db.get_value(
		"Leave Application", name, ["employee", "leave_type", "from_date", "to_date"], as_dict=True
	)
	if not row:
		return {}
	year = getdate(row.from_date).year
	taken = frappe.get_list(
		"Leave Application",
		filters={
			"employee": row.employee,
			"leave_type": row.leave_type,
			"status": "Approved",
			"docstatus": 1,
			"from_date": ["between", [f"{year}-01-01", f"{year}-12-31"]],
		},
		fields=["total_leave_days"],
		limit_page_length=0,
	)
	overlapping = frappe.get_list(
		"Leave Application",
		filters={
			"name": ["!=", name],
			"status": "Approved",
			"docstatus": 1,
			"from_date": ["<=", row.to_date],
			"to_date": [">=", row.from_date],
		},
		fields=["name"],
		limit_page_length=0,
	)
	return {
		"taken_this_year": flt(sum(flt(r.total_leave_days) for r in taken), 1),
		"others_away": len(overlapping),
	}

def _expense_claim_figures(name: str) -> dict:
	row = frappe.db.get_value("Expense Claim", name, ["employee", "posting_date"], as_dict=True)
	if not row:
		return {}
	year = getdate(row.posting_date).year
	claims = frappe.get_list(
		"Expense Claim",
		filters={
			"employee": row.employee,
			"docstatus": 1,
			"posting_date": ["between", [f"{year}-01-01", f"{year}-12-31"]],
		},
		fields=["total_claimed_amount", "total_amount_reimbursed"],
		limit_page_length=0,
	)
	return {
		"claimed_this_year": flt(sum(flt(r.total_claimed_amount) for r in claims), 2),
		"reimbursed_this_year": flt(sum(flt(r.total_amount_reimbursed) for r in claims), 2),
		"claims_this_year": len(claims),
	}

def _job_opening_figures(name: str) -> dict:
	posted_on = frappe.db.get_value("Job Opening", name, "posted_on")
	applicants = frappe.get_list(
		"Job Applicant", filters={"job_title": name}, fields=["name", "status"], limit_page_length=0
	)
	interviews = frappe.get_list(
		"Interview", filters={"job_opening": name}, fields=["name"], limit_page_length=0
	)
	return {
		"applicants": len(applicants),
		"shortlisted": sum(1 for a in applicants if a.status == "Shortlisted"),
		"interviews": len(interviews),
		"days_open": (getdate(today()) - getdate(posted_on)).days if posted_on else None,
	}

def _job_applicant_figures(name: str) -> dict:
	creation = frappe.db.get_value("Job Applicant", name, "creation")
	interviews = frappe.get_list(
		"Interview",
		filters={"job_applicant": name},
		fields=["name", "average_rating"],
		limit_page_length=0,
	)
	offers = frappe.get_list(
		"Job Offer", filters={"job_applicant": name}, fields=["name"], limit_page_length=0
	)
	rated = [flt(i.average_rating) for i in interviews if i.average_rating]
	return {
		"interviews": len(interviews),
		"offers": len(offers),
		"average_rating": flt(sum(rated) / len(rated), 2) if rated else None,
		"days_in_pipeline": (getdate(today()) - getdate(creation)).days if creation else None,
	}

def _job_profile_figures(name: str) -> dict:
	"""How real a job profile is: who holds it, and whether it is covered."""
	# Employee.job_profile is an HRMS custom field; on a site whose patches have not
	# run it does not exist and filtering on it would error.
	employees = (
		frappe.get_list(
			"Employee",
			filters={"job_profile": name, "status": "Active"},
			fields=["name"],
			limit_page_length=0,
		)
		if frappe.get_meta("Employee").has_field("job_profile")
		else []
	)
	plans = frappe.get_list(
		"Succession Plan",
		filters={"job_profile": name},
		fields=["name", "status"],
		limit_page_length=0,
	)
	return {
		"employees": len(employees),
		"succession_plans": len(plans),
		"active_plans": sum(1 for p in plans if p.status == "Active"),
	}

def _feedback_campaign_figures(name: str) -> dict:
	"""Reviewer progress. Read off the doc: reviewers are a child table."""
	doc = frappe.get_doc("Feedback Campaign", name)
	reviewers = doc.reviewers or []
	submitted = sum(1 for r in reviewers if r.status == "Submitted")
	return {
		"reviewers": len(reviewers),
		"submitted": submitted,
		"pending": len(reviewers) - submitted,
	}

def _appraisal_figures(name: str) -> dict:
	feedback = frappe.get_list(
		"Employee Performance Feedback",
		filters={"appraisal": name, "docstatus": 1},
		fields=["name"],
		limit_page_length=0,
	)
	row = frappe.db.get_value("Appraisal", name, ["employee", "appraisal_cycle"], as_dict=True)
	goals = (
		frappe.get_list(
			"Goal",
			filters={"employee": row.employee, "appraisal_cycle": row.appraisal_cycle},
			fields=["name", "status"],
			limit_page_length=0,
		)
		if row
		else []
	)
	return {
		"feedback_received": len(feedback),
		"goals": len(goals),
		"goals_completed": sum(1 for g in goals if g.status == "Completed"),
	}

_RECORD_FIGURES = {
	"Leave Application": _leave_application_figures,
	"Expense Claim": _expense_claim_figures,
	"Job Opening": _job_opening_figures,
	"Job Applicant": _job_applicant_figures,
	"Job Profile": _job_profile_figures,
	"Feedback Campaign": _feedback_campaign_figures,
	"Appraisal": _appraisal_figures,
}

def get_record_figures(doctype: str, name: str) -> dict:
	"""Aggregated key figures for a record page. ``{}`` for uncurated doctypes."""
	_assert_record_access(doctype, name, "read")
	provider = _RECORD_FIGURES.get(doctype)
	return provider(name) if provider else {}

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
				rows.append({"name": child.name, **{fn: child.get(fn) for fn in colnames}})
		table_defaults = {}
		if meta.name == "Expense Claim Type" and df.fieldname == "accounts":
			company = frappe.defaults.get_user_default("Company")
			if company and frappe.has_permission("Company", ptype="read", doc=company):
				table_defaults["company"] = company
				default_account = frappe.db.get_value("Company", company, "default_expense_account")
				if default_account:
					table_defaults["default_account"] = default_account

		tables.append(
			{
				"fieldname": df.fieldname,
				"label": frappe._(df.label) if df.label else df.fieldname,
				"child_doctype": df.options,
				"reqd": cint(df.reqd),
				"read_only": bool(cint(df.read_only) or df.permlevel),
				"columns": columns,
				"rows": rows,
				"defaults": table_defaults,
			}
		)
	return tables

def _record_child_table_descriptors(doctype: str, meta, doc, tables=None) -> list[dict]:
	"""Keep project, task and time fields visible in Timesheet record rows."""
	tables = tables if tables is not None else _child_table_descriptors(meta, doc)
	if doctype != "Timesheet":
		return tables
	preferred = ("activity_type", "from_time", "to_time", "hours", "project", "task", "description")
	for table in tables:
		if table["child_doctype"] != "Timesheet Detail":
			continue
		columns = {column["fieldname"]: column for column in table["columns"]}
		selected = [columns[fieldname] for fieldname in preferred if fieldname in columns]
		table["columns"] = selected
		table["rows"] = [
			{column["fieldname"]: row.get(column["fieldname"]) for column in selected} for row in table["rows"]
		]
	return tables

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
	private_campaign = bool(
		doc and doctype == "Feedback Campaign" and is_launched_anonymous_campaign(doc.name)
	)
	return {
		"doctype": doctype,
		"name": name,
		"title_field": meta.title_field or "name",
		"is_submittable": bool(meta.is_submittable),
		"docstatus": doc.docstatus if doc else 0,
		"fields": _form_field_descriptors(meta, doc),
		"child_tables": [] if private_campaign else _child_table_descriptors(meta, doc),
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
		# Approval decisions must use approve_request/reject_request so the
		# approval field and document lifecycle (docstatus) change atomically.
		if doctype == "Expense Claim" and fieldname == "approval_status":
			continue
		df = meta.get_field(fieldname)
		is_appraisal_reflection = doctype == "Appraisal" and fieldname == "reflections"
		if (
			df
			and fieldname in writable
			and not (
				doctype == "Shift Assignment"
				and doc.docstatus == 1
				and not df.allow_on_submit
			)
			and (df.fieldtype in _EDITABLE_FIELD_TYPES or df.fieldtype == "Attach" or is_appraisal_reflection)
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
		if doctype == "Expense Claim Type" and table_fieldname == "accounts":
			for row in cleaned:
				tax_template = row.get("tax_template")
				if not tax_template:
					continue
				template_company = frappe.db.get_value(
					"Purchase Taxes and Charges Template", tax_template, "company"
				)
				if template_company != row.get("company"):
					frappe.throw(
						frappe._("The tax template must belong to the same company as the expense account."),
						frappe.ValidationError,
					)
		doc.set(table_fieldname, cleaned)

	if name:
		doc.save()
	else:
		doc.insert()
	# The refreshed token lets the record page keep editing without a full refetch.
	return {"name": doc.name, "modified": str(doc.modified)}

def get_record_comments(doctype: str, name: str) -> list[dict]:
	"""Comment timeline for a record page, oldest first.

	Leaner than ``frappe.desk.form.load.get_docinfo`` (which also bundles
	attachments, versions and assignments); posting reuses Frappe's own
	``frappe.desk.form.utils.add_comment`` instead of a dokosrh-local endpoint.
	"""
	_assert_record_access(doctype, name, "read")
	if _record_has_launched_anonymous_feedback(doctype, name):
		return []
	return frappe.get_all(
		"Comment",
		filters={"reference_doctype": doctype, "reference_name": name, "comment_type": "Comment"},
		fields=["name", "creation", "content", "owner", "comment_by"],
		order_by="creation asc",
	)

def get_record_versions(doctype: str, name: str) -> list[dict]:
	"""Field-change summaries for an authorized record, without Version read access."""
	_assert_record_access(doctype, name, "read")
	if _record_has_launched_anonymous_feedback(doctype, name):
		return []
	meta = frappe.get_meta(doctype)
	child_metas = {}

	def field_label(fieldname: str, target_meta=None) -> str:
		if fieldname == "docstatus":
			return frappe._("Document Status")
		target_meta = target_meta or meta
		field = target_meta.get_field(fieldname)
		if field and field.label:
			return frappe._(field.label)
		return frappe._(fieldname.replace("_", " ").capitalize())

	record = frappe.db.get_value(doctype, name, ["creation", "owner"], as_dict=True)
	versions = frappe.get_all(
		"Version",
		filters={"ref_doctype": doctype, "docname": name},
		fields=["name", "creation", "owner", "data"],
		order_by="creation desc",
		limit_page_length=20,
	)
	result = [
		{
			"name": f"created-{doctype}-{name}",
			"creation": record.creation,
			"owner": record.owner,
			"action": "created",
		}
	]
	for version in versions:
		try:
			data = frappe.parse_json(version.data) if version.data else {}
		except (TypeError, ValueError):
			data = {}
		fields = []
		changed = data.get("changed")
		if isinstance(changed, dict):
			fields.extend(field_label(fieldname) for fieldname in changed)
		elif isinstance(changed, list):
			fields.extend(
				field_label(row[0]) for row in changed if isinstance(row, (list, tuple)) and row
			)
		for operation, label in (("added", "added"), ("removed", "removed")):
			rows = data.get(operation)
			if isinstance(rows, list):
				fields.extend(
					f"{field_label(row[0])} ({frappe._(label)})"
					for row in rows
					if isinstance(row, (list, tuple)) and row
				)
		for row_change in data.get("row_changed") or []:
			if not isinstance(row_change, (list, tuple)) or len(row_change) < 4:
				continue
			table_field = meta.get_field(row_change[0])
			child_meta = None
			if table_field and table_field.options:
				child_meta = child_metas.setdefault(
					table_field.options, frappe.get_meta(table_field.options)
				)
			fields.extend(
				f"{field_label(row_change[0])}: {field_label(change[0], child_meta)}"
				for change in row_change[3]
				if isinstance(change, (list, tuple)) and change
			)
		if fields:
			result.append(
				{
					"name": version.name,
					"creation": version.creation,
					"owner": version.owner,
					"fields": ", ".join(dict.fromkeys(fields)),
				}
			)
	return result

def _record_has_launched_anonymous_feedback(doctype: str, name: str) -> bool:
	"""Whether this campaign or feedback response belongs to a launched anonymous round."""
	if doctype == "Feedback Campaign":
		return is_launched_anonymous_campaign(name)
	if doctype == "Employee Performance Feedback":
		return is_anonymous_feedback(frappe.get_doc(doctype, name))
	return False

def get_single_settings(doctype: str) -> dict:
	"""Field schema + current values for an allow-listed Single settings doctype."""
	_assert_area_doctype(doctype, _AREA_SINGLE_DOCTYPES, "read")
	meta = frappe.get_meta(doctype)
	doc = frappe.get_single(doctype)
	return {"doctype": doctype, "fields": _form_field_descriptors(meta, doc)}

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
