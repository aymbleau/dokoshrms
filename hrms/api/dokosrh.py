# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Aggregation endpoints for the Dokos RH (/dokosrh) web frontend.

This module hosts only the screen-shaped endpoints that have no clean single
source today (translations, dashboard, approvals inbox). Everything else reuses
the per-domain endpoints already in ``hrms.api`` (built for the mobile PWA) or
generic Frappe document/list resources.
"""

import frappe
from frappe.utils import add_days, cint, flt, getdate, now_datetime, today

from hrms.api import analytics as analytics_api
from hrms.api import approvals as approvals_api
from hrms.api import attendance as attendance_api
from hrms.api import dashboard as dashboard_api
from hrms.api import documents as documents_api
from hrms.api import employee_file as employee_file_api
from hrms.api import employees as employees_api
from hrms.api import expenses as expenses_api
from hrms.api import forms as forms_api
from hrms.api import leave as leave_api
from hrms.api import lifecycle as lifecycle_api
from hrms.api import performance as performance_api
from hrms.api import planning as planning_api
from hrms.api import recruitment as recruitment_api
from hrms.api import records as records_api
from hrms.api import skills as skills_api
from hrms.api import talent as talent_api
from hrms.api import training as training_api
from hrms.api import user_roles as user_roles_api
from hrms.api import get_attendance_requests, get_expense_claims, get_shift_requests, get_shifts
from hrms.api.employee_file import _FILE_PANELS
from hrms.api.employees import _DIRECTORY_FIELDS
from hrms.api.records import _RECORD_FIGURES, _record_sections
from hrms.api.forms import (
	_EDITABLE_FIELD_TYPES,
	_attach_field_descriptor,
	_child_table_descriptors,
	_field_descriptor,
	_form_field_descriptors,
)
from hrms.api.leave import get_leave_applications, get_leave_balance_map
from hrms.api.security_utils import (
	_APPROVER_FIELDS,
	_AREA_FORM_DOCTYPES,
	_AREA_SINGLE_DOCTYPES,
	_FULL_ACCESS_ROLES,
	_RECORD_EXTRA_GUARDS,
	_assert_area_doctype,
	_assert_can_view_employee,
	_assert_hr_area,
	_assert_record_access,
	_require_employee,
	_sees_all_employees,
	_session_employee,
	_visible_employee_names,
)
from hrms.api.translations import get_translations as _get_translations
from hrms.integrations import lms


@frappe.whitelist()
def get_translations() -> dict:
	"""Return translated UI messages for the Dokos RH SPA."""
	return _get_translations()


# ---------------------------------------------------------------------------
# Request lifecycle
#
# In HRMS (without a custom workflow) a request is created as a DRAFT
# (docstatus 0) and the approver SUBMITS it after setting the decision status.
# That is exactly what hrms.api.get_filters(for_approval=True) matches, so the
# create / approve / reject helpers below stay consistent with the inbox query.
# ---------------------------------------------------------------------------


@frappe.whitelist()
def apply_leave(
	leave_type: str,
	from_date: str,
	to_date: str,
	half_day: int = 0,
	half_day_date: str | None = None,
	description: str | None = None,
	leave_approver: str | None = None,
) -> str:
	return leave_api.apply_leave(leave_type, from_date, to_date, half_day, half_day_date, description, leave_approver)


@frappe.whitelist()
def create_expense_claim(
	expenses: list | str,
	expense_approver: str | None = None,
	cost_center: str | None = None,
	payable_account: str | None = None,
) -> str:
	return expenses_api.create_expense_claim(expenses, expense_approver, cost_center, payable_account)


@frappe.whitelist()
def create_expense_claim_ex(
	expenses: list | str,
	expense_approver: str | None = None,
	cost_center: str | None = None,
	payable_account: str | None = None,
	save_draft: bool = False,
) -> dict:
	return expenses_api.create_expense_claim_ex(expenses, expense_approver, cost_center, payable_account, save_draft)


@frappe.whitelist()
def get_expense_claim_lines(name: str) -> dict:
	return expenses_api.get_expense_claim_lines(name)


@frappe.whitelist()
def get_expense_receipt(expense_claim: str, expense_detail: str) -> dict:
	return expenses_api.get_expense_receipt(expense_claim, expense_detail)


@frappe.whitelist()
def update_expense_claim_ex(
	name: str,
	expenses: list | str,
	expense_approver: str | None = None,
) -> dict:
	return expenses_api.update_expense_claim_ex(name, expenses, expense_approver)


@frappe.whitelist()
def withdraw_request(doctype: str, name: str) -> None:
	return approvals_api.withdraw_request(doctype, name)


@frappe.whitelist()
def approve_request(doctype: str, name: str) -> str:
	return approvals_api.approve_request(doctype, name)


@frappe.whitelist()
def reject_request(doctype: str, name: str) -> str:
	return approvals_api.reject_request(doctype, name)


@frappe.whitelist()
def get_checkin_status() -> dict:
	return attendance_api.get_checkin_status()


@frappe.whitelist()
def employee_checkin(log_type: str, latitude: float | None = None, longitude: float | None = None) -> dict:
	return attendance_api.employee_checkin(log_type, latitude, longitude)


@frappe.whitelist()
def create_attendance_request(
	from_date: str,
	to_date: str,
	reason: str,
	explanation: str | None = None,
	half_day: int = 0,
	half_day_date: str | None = None,
	shift: str | None = None,
) -> str:
	return attendance_api.create_attendance_request(
		from_date, to_date, reason, explanation, half_day, half_day_date, shift
	)


@frappe.whitelist()
def get_dashboard() -> dict:
	return dashboard_api.get_dashboard()


@frappe.whitelist()
def get_employee_planning(month_start: str, month_end: str) -> dict:
	return planning_api.get_employee_planning(month_start, month_end)


@frappe.whitelist()
def get_approvals_inbox(include_history: bool = False) -> list[dict]:
	return approvals_api.get_approvals_inbox(include_history)


# ---------------------------------------------------------------------------
# Directory, org chart and subordinate drill-down
# ---------------------------------------------------------------------------

@frappe.whitelist()
def get_employees(filters: dict | str | None = None) -> list[dict]:
	return employees_api.get_employees(filters)


@frappe.whitelist()
def get_org_children(parent: str | None = None) -> list[dict]:
	return employees_api.get_org_children(parent)


@frappe.whitelist()
def set_reports_to(employee: str, reports_to: str | None = None) -> dict:
	return employees_api.set_reports_to(employee, reports_to)


# ---------------------------------------------------------------------------
# Employee file
#
# The one screen that recaps everything HR holds about a person. Two endpoints:
# a cheap manifest (identity + per-tab counts) and a per-tab loader, because
# fanning out over ~30 doctypes in a single payload would stall a page most
# people open to read one tab.
#
# _EMPLOYEE_FILE_TABS is the security boundary for the loader: the client names a
# TAB KEY, never a doctype and never a filter. Row-level access is
# _assert_can_view_employee (self + reports_to subtree, or everything for HR) —
# the dokosrh rule, which is why these lists cannot be built client-side from
# frappe.client.get_list: that would return rows for any employee an HR User can
# read, ignoring the hierarchy.
#
# Payroll is absent by construction: no Payroll doctype appears in any panel.
# ---------------------------------------------------------------------------


@frappe.whitelist()
def get_employee_file(employee: str) -> dict:
	return employee_file_api.get_employee_file(employee)


@frappe.whitelist()
def get_employee_file_tab(employee: str, tab: str) -> dict:
	return employee_file_api.get_employee_file_tab(employee, tab)


# ---------------------------------------------------------------------------
# My Profile settings dialog
#
# The /dokosrh "My Profile" entry opens a tabbed settings dialog (Frappe CRM /
# Builder style): a curated "User" tab, then one tab per Employee Tab Break with
# every field the caller may read. Writable fields are editable, the rest are
# shown disabled. Both read and save operate ONLY on the session user's own User
# and Employee records (names are derived from frappe.session.user, never taken
# from the client) so there is no IDOR surface. Saves are clamped to the User
# allow-list and the permission-derived Employee writable set.
# ---------------------------------------------------------------------------

# Curated, self-editable User fields for the dialog's first tab (display order).
_USER_TAB_FIELDS = (
	"first_name",
	"last_name",
	"full_name",
	"email",
	"username",
	"language",
	"time_zone",
	"phone",
	"mobile_no",
	"gender",
	"birth_date",
	"location",
	"bio",
	"user_image",
)

# Rendered disabled: full_name is computed from first/last; email is the login.
_USER_READONLY = frozenset({"full_name", "email"})

# Employee fields that the session user may edit on their own Employee record,
# regardless of role permissions. This enables self-service for address, contact,
# and emergency details without granting global Employee write permission.
_EMPLOYEE_SELF_EDITABLE_FIELDS = frozenset(
	{
		# Address
		"current_address",
		"permanent_address",
		"current_accommodation_type",
		"permanent_accommodation_type",
		# Contact
		"cell_number",
		"company_email",
		"personal_email",
		"prefered_contact_email",
		# Emergency contact
		"emergency_phone_number",
		"person_to_be_contacted",
		"relation",
	}
)

# Employee fields that should NOT appear in the self-service profile dialog.
# These are administrative fields that an employee should not see/edit.
_EMPLOYEE_SELF_EXCLUDE_FIELDS = frozenset(
	{
		"holiday_list",
		"mode_of_payment",
		"salary_currency",
		"salutation",
		"user_id",
		"salary_mode",
		"bank_name",
		"bank_ac_no",
		"iban",
	}
)

# Employee fields that should be displayed read-only (non-interactive) in the
# self-service profile dialog. These are professional fields that are useful to
# see but must not be interactive Links (no search_link).
_EMPLOYEE_DISPLAY_ONLY_FIELDS = frozenset(
	{
		"company",
		"department",
		"designation",
		"reports_to",
		"branch",
	}
)

# Fieldtypes the dialog can render/edit. Everything else (Table, Section/Column/
# Tab Break, HTML, Button, Geolocation, Signature, Code, Attach Image, …) is
# skipped — Attach Image (user_image) shows as the avatar, not as an editor.

# What a record PAGE may render. A superset of _EDITABLE_FIELD_TYPES: a page must
# show everything the reader would see in desk, including fieldtypes the SPA has
# no editor for (Rating, Attach, Text Editor, …). _EDITABLE_FIELD_TYPES stays the
# write clamp — these extra types are display-only, flagged `editable: False`.

# Layout-only fieldtypes. Never returned as fields; Section/Tab Breaks are what
# _record_sections groups on, Column Breaks are dropped (the SPA lays out its own
# responsive grid).




def _employee_tabs(employee: str) -> list[dict]:
	"""Employee fields grouped by Tab Break, filtered to the caller's readable set."""
	meta = frappe.get_meta("Employee")
	doc = frappe.get_doc("Employee", employee)
	readable = set(meta.get_permitted_fieldnames(permission_type="read"))
	writable = set(meta.get_permitted_fieldnames(permission_type="write")) | _EMPLOYEE_SELF_EDITABLE_FIELDS

	tabs: list[dict] = []
	current: dict | None = None
	for df in meta.fields:
		if df.fieldtype == "Tab Break":
			current = {"label": frappe._(df.label) if df.label else df.fieldname, "fields": []}
			tabs.append(current)
			continue
		if df.fieldtype not in _EDITABLE_FIELD_TYPES:  # skips Section/Column Break, Table, …
			continue
		if df.hidden or df.fieldname not in readable or df.fieldname in _EMPLOYEE_SELF_EXCLUDE_FIELDS:
			continue
		if current is None:  # fields appearing before the first Tab Break
			current = {"label": frappe._("Details"), "fields": []}
			tabs.append(current)
		display_only = df.fieldname in _EMPLOYEE_DISPLAY_ONLY_FIELDS
		current["fields"].append(
			_field_descriptor(df, doc.get(df.fieldname), df.fieldname in writable, display_only=display_only)
		)

	return [tab for tab in tabs if tab["fields"]]  # drop empty tabs


@frappe.whitelist()
def get_profile_settings() -> dict:
	"""Field schema + current values for the My Profile settings dialog.

	Always the SESSION user's own User and Employee — no id is accepted from the
	client. ``employee_name`` is None (and ``employee_tabs`` empty) when the user
	is not linked to an Employee.
	"""
	user_name = frappe.session.user
	user_meta = frappe.get_meta("User")
	user_doc = frappe.get_doc("User", user_name)
	user_fields = []
	for fieldname in _USER_TAB_FIELDS:
		df = user_meta.get_field(fieldname)
		if not df:
			continue
		user_fields.append(_field_descriptor(df, user_doc.get(fieldname), fieldname not in _USER_READONLY))

	employee = _session_employee()
	return {
		"user": {"name": user_name, "label": frappe._("User"), "fields": user_fields},
		"employee_name": employee,
		"employee_tabs": _employee_tabs(employee) if employee else [],
	}


@frappe.whitelist()
def save_profile_settings(user_values: dict | None = None, employee_values: dict | None = None) -> dict:
	"""Persist edits to the session user's own User + Employee.

	Only fields the caller may write are applied; anything else in the payload is
	silently ignored. The endpoint owns access control, so it saves with
	ignore_permissions=True after clamping the payload.
	"""
	user_values = frappe.parse_json(user_values) if user_values else {}
	employee_values = frappe.parse_json(employee_values) if employee_values else {}

	# User: restrict to the curated, self-editable allow-list.
	allowed_user = set(_USER_TAB_FIELDS) - set(_USER_READONLY)
	user_doc = frappe.get_doc("User", frappe.session.user)
	changed = False
	for fieldname, value in user_values.items():
		if fieldname in allowed_user:
			user_doc.set(fieldname, value)
			changed = True
	if changed:
		user_doc.save(ignore_permissions=True)

	# Employee: restrict to permission-derived writable set + self-editable allow-list.
	employee = _session_employee()
	if employee and employee_values:
		emp_meta = frappe.get_meta("Employee")
		writable = (
			set(emp_meta.get_permitted_fieldnames(permission_type="write")) | _EMPLOYEE_SELF_EDITABLE_FIELDS
		)
		emp_doc = frappe.get_doc("Employee", employee)
		emp_changed = False
		for fieldname, value in employee_values.items():
			df = emp_meta.get_field(fieldname)
			if df and fieldname in writable and df.fieldtype in _EDITABLE_FIELD_TYPES:
				emp_doc.set(fieldname, value)
				emp_changed = True
		if emp_changed:
			emp_doc.save(ignore_permissions=True)

	return {"ok": True}


# ---------------------------------------------------------------------------
# Area pages: generic form schema + config-master / Single settings
#
# The /dokosrh area pages (Recruitment, Leaves, …) show transactions and core
# masters as TABS (listed/created/edited directly through generic Frappe
# document/list resources, which Frappe permission-checks). The "Setup" gear on
# each area edits Type/Category/Template config masters and Single settings via
# the dialogs below.
#
# The two generic, doctype-parameterised endpoints (``get_doctype_form_fields``
# and the Single-settings pair) are guarded two ways: the ``doctype`` argument
# must be in an explicit HRMS allow-list (no arbitrary-doctype introspection),
# AND the caller must hold the matching Frappe permission. They never use
# ignore_permissions.








# DocTypes needing a row-level check beyond frappe.has_permission before a record
# page may read or write them.
#


@frappe.whitelist()
def get_record(doctype: str, name: str) -> dict:
	return records_api.get_record(doctype, name)


# ---------------------------------------------------------------------------
# Record page key figures
#
# Only for figures that need AGGREGATION — anything readable straight off the
# document is pulled from get_record's own sections by the client. Each callable
# is written against exactly one doctype and takes no client input beyond the
# record name, and every query inside goes through permission-checked
# frappe.get_list so a figure can never widen what the caller may see.
# ---------------------------------------------------------------------------


















@frappe.whitelist()
def get_record_figures(doctype: str, name: str) -> dict:
	return records_api.get_record_figures(doctype, name)




@frappe.whitelist()
def get_doctype_form_fields(doctype: str, name: str | None = None) -> dict:
	return forms_api.get_doctype_form_fields(doctype, name)


# What a list tab may filter and sort on. Wider than _EDITABLE_FIELD_TYPES on
# purpose — a computed Percent or a Read Only field is perfectly good to filter by
# even though no dialog will ever let you type into it. Only layout breaks, child
# tables and blobs (which have no meaningful comparison) are out.

# Free-text search LIKEs every field it is given, so the set has to stay short:
# each extra column is another OR against an unindexed string on every keystroke.

# Standard columns every doctype carries. Offered last — useful ("created this
# month", "owned by me") but never what someone reaches for first.




@frappe.whitelist()
def get_list_view_fields(doctype: str) -> dict:
	return forms_api.get_list_view_fields(doctype)


@frappe.whitelist()
def save_area_doc(
	doctype: str,
	name: str | None = None,
	values: dict | str | None = None,
	children: dict | str | None = None,
	modified: str | None = None,
) -> dict:
	return forms_api.save_area_doc(doctype, name, values, children, modified)


@frappe.whitelist()
def get_record_comments(doctype: str, name: str) -> list[dict]:
	return records_api.get_record_comments(doctype, name)


@frappe.whitelist()
def get_single_settings(doctype: str) -> dict:
	return forms_api.get_single_settings(doctype)


@frappe.whitelist()
def save_single_settings(doctype: str, values: dict | str | None = None) -> dict:
	return forms_api.save_single_settings(doctype, values)


# ---------------------------------------------------------------------------
# Recruitment area summary widgets
# ---------------------------------------------------------------------------


@frappe.whitelist()
@frappe.read_only()
def get_recruitment_summary() -> dict:
	return recruitment_api.get_recruitment_summary()


@frappe.whitelist()
def get_leaves_summary() -> dict:
	return leave_api.get_leaves_summary()


@frappe.whitelist()
def get_attendance_summary() -> dict:
	return attendance_api.get_attendance_summary()


@frappe.whitelist()
def get_people_summary() -> dict:
	return employees_api.get_people_summary()


@frappe.whitelist()
def get_expenses_summary() -> dict:
	return expenses_api.get_expenses_summary()


@frappe.whitelist()
def get_lifecycle_summary() -> dict:
	return lifecycle_api.get_lifecycle_summary()


@frappe.whitelist()
def get_performance_summary() -> dict:
	return performance_api.get_performance_summary()


@frappe.whitelist()
def get_skills_summary() -> dict:
	return skills_api.get_skills_summary()


@frappe.whitelist()
def get_hr_reports() -> dict:
	return analytics_api.get_hr_reports()


@frappe.whitelist()
def get_hr_analytics(company: str | None = None, months: int = 12) -> dict:
	return analytics_api.get_hr_analytics(company, months)


@frappe.whitelist()
def get_my_documents() -> dict:
	return documents_api.get_my_documents()


@frappe.whitelist()
def get_hr_documents_overview() -> dict:
	return documents_api.get_hr_documents_overview()


@frappe.whitelist()
def get_hr_documents() -> dict:
	return documents_api.get_hr_documents()


@frappe.whitelist()
def get_employee_document_type(document_type: str) -> dict:
	return documents_api.get_employee_document_type(document_type)


@frappe.whitelist()
def get_training_summary() -> dict:
	return training_api.get_training_summary()


@frappe.whitelist()
def get_training_dashboard() -> dict:
	return training_api.get_training_dashboard()


@frappe.whitelist()
def get_skill_gap(
	department: str | None = None,
	designation: str | None = None,
	job_profile: str | None = None,
	employee: str | None = None,
	essential_only: int | None = 0,
	limit: int | None = 200,
) -> dict:
	return skills_api.get_skill_gap(department, designation, job_profile, employee, essential_only, limit)


@frappe.whitelist()
def get_nine_box(review_cycle: str | None = None) -> dict:
	return talent_api.get_nine_box(review_cycle)


@frappe.whitelist()
def get_talent_summary() -> dict:
	return talent_api.get_talent_summary()


@frappe.whitelist()
def get_onboarding_dashboard():
	return lifecycle_api.get_onboarding_dashboard()


@frappe.whitelist()
def get_recruitment_pipeline():
	return recruitment_api.get_recruitment_pipeline()


@frappe.whitelist()
def get_job_openings(
	filters: dict | None = None,
	fields: list[str] | None = None,
	limit_start: int = 0,
	limit_page_length: int = 20,
) -> list[dict]:
	return recruitment_api.get_job_openings(filters, fields, limit_start, limit_page_length)


@frappe.whitelist()
def get_manager_summary():
	return dashboard_api.get_manager_summary()


@frappe.whitelist()
def get_hr_summary():
	return analytics_api.get_hr_summary()


@frappe.whitelist()
def get_my_training() -> dict:
	return training_api.get_my_training()


@frappe.whitelist()
def get_training_catalogue(search: str | None = None) -> dict:
	return training_api.get_training_catalogue(search)


@frappe.whitelist()
def get_training_program_detail(training_program: str) -> dict:
	return training_api.get_training_program_detail(training_program)


@frappe.whitelist()
def request_training(training_program: str) -> str:
	return training_api.request_training(training_program)


# ---------------------------------------------------------------------------
# Employee-file user roles
#
# Lets HR Managers (non-privileged roles) and Administrators (all roles)
# grant or revoke roles on the User linked to a visible Employee, from the
# Employee file. The allow-list and every guard live server-side in
# security_utils; the SPA only renders what the read endpoint returns.
# ---------------------------------------------------------------------------


@frappe.whitelist()
def get_employee_user_roles(employee: str) -> dict:
	return user_roles_api.get_employee_user_roles(employee)


@frappe.whitelist()
def set_employee_user_roles(employee: str, roles: list) -> dict:
	return user_roles_api.set_employee_user_roles(employee, roles)
