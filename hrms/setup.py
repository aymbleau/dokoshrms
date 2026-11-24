import os
from collections import defaultdict

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.desk.page.setup_wizard.install_fixtures import _
from frappe.desk.page.setup_wizard.setup_wizard import make_records
from frappe.permissions import add_permission, update_permission_property

from hrms.hr.doctype.appointment_letter_template.appointment_letter_template import create_default_template
from hrms.overrides.company import delete_company_fixtures
from hrms.subscription_utils import is_new_hr_site, set_hrms_as_default_app


def after_install():
	create_custom_fields(get_custom_fields(), ignore_validate=True)
	rename_employee_details_tab()
	set_employee_form_layout()
	create_salary_slip_loan_fields()
	make_fixtures()
	create_default_template()
	setup_notifications()
	sync_expense_claim_notifications()
	update_hr_defaults()
	# add_non_standard_user_types() # @dokos
	set_single_defaults()
	setup_repost_defaults()
	create_default_role_profiles()
	run_post_install_patches()
	create_custom_role("Manager")
	add_default_hr_permissions()
	add_expense_claim_journal_rules()  # @dokos

	if is_new_hr_site():
		set_hrms_as_default_app()


def add_expense_claim_journal_rules():  # @dokos
	"""Companies created before HRMS was installed have no Expense Claim journal rule."""
	from hrms.overrides.company import add_expense_claim_journal_rule

	for company in frappe.get_all("Company", pluck="name"):
		add_expense_claim_journal_rule(company)


def before_uninstall():
	delete_custom_fields(get_custom_fields())
	delete_custom_fields(get_salary_slip_loan_fields())
	frappe.db.delete("Property Setter", EMPLOYEE_DETAILS_TAB_LABEL)
	for setter in get_employee_layout_setters():
		frappe.db.delete("Property Setter", setter)
	delete_company_fixtures()


def before_disable():
	"""Hide the customizations of this app. The site calls this while the app is still active."""
	from frappe.custom import hide_customizations

	hide_customizations(get_customizations())


def after_enable():
	"""Show the customizations of this app again. The site calls this after the app is active."""
	from frappe.custom import unhide_customizations

	unhide_customizations(get_customizations())


EMPLOYEE_DETAILS_TAB_LABEL = {"doc_type": "Employee", "field_name": "basic_details_tab", "property": "label"}


def rename_employee_details_tab():
	"""The first tab is also labelled Overview, so it is renamed to Details."""
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	make_property_setter(
		"Employee", "basic_details_tab", "label", "Details", "Data", validate_fields_for_doctype=False
	)


# The Employee form, grouped as the profile shows it. Only the layout changes: these ERPNext tabs
# become sections, each moved with its fields to the end of the tab it is grouped under.
EMPLOYEE_TABS_TO_SECTIONS = {
	"personal_details": "contact_details",
	"employment_details": "attendance_and_leave_details",
	"profile_tab": "attendance_and_leave_details",
}
EMPLOYEE_TAB_LABELS = {
	"contact_details": "Personal",
	"attendance_and_leave_details": "Employment",
	"salary_information": "Payroll",
	# ERPNext labels it Profile, the same as the profile tab this app adds
	"profile_tab": "Background",
}


def set_employee_form_layout():
	"""Group the Employee form into Personal, Employment and Payroll.

	A site that arranged the form itself in Customize Form keeps its order. Those property setters
	are not system generated, and the ones made here are, so disabling the app leaves the site's own.
	"""
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	def make(fieldname, property, value, property_type="Data"):
		make_property_setter(
			"Employee", fieldname, property, value, property_type, validate_fields_for_doctype=False
		)

	make("profile_tab", "label", EMPLOYEE_TAB_LABELS["profile_tab"])
	if frappe.db.exists(
		"Property Setter", {"doc_type": "Employee", "property": "field_order", "is_system_generated": 0}
	):
		return

	make_property_setter(
		"Employee", None, "field_order", frappe.as_json(get_employee_field_order()), "Data", for_doctype=True
	)
	for fieldname in EMPLOYEE_TABS_TO_SECTIONS:
		make(fieldname, "fieldtype", "Section Break")
		make(fieldname, "collapsible", "0", "Check")
	for fieldname, label in EMPLOYEE_TAB_LABELS.items():
		make(fieldname, "label", label)


def get_employee_field_order() -> list[str]:
	"""ERPNext's own fields in the grouped order. The custom fields follow their insert_after, and
	a field ERPNext adds later follows the field before it."""
	fields = frappe.get_doc("DocType", "Employee").fields
	order = [field.fieldname for field in fields]
	tab_breaks = {field.fieldname for field in fields if field.fieldtype == "Tab Break"}
	kept_tabs = tab_breaks - set(EMPLOYEE_TABS_TO_SECTIONS)

	def up_to_next(start: str, tabs: set[str]) -> list[str]:
		end = order.index(start) + 1
		while end < len(order) and order[end] not in tabs:
			end += 1
		return order[order.index(start) : end]

	for section, tab in EMPLOYEE_TABS_TO_SECTIONS.items():
		moved = up_to_next(section, tab_breaks)
		for fieldname in moved:
			order.remove(fieldname)
		position = order.index(up_to_next(tab, kept_tabs)[-1]) + 1
		order[position:position] = moved

	return order


def get_employee_layout_setters() -> list[dict]:
	setters = [{"doc_type": "Employee", "property": "field_order", "is_system_generated": 1}]
	for fieldname in EMPLOYEE_TABS_TO_SECTIONS:
		for property in ("fieldtype", "collapsible"):
			setters.append(
				{
					"doc_type": "Employee",
					"field_name": fieldname,
					"property": property,
					"is_system_generated": 1,
				}
			)
	for fieldname in EMPLOYEE_TAB_LABELS:
		setters.append(
			{"doc_type": "Employee", "field_name": fieldname, "property": "label", "is_system_generated": 1}
		)
	return setters


def get_regional_custom_fields():
	"""Return the custom fields that the country of each company adds.

	A country with no regional module, or with no function for these fields, adds nothing.
	"""
	sources = []
	for country in frappe.get_all("Company", pluck="country", distinct=True):
		try:
			getter = frappe.get_attr(f"hrms.regional.{frappe.scrub(country)}.setup.get_custom_fields")
		except (ImportError, AttributeError):
			continue
		sources.append(getter())

	return sources


def get_customizations():
	field_sources = [get_custom_fields(), *get_regional_custom_fields()]
	if "lending" in frappe.get_installed_apps():
		field_sources.append(get_salary_slip_loan_fields())

	fieldnames = defaultdict(list)
	for custom_fields in field_sources:
		for doctype, fields in custom_fields.items():
			fieldnames[doctype].extend(field["fieldname"] for field in fields)

	return {
		"Custom Field": [
			{"dt": doctype, "fieldname": ("in", fields)} for doctype, fields in fieldnames.items()
		],
		"Property Setter": [
			{"doc_type": "Salary Slip", "field_name": "rounded_total", "property": "hidden"},
			{"doc_type": "Salary Slip", "field_name": "rounded_total", "property": "print_hide"},
			EMPLOYEE_DETAILS_TAB_LABEL,
			*get_employee_layout_setters(),
		],
		"Custom DocPerm": [
			{"parent": doctype, "role": role}
			for role, permissions in HR_ROLE_PERMISSIONS.items()
			for doctype in permissions
		],
	}


def after_app_install(app_name):
	"""Set up integrations that only make sense once another app is present"""
	# @dokos: one branch per companion app (lending, lms, helpdesk) instead of upstream's
	# lending-only early return — keep every branch, before_app_uninstall mirrors them.
	if app_name == "lending":
		print("Updating payroll setup for loans")
		create_custom_fields(get_salary_slip_loan_fields(), ignore_validate=True)
		add_lending_docperms_to_ess()

	if app_name == "lms":  # @dokos
		print("Linking training programs to the course catalogue")
		create_custom_fields(get_lms_training_fields(), ignore_validate=True)

	if app_name == "helpdesk":  # @dokos
		print("Setting up the HR service desk")
		from hrms.integrations.helpdesk import setup_hr_desk

		setup_hr_desk()


def before_app_uninstall(app_name):
	"""Clean up integrations when the app they depend on goes away"""
	if app_name == "lending":
		print("Updating payroll setup for loans")
		delete_custom_fields(get_salary_slip_loan_fields())
		remove_lending_docperms_from_ess()

	if app_name == "lms":
		print("Unlinking training programs from the course catalogue")
		delete_custom_fields(get_lms_training_fields())


def get_lms_training_fields():
	"""Link a Training Program to an LMS course, when the LMS app provides one.

	Kept out of get_custom_fields() because the field's Link target only exists
	while the `lms` app is installed — a dangling Link would break the form.
	"""
	return {
		"Training Program": [
			{
				"fieldname": "lms_course",
				"fieldtype": "Link",
				"label": _("Course"),
				"options": "LMS Course",
				"description": _("Course learners follow for this programme."),
				"insert_after": "description",
			}
		]
	}


def get_custom_fields():
	"""HR specific custom fields that need to be added to the masters in ERPNext"""
	# For translations
	__ = _("HR & Payroll")
	__ = _("HR & Payroll Settings")
	__ = _("Default Expense Claim Payable Account")
	__ = _("Default Employee Advance Account")
	__ = _("Default Payroll Payable Account")
	__ = _("Payroll Cost Center")
	__ = _("Leave Block List")
	__ = _("Approvers")
	__ = _("The first Approver in the list will be set as the default Approver.")
	__ = _("Shift Request Approver")
	__ = _("Days for which Holidays are blocked for this department.")
	__ = _("Leave Approver")
	__ = _("Expense Approver")
	__ = _("Appraisal Template")
	__ = _("Required Skills")
	__ = _("Skills")
	__ = _("Employment Type")
	__ = _("Job Applicant")
	__ = _("Grade")
	__ = _("Default Shift")
	__ = _("Health Insurance")
	__ = _("Health Insurance Provider")
	__ = _("Health Insurance No")
	__ = _("Shift Request Approver")
	__ = _("Payroll Cost Center")
	__ = _("Total Expense Claim (via Expense Claims)")
	__ = _("Salary Slip")
	__ = _("HR")

	return {
		"File": [
			{
				"fieldname": "document_type",
				"fieldtype": "Select",
				"label": _("Document Type"),
				"options": "Resume\nOffer\nContract\nOther",
				"insert_after": "file_name",
				"hidden": 1,
			},
		],
		"Company": [
			{
				"fieldname": "hr_and_payroll_tab",
				"fieldtype": "Tab Break",
				"label": _("HR & Payroll"),
				"insert_after": "purchase_expense_contra_account",
			},
			{
				"fieldname": "hr_settings_section",
				"fieldtype": "Section Break",
				"label": "HR & Payroll Settings",
				"insert_after": "hr_and_payroll_tab",
			},
			{
				"depends_on": "eval:!doc.__islocal",
				"fieldname": "default_expense_claim_payable_account",
				"fieldtype": "Link",
				"ignore_user_permissions": 1,
				"label": "Default Expense Claim Payable Account",
				"no_copy": 1,
				"options": "Account",
				"insert_after": "hr_settings_section",
			},
			{
				"fieldname": "default_employee_advance_account",
				"fieldtype": "Link",
				"label": "Default Employee Advance Account",
				"no_copy": 1,
				"options": "Account",
				"insert_after": "default_expense_claim_payable_account",
			},
			{
				"fieldname": "column_break_10",
				"fieldtype": "Column Break",
				"insert_after": "default_employee_advance_account",
			},
			{
				"depends_on": "eval:!doc.__islocal",
				"fieldname": "default_payroll_payable_account",
				"fieldtype": "Link",
				"ignore_user_permissions": 1,
				"label": "Default Payroll Payable Account",
				"no_copy": 1,
				"options": "Account",
				"insert_after": "column_break_10",
			},
		],
		"Department": [
			{
				"fieldname": "section_break_4",
				"fieldtype": "Section Break",
				"insert_after": "disabled",
			},
			{
				"fieldname": "payroll_cost_center",
				"fieldtype": "Link",
				"label": "Payroll Cost Center",
				"options": "Cost Center",
				"insert_after": "section_break_4",
			},
			{
				"fieldname": "column_break_9",
				"fieldtype": "Column Break",
				"insert_after": "payroll_cost_center",
			},
			{
				"description": "Days for which Holidays are blocked for this department.",
				"fieldname": "leave_block_list",
				"fieldtype": "Link",
				"in_list_view": 1,
				"label": "Leave Block List",
				"options": "Leave Block List",
				"insert_after": "column_break_9",
			},
			{
				"description": "The first Approver in the list will be set as the default Approver.",
				"fieldname": "approvers",
				"fieldtype": "Section Break",
				"label": "Approvers",
				"insert_after": "leave_block_list",
			},
			{
				"fieldname": "shift_request_approver",
				"fieldtype": "Table",
				"label": "Shift Request Approver",
				"options": "Department Approver",
				"insert_after": "approvers",
			},
			{
				"fieldname": "leave_approvers",
				"fieldtype": "Table",
				"label": "Leave Approver",
				"options": "Department Approver",
				"insert_after": "shift_request_approver",
			},
			{
				"fieldname": "expense_approvers",
				"fieldtype": "Table",
				"label": "Expense Approver",
				"options": "Department Approver",
				"insert_after": "leave_approvers",
			},
		],
		"Designation": [
			{
				"fieldname": "appraisal_template",
				"fieldtype": "Link",
				"label": "Appraisal Template",
				"options": "Appraisal Template",
				"insert_after": "description",
				"allow_in_quick_entry": 1,
			},
			{
				"fieldname": "required_skills_section",
				"fieldtype": "Section Break",
				"label": "Required Skills",
				"insert_after": "appraisal_template",
			},
			{
				"fieldname": "skills",
				"fieldtype": "Table",
				"label": "Skills",
				"options": "Designation Skill",
				"insert_after": "required_skills_section",
			},
		],
		"Employee": [
			# no insert_after, so the profile is the first tab
			{
				"fieldname": "profile",
				"fieldtype": "Tab Break",
				"label": _("Profile"),
			},
			{
				"fieldname": "employee_profile",
				"fieldtype": "Vue Component",
				"options": "hrms.page.employee-profile",
				"label": _("Profile"),
				"insert_after": "profile",
				"depends_on": "eval:!doc.__islocal",
			},
			# what the employee writes about themselves, shown and edited in the profile above
			{
				"fieldname": "profile_sections",
				"fieldtype": "Table",
				"options": "Employee Profile Section",
				"label": _("Profile Sections"),
				"insert_after": "employee_profile",
				"hidden": 1,
			},
			{
				"fieldname": "overview_tab",
				"fieldtype": "Tab Break",
				"label": _("Overview"),
				"insert_after": "profile_sections",
			},
			# The employee uploads these from their profile, and HR verifies them here. Before Passport
			# Details: after a tab's last field, a custom section would land in the next tab.
			{
				"fieldname": "documents_section",
				"fieldtype": "Section Break",
				"label": _("Documents"),
				"insert_after": "health_insurance_no",
			},
			{
				"fieldname": "documents",
				"fieldtype": "Table",
				"options": "Employee Document",
				"label": _("Documents"),
				"insert_after": "documents_section",
			},
			{
				"fieldname": "overview_html",
				"fieldtype": "HTML",
				"label": _("Overview HTML"),
				"insert_after": "overview_tab",
				"depends_on": "eval:!doc.__islocal",
			},
			{
				"fieldname": "employment_type",
				"fieldtype": "Link",
				"ignore_user_permissions": 1,
				"label": "Employment Type",
				"options": "Employment Type",
				"insert_after": "department",
				"in_list_view": 1,
			},
			{
				"fieldname": "job_applicant",
				"fieldtype": "Link",
				"label": "Job Applicant",
				"options": "Job Applicant",
				"insert_after": "employment_details",
				"depends_on": "eval:doc.job_applicant",
				"read_only": 1,
			},
			{
				"fieldname": "job_offer",
				"fieldtype": "Link",
				"label": _("Job Offer"),
				"options": "Job Offer",
				"insert_after": "job_applicant",
				"depends_on": "eval:doc.job_offer",
				"read_only": 1,
			},
			{
				"fieldname": "grade",
				"fieldtype": "Link",
				"label": "Grade",
				"options": "Employee Grade",
				"insert_after": "branch",
			},
			{
				"fieldname": "job_profile",
				"fieldtype": "Link",
				"label": "Job Profile",
				"options": "Job Profile",
				"description": "Reference job this employee is measured against in skill gap analysis.",
				"insert_after": "grade",
			},
			{
				"fieldname": "default_shift",
				"fieldtype": "Link",
				"label": "Default Shift",
				"options": "Shift Type",
				"insert_after": "holiday_list",
			},
			{
				"collapsible": 1,
				"fieldname": "health_insurance_section",
				"fieldtype": "Section Break",
				"label": "Health Insurance",
				"insert_after": "health_details",
			},
			{
				"fieldname": "health_insurance_provider",
				"fieldtype": "Link",
				"label": "Health Insurance Provider",
				"options": "Employee Health Insurance",
				"insert_after": "health_insurance_section",
			},
			{
				"depends_on": "eval:doc.health_insurance_provider",
				"fieldname": "health_insurance_no",
				"fieldtype": "Data",
				"label": "Health Insurance No",
				"insert_after": "health_insurance_provider",
			},
			{
				"fieldname": "approvers_section",
				"fieldtype": "Section Break",
				"label": "Approvers",
				"insert_after": "default_shift",
			},
			{
				"fieldname": "expense_approver",
				"fieldtype": "Link",
				"label": "Expense Approver",
				"options": "User",
				"insert_after": "approvers_section",
				"ignore_user_permissions": 1,
			},
			{
				"fieldname": "leave_approver",
				"fieldtype": "Link",
				"label": "Leave Approver",
				"options": "User",
				"insert_after": "expense_approver",
				"ignore_user_permissions": 1,
			},
			{
				"fieldname": "column_break_45",
				"fieldtype": "Column Break",
				"insert_after": "leave_approver",
			},
			{
				"fieldname": "shift_request_approver",
				"fieldtype": "Link",
				"label": "Shift Request Approver",
				"options": "User",
				"insert_after": "column_break_45",
				"ignore_user_permissions": 1,
			},
			{
				"fieldname": "employee_advance_account",
				"fieldtype": "Link",
				"label": _("Employee Advance Account"),
				"options": "Account",
				"insert_after": "salary_mode",
			},
			{
				"fieldname": "salary_cb",
				"fieldtype": "Column Break",
				"insert_after": "employee_advance_account",
			},
			{
				"fetch_from": "department.payroll_cost_center",
				"fetch_if_empty": 1,
				"fieldname": "payroll_cost_center",
				"fieldtype": "Link",
				"label": "Payroll Cost Center",
				"options": "Cost Center",
				"insert_after": "salary_cb",
			},
			{
				"fieldname": "expense_claim_payable_account",
				"fieldtype": "Link",
				"label": _("Expense Claim Payable Account"),
				"options": "Account",
				"insert_after": "payroll_cost_center",
				"description": _("Used instead of the company default on this employee's expense claims"),
			},
		],
		"Project": [
			{
				"fieldname": "total_expense_claim",
				"fieldtype": "Currency",
				"label": "Total Expense Claim (via Expense Claims)",
				"read_only": 1,
				"insert_after": "total_costing_amount",
			},
		],
		"Task": [
			{
				"fieldname": "total_expense_claim",
				"fieldtype": "Currency",
				"label": "Total Expense Claim (via Expense Claim)",
				"options": "Company:company:default_currency",
				"read_only": 1,
				"insert_after": "total_costing_amount",
			},
		],
		"Timesheet": [
			{
				"fieldname": "salary_slip",
				"fieldtype": "Link",
				"label": "Salary Slip",
				"no_copy": 1,
				"options": "Salary Slip",
				"print_hide": 1,
				"read_only": 1,
				"insert_after": "column_break_3",
			},
		],
		"Terms and Conditions": [
			{
				"default": "1",
				"fieldname": "hr",
				"fieldtype": "Check",
				"label": "HR",
				"insert_after": "buying",
			},
		],
	}


def make_fixtures():
	records = [
		# expense claim type
		{"doctype": "Expense Claim Type", "name": frappe._("Calls"), "expense_type": frappe._("Calls")},
		{"doctype": "Expense Claim Type", "name": frappe._("Food"), "expense_type": frappe._("Food")},
		{"doctype": "Expense Claim Type", "name": frappe._("Medical"), "expense_type": frappe._("Medical")},
		{"doctype": "Expense Claim Type", "name": frappe._("Others"), "expense_type": frappe._("Others")},
		{"doctype": "Expense Claim Type", "name": frappe._("Travel"), "expense_type": frappe._("Travel")},
		# vehicle service item
		{"doctype": "Vehicle Service Item", "service_item": "Brake Oil"},
		{"doctype": "Vehicle Service Item", "service_item": "Brake Pad"},
		{"doctype": "Vehicle Service Item", "service_item": "Clutch Plate"},
		{"doctype": "Vehicle Service Item", "service_item": "Engine Oil"},
		{"doctype": "Vehicle Service Item", "service_item": "Oil Change"},
		{"doctype": "Vehicle Service Item", "service_item": "Wheels"},
		# leave type
		{
			"doctype": "Leave Type",
			"leave_type_name": frappe._("Casual Leave"),
			"name": frappe._("Casual Leave"),
			"allow_encashment": 1,
			"is_carry_forward": 1,
			"max_continuous_days_allowed": "3",
			"include_holiday": 1,
		},
		{
			"doctype": "Leave Type",
			"leave_type_name": frappe._("Compensatory Off"),
			"name": frappe._("Compensatory Off"),
			"allow_encashment": 0,
			"is_carry_forward": 0,
			"include_holiday": 1,
			"is_compensatory": 1,
		},
		{
			"doctype": "Leave Type",
			"leave_type_name": frappe._("Sick Leave"),
			"name": frappe._("Sick Leave"),
			"allow_encashment": 0,
			"is_carry_forward": 0,
			"include_holiday": 1,
		},
		{
			"doctype": "Leave Type",
			"leave_type_name": frappe._("Privilege Leave"),
			"name": frappe._("Privilege Leave"),
			"allow_encashment": 0,
			"is_carry_forward": 0,
			"include_holiday": 1,
		},
		{
			"doctype": "Leave Type",
			"leave_type_name": frappe._("Leave Without Pay"),
			"name": frappe._("Leave Without Pay"),
			"allow_encashment": 0,
			"is_carry_forward": 0,
			"is_lwp": 1,
			"include_holiday": 1,
		},
		# Employment Type
		{"doctype": "Employment Type", "employee_type_name": frappe._("Full-time")},
		{"doctype": "Employment Type", "employee_type_name": frappe._("Part-time")},
		{"doctype": "Employment Type", "employee_type_name": frappe._("Probation")},
		{"doctype": "Employment Type", "employee_type_name": frappe._("Contract")},
		{"doctype": "Employment Type", "employee_type_name": frappe._("Commission")},
		{"doctype": "Employment Type", "employee_type_name": frappe._("Piecework")},
		{"doctype": "Employment Type", "employee_type_name": frappe._("Intern")},
		{"doctype": "Employment Type", "employee_type_name": frappe._("Apprentice")},
		# Job Applicant Source
		{"doctype": "Job Applicant Source", "source_name": frappe._("Website Listing")},
		{"doctype": "Job Applicant Source", "source_name": frappe._("Walk In")},
		{"doctype": "Job Applicant Source", "source_name": frappe._("Employee Referral")},
		{"doctype": "Job Applicant Source", "source_name": frappe._("Campaign")},
		# Offer Term
		{"doctype": "Offer Term", "offer_term": frappe._("Date of Joining")},
		{"doctype": "Offer Term", "offer_term": frappe._("Annual Salary")},
		{"doctype": "Offer Term", "offer_term": frappe._("Probationary Period")},
		{"doctype": "Offer Term", "offer_term": frappe._("Employee Benefits")},
		{"doctype": "Offer Term", "offer_term": frappe._("Working Hours")},
		{"doctype": "Offer Term", "offer_term": frappe._("Stock Options")},
		{"doctype": "Offer Term", "offer_term": frappe._("Department")},
		{"doctype": "Offer Term", "offer_term": frappe._("Job Description")},
		{"doctype": "Offer Term", "offer_term": frappe._("Responsibilities")},
		{"doctype": "Offer Term", "offer_term": frappe._("Leaves per Year")},
		{"doctype": "Offer Term", "offer_term": frappe._("Notice Period")},
		{"doctype": "Offer Term", "offer_term": frappe._("Incentives")},
		# Skill Proficiency Level — gives the 5-star proficiency rating a shared meaning,
		# without which declared levels cannot be compared between employees.
		{
			"doctype": "Skill Proficiency Level",
			"level_name": frappe._("Awareness"),
			"level": 1,
			"description": frappe._("Understands the basics and works under supervision."),
		},
		{
			"doctype": "Skill Proficiency Level",
			"level_name": frappe._("Working Knowledge"),
			"level": 2,
			"description": frappe._("Applies the skill with occasional guidance."),
		},
		{
			"doctype": "Skill Proficiency Level",
			"level_name": frappe._("Proficient"),
			"level": 3,
			"description": frappe._("Works autonomously in standard situations."),
		},
		{
			"doctype": "Skill Proficiency Level",
			"level_name": frappe._("Advanced"),
			"level": 4,
			"description": frappe._("Handles complex situations and guides others."),
		},
		{
			"doctype": "Skill Proficiency Level",
			"level_name": frappe._("Expert"),
			"level": 5,
			"description": frappe._("Recognised reference who defines the practice."),
		},
		# Employee Document Type — the two sides of the employee vault. Required and
		# expiring flags drive the "missing documents" and "expiring soon" reporting.
		{
			"doctype": "Employee Document Type",
			"document_type": frappe._("Identity Document"),
			"side": "Employee",
			"has_number": 1,
			"is_required": 1,
			"has_expiry": 1,
		},
		{
			"doctype": "Employee Document Type",
			"document_type": frappe._("Proof of Address"),
			"side": "Employee",
			"is_required": 1,
		},
		{
			"doctype": "Employee Document Type",
			"document_type": frappe._("Bank Details"),
			"side": "Employee",
			"is_required": 1,
		},
		{
			"doctype": "Employee Document Type",
			"document_type": frappe._("Diploma"),
			"side": "Employee",
		},
		{
			"doctype": "Employee Document Type",
			"document_type": frappe._("Work Permit"),
			"side": "Employee",
			"has_number": 1,
			"has_expiry": 1,
		},
		{
			"doctype": "Employee Document Type",
			"document_type": frappe._("Employment Contract"),
			"side": "Employer",
			"is_required": 1,
		},
		{
			"doctype": "Employee Document Type",
			"document_type": frappe._("Contract Amendment"),
			"side": "Employer",
		},
		{
			"doctype": "Employee Document Type",
			"document_type": frappe._("Payslip"),
			"side": "Employer",
		},
		{
			"doctype": "Employee Document Type",
			"document_type": frappe._("Work Certificate"),
			"side": "Employer",
		},
		{
			"doctype": "Employee Document Type",
			"document_type": frappe._("Medical Check-up"),
			"side": "Employer",
			"has_expiry": 1,
		},
		# Email Account
		{"doctype": "Email Account", "email_id": "jobs@example.com", "append_to": "Job Applicant"},
	]

	make_records(records)


# @dokos: shared by the 3 standard Leave Application Notifications (upstream PR #5178).
LEAVE_APPLICATION_EMAIL_TEMPLATE = "Leave Application Notification"
# @dokos: subject translated at render time, like the pre-#5178 per-template subjects were.
LEAVE_APPLICATION_EMAIL_SUBJECT = (
	'{{ _("Leave Application") }} {{ name }}: '
	'{{ _("Pending Approval") if status == "Open" else _(status) }}'
)


def setup_notifications():
	base_path = frappe.get_app_path("hrms", "hr", "doctype")

	# Leave Application
	response = frappe.read_file(
		os.path.join(base_path, "leave_application/leave_application_email_template.html")
	)
	records = [
		{
			"doctype": "Email Template",
			# @dokos: untranslated name — the 3 standard Leave Application Notifications link
			# to it by this exact name, so a translated name (fr sites) breaks every send.
			"name": LEAVE_APPLICATION_EMAIL_TEMPLATE,
			"response": response,
			"subject": LEAVE_APPLICATION_EMAIL_SUBJECT,
			"owner": frappe.session.user,
		}
	]

	# Interview
	response = frappe.read_file(
		os.path.join(base_path, "interview/interview_reminder_notification_template.html")
	)
	records += [
		{
			"doctype": "Email Template",
			"name": _("Interview Reminder"),
			"response": response,
			"subject": _("Interview Reminder"),
			"owner": frappe.session.user,
		}
	]
	response = frappe.read_file(
		os.path.join(base_path, "interview/interview_feedback_reminder_template.html")
	)
	records += [
		{
			"doctype": "Email Template",
			"name": _("Interview Feedback Reminder"),
			"response": response,
			"subject": _("Interview Feedback Reminder"),
			"owner": frappe.session.user,
		}
	]

	# Exit Interview
	response = frappe.read_file(
		os.path.join(base_path, "exit_interview/exit_questionnaire_notification_template.html")
	)
	records += [
		{
			"doctype": "Email Template",
			"name": _("Exit Questionnaire Notification"),
			"response": response,
			"subject": _("Exit Questionnaire Notification"),
			"owner": frappe.session.user,
		}
	]

	make_records(records)


def sync_expense_claim_notifications():
	"""Keep the standard Expense Claim notification records in step with their JSON files."""
	from frappe.email.doctype.notification.notification import clear_notification_cache
	from frappe.modules.import_file import import_file_by_path

	base_path = frappe.get_app_path("hrms", "hr", "notification")
	for notification in (
		"expense_claim_pending_approval/expense_claim_pending_approval.json",
		"expense_claim_approver_changed/expense_claim_approver_changed.json",
	):
		import_file_by_path(os.path.join(base_path, notification), force=True)

	clear_notification_cache()


def update_hr_defaults():
	hr_settings = frappe.get_doc("HR Settings")
	hr_settings.emp_created_by = "Naming Series"

	hr_settings.send_interview_reminder = 1
	hr_settings.interview_reminder_template = _("Interview Reminder")
	hr_settings.remind_before = "00:15:00"

	hr_settings.send_interview_feedback_reminder = 1
	hr_settings.feedback_reminder_notification_template = _("Interview Feedback Reminder")

	hr_settings.exit_questionnaire_notification_template = _("Exit Questionnaire Notification")
	hr_settings.save()


def set_single_defaults():
	for dt in ("HR Settings", "Payroll Settings"):
		default_values = frappe.get_all(
			"DocField",
			filters={"parent": dt},
			fields=["fieldname", "default"],
			as_list=True,
		)
		if default_values:
			try:
				doc = frappe.get_doc(dt, dt)
				for fieldname, value in default_values:
					doc.set(fieldname, value)
				doc.flags.ignore_mandatory = True
				doc.save()
			except frappe.ValidationError:
				pass


def create_default_role_profiles():
	for role_profile_name, roles in DEFAULT_ROLE_PROFILES.items():
		if frappe.db.exists("Role Profile", role_profile_name):
			continue

		role_profile = frappe.new_doc("Role Profile")
		role_profile.role_profile = role_profile_name
		for role in roles:
			role_profile.append("roles", {"role": role})

		role_profile.insert(ignore_permissions=True)


def get_post_install_patches():
	return (
		"erpnext.patches.v13_0.move_tax_slabs_from_payroll_period_to_income_tax_slab",
		"erpnext.patches.v13_0.move_doctype_reports_and_notification_from_hr_to_payroll",
		"erpnext.patches.v13_0.move_payroll_setting_separately_from_hr_settings",
		"erpnext.patches.v13_0.update_start_end_date_for_old_shift_assignment",
		"erpnext.patches.v13_0.updates_for_multi_currency_payroll",
		"erpnext.patches.v13_0.update_reason_for_resignation_in_employee",
		"erpnext.patches.v13_0.set_company_in_leave_ledger_entry",
		"erpnext.patches.v13_0.rename_stop_to_send_birthday_reminders",
		"erpnext.patches.v13_0.set_training_event_attendance",
		"erpnext.patches.v14_0.set_payroll_cost_centers",
		"erpnext.patches.v13_0.update_employee_advance_status",
		"erpnext.patches.v13_0.update_expense_claim_status_for_paid_advances",
		"erpnext.patches.v14_0.delete_employee_transfer_property_doctype",
		"erpnext.patches.v13_0.set_payroll_entry_status",
		# HRMS
		"create_country_fixtures",
		"update_allocate_on_in_leave_type",
		"update_performance_module_changes",
	)


def run_post_install_patches():
	print("\nPatching Existing Data...")

	POST_INSTALL_PATCHES = get_post_install_patches()
	frappe.flags.in_patch = True

	try:
		for patch in POST_INSTALL_PATCHES:
			patch_name = patch.split(".")[-1]
			if not patch_name:
				continue

			frappe.get_attr(f"hrms.patches.post_install.{patch_name}.execute")()
	finally:
		frappe.flags.in_patch = False


# LENDING APP SETUP & CLEANUP
def create_salary_slip_loan_fields():
	if "lending" in frappe.get_installed_apps():
		create_custom_fields(get_salary_slip_loan_fields(), ignore_validate=True)


def add_lending_docperms_to_ess():
	doc = frappe.get_doc("User Type", "Employee Self Service")

	loan_docperms = get_lending_docperms_for_ess()
	append_docperms_to_user_type(loan_docperms, doc)

	doc.flags.ignore_links = True
	doc.save(ignore_permissions=True)


def remove_lending_docperms_from_ess():
	doc = frappe.get_doc("User Type", "Employee Self Service")

	loan_docperms = get_lending_docperms_for_ess()

	for row in list(doc.user_doctypes):
		if row.document_type in loan_docperms:
			doc.user_doctypes.remove(row)

	doc.flags.ignore_links = True
	doc.save(ignore_permissions=True)


# ESS USER TYPE SETUP & CLEANUP
def add_non_standard_user_types():
	user_types = get_user_types_data()

	for user_type, data in user_types.items():
		create_custom_role(data)
		create_user_type(user_type, data)


def get_user_types_data():
	return {
		"Employee Self Service": {
			"role": "Employee Self Service",
			"apply_user_permission_on": "Employee",
			"user_id_field": "user_id",
			"doctypes": {
				# masters
				"Holiday List": ["read"],
				"Employee": ["read", "write"],
				"Company": ["read"],
				# payroll
				"Salary Slip": ["read"],
				"Employee Benefit Application": ["read", "write", "create", "delete"],
				# expenses
				"Expense Claim": ["read", "write", "create", "delete"],
				"Expense Claim Type": ["read"],
				"Employee Advance": ["read", "write", "create", "delete"],
				# leave and attendance
				"Leave Type": ["read"],
				"Leave Application": ["read", "write", "create", "delete"],
				"Attendance Request": ["read", "write", "create", "delete"],
				"Compensatory Leave Request": ["read", "write", "create", "delete"],
				# tax
				"Employee Tax Exemption Declaration": ["read", "write", "create", "delete"],
				"Employee Tax Exemption Proof Submission": ["read", "write", "create", "delete"],
				# projects
				"Timesheet": ["read", "write", "create", "delete", "submit", "cancel", "amend"],
				# trainings
				"Training Program": ["read"],
				"Training Feedback": ["read", "write", "create", "delete", "submit", "cancel", "amend"],
				# shifts
				"Employee Checkin": ["read"],
				"Shift Request": ["read", "write", "create", "delete", "submit", "cancel", "amend"],
				# misc
				"Employee Grievance": ["read", "write", "create", "delete"],
				"Employee Referral": ["read", "write", "create", "delete"],
				"Travel Request": ["read", "write", "create", "delete", "submit"],
			},
		}
	}


def get_lending_docperms_for_ess():
	return {
		"Loan": ["read"],
		"Loan Application": ["read", "write", "create", "delete", "submit"],
		"Loan Product": ["read"],
	}


def create_custom_role(role):
	if isinstance(role, str):
		role_name = role
	else:
		role_name = role.get("role")
	if role_name and not frappe.db.exists("Role", role_name):
		frappe.get_doc({"doctype": "Role", "role_name": role_name, "desk_access": 1, "is_custom": 1}).insert(
			ignore_permissions=True
		)


def create_user_type(user_type, data):
	if frappe.db.exists("User Type", user_type):
		doc = frappe.get_cached_doc("User Type", user_type)
		doc.user_doctypes = []
	else:
		doc = frappe.new_doc("User Type")
		doc.update(
			{
				"name": user_type,
				"role": data.get("role"),
				"user_id_field": data.get("user_id_field"),
				"apply_user_permission_on": data.get("apply_user_permission_on"),
			}
		)

	docperms = data.get("doctypes")
	if doc.role == "Employee Self Service" and "lending" in frappe.get_installed_apps():
		docperms.update(get_lending_docperms_for_ess())

	append_docperms_to_user_type(docperms, doc)

	doc.flags.ignore_links = True
	doc.save(ignore_permissions=True)


def append_docperms_to_user_type(docperms, doc):
	existing_doctypes = [d.document_type for d in doc.user_doctypes]

	for doctype, perms in docperms.items():
		if doctype in existing_doctypes:
			continue

		args = {"document_type": doctype}
		for perm in perms:
			args[perm] = 1

		doc.append("user_doctypes", args)


def update_select_perm_after_install():
	sync_expense_claim_notifications()

	if not frappe.flags.update_select_perm_after_migrate:
		return

	frappe.flags.ignore_select_perm = False
	for row in frappe.get_all("User Type", filters={"is_standard": 0}):
		print("Updating user type :- ", row.name)
		doc = frappe.get_doc("User Type", row.name)
		doc.flags.ignore_links = True
		doc.save()

	frappe.flags.update_select_perm_after_migrate = False


def delete_custom_fields(custom_fields: dict):
	"""
	:param custom_fields: a dict like `{'Salary Slip': [{fieldname: 'loans', ...}]}`
	"""
	for doctype, fields in custom_fields.items():
		frappe.db.delete(
			"Custom Field",
			{
				"fieldname": ("in", [field["fieldname"] for field in fields]),
				"dt": doctype,
			},
		)

		frappe.clear_cache(doctype=doctype)


DEFAULT_ROLE_PROFILES = {
	"HR": [
		"HR User",
		"HR Manager",
		"Leave Approver",
		"Expense Approver",
	],
}


def get_salary_slip_loan_fields():
	# For translations
	__ = _("Loan Repayment")
	__ = _("Employee Loan")
	__ = _("Total Principal Amount")
	__ = _("Total Interest Amount")
	__ = _("Total Loan Repayment")
	__ = _("Repay From Salary")
	__ = _("Payroll Payable Account")
	__ = _("Process Payroll Accounting Entry based on Employee")

	return {
		"Salary Slip": [
			{
				"fieldname": "loan_repayment_sb_1",
				"fieldtype": "Section Break",
				"label": "Loan Repayment",
				"depends_on": "total_loan_repayment",
				"insert_after": "base_total_deduction",
			},
			{
				"fieldname": "loans",
				"fieldtype": "Table",
				"label": "Employee Loan",
				"options": "Salary Slip Loan",
				"print_hide": 1,
				"insert_after": "loan_repayment_sb_1",
			},
			{
				"fieldname": "loan_details_sb_1",
				"fieldtype": "Section Break",
				"depends_on": "eval:doc.docstatus != 0",
				"insert_after": "loans",
			},
			{
				"fieldname": "total_principal_amount",
				"fieldtype": "Currency",
				"label": "Total Principal Amount",
				"default": "0",
				"options": "Company:company:default_currency",
				"read_only": 1,
				"insert_after": "loan_details_sb_1",
			},
			{
				"fieldname": "total_interest_amount",
				"fieldtype": "Currency",
				"label": "Total Interest Amount",
				"default": "0",
				"options": "Company:company:default_currency",
				"read_only": 1,
				"insert_after": "total_principal_amount",
			},
			{
				"fieldname": "loan_cb_1",
				"fieldtype": "Column Break",
				"insert_after": "total_interest_amount",
			},
			{
				"fieldname": "total_loan_repayment",
				"fieldtype": "Currency",
				"label": "Total Loan Repayment",
				"default": "0",
				"options": "Company:company:default_currency",
				"read_only": 1,
				"insert_after": "loan_cb_1",
			},
		],
		"Loan": [
			{
				"default": "0",
				"depends_on": 'eval:doc.applicant_type=="Employee"',
				"fieldname": "repay_from_salary",
				"fieldtype": "Check",
				"label": "Repay From Salary",
				"insert_after": "status",
			},
		],
		"Loan Repayment": [
			{
				"default": "0",
				"fieldname": "repay_from_salary",
				"fieldtype": "Check",
				"label": "Repay From Salary",
				"insert_after": "is_term_loan",
			},
			{
				"depends_on": "eval:doc.repay_from_salary",
				"fieldname": "payroll_payable_account",
				"fieldtype": "Link",
				"label": "Payroll Payable Account",
				"mandatory_depends_on": "eval:doc.repay_from_salary",
				"options": "Account",
				"insert_after": "payment_account",
			},
			{
				"default": "0",
				"depends_on": 'eval:doc.applicant_type=="Employee"',
				"fieldname": "process_payroll_accounting_entry_based_on_employee",
				"hidden": 1,
				"fieldtype": "Check",
				"label": "Process Payroll Accounting Entry based on Employee",
				"insert_after": "repay_from_salary",
			},
		],
	}


# Project and Task perms are needed for the Employee Onboarding / Separation flow, which
# creates a Project and Tasks and assigns them to users. assign_to.add() does a read check
# on Task, and on_cancel deletes the Project and its Tasks.
_PROJECT_TASK_PERMS = {
	"Project": {"read": 1, "write": 1, "create": 1, "delete": 1},
	"Task": {"read": 1, "write": 1, "create": 1, "delete": 1},
}

# permissions this app grants on other apps' doctypes
HR_ROLE_PERMISSIONS = {
	"HR User": {
		"Role": {"read": 1},
		"Currency": {"read": 1},
		"Account": {"read": 1, "select": 1},
		"Payment Entry": {"read": 1, "write": 1, "create": 1, "submit": 1},
		**_PROJECT_TASK_PERMS,
	},
	"HR Manager": {
		"Role": {"read": 1},
		"Currency": {"read": 1},
		"Account": {"read": 1, "select": 1},
		"Payment Entry": {"read": 1, "write": 1, "create": 1, "submit": 1},
		"Email Account": {"read": 1},
		**_PROJECT_TASK_PERMS,
	},
	"Manager": {
		"Company": {"read": 1, "select": 1},
		"Department": {"read": 1, "select": 1},
		"Branch": {"read": 1, "select": 1},
		"Designation": {"read": 1, "select": 1},
		"Shift Type": {"read": 1, "select": 1},
		"Shift Location": {"read": 1, "select": 1},
	},
}


def add_default_hr_permissions():
	for role, permissions in HR_ROLE_PERMISSIONS.items():
		for doctype, ptypes in permissions.items():
			add_permission(doctype, role)

			for ptype, value in ptypes.items():
				update_permission_property(doctype, role, permlevel=0, ptype=ptype, value=value)


def setup_repost_defaults():
	accounts_settings = frappe.get_doc("Accounts Settings")
	for x in frappe.get_hooks("repost_allowed_doctypes"):
		accounts_settings.append("repost_allowed_types", {"document_type": x})
	accounts_settings.save()
