# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Enforce the 360 anonymity promise on user-facing reads.

HR may see the reviewer roster while configuring a draft. Once an anonymous
campaign launches, only internal campaign processing keeps the associations;
the application exposes aggregate results and each reviewer can access their
own response.
"""

import json
import re
from urllib.parse import unquote

import frappe

FEEDBACK_IDENTITY_FIELDS = frozenset(
	{
		"reviewer",
		"reviewer_name",
		"reviewer_designation",
		"reviewer_relationship",
		"user",
		"owner",
		"modified_by",
	}
)
REVIEWER_ROW_IDENTITY_FIELDS = FEEDBACK_IDENTITY_FIELDS | {"feedback", "relationship", "status"}


def is_launched_anonymous_campaign(name: str | None) -> bool:
	"""True once an anonymous campaign has made its promise to reviewers."""
	return bool(
		name
		and frappe.db.get_value(
			"Feedback Campaign",
			{"name": name, "is_anonymous": 1, "launched_on": ("is", "set")},
			"name",
		)
	)


def is_anonymous_feedback(doc) -> bool:
	"""Check whether a feedback document belongs to a launched anonymous campaign."""
	return is_launched_anonymous_campaign(doc.get("feedback_campaign"))


def is_campaign_reviewer(campaign: str, user: str | None = None) -> bool:
	"""Allow a reviewer to access only the response assigned to their employee record."""
	user = user or frappe.session.user
	employee = frappe.db.get_value("Employee", {"user_id": user}, "name")
	return bool(
		employee and frappe.db.exists("Feedback Reviewer", {"parent": campaign, "reviewer": employee})
	)


def feedback_has_permission(doc, ptype: str | None = None, user: str | None = None) -> bool:
	"""Keep launched anonymous responses private from anyone except their reviewer."""
	if ptype not in ("read", "select") or not is_anonymous_feedback(doc):
		return True
	campaign = doc.get("feedback_campaign")
	return is_campaign_reviewer(campaign, user)


def reviewer_row_has_permission(doc, ptype: str | None = None, user: str | None = None) -> bool:
	"""Prevent direct reads of reviewer rows after an anonymous campaign launches."""
	if ptype not in ("read", "select") or not is_launched_anonymous_campaign(doc.get("parent")):
		return True
	return is_campaign_reviewer(doc.parent, user)


def feedback_permission_query(user: str | None = None, doctype: str | None = None):
	"""Hide individual feedback documents from lists after an anonymous campaign launches."""
	feedback = frappe.qb.DocType("Employee Performance Feedback")
	return _not_launched_anonymous(feedback.feedback_campaign)


def reviewer_permission_query(user: str | None = None, doctype: str | None = None):
	"""Hide anonymous campaign roster rows from list queries."""
	reviewer = frappe.qb.DocType("Feedback Reviewer")
	return _not_launched_anonymous(reviewer.parent)


def _not_launched_anonymous(campaign_field):
	campaign = frappe.qb.DocType("Feedback Campaign")
	private_campaigns = (
		frappe.qb.from_(campaign)
		.select(campaign.name)
		.where((campaign.is_anonymous == 1) & campaign.launched_on.isnotnull())
	)
	return campaign_field.isnull() | campaign_field.notin(private_campaigns)


def anonymize_campaign_dict(data: dict) -> dict:
	"""Remove the reviewer roster from serialized anonymous campaign documents."""
	data["reviewers"] = []
	return data


def anonymize_feedback_dict(data: dict) -> dict:
	"""Remove reviewer identifiers and authorship metadata from a response."""
	for fieldname in FEEDBACK_IDENTITY_FIELDS:
		data.pop(fieldname, None)
	return data


def anonymize_reviewer_row_dict(data: dict) -> dict:
	"""Remove reviewer, relationship and feedback links from a roster row."""
	for fieldname in REVIEWER_ROW_IDENTITY_FIELDS:
		data.pop(fieldname, None)
	return data


def after_request(response, request):
	"""Redact direct field-value APIs and form timelines for launched anonymous campaigns."""
	if not response.is_json:
		return

	payload = response.get_json(silent=True)
	if not isinstance(payload, dict):
		return
	params = _request_params(request)
	doctype, name = _request_document(request, params)
	if doctype:
		try:
			private_record = _record_is_anonymous(doctype, name, params)
		except Exception:
			private_record = True
		if private_record:
			payload.pop("docinfo", None)
			_redact_related_record_payload(payload, request.path)
			if request.path.endswith("/frappe.client.get_value"):
				_redact_requested_value(payload, doctype, params)
		_redact_document_rows(payload, doctype, params, force=private_record)
		response.set_data(frappe.as_json(payload))


def _request_params(request) -> dict:
	"""Read parameters from query, form and JSON RPC requests."""
	params = dict(request.values)
	if request.is_json:
		params.update(request.get_json(silent=True) or {})
	return params


def _request_document(request, params: dict) -> tuple[str | None, str | None]:
	"""Resolve the DocType and name from RPC or REST resource routes."""
	doctype = params.get("doctype") or params.get("dt")
	name = params.get("name") or params.get("dn") or params.get("docname")
	if request.path.startswith("/api/resource/"):
		parts = request.path.removeprefix("/api/resource/").split("/")
		doctype = unquote(parts[0])
		name = unquote(parts[1]) if len(parts) > 1 else name
	return doctype, name


def _redact_related_record_payload(payload: dict, path: str) -> None:
	"""Hide authors, comments, versions and attachments on anonymous record timelines."""
	if path.endswith("/frappe.desk.form.activity.get_activity_timeline"):
		payload["message"] = {
			"activities": [],
			"has_more_emails": False,
			"has_more_milestones": False,
			"next_milestone_start": 0,
		}
	elif path.endswith(
		(
			"/frappe.desk.form.load.get_communications",
			"/frappe.desk.form.load.get_comments",
			"/frappe.desk.form.load.get_filtered_attachments",
		)
	):
		payload["message"] = []
	elif path.endswith("/frappe.desk.form.linked_with.get"):
		payload["message"] = {}
	elif path.endswith(
		(
			"/frappe.desk.form.linked_with.get_submitted_linked_docs",
			"/frappe.desk.form.linked_with.get_linked_docs_to_delete",
		)
	):
		payload["message"] = {"docs": [], "count": 0, "truncated": False}


def _record_is_anonymous(doctype: str, name: str | None, params: dict) -> bool:
	"""Resolve a direct record or field query to its anonymous campaign."""
	if doctype == "Feedback Campaign":
		return is_launched_anonymous_campaign(name or _name_from_filters(doctype, params))
	if doctype == "Employee Performance Feedback":
		name = name or _name_from_filters(doctype, params)
		campaign = (
			frappe.db.get_value(doctype, name, "feedback_campaign")
			if name
			else _filter_value(params, "feedback_campaign")
		)
		return is_launched_anonymous_campaign(campaign)
	if doctype == "Feedback Reviewer":
		name = name or _name_from_filters(doctype, params)
		campaign = params.get("parent") or (
			frappe.db.get_value(doctype, name, "parent") if name else _filter_value(params, "parent")
		)
		return is_launched_anonymous_campaign(campaign)
	return False


def _name_from_filters(doctype: str, params: dict) -> str | None:
	"""Resolve the one record targeted by a client get_value filter."""
	filters = _parse_query_value(params.get("filters"))
	if not filters:
		return None
	if isinstance(filters, str):
		return filters
	return frappe.db.get_value(doctype, filters, "name")


def _filter_value(params: dict, fieldname: str) -> str | None:
	"""Find an equality filter from dict or list-form Frappe query parameters."""
	filters = _parse_query_value(params.get("filters"))
	if isinstance(filters, dict):
		return filters.get(fieldname)
	for row in filters or []:
		if len(row) >= 4 and row[-3] == fieldname and row[-2] == "=":
			return row[-1]
	return None


def _redact_requested_value(payload: dict, doctype: str, params: dict) -> None:
	"""Blank sensitive values returned by frappe.client.get_value."""
	requested = _requested_fields(params)
	blocked = REVIEWER_ROW_IDENTITY_FIELDS if doctype == "Feedback Reviewer" else FEEDBACK_IDENTITY_FIELDS
	if not blocked.intersection({_projected_field_name(field) for field in requested}):
		return
	identity_keys = _requested_identity_keys(doctype, requested)
	message = payload.get("message")
	if isinstance(message, dict):
		for fieldname in identity_keys:
			message.pop(fieldname, None)
	else:
		payload["message"] = None


def _redact_document_rows(payload: dict, doctype: str, params: dict, force: bool = False) -> None:
	"""Strip identity fields from list and document responses, including REST rows."""
	blocked = {
		"Feedback Campaign": None,
		"Employee Performance Feedback": FEEDBACK_IDENTITY_FIELDS,
		"Feedback Reviewer": REVIEWER_ROW_IDENTITY_FIELDS,
	}.get(doctype)
	if blocked is None and doctype != "Feedback Campaign":
		return
	message = payload.get("message", payload.get("data"))
	rows = message if isinstance(message, list) else [message]
	requested_fields = _requested_fields(params)
	identity_keys = _requested_identity_keys(doctype, requested_fields)
	try:
		private_query = (
			_query_contains_anonymous_campaign(doctype, params)
			if not any(_row_name(row, requested_fields) for row in rows)
			else False
		)
	except Exception:
		private_query = True
	for row in rows:
		if not isinstance(row, dict | list):
			continue
		name = _row_name(row, requested_fields) or params.get("name")
		try:
			private_record = _record_is_anonymous(doctype, name, params)
		except Exception:
			private_record = True
		if not force and not private_query and not private_record:
			continue
		if doctype == "Feedback Campaign":
			if isinstance(row, dict):
				row["reviewers"] = []
		elif isinstance(row, dict):
			for fieldname in identity_keys:
				row.pop(fieldname, None)
		else:
			for index, fieldname in enumerate(requested_fields):
				if _projected_field_name(fieldname) in blocked and index < len(row):
					row[index] = None


def _requested_fields(params: dict) -> list:
	"""Normalize the field projection from Frappe list or scalar read APIs."""
	fields = _parse_query_value(params.get("fields") or params.get("fieldname")) or []
	return fields if isinstance(fields, list) else [fields]


def _projected_field_name(field) -> str:
	"""Get the source fieldname before any table prefix or SQL alias."""
	field = field.get("fieldname", "") if isinstance(field, dict) else str(field)
	source = re.split(r"\s+as\s+", field, maxsplit=1, flags=re.IGNORECASE)[0]
	return source.rsplit(".", 1)[-1].strip("` ")


def _requested_identity_keys(doctype: str, fields: list) -> set[str]:
	"""Include caller-selected aliases for reviewer identity fields in redaction."""
	blocked = REVIEWER_ROW_IDENTITY_FIELDS if doctype == "Feedback Reviewer" else FEEDBACK_IDENTITY_FIELDS
	keys = set(blocked)
	for field in fields:
		field = field.get("fieldname", "") if isinstance(field, dict) else str(field)
		parts = re.split(r"\s+as\s+", field, maxsplit=1, flags=re.IGNORECASE)
		if _projected_field_name(field) in blocked and len(parts) == 2:
			keys.add(parts[1].strip().strip('`"'))
	return keys


def _row_name(row, fields: list) -> str | None:
	"""Read the document name from dict or tuple-style list results."""
	if isinstance(row, dict):
		return row.get("name")
	if isinstance(row, list):
		for index, field in enumerate(fields):
			if _projected_field_name(field) == "name" and index < len(row):
				return row[index]
	return None


def _query_contains_anonymous_campaign(doctype: str, params: dict) -> bool:
	"""Detect anonymous rows when a caller omits their names from a list projection."""
	if doctype not in ("Employee Performance Feedback", "Feedback Reviewer"):
		return False
	filters = _parse_query_value(params.get("filters"))
	query = {
		"fields": ["name", "feedback_campaign" if doctype == "Employee Performance Feedback" else "parent"]
	}
	if filters:
		query["filters"] = filters
	if or_filters := _parse_query_value(params.get("or_filters")):
		query["or_filters"] = or_filters
	for key in ("order_by", "limit_start"):
		if params.get(key):
			query[key] = params[key]
	if limit := params.get("limit_page_length") or params.get("limit"):
		query["limit"] = int(limit)
	else:
		query["limit"] = 20
	rows = frappe.get_all(doctype, **query)
	campaigns = {
		row.get("feedback_campaign") or row.get("parent")
		for row in rows
		if row.get("feedback_campaign") or row.get("parent")
	}
	return any(is_launched_anonymous_campaign(campaign) for campaign in campaigns)


def _parse_query_value(value):
	"""Parse JSON-encoded filters without changing already-parsed values."""
	if not isinstance(value, str) or not value:
		return value
	try:
		return json.loads(value)
	except ValueError:
		return value
