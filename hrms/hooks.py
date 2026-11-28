app_name = "hrms"
app_title = "HRMS"
app_publisher = "Frappe Technologies Pvt. Ltd."
app_description = "Modern HR and Payroll Software"
app_email = "contact@frappe.io"
app_license = "GNU General Public License (v3)"
required_apps = ["erpnext"]
source_link = "http://gitlab.com/dokos/hrms"
app_logo_url = "/assets/hrms/images/dokos-hr-logo.svg"
app_home = "/desk/hr-setup"


add_to_apps_screen = [
	{
		"name": "hrms",
		# @dokos: fork branding — upstream's frappe-hr-logo.svg is not shipped in the fork
		"logo": "/assets/hrms/images/dokos-hr-logo.svg",
		"title": "HR",  # @dokos
		"route": app_home,
		"setup_wizard_text": "Let's build a workplace your team will love.",
		"has_permission": "hrms.hr.utils.check_app_permission",
		"sequence_id": 2,
	}
]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
app_include_js = [
	"hrms.bundle.js",
]
app_include_css = "hrms.bundle.css"
code_only_modules = {"HR": ["HR Setup"]}
app_include_icons = ["/assets/hrms/icons/module-icons.svg"]

# website

# include js, css files in header of web template
# web_include_css = "/assets/hrms/css/hrms.css"
# web_include_js = "/assets/hrms/js/hrms.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "hrms/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
	"Employee": ["public/js/erpnext/employee.js", "public/js/erpnext/employee_overview.js"],
	"Company": "public/js/erpnext/company.js",
	"Department": "public/js/erpnext/department.js",
	"Timesheet": "public/js/erpnext/timesheet.js",
	"Payment Entry": "public/js/erpnext/payment_entry.js",
	"Journal Entry": "public/js/erpnext/journal_entry.js",
	"Delivery Trip": "public/js/erpnext/delivery_trip.js",
	"Bank Transaction": "public/js/erpnext/bank_transaction.js",
}

doctype_regional_js = {
	"Holiday List": {"France": "public/js/regional/france/holiday_list.js"},
	"Leave Type": {"France": "public/js/regional/france/leave_type.js"},
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

calendars = ["Leave Application"]

# Generators
# ----------

# automatically create page for each record of this doctype
website_generators = ["Job Opening"]

website_route_rules = [
	{"from_route": "/hrms/<path:app_path>", "to_route": "hrms"},
	{"from_route": "/hr/<path:app_path>", "to_route": "roster"},
	{"from_route": "/dokosrh", "to_route": "dokosrh"},
	{"from_route": "/dokosrh/<path:app_path>", "to_route": "dokosrh"},
]

# Send the legacy standalone roster URL to the roster view now hosted inside the
# /dokosrh frontend. The old roster SPA (www/roster.*, public/roster) is kept in
# place; only the entry URL is redirected.
website_redirects = [
	{"source": "/hr/roster", "target": "/dokosrh/roster"},
	{"source": r"/hr/roster/(.*)", "target": "/dokosrh/roster"},
]
# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
	"methods": [
		"hrms.utils.get_country",
	],
}

# Installation
# ------------

# before_install = "hrms.install.before_install"
after_install = "hrms.install.after_install"
after_migrate = "hrms.setup.update_select_perm_after_install"

setup_wizard_requires = "assets/hrms/js/setup_wizard.js"
setup_wizard_stages = "hrms.setup_wizard.get_setup_stages"
setup_wizard_complete = "hrms.subscription_utils.update_erpnext_access"

extend_bootinfo = "hrms.utils.extend_bootinfo"

# Uninstallation
# ------------

before_uninstall = "hrms.uninstall.before_uninstall"
# after_uninstall = "hrms.uninstall.after_uninstall"

# Disable / Enable
# ----------------

before_disable = "hrms.setup.before_disable"
after_enable = "hrms.setup.after_enable"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "hrms.utils.before_app_install"
after_app_install = "hrms.setup.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

before_app_uninstall = "hrms.setup.before_app_uninstall"
# after_app_uninstall = "hrms.utils.after_app_uninstall"


# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "hrms.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# The employee document vault is scoped per row, not per role: an employee sees
# their own file only, and confidential documents are HR-Manager-only. Both hooks
# are needed — the query condition covers list views and reports, has_permission
# covers direct access to a single record.
permission_query_conditions = {
	"Employee Vault Document": "hrms.hr.doctype.employee_vault_document.employee_vault_document.get_permission_query_conditions",
	"Department": "hrms.api.permissions.get_department_permission_query_conditions",
	"Company": "hrms.api.permissions.get_company_permission_query_conditions",
	"Training Request": "hrms.hr.doctype.training_request.training_request.get_permission_query_conditions",
	"Appraisal": "hrms.api.permissions.get_appraisal_permission_query_conditions",
	"Employee Performance Feedback": [
		"hrms.hr.doctype.feedback_campaign.privacy.feedback_permission_query",
		"hrms.api.permissions.get_employee_feedback_permission_query_conditions",
	],
	"Employee Checkin Correction Request": "hrms.api.permissions.get_checkin_correction_permission_query_conditions",
	"Feedback Reviewer": "hrms.hr.doctype.feedback_campaign.privacy.reviewer_permission_query",
}

has_permission = {
	"Employee Vault Document": "hrms.hr.doctype.employee_vault_document.employee_vault_document.has_permission",
	"Training Request": "hrms.hr.doctype.training_request.training_request.has_permission",
	"Appraisal": "hrms.api.permissions.has_performance_record_permission",
	"Employee Performance Feedback": [
		"hrms.hr.doctype.feedback_campaign.privacy.feedback_has_permission",
		"hrms.api.permissions.has_performance_record_permission",
	],
	"Employee Checkin Correction Request": "hrms.api.permissions.has_checkin_correction_permission",
	"Feedback Reviewer": "hrms.hr.doctype.feedback_campaign.privacy.reviewer_row_has_permission",
}

# Direct Frappe APIs also return scalar fields and form timelines, which bypass
# Document.as_dict() and therefore need the same anonymity projection.
after_request = ["hrms.hr.doctype.feedback_campaign.privacy.after_request"]

# DocType Class
# ---------------
# Override standard doctype classes

override_doctype_class = {
	"Employee": "hrms.overrides.employee_master.EmployeeMaster",
	"Timesheet": "hrms.overrides.employee_timesheet.EmployeeTimesheet",
	"Payment Entry": "hrms.overrides.employee_payment_entry.EmployeePaymentEntry",
	"Project": "hrms.overrides.employee_project.EmployeeProject",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"User": {
		"validate": [
			"erpnext.setup.doctype.employee.employee.validate_employee_role",
			"hrms.overrides.employee_master.update_approver_user_roles",
		],
	},
	"Company": {
		"validate": "hrms.overrides.company.validate_default_accounts",
		"on_update": [
			"hrms.overrides.company.make_company_fixtures",
			"hrms.overrides.company.set_default_hr_accounts",
			"hrms.overrides.company.set_expense_claim_type_accounts",
			# @dokos: creates the Holiday List Assignment backing the fork's
			# holiday-list-assignment model (see patches.v16_0.create_holiday_list_assignments).
			# Upstream has no equivalent - do not drop when porting Company doc_events.
			"hrms.overrides.company.sync_default_holiday_list_assignment",
			"hrms.overrides.company.add_expense_claim_journal_rule",  # @dokos
		],
		"on_trash": "hrms.overrides.company.handle_linked_docs",
	},
	"Holiday List": {
		"on_update": "hrms.utils.holiday_list.invalidate_cache",
		"on_trash": "hrms.utils.holiday_list.invalidate_cache",
	},
	"Timesheet": {"validate": "hrms.hr.utils.validate_active_employee"},
	"Payment Entry": {
		"on_submit": "hrms.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
		"on_cancel": "hrms.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
		"on_update_after_submit": "hrms.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
	},
	"Unreconcile Payment": {
		"on_submit": "hrms.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
	},
	"Journal Entry": {
		"validate": "hrms.hr.doctype.expense_claim.expense_claim.validate_expense_claim_in_jv",
		"on_submit": [
			"hrms.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
			"hrms.hr.doctype.full_and_final_statement.full_and_final_statement.update_full_and_final_statement_status",
			"hrms.payroll.doctype.salary_withholding.salary_withholding.update_salary_withholding_payment_status",
			"hrms.regional.france.integrations.payfit.accounting.on_journal_entry_submit",  # @dokos
		],
		"on_update_after_submit": "hrms.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
		"on_cancel": [
			"hrms.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
			"hrms.payroll.doctype.salary_slip.salary_slip.unlink_ref_doc_from_salary_slip",
			"hrms.hr.doctype.full_and_final_statement.full_and_final_statement.update_full_and_final_statement_status",
			"hrms.payroll.doctype.salary_withholding.salary_withholding.update_salary_withholding_payment_status",
			"hrms.regional.france.integrations.payfit.accounting.on_journal_entry_cancel",  # @dokos
		],
		"on_trash": "hrms.regional.france.integrations.payfit.accounting.on_journal_entry_trash",  # @dokos
	},
	"Loan": {"validate": "hrms.hr.utils.validate_loan_repay_from_salary"},
	"Employee": {
		"validate": "hrms.overrides.employee_master.validate_onboarding_process",
		"on_update": [
			"hrms.overrides.employee_master.update_approver_role",
			"hrms.overrides.employee_master.publish_update",
		],
		"after_insert": [
			"hrms.overrides.employee_master.update_job_applicant_and_offer",
			"hrms.telemetry.on_milestone_insert",
			"hrms.telemetry.on_employee_from_job_offer",
		],
		"on_trash": "hrms.overrides.employee_master.update_employee_transfer",
		"after_delete": "hrms.overrides.employee_master.publish_update",
	},
	"Project": {"validate": "hrms.controllers.employee_boarding_controller.update_employee_boarding_status"},
	"Task": {
		"on_update": "hrms.controllers.employee_boarding_controller.update_task",
		# @dokos: also refresh employee boarding status when a boarding task is deleted
		"after_delete": "hrms.controllers.employee_boarding_controller.update_task",
	},
	"File": {
		# @dokos: clear receipt/amount/expense_type on Expense when its receipt file is deleted
		"on_trash": "hrms.hr.doctype.expense.expense.on_file_deletion",
	},
	# ---- Usage telemetry: recurring feature usage (see hrms/telemetry.py) ----
	"Leave Application": {
		"on_submit": [
			"hrms.telemetry.on_leave_application_submit",
			"hrms.regional.france.integrations.payfit.push.on_leave_submit",  # @dokos
		],
		"on_cancel": "hrms.regional.france.integrations.payfit.push.on_leave_cancel",  # @dokos
	},
	"Expense Claim": {"on_submit": "hrms.telemetry.on_expense_claim_submit"},
	"Attendance Request": {"on_submit": "hrms.telemetry.on_attendance_request_submit"},
	"Shift Request": {"on_submit": "hrms.telemetry.on_shift_request_submit"},
	"Employee Checkin": {"after_insert": "hrms.telemetry.on_employee_checkin"},
	"Payroll Entry": {"on_submit": "hrms.telemetry.on_payroll_entry_submit"},
	"Job Offer": {
		"on_submit": "hrms.telemetry.on_job_offer_submit",
		"on_change": "hrms.telemetry.on_job_offer_change",
	},
	"Appraisal": {"on_submit": "hrms.telemetry.on_appraisal_submit"},
	"Interview": {"on_submit": "hrms.telemetry.on_interview_submit"},
	# ---- Activation telemetry: post-install setup funnel (first-time milestones) ----
	"Shift Type": {"after_insert": "hrms.telemetry.on_milestone_insert"},
	"Leave Type": {"after_insert": "hrms.telemetry.on_milestone_insert"},
	"Salary Structure": {"after_insert": "hrms.telemetry.on_milestone_insert"},
	"Job Opening": {"after_insert": "hrms.telemetry.on_milestone_insert"},
	"Appraisal Cycle": {"after_insert": "hrms.telemetry.on_milestone_insert"},
	"Employee Onboarding": {"after_insert": "hrms.telemetry.on_milestone_insert"},
	"Salary Slip": {"on_submit": "hrms.telemetry.on_milestone_submit"},
}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"all": [
		"hrms.hr.doctype.interview.interview.send_interview_reminder",
	],
	"hourly_long": [
		"hrms.hr.doctype.shift_type.shift_type.update_last_sync_of_checkin",
		"hrms.hr.doctype.shift_type.shift_type.process_auto_attendance_for_all_shifts",
		"hrms.hr.doctype.shift_schedule_assignment.shift_schedule_assignment.process_auto_shift_creation",
	],
	"daily": [
		"hrms.controllers.employee_reminders.send_birthday_reminders",
		"hrms.controllers.employee_reminders.send_work_anniversary_reminders",
		"hrms.hr.doctype.interview.interview.send_daily_feedback_reminder",
		"hrms.hr.doctype.shift_assignment.shift_assignment.mark_expired_shift_assignments_as_inactive",
		"hrms.hr.doctype.job_opening.job_opening.close_expired_job_openings",
		"hrms.hr.doctype.employee_vault_document.employee_vault_document.notify_expiring_documents",
		"hrms.telemetry.capture_daily_attendance_pulse",
	],
	"daily_long": [
		"hrms.hr.doctype.leave_ledger_entry.leave_ledger_entry.process_expired_allocation",
		"hrms.hr.utils.generate_leave_encashment",
		"hrms.hr.utils.allocate_earned_leaves",
		"hrms.regional.france.integrations.payfit.tasks.sync_all_leaves",  # @dokos
	],
	"weekly": ["hrms.controllers.employee_reminders.send_reminders_in_advance_weekly"],
	"monthly": ["hrms.controllers.employee_reminders.send_reminders_in_advance_monthly"],
}

advance_payment_payable_doctypes = ["Leave Encashment", "Gratuity", "Employee Advance"]

invoice_doctypes = ["Expense Claim"]

period_closing_doctypes = ["Payroll Entry"]

accounting_dimension_doctypes = [
	"Expense Claim",
	"Expense Claim Detail",
	"Expense Taxes and Charges",
	"Payroll Entry",
	"Leave Encashment",
]

bank_reconciliation_doctypes = ["Expense Claim"]

audit_trail_doctypes = ["Expense Claim", "Payroll Entry", "Salary Slip", "Leave Encashment", "Gratuity"]

# @dokos: the providers shown on the HR Integrations page, in tab order.
hr_integration_providers = [
	"hrms.regional.france.integrations.payfit.provider.PayfitProvider",
]

# @dokos
default_log_clearing_doctypes = {
	"HR Integration Log": 180,
}

# Testing
# -------

before_tests = "hrms.tests.test_utils.before_tests"

# Overriding Methods
# -----------------------------

# get matching queries for Bank Reconciliation
get_matching_queries = "hrms.hr.utils.get_matching_queries"

regional_overrides = {
	"India": {
		"hrms.hr.utils.calculate_annual_eligible_hra_exemption": "hrms.regional.india.utils.calculate_annual_eligible_hra_exemption",
		"hrms.hr.utils.calculate_hra_exemption_for_period": "hrms.regional.india.utils.calculate_hra_exemption_for_period",
		"hrms.hr.utils.calculate_tax_with_marginal_relief": "hrms.regional.india.utils.calculate_tax_with_marginal_relief",
	},
	"France": {
		"hrms.hr.doctype.leave_application.leave_application.get_regional_number_of_leave_days": "hrms.regional.france.hr.utils.get_regional_number_of_leave_days",
		"hrms.hr.doctype.leave_application.leave_application.validate_leave_overlap": "hrms.regional.france.hr.utils.validate_leave_overlap",
		"hrms.hr.doctype.leave_application.leave_application.create_leave_application_ledger_entry": "hrms.regional.france.hr.utils.create_leave_application_ledger_entry",  # @dokos
		"hrms.hr.utils.allocate_earned_leaves": "hrms.regional.france.hr.utils.allocate_earned_leaves",
		"hrms.hr.utils.get_monthly_earned_leave": "hrms.regional.france.hr.utils.get_monthly_earned_leave",
	},
}

# ERPNext doctypes for Global Search
global_search_doctypes = {
	"Default": [
		{"doctype": "Salary Slip", "index": 19},
		{"doctype": "Leave Application", "index": 20},
		{"doctype": "Expense Claim", "index": 21},
		{"doctype": "Employee Grade", "index": 37},
		{"doctype": "Job Opening", "index": 39},
		{"doctype": "Job Applicant", "index": 40},
		{"doctype": "Job Offer", "index": 41},
		{"doctype": "Salary Structure Assignment", "index": 42},
		{"doctype": "Appraisal", "index": 43},
	],
}

# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "hrms.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
override_doctype_dashboards = {
	"Employee": "hrms.overrides.dashboard_overrides.get_dashboard_for_employee",
	"Holiday List": "hrms.overrides.dashboard_overrides.get_dashboard_for_holiday_list",
	"Task": "hrms.overrides.dashboard_overrides.get_dashboard_for_project",
	"Project": "hrms.overrides.dashboard_overrides.get_dashboard_for_project",
	"Timesheet": "hrms.overrides.dashboard_overrides.get_dashboard_for_timesheet",
	"Bank Account": "hrms.overrides.dashboard_overrides.get_dashboard_for_bank_account",
}

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

ignore_links_on_delete = [
	"PWA Notification",
	"HR Integration Log",  # @dokos: history, it never holds a document back
]

# @dokos: unpaid employee advances as a cash flow forecast source
cash_flow_forecast_providers = ["hrms.hr.cash_flow.get_providers"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"hrms.auth.validate"
# ]

# Translation
# --------------------------------

# Make link fields search translated document names for these DocTypes
# Recommended only for DocTypes which have limited documents with untranslated names
# For example: Role, Gender, etc.
# translated_search_doctypes = []

company_data_to_be_ignored = [
	"Salary Component Account",
	"Expense Claim Account",
	"Salary Structure",
	"Salary Structure Assignment",
	"Payroll Period",
	"Income Tax Slab",
	"Leave Period",
	"Leave Policy Assignment",
	"Employee Onboarding Template",
	"Employee Separation Template",
]

# List of apps whose translatable strings should be excluded from this app's translations.
ignore_translatable_strings_from = ["frappe", "erpnext"]
employee_holiday_list = ["hrms.utils.holiday_list.get_holiday_list_for_employee"]
export_python_type_annotations = True
require_type_annotated_api_methods = True
repost_allowed_doctypes = ["Expense Claim"]

# Expose method source code through the API discovery endpoints. Safe for open
# source apps and helps API clients understand what a method does.
expose_discovery_source = True
