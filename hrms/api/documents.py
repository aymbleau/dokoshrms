# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Employee document vault and compliance endpoints."""

import frappe

from hrms.api.security_utils import _assert_hr_area, _session_employee


@frappe.whitelist()
def get_my_documents() -> dict:
	"""Return the session user's document vault and missing mandatory documents."""

	employee = _session_employee()

	if not employee:
		return {
			"employee": None,
			"documents": [],
			"missing_employee": [],
			"missing_employer": [],
		}

	from hrms.hr.doctype.employee_document.employee_document import get_my_missing_mandatory_documents

	documents = frappe.get_list(
		"Employee Document",
		filters={"employee": employee},
		fields=[
			"name",
			"document_type",
			"side",
			"file",
			"valid_from",
			"valid_until",
			"uploaded_by",
			"creation",
		],
		order_by="side asc, creation desc",
	)

	missing_employee = get_my_missing_mandatory_documents()

	# Employer-side missing docs are only relevant for HR; self-service doesn't need them.
	missing_employer = []

	return {
		"employee": employee,
		"documents": documents,
		"missing_employee": missing_employee,
		"missing_employer": missing_employer,
	}


@frappe.whitelist()
def get_hr_documents_overview() -> dict:
	"""Org-wide view of missing mandatory documents, grouped by document type.

	Reuses the same per-employee rule as get_my_documents (get_missing_mandatory_
	documents) rather than re-deriving mandatory/side logic here — just aggregated
	the other way round: by document type instead of by employee.
	"""
	_assert_hr_area()

	from hrms.hr.doctype.employee_document.employee_document import (
		get_missing_mandatory_documents,
	)

	employees = frappe.get_all(
		"Employee",
		filters={"status": "Active"},
		fields=["name", "employee_name", "department", "designation"],
	)

	by_type = {}
	for emp in employees:
		for row in get_missing_mandatory_documents(emp.name):
			key = (row.get("document_type"), row.get("side"))
			by_type.setdefault(key, []).append(emp)

	groups = [
		{
			"document_type": doc_type,
			"side": side,
			"employees": emps,
		}
		for (doc_type, side), emps in by_type.items()
	]
	# Employee-side gaps (the person owes the document) surface before
	# Employer-side ones (HR owes it) — that's the actionable-for-HR order.
	groups.sort(key=lambda g: (g["side"] != "Employee", g["document_type"]))

	return {
		"employees_total": len(employees),
		"groups": groups,
	}


@frappe.whitelist()
def get_hr_documents() -> dict:
	_assert_hr_area()

	documents = frappe.get_all(
		"Employee Document",
		fields=[
			"name",
			"employee",
			"employee_name",
			"document_type",
			"side",
			"file",
			"valid_until",
			"is_confidential",
			"creation",
			"modified",
		],
		order_by="modified desc",
		limit_page_length=1000,
	)

	return {
		"documents": documents,
		"total": len(documents),
	}


@frappe.whitelist()
def get_employee_document_type(document_type: str) -> dict:
	"""Return the rules attached to an Employee Document Type."""

	if not document_type:
		return {}

	if not frappe.db.exists("Employee Document Type", document_type):
		return {}

	doc = frappe.get_doc("Employee Document Type", document_type)

	return {
		"name": doc.name,
		"side": doc.side,
		"is_mandatory": doc.is_mandatory,
		"has_expiry": doc.has_expiry,
		"retention_months": doc.retention_months,
		"description": doc.description,
	}


