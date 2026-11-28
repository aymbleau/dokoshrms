# Copyright (c) 2026, Dokos SAS and Contributors
# License: GNU General Public License v3. See license.txt

"""French default "promesse d'embauche" template.

The standard template follows foreign labour law (retirement age, termination without notice,
cost to company), so French companies get a neutral French letter as their default instead.
"""

import frappe

from hrms.hr.doctype.appointment_letter_template.appointment_letter_template import (
	get_default_letter_body,
	get_default_template,
)

TEMPLATE_NAME = "Promesse d'embauche"
DOCTYPE = "Appointment Letter Template"


def setup_appointment_letter_template() -> None:
	"""Create the French template once.

	It becomes the default only when no default exists, or when the default is the standard
	template left untouched. A template the user wrote or edited stays the default.
	"""
	if frappe.db.exists(DOCTYPE, TEMPLATE_NAME):
		return

	frappe.get_doc(
		{
			"doctype": DOCTYPE,
			"template_name": TEMPLATE_NAME,
			"is_default": int(can_replace_default()),
			"letter_body": get_french_letter_body(),
		}
	).insert(ignore_permissions=True)


def can_replace_default() -> bool:
	default = get_default_template()
	if not default:
		return True
	# compared on the body: the standard template name is translated at install time
	return frappe.db.get_value(DOCTYPE, default, "letter_body") == get_default_letter_body()


def get_french_letter_body() -> str:
	path = frappe.get_app_path("hrms", "regional", "france", "hr", "appointment_letter_body.html")
	body = "".join(line.strip() for line in frappe.read_file(path).splitlines())
	return f'<div class="ql-editor read-mode">{body}</div>'
