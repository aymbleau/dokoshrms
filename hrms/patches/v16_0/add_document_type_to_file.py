from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from hrms.setup import get_custom_fields


def execute():
	"""Add the category field used by the DokosRH applicant documents page."""
	create_custom_fields({"File": get_custom_fields()["File"]}, ignore_validate=True)
