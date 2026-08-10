import frappe

# Property Setters the France regional setup used to create for Leave Type fields that no
# longer exist. `based_on_date_of_joining` was dropped from Leave Type by
# hrms/patches/post_install/update_allocate_on_in_leave_type.py (superseded by
# `allocate_on_day`), but the setter kept being recreated on every regional setup run and
# lingers on sites installed before it was removed from hrms/regional/france/setup.py.
STALE_SETTERS = [
	{"doc_type": "Leave Type", "field_name": "based_on_date_of_joining"},
]


def execute():
	for filters in STALE_SETTERS:
		for name in frappe.get_all("Property Setter", filters=filters, pluck="name"):
			frappe.delete_doc("Property Setter", name, ignore_missing=True, force=True)
