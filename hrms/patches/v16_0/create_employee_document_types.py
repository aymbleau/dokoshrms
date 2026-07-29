import frappe
from frappe import _

# Mirrors the Employee Document Type records seeded by hrms.setup.make_fixtures, so
# sites installed before the vault shipped get a usable starting set. Tuples are
# (name, side, is_mandatory, has_expiry).
DEFAULT_DOCUMENT_TYPES = [
	("Identity Document", "Employee", 1, 1),
	("Proof of Address", "Employee", 1, 0),
	("Bank Details", "Employee", 1, 0),
	("Diploma", "Employee", 0, 0),
	("Work Permit", "Employee", 0, 1),
	("Employment Contract", "Employer", 1, 0),
	("Contract Amendment", "Employer", 0, 0),
	("Payslip", "Employer", 0, 0),
	("Work Certificate", "Employer", 0, 0),
	("Medical Check-up", "Employer", 0, 1),
]


def execute():
	# Leave an existing set alone: a site that has defined its own document types
	# must not have ours appended alongside them.
	if frappe.db.count("Employee Document Type"):
		return

	for document_type, side, is_mandatory, has_expiry in DEFAULT_DOCUMENT_TYPES:
		frappe.get_doc(
			{
				"doctype": "Employee Document Type",
				"document_type": _(document_type),
				"side": side,
				"is_mandatory": is_mandatory,
				"has_expiry": has_expiry,
			}
		).insert(ignore_permissions=True)
