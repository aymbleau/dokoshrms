# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Permission-checked record endpoints."""

import frappe
from frappe.utils import cint, flt, getdate, today

from hrms.api.forms import _EDITABLE_FIELD_TYPES, _child_table_descriptors, _field_descriptor

from hrms.api.security_utils import _assert_record_access, _session_employee


@frappe.whitelist()
def get_record_comments(doctype: str, name: str) -> list[dict]:
	"""Comment timeline for a record page, oldest first.

	Leaner than ``frappe.desk.form.load.get_docinfo`` (which also bundles
	attachments, versions and assignments); posting reuses Frappe's own
	``frappe.desk.form.utils.add_comment`` instead of a dokosrh-local endpoint.
	"""
	_assert_record_access(doctype, name, "read")
	return frappe.get_all(
		"Comment",
		filters={"reference_doctype": doctype, "reference_name": name, "comment_type": "Comment"},
		fields=["name", "creation", "content", "owner", "comment_by"],
		order_by="creation asc",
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


def _record_sections(meta, doc) -> list[dict]:
	"""Readable fields grouped by Tab Break > Section Break, in meta order.

	Returns ``[{key, tab, label, collapsible, fields: [descriptor, …]}]``. The key
	is the Section Break's own fieldname so a client registry can address a section
	stably across upgrades; breaks without one get a positional fallback. Fields
	appearing before the first break land in a synthetic ``_main`` section, and
	sections left with no visible field are dropped so a permlevel-restricted caller
	never sees an empty heading.
	"""
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))
	writable = set(meta.get_permitted_fieldnames(permission_type="write"))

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


@frappe.whitelist()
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
	return {
		"doctype": doctype,
		"name": doc.name,
		"title": _record_title(meta, doc),
		"docstatus": doc.docstatus,
		"is_submittable": bool(meta.is_submittable),
		"modified": str(doc.modified),
		"owner": doc.owner,
		"creation": str(doc.creation),
		"permissions": {
			"read": True,  # implied by reaching here
			"write": frappe.has_permission(doctype, ptype="write", doc=doc),
			"submit": bool(meta.is_submittable) and frappe.has_permission(doctype, ptype="submit", doc=doc),
			"cancel": bool(meta.is_submittable) and frappe.has_permission(doctype, ptype="cancel", doc=doc),
			"delete": frappe.has_permission(doctype, ptype="delete", doc=doc),
		},
		"sections": _record_sections(meta, doc),
		"child_tables": _child_table_descriptors(meta, doc),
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


@frappe.whitelist()
def get_record_figures(doctype: str, name: str) -> dict:
	"""Aggregated key figures for a record page. ``{}`` for uncurated doctypes."""
	_assert_record_access(doctype, name, "read")
	provider = _RECORD_FIGURES.get(doctype)
	return provider(name) if provider else {}
