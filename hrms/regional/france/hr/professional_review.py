# Copyright (c) 2026, Dokos SAS and Contributors
# License: GNU General Public License v3. See license.txt

"""French "entretien professionnel" defaults.

A legal obligation distinct from the annual performance review: every employee is
entitled to one at least every two years, and it looks at career path, training
and qualification rather than at results delivered over the period.
"""

import frappe
from frappe import _

# Article L6315-1 of the French Code du travail: at least once every two years.
PROFESSIONAL_REVIEW_INTERVAL_YEARS = 2

TEMPLATE_NAME = "Entretien professionnel"


def setup_professional_review_template():
	"""Seed the KRA + template used for the entretien professionnel.

	Left alone if it already exists, so a site that has adapted the wording keeps it.
	"""
	if frappe.db.exists("Appraisal Template", TEMPLATE_NAME):
		return

	topics = [
		(
			_("Career Path"),
			_("Review of the career path since the last interview and the employee's own wishes."),
		),
		(_("Training"), _("Training followed, and training needed for the period ahead.")),
		(
			_("Qualification and Certification"),
			_("Progress towards a qualification, certification or validation of experience."),
		),
		(_("Employability"), _("Skills to develop to stay employable in the role and beyond.")),
	]

	kras = []
	for title, description in topics:
		if not frappe.db.exists("KRA", title):
			frappe.get_doc({"doctype": "KRA", "title": title, "description": description}).insert(
				ignore_permissions=True
			)
		kras.append(title)

	# Equal weighting: the entretien professionnel is a structured conversation, not
	# a scored assessment, so no topic outranks another.
	weightage = round(100 / len(kras), 2)
	goals = [{"key_result_area": kra, "per_weightage": weightage} for kra in kras]
	# Absorb the rounding remainder on the last row so the total is exactly 100.
	goals[-1]["per_weightage"] = round(100 - weightage * (len(kras) - 1), 2)

	frappe.get_doc(
		{
			"doctype": "Appraisal Template",
			"template_title": TEMPLATE_NAME,
			"description": _(
				"Structured career conversation required at least every two years under French law."
			),
			"goals": goals,
		}
	).insert(ignore_permissions=True)
