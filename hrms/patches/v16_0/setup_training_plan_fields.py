import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from hrms.setup import get_lms_training_fields


def execute():
	"""Back-fill the LMS course link on sites where `lms` was installed before hrms gained it.

	after_app_install only fires when the app is installed, so a site that already
	had `lms` when this feature shipped would otherwise never get the field.
	"""
	if "lms" not in frappe.get_installed_apps():
		return

	if not frappe.db.exists("DocType", "LMS Course"):
		return

	create_custom_fields(get_lms_training_fields(), ignore_validate=True)
