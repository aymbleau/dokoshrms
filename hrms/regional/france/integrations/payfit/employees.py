# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""@dokos: link PayFit contracts to Dokos employees.

PayFit identifies a person by a collaborator and each of their employments by a
contract; payroll lines and absences both carry the ``contractId``. The links are
stored on the connection (``employee_mappings``) so payroll and leaves resolve the
same way, and so a link fixed by hand is never lost.
"""

import unicodedata
from typing import TYPE_CHECKING

import frappe
from frappe import _
from frappe.utils import getdate

from hrms.regional.france.integrations.payfit.client import PayfitClient

if TYPE_CHECKING:
	from hrms.hr.doctype.payfit_connection.payfit_connection import PayfitConnection

EMAIL_FIELDS = ("company_email", "personal_email", "prefered_email")


def normalize_name(name: str) -> str:
	"""Canonical form of a person name for tolerant matching.

	PayFit and Dokos names often differ only by accents, punctuation, spacing or case
	(``CharlesHenri Decultot`` vs ``Charles-Henri Decultot``). Decomposing to NFKD,
	dropping combining marks and keeping lowercased alphanumerics collapses both.
	"""
	decomposed = unicodedata.normalize("NFKD", str(name or ""))
	stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
	return "".join(char for char in stripped.lower() if char.isalnum())


class EmployeeIndex:
	"""Employees of a company indexed by email and normalized name.

	A key shared by two employees is ambiguous and dropped, so a line is reported
	unresolved instead of being attached to the wrong person.
	"""

	def __init__(self, company: str):
		self.by_email: dict[str, str] = {}
		self.by_name: dict[str, str] = {}
		ambiguous_emails: set[str] = set()
		ambiguous_names: set[str] = set()

		employees = frappe.get_all(
			"Employee",
			filters={"company": company},
			fields=["name", "employee_name", *EMAIL_FIELDS],
		)
		for employee in employees:
			for field in EMAIL_FIELDS:
				_add(
					self.by_email,
					ambiguous_emails,
					(employee.get(field) or "").strip().lower(),
					employee.name,
				)
			_add(self.by_name, ambiguous_names, normalize_name(employee.employee_name), employee.name)

		for key in ambiguous_emails:
			self.by_email.pop(key, None)
		for key in ambiguous_names:
			self.by_name.pop(key, None)

	def match(self, email: str | None = None, name: str | None = None) -> tuple[str | None, str | None]:
		"""Return ``(employee, method)``, trying the email before the name."""
		if email and (employee := self.by_email.get(email.strip().lower())):
			return employee, "Email"
		if name and (employee := self.by_name.get(normalize_name(name))):
			return employee, "Name"
		return None, None


def _add(index: dict[str, str], ambiguous: set[str], key: str, employee: str) -> None:
	if not key:
		return
	if key in index and index[key] != employee:
		ambiguous.add(key)
	else:
		index[key] = employee


def get_contract_employees(connection: "PayfitConnection") -> dict[str, str]:
	"""``{payfit_contract_id: employee}`` for every linked contract."""
	return {
		row.payfit_contract_id: row.employee
		for row in connection.employee_mappings
		if row.payfit_contract_id and row.employee
	}


def contract_for(connection: "PayfitConnection", employee: str, on_date) -> str:
	"""The PayFit contract of ``employee`` that covers ``on_date``.

	An employee can have several contracts in PayFit (a fixed term then a permanent
	one). Throw when no linked contract covers the date, or when several do.
	"""
	on_date = getdate(on_date)
	rows = [
		row for row in connection.employee_mappings if row.employee == employee and row.payfit_contract_id
	]
	if not rows:
		frappe.throw(_("Employee {0} is not linked to a PayFit contract").format(employee))
	if len(rows) == 1:
		return rows[0].payfit_contract_id

	covering = [
		row
		for row in rows
		if (not row.contract_start_date or getdate(row.contract_start_date) <= on_date)
		and (not row.contract_end_date or getdate(row.contract_end_date) >= on_date)
	]
	if len(covering) != 1:
		frappe.throw(
			_("Employee {0} has {1} PayFit contracts on {2}: fetch the employees from PayFit again").format(
				employee, len(covering), frappe.format(on_date, "Date")
			)
		)
	return covering[0].payfit_contract_id


def fetch_employees(connection: "PayfitConnection") -> dict:
	"""Add every PayFit contract to the connection and match it to an employee.

	Rows matched by hand (``Manual``) are kept as they are.
	"""
	client = PayfitClient(connection)
	collaborators = {collaborator.get("id"): collaborator for collaborator in client.list_collaborators()}
	contracts = client.list_contracts()

	index = EmployeeIndex(connection.company)
	rows = {row.payfit_contract_id: row for row in connection.employee_mappings}
	for contract in contracts:
		contract_id = contract.get("id") or contract.get("contractId")
		if not contract_id:
			continue

		collaborator = collaborators.get(contract.get("collaboratorId")) or {}
		row = rows.get(contract_id) or connection.append(
			"employee_mappings", {"payfit_contract_id": contract_id}
		)
		rows[contract_id] = row
		row.payfit_collaborator_id = collaborator.get("id")
		row.payfit_name = collaborator_name(collaborator)
		row.payfit_email = collaborator_email(collaborator)
		row.contract_start_date = contract_date(contract, "startDate", "start_date")
		row.contract_end_date = contract_date(contract, "endDate", "end_date")

		if row.match_method == "Manual" and row.employee:
			continue

		employee, method = index.match(row.payfit_email, row.payfit_name)
		if employee or not row.employee:
			row.employee, row.match_method = employee, method

	connection.save()
	matched = sum(1 for row in connection.employee_mappings if row.employee)
	return {"total": len(connection.employee_mappings), "matched": matched}


def contract_date(contract: dict, *keys: str):
	for key in keys:
		value = contract.get(key)
		if isinstance(value, dict):
			value = value.get("date")
		if value:
			return getdate(value)
	return None


def collaborator_name(collaborator: dict) -> str | None:
	name = " ".join(part for part in (collaborator.get("firstName"), collaborator.get("lastName")) if part)
	return name or collaborator.get("fullName") or None


def collaborator_email(collaborator: dict) -> str | None:
	for key in ("email", "professionalEmail", "personalEmail"):
		if collaborator.get(key):
			return collaborator[key]
	for entry in collaborator.get("emails") or []:
		email = entry.get("email") if isinstance(entry, dict) else entry
		if email:
			return email
	return None
