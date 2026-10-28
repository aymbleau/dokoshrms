from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from hrms.setup import get_custom_fields


def execute():
	field = next(
		field
		for field in get_custom_fields()["Employee"]
		if field["fieldname"] == "expense_claim_payable_account"
	)
	create_custom_fields({"Employee": [field]}, ignore_validate=True)
