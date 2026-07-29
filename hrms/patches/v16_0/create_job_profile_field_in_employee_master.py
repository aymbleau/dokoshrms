import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_field

# Mirrors the Skill Proficiency Level records seeded by hrms.setup.make_fixtures, so
# that sites installed before the job profile feature also get a usable scale. Without
# named levels the proficiency ratings still work, they just read as bare numbers.
DEFAULT_PROFICIENCY_LEVELS = [
	(1, "Awareness", "Understands the basics and works under supervision."),
	(2, "Working Knowledge", "Applies the skill with occasional guidance."),
	(3, "Proficient", "Works autonomously in standard situations."),
	(4, "Advanced", "Handles complex situations and guides others."),
	(5, "Expert", "Recognised reference who defines the practice."),
]


def execute():
	create_custom_field(
		"Employee",
		{
			"fieldname": "job_profile",
			"fieldtype": "Link",
			"label": _("Job Profile"),
			"options": "Job Profile",
			"description": _("Reference job this employee is measured against in skill gap analysis."),
			"insert_after": "grade",
		},
	)

	create_default_proficiency_levels()


def create_default_proficiency_levels():
	# Leave an existing scale alone: a site that already defined its own levels must
	# not have ours appended alongside them.
	if frappe.db.count("Skill Proficiency Level"):
		return

	for level, name, description in DEFAULT_PROFICIENCY_LEVELS:
		frappe.get_doc(
			{
				"doctype": "Skill Proficiency Level",
				"level_name": _(name),
				"level": level,
				"description": _(description),
			}
		).insert(ignore_permissions=True)
