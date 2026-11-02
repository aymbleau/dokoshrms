# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Permission-scoped employee file and its tabs."""

import frappe

from hrms.api.employees import _DIRECTORY_FIELDS
from hrms.api.leave import get_leave_balance_map
from hrms.api.records import _record_sections
from hrms.api.security_utils import _assert_can_view_employee, _sees_all_employees, _session_employee


def _panel(doctype: str, label: str, fields: str, order_by: str, field: str = "employee") -> dict:
	"""One list on an employee-file tab. ``field`` is the Link back to Employee."""
	return {
		"doctype": doctype,
		"label": label,  # translated at render time, not at import time
		"fields": fields.split(","),
		"order_by": order_by,
		"field": field,
	}


_FILE_PANELS = {
	"contract": (
		_panel(
			"Employment Contract",
			"Contracts",
			"name,contract_type,designation,weekly_working_hours,date_of_joining,relieving_date",
			"date_of_joining desc",
		),
		_panel(
			"Employee Onboarding",
			"Onboarding",
			"name,date_of_joining,boarding_status,company",
			"date_of_joining desc",
		),
		_panel("Employee Promotion", "Promotions", "name,promotion_date,company", "promotion_date desc"),
		_panel(
			"Employee Transfer",
			"Transfers",
			"name,transfer_date,new_company,department",
			"transfer_date desc",
		),
		_panel(
			"Employee Separation",
			"Separation",
			"name,resignation_letter_date,boarding_status",
			"resignation_letter_date desc",
		),
		_panel("Exit Interview", "Exit interview", "name,date,status,employee_status", "date desc"),
		_panel(
			"Full and Final Statement",
			"Full & final",
			"name,transaction_date,status,total_payable_amount",
			"transaction_date desc",
		),
	),
	"leave": (
		_panel(
			"Leave Application",
			"Leave requests",
			"name,leave_type,from_date,to_date,total_leave_days,status",
			"from_date desc",
		),
		_panel(
			"Leave Allocation",
			"Allocations",
			"name,leave_type,from_date,to_date,total_leaves_allocated",
			"from_date desc",
		),
		_panel(
			"Leave Policy Assignment",
			"Policy assignments",
			"name,leave_policy,effective_from,effective_to",
			"effective_from desc",
		),
		_panel(
			"Compensatory Leave Request",
			"Compensatory requests",
			"name,leave_type,work_from_date,work_end_date",
			"work_from_date desc",
		),
		_panel(
			"Leave Encashment",
			"Encashments",
			"name,leave_type,encashment_date,encashment_amount,status",
			"encashment_date desc",
		),
	),
	"attendance": (
		_panel(
			"Attendance",
			"Attendance",
			"name,attendance_date,status,working_hours,shift",
			"attendance_date desc",
		),
		_panel(
			"Attendance Request",
			"Attendance requests",
			"name,from_date,to_date,reason,docstatus",
			"from_date desc",
		),
		_panel("Employee Checkin", "Check-ins", "name,log_type,time,shift", "time desc"),
		_panel(
			"Shift Assignment",
			"Shift assignments",
			"name,shift_type,start_date,end_date,status",
			"start_date desc",
		),
		_panel(
			"Shift Request", "Shift requests", "name,shift_type,from_date,to_date,status", "from_date desc"
		),
		_panel(
			"Overtime Slip",
			"Overtime",
			"name,posting_date,start_date,end_date,total_overtime_duration",
			"posting_date desc",
		),
		_panel("Timesheet", "Timesheets", "name,start_date,end_date,total_hours,status", "start_date desc"),
	),
	"expenses": (
		_panel(
			"Expense Claim",
			"Expense claims",
			"name,posting_date,total_claimed_amount,total_amount_reimbursed,approval_status,currency",
			"posting_date desc",
		),
		_panel(
			"Employee Advance",
			"Advances",
			"name,posting_date,purpose,advance_amount,claimed_amount,status,currency",
			"posting_date desc",
		),
		_panel("Travel Request", "Travel requests", "name,travel_type,purpose_of_travel", "creation desc"),
		_panel("Vehicle Log", "Vehicle logs", "name,date,license_plate,odometer", "date desc"),
	),
	"performance": (
		_panel(
			"Appraisal",
			"Appraisals",
			"name,appraisal_cycle,appraisal_type,total_score,self_score,final_score",
			"creation desc",
		),
		_panel("Goal", "Goals", "name,goal_name,start_date,end_date,progress,status", "end_date desc"),
		_panel(
			"Employee Performance Feedback",
			"Feedback received",
			"name,reviewer_name,reviewer_relationship,total_score,added_on",
			"added_on desc",
		),
		_panel(
			"Employee Performance Feedback",
			"Feedback given",
			"name,employee_name,total_score,added_on",
			"added_on desc",
			field="reviewer",
		),
		_panel(
			"Feedback Campaign", "360° campaigns", "name,appraisal_cycle,due_date,status", "due_date desc"
		),
	),
	"training": (
		_panel(
			"Training Request",
			"Training needs",
			"name,request_date,training_program,linked_skill,priority,status",
			"request_date desc",
		),
		_panel(
			"Training Feedback",
			"Session feedback",
			"name,event_name,course,trainer_name",
			"creation desc",
		),
	),
	"talent": (
		_panel(
			"Talent Review",
			"Nine-box reviews",
			"name,review_cycle,review_date,performance_rating,potential_rating,nine_box_cell,is_high_potential",
			"review_date desc",
		),
		_panel(
			"Succession Plan",
			"Key positions held",
			"name,job_profile,status,risk_of_loss,impact_of_loss",
			"creation desc",
			field="incumbent",
		),
	),
	"other": (
		_panel(
			"Employee Referral",
			"Referrals made",
			"name,full_name,for_designation,date,status",
			"date desc",
			field="referrer",
		),
		_panel(
			"Job Applicant",
			"Candidates sourced",
			"name,applicant_name,designation,status",
			"creation desc",
			field="source_name",
		),
		_panel(
			"Job Requisition",
			"Requisitions raised",
			"name,designation,no_of_positions,posting_date,status",
			"posting_date desc",
			field="requested_by",
		),
	),
	# Grievances are separated out because they are gated differently: see
	# _SELF_RESTRICTED_TABS below.
	"grievances": (
		_panel(
			"Employee Grievance",
			"Raised by this employee",
			"name,subject,grievance_type,date,status",
			"date desc",
			field="raised_by",
		),
		_panel(
			"Employee Grievance",
			"Naming this employee",
			"name,subject,grievance_type,date,status",
			"date desc",
			field="employee_responsible",
		),
	),
}

# Tabs an employee may not open about themselves. _assert_can_view_employee
# returns True for your OWN record, so without this a self-view would surface the
# grievances filed against you — which is exactly what the subject must not read.
_SELF_RESTRICTED_TABS = frozenset({"grievances"})

_FILE_TAB_LABELS = {
	"overview": "Overview",
	"contract": "Contract & tenure",
	"leave": "Leave",
	"attendance": "Attendance & time",
	"expenses": "Expenses & travel",
	"documents": "Documents",
	"performance": "Performance",
	"skills": "Skills",
	"training": "Training",
	"talent": "Career & succession",
	"other": "Recruitment",
	"grievances": "Grievances",
}

_FILE_PANEL_LIMIT = 20

# Employee fields the file never shows: payroll figures and the bank coordinates
# that exist to pay them. Frappe's permlevels already restrict some of these, but
# /dokosrh excludes payroll by product decision, not by permission accident.
# Employee's whole Salary tab is dropped from the file. Keyed on the Tab Break's
# FIELDNAME, not its label: "Salary" is translated ("Salaire"), and an earlier
# attempt that keyed on the section instead matched nothing and let the tab through.
_PAYROLL_EMPLOYEE_TABS = frozenset({"salary_information"})

_PAYROLL_EMPLOYEE_FIELDS = frozenset(
	{
		"ctc",
		"salary_currency",
		"salary_mode",
		"payroll_cost_center",
		"bank_name",
		"bank_ac_no",
		"iban",
	}
)


def _restricted_for(employee: str, tab: str) -> bool:
	"""True when the caller may see the employee but not THIS tab about them."""
	return tab in _SELF_RESTRICTED_TABS and not _sees_all_employees() and employee == _session_employee()


def _load_panels(employee: str, tab: str) -> list[dict]:
	"""Every panel of a tab. A failing panel degrades to empty, never to a 500.

	ignore_permissions is deliberate and safe here: _assert_can_view_employee has
	already run and IS the access control for these lists (see the module header).
	The one exception is Employee Document, which has row-level rules of its own
	and therefore gets its own loader — see _file_tab_documents.
	"""
	panels = []
	for spec in _FILE_PANELS.get(tab, ()):
		try:
			rows = frappe.get_list(
				spec["doctype"],
				filters={spec["field"]: employee, "docstatus": ["!=", 2]},
				fields=spec["fields"],
				order_by=spec["order_by"],
				limit=_FILE_PANEL_LIMIT,
				ignore_permissions=True,
			)
			columns = _panel_columns(spec)
		except Exception:
			# Doctype missing (app not installed) or a field renamed upstream.
			continue
		panels.append(
			{
				"key": f"{spec['doctype']}:{spec['field']}",
				"label": frappe._(spec["label"]),
				"doctype": spec["doctype"],
				"columns": columns,
				"rows": rows,
			}
		)
	return panels


def _panel_columns(spec: dict) -> list[dict]:
	"""Column headers for a panel, from the doctype's own meta.

	Labels come from the schema rather than being humanised client-side, so a
	panel says "Date of Joining", not "date of joining", and stays translated.
	``name`` is the row identifier and is never rendered as a column.
	"""
	meta = frappe.get_meta(spec["doctype"])
	columns = []
	for fieldname in spec["fields"]:
		if fieldname in ("name", "docstatus"):
			continue
		df = meta.get_field(fieldname)
		columns.append(
			{
				"fieldname": fieldname,
				"label": (frappe._(df.label) if df and df.label else fieldname),
				"fieldtype": df.fieldtype if df else "Data",
				"options": df.options if df else None,
			}
		)
	return columns


def _file_tab_overview(employee: str) -> dict:
	"""The Employee document itself, grouped by its own Tab/Section Breaks.

	Reuses _record_sections so the overview edits exactly like a record page,
	minus the payroll block: /dokosrh does not do payroll, and salary and bank
	details are the fields people least expect a manager drill-down to reveal.
	Filtering by FIELDNAME rather than by section, because Employee's salary
	Section Break carries no fieldname — keying on the section silently matched
	nothing and let every one of these through.
	"""
	meta = frappe.get_meta("Employee")
	doc = frappe.get_doc("Employee", employee)
	sections = []
	for section in _record_sections(meta, doc):
		if section["tab_key"] in _PAYROLL_EMPLOYEE_TABS:
			continue
		fields = [f for f in section["fields"] if f["fieldname"] not in _PAYROLL_EMPLOYEE_FIELDS]
		if fields:
			sections.append({**section, "fields": fields})
	return {
		"sections": sections,
		"modified": str(doc.modified),
		"can_edit": frappe.has_permission("Employee", ptype="write", doc=doc),
	}


def _file_tab_leave(employee: str) -> dict:
	"""Leave panels plus the balance map — the most expensive call in the file, so
	it lives here and never in the manifest."""
	try:
		balances = get_leave_balance_map(employee) or {}
	except Exception:
		balances = {}
	return {"balances": balances, "panels": _load_panels(employee, "leave")}


def _file_tab_documents(employee: str) -> dict:
	"""The vault, permission-checked.

	NOT _load_panels: that passes ignore_permissions=True, which would bypass
	Employee Document's get_permission_query_conditions and expose confidential
	files to a viewer who must not see them. frappe.get_list applies the query
	condition, so an HR User silently gets the non-confidential subset — which is
	the intended behaviour, and why no "N hidden" count is reported (that would
	leak the very thing the condition hides).
	"""
	documents = frappe.get_list(
		"Employee Document",
		filters={"employee": employee},
		fields=[
			"name",
			"document_type",
			"side",
			"file",
			"valid_from",
			"valid_until",
			"is_confidential",
			"uploaded_by",
		],
		order_by="side asc, creation desc",
		limit=100,
	)
	try:
		from hrms.hr.doctype.employee_document.employee_document import (
			get_missing_mandatory_documents,
		)

		missing = get_missing_mandatory_documents(employee) or []
	except Exception:
		missing = []
	return {"documents": documents, "missing": missing}


def _file_tab_skills(employee: str) -> dict:
	"""The employee's skill map rows (the child table is the interesting part)."""
	name = frappe.db.get_value("Employee Skill Map", {"employee": employee}, "name")
	if not name:
		return {"skills": [], "trainings": []}
	doc = frappe.get_doc("Employee Skill Map", name)
	return {
		"name": name,
		"skills": [
			{
				"skill": row.skill,
				"proficiency": row.proficiency,
				"evaluation_date": row.evaluation_date,
			}
			for row in doc.employee_skills or []
		],
		"trainings": [
			{"training": row.training, "training_date": row.training_date} for row in doc.trainings or []
		],
	}


def _file_tab_panels_only(tab: str):
	return lambda employee: {"panels": _load_panels(employee, tab)}


# tab key -> loader. The allow-list IS the boundary: the client can name a key
# here and nothing else.
_EMPLOYEE_FILE_TABS = {
	"overview": _file_tab_overview,
	"contract": _file_tab_panels_only("contract"),
	"leave": _file_tab_leave,
	"attendance": _file_tab_panels_only("attendance"),
	"expenses": _file_tab_panels_only("expenses"),
	"documents": _file_tab_documents,
	"performance": _file_tab_panels_only("performance"),
	"skills": _file_tab_skills,
	"training": _file_tab_panels_only("training"),
	"talent": _file_tab_panels_only("talent"),
	"other": _file_tab_panels_only("other"),
	"grievances": _file_tab_panels_only("grievances"),
}

# Extra identity fields the file header shows beyond the directory set.
_FILE_HEADER_FIELDS = (
	"date_of_joining",
	"relieving_date",
	"employment_type",
	"grade",
	"branch",
	"holiday_list",
	"job_profile",
	"employee_number",
)


def _file_tab_count(employee: str, tab: str) -> int:
	"""Rows across a tab's panels. Counting is 1 indexed COUNT(*) per panel."""
	total = 0
	for spec in _FILE_PANELS.get(tab, ()):
		try:
			total += frappe.db.count(spec["doctype"], {spec["field"]: employee, "docstatus": ["!=", 2]})
		except Exception:
			continue
	return total


@frappe.whitelist()
def get_employee_file(employee: str) -> dict:
	"""Identity header and tab manifest for the Employee file. No document bodies."""
	_assert_can_view_employee(employee)

	# job_profile / employment_type / grade are HRMS custom fields on Employee; on a
	# site whose patches have not run they simply do not exist, and asking for a
	# missing column would 500 the whole page.
	meta = frappe.get_meta("Employee")
	fields = [f for f in (*_DIRECTORY_FIELDS, *_FILE_HEADER_FIELDS) if f == "name" or meta.has_field(f)]
	info = frappe.db.get_value("Employee", employee, fields, as_dict=True) or {}

	manager = None
	if info.get("reports_to"):
		manager = frappe.db.get_value(
			"Employee", info["reports_to"], ["name", "employee_name", "image", "designation"], as_dict=True
		)
	direct_reports = frappe.get_list(
		"Employee",
		filters={"reports_to": employee, "status": "Active"},
		fields=["name", "employee_name", "image", "designation"],
		order_by="employee_name asc",
		limit=50,
		ignore_permissions=True,
	)

	tabs = []
	for key in _EMPLOYEE_FILE_TABS:
		if _restricted_for(employee, key):
			continue  # not merely empty — the tab must not exist for the subject
		entry = {"key": key, "label": frappe._(_FILE_TAB_LABELS[key]), "count": None}
		if key in _FILE_PANELS:
			entry["count"] = _file_tab_count(employee, key)
		tabs.append(entry)

	return {
		"employee": info,
		"manager": manager,
		"direct_reports": direct_reports,
		"tabs": tabs,
		"can_edit": frappe.has_permission("Employee", ptype="write", doc=employee),
	}


@frappe.whitelist()
def get_employee_file_tab(employee: str, tab: str) -> dict:
	"""One tab's contents. ``tab`` must name a key in the allow-list."""
	_assert_can_view_employee(employee)
	loader = _EMPLOYEE_FILE_TABS.get(tab)
	if not loader:
		frappe.throw(frappe._("Unknown tab."), frappe.PermissionError)
	if _restricted_for(employee, tab):
		frappe.throw(frappe._("This information is visible to HR only."), frappe.PermissionError)
	return loader(employee)
