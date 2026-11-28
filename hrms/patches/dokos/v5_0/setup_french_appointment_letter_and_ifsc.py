# @dokos
import frappe

from hrms.regional.france.hr.appointment_letter_template import setup_appointment_letter_template
from hrms.regional.france.setup import make_property_setters


def execute():
	"""French sites get the French appointment letter template and hide the Indian IFSC code."""
	if not frappe.db.exists("Company", {"country": "France"}):
		return

	setup_appointment_letter_template()
	make_property_setters()
