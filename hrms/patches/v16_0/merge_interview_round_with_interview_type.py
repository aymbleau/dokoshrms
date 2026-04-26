import frappe
from frappe.model.rename_doc import rename_doc


def execute():
	updated = []
	if frappe.db.has_table("Interview Round"):
		for interview_round, interview_type in frappe.get_all(
			"Interview Round", fields=["name", "interview_type"], as_list=True
		):
			if not interview_type or interview_type in updated:
				it = frappe.new_doc("Interview Type")
				it.name = interview_round
				it.flags.name_set = True
				it.insert(ignore_if_duplicate=True)
			else:
				rename_doc("Interview Type", interview_type, interview_round)
				updated.append(interview_type)
