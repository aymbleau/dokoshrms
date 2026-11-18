# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""The employee document vault.

Two sides live in the same table: documents the employee supplies (identity, bank
details, diplomas) and documents the employer produces (contract, payslips,
certificates). Access is row-level, not role-level — an employee sees their own
file and nothing else — so it is enforced through both a permission query
condition (list views, reports) and a has_permission check (individual records).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, getdate, today

from erpnext.setup.doctype.employee.employee import get_employee_email

from hrms.api.security_utils import HR_ROLES

# How far ahead an expiring document is reported, so there is time to renew it.
EXPIRY_WARNING_DAYS = 60


class EmployeeVaultDocument(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		document_type: DF.Link
		employee: DF.Link
		employee_name: DF.Data | None
		file: DF.Attach
		has_expiry: DF.Check
		is_confidential: DF.Check
		naming_series: DF.Literal["HR-DOC-.YYYY.-"]
		notes: DF.SmallText | None
		side: DF.Literal["Employee", "Employer"]
		uploaded_by: DF.Link | None
		valid_from: DF.Date | None
		valid_until: DF.Date | None
	# end: auto-generated types

	def before_insert(self):
		if not self.uploaded_by:
			self.uploaded_by = frappe.session.user

	def validate(self):
		self.validate_validity_period()
		self.validate_own_document()

	def validate_validity_period(self):
		if self.valid_from and self.valid_until and getdate(self.valid_until) < getdate(self.valid_from):
			frappe.throw(_("Valid Until cannot be before Valid From."), title=_("Invalid Validity Period"))

	def validate_own_document(self):
		"""An employee may only file documents against their own record."""
		if _is_hr_user():
			return

		if self.employee != _session_employee():
			frappe.throw(
				_("You can only add documents to your own file."),
				frappe.PermissionError,
				title=_("Not Allowed"),
			)

		if self.is_confidential:
			frappe.throw(
				_("Only HR can mark a document confidential."),
				frappe.PermissionError,
				title=_("Not Allowed"),
			)


def _session_employee() -> str | None:
	return frappe.db.get_value("Employee", {"user_id": frappe.session.user}, "name")


def _is_hr_user() -> bool:
	if frappe.session.user == "Administrator":
		return True
	return bool(set(HR_ROLES) & set(frappe.get_roles()))


def _is_hr_manager() -> bool:
	if frappe.session.user == "Administrator":
		return True
	return "HR Manager" in frappe.get_roles()


def get_permission_query_conditions(user: str | None = None) -> str:
	"""Restrict list views and reports to what the caller may see.

	HR Managers see everything. HR Users see everything except confidential files.
	Everybody else sees their own non-confidential documents only.
	"""
	user = user or frappe.session.user

	if user == "Administrator":
		return ""

	roles = set(frappe.get_roles(user))

	if "HR Manager" in roles:
		return ""

	if "HR User" in roles:
		return "`tabEmployee Vault Document`.`is_confidential` = 0"

	employee = frappe.db.get_value("Employee", {"user_id": user}, "name")
	if not employee:
		# No linked Employee means no vault of their own to look at.
		return "1 = 0"

	return f"""`tabEmployee Vault Document`.`employee` = {frappe.db.escape(employee)}
		and `tabEmployee Vault Document`.`is_confidential` = 0"""


def has_permission(doc, ptype: str = "read", user: str | None = None) -> bool:
	"""Row-level check for an individual document.

	The query condition above covers lists; this covers direct access to one record,
	which would otherwise bypass it.
	"""
	user = user or frappe.session.user

	if user == "Administrator":
		return True

	roles = set(frappe.get_roles(user))

	if "HR Manager" in roles:
		return True

	if "HR User" in roles:
		return not doc.is_confidential

	if doc.is_confidential:
		return False

	employee = frappe.db.get_value("Employee", {"user_id": user}, "name")
	if not employee or doc.employee != employee:
		return False

	# Employees may read and file their own documents, but not rewrite or remove
	# what is already in their file — the vault is a record, not a scratch pad.
	return ptype in ("read", "create", "print", "email")


@frappe.whitelist()
def get_missing_mandatory_documents(employee: str | None = None) -> list[dict]:
	"""Mandatory document types with nothing filed against them."""
	if not _is_hr_user():
		frappe.throw(
			_("Only HR users can view organisation-wide document compliance."),
			frappe.PermissionError,
		)
	mandatory = frappe.get_all(
		"Employee Document Type",
		filters={"is_required": 1},
		fields=["name", "side"],
	)
	if not mandatory:
		return []

	employees = (
		[employee] if employee else frappe.get_all("Employee", filters={"status": "Active"}, pluck="name")
	)
	if not employees:
		return []

	filed = frappe.get_all(
		"Employee Vault Document",
		filters={"employee": ("in", employees)},
		fields=["employee", "document_type"],
	)
	filed_pairs = {(row.employee, row.document_type) for row in filed}

	names = dict(
		frappe.get_all(
			"Employee",
			filters={"name": ("in", employees)},
			fields=["name", "employee_name"],
			as_list=True,
		)
	)

	return [
		{
			"employee": emp,
			"employee_name": names.get(emp),
			"document_type": doc_type.name,
			"side": doc_type.side,
		}
		for emp in employees
		for doc_type in mandatory
		if (emp, doc_type.name) not in filed_pairs
	]


@frappe.whitelist()
def get_my_missing_mandatory_documents() -> list[dict]:
	"""Missing mandatory documents for the SESSION employee only (self-service).

	Returns only Employee-side mandatory documents that the current employee
	has not yet filed. No HR role required.
	"""
	employee = _session_employee()
	if not employee:
		return []

	mandatory = frappe.get_all(
		"Employee Document Type",
		filters={"is_required": 1, "side": "Employee"},
		fields=["name"],
	)
	if not mandatory:
		return []

	filed = frappe.get_all(
		"Employee Vault Document",
		filters={"employee": employee},
		fields=["document_type"],
	)
	filed_types = {row.document_type for row in filed}

	return [
		{
			"employee": employee,
			"document_type": doc_type.name,
			"side": "Employee",
		}
		for doc_type in mandatory
		if doc_type.name not in filed_types
	]


@frappe.whitelist(methods=["POST"])
def remind_missing_document(employee: str, document_type: str) -> dict:
	"""Email an employee about a mandatory document that is still missing.

	Statuses acknowledged by the UI:

	* ``sent``          — the reminder email was dispatched.
	* ``already_filed`` — the document has been filed in the meantime; nothing sent.
	* ``no_email``      — no usable address could be resolved; nothing sent.
	"""
	if not _is_hr_user():
		frappe.throw(
			_("Only HR users can remind employees about missing documents."),
			frappe.PermissionError,
		)

	if not frappe.db.exists("Employee", employee):
		frappe.throw(_("Employee {0} does not exist.").format(employee))

	if not frappe.db.exists("Employee Document Type", document_type):
		frappe.throw(
			_("Document type {0} does not exist.").format(document_type),
			title=_("Invalid Document Type"),
		)

	if not frappe.db.get_value("Employee Document Type", document_type, "is_required"):
		frappe.throw(
			_("Document type {0} is not mandatory.").format(document_type),
			title=_("Invalid Document Type"),
		)

	still_missing = {row["document_type"] for row in get_missing_mandatory_documents(employee)}
	if document_type not in still_missing:
		return {"status": "already_filed"}

	email = _employee_email(employee)
	if not email:
		return {"status": "no_email"}

	frappe.sendmail(
		recipients=[email],
		subject=_("Missing mandatory document"),
		message=_(
			"The mandatory document “{0}” is missing from your file. "
			"Please upload it from your documents area: {1}"
		).format(document_type, frappe.utils.get_url("/dokosrh/documents")),
		reference_doctype="Employee Vault Document",
	)

	return {"status": "sent"}


def _employee_email(employee: str) -> str | None:
	try:
		return get_employee_email(frappe.get_cached_doc("Employee", employee))
	except frappe.DoesNotExistError:
		return None


@frappe.whitelist()
def get_expiring_documents(within_days: int = EXPIRY_WARNING_DAYS) -> list[dict]:
	"""Documents whose validity ends soon, or has already ended."""
	if not _is_hr_user():
		frappe.throw(
			_("Only HR users can view organisation-wide document expiry information."),
			frappe.PermissionError,
		)
	return frappe.get_all(
		"Employee Vault Document",
		filters={
			"valid_until": ("<=", add_days(today(), int(within_days))),
			"has_expiry": 1,
		},
		fields=["name", "employee", "employee_name", "document_type", "side", "valid_until"],
		order_by="valid_until asc",
	)


def notify_expiring_documents():
	"""Daily scheduled task: tell HR which documents need renewing.

	Runs unattended, so it must not raise: a failure here would stall the rest of
	the daily queue.
	"""
	expiring = get_expiring_documents()
	if not expiring:
		return

	recipients = _hr_manager_emails()
	if not recipients:
		return

	rows = "".join(_expiring_document_row(row) for row in expiring)

	frappe.sendmail(
		recipients=recipients,
		subject=_("Employee documents expiring soon"),
		message=_("The following employee documents are reaching the end of their validity:")
		+ f"<table border='1' cellpadding='6' style='border-collapse:collapse'>"
		f"<tr><th>{_('Employee')}</th><th>{_('Document')}</th><th>{_('Valid Until')}</th></tr>"
		f"{rows}</table>",
		reference_doctype="Employee Vault Document",
	)


def _hr_manager_emails() -> list[str]:
	users = frappe.get_all(
		"Has Role",
		filters={"role": "HR Manager", "parenttype": "User"},
		pluck="parent",
	)
	if not users:
		return []

	return frappe.get_all(
		"User",
		filters={"name": ("in", users), "enabled": 1},
		pluck="email",
	)


def _expiring_document_row(row) -> str:
	employee = frappe.utils.escape_html(row.employee_name or row.employee)
	document_type = frappe.utils.escape_html(row.document_type)
	valid_until = frappe.utils.format_date(row.valid_until)
	return f"<tr><td>{employee}</td><td>{document_type}</td><td>{valid_until}</td></tr>"
