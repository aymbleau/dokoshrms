# Copyright (c) 2026, Dokos SAS and Contributors
# License: GNU General Public License v3. See license.txt

import frappe

from hrms.hr.doctype.appointment_letter_template.appointment_letter_template import (
	create_default_template,
	get_default_template,
)
from hrms.regional.france.hr.appointment_letter_template import (
	TEMPLATE_NAME,
	setup_appointment_letter_template,
)
from hrms.tests.utils import HRMSTestSuite

DOCTYPE = "Appointment Letter Template"


class TestFrenchAppointmentLetterTemplate(HRMSTestSuite):
	def setUp(self):
		frappe.db.delete(DOCTYPE)

	def test_replaces_untouched_standard_default(self):
		create_default_template()
		setup_appointment_letter_template()
		self.assertEqual(get_default_template(), TEMPLATE_NAME)

	def test_becomes_default_when_none_exists(self):
		setup_appointment_letter_template()
		self.assertEqual(get_default_template(), TEMPLATE_NAME)

	def test_keeps_edited_default(self):
		create_default_template()
		frappe.db.set_value(DOCTYPE, get_default_template(), "letter_body", "<p>Own wording</p>")
		standard = get_default_template()

		setup_appointment_letter_template()

		self.assertEqual(get_default_template(), standard)
		self.assertTrue(frappe.db.exists(DOCTYPE, TEMPLATE_NAME))

	def test_does_not_recreate_existing_template(self):
		setup_appointment_letter_template()
		frappe.db.set_value(DOCTYPE, TEMPLATE_NAME, {"letter_body": "<p>Adapted</p>", "is_default": 0})

		setup_appointment_letter_template()

		self.assertEqual(frappe.db.get_value(DOCTYPE, TEMPLATE_NAME, "letter_body"), "<p>Adapted</p>")
		self.assertFalse(get_default_template())

	def test_hides_ifsc_code_on_bank_details_change_request(self):
		from hrms.regional.france.setup import make_property_setters

		make_property_setters()
		self.assertTrue(frappe.get_meta("Bank Details Change Request").get_field("ifsc_code").hidden)
