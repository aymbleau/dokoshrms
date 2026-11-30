# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Characterize DokosRH's public route names and explicit HTTP restrictions."""

import ast
import unittest
from pathlib import Path


EXPECTED_ENDPOINTS = {
	"get_translations",
	"apply_leave",
	"create_expense_claim",
	"create_expense_claim_ex",
	"get_expense_claim_lines",
	"get_expense_receipt",
	"update_expense_claim_ex",
	"submit_expense_claim_for_approval",
	"withdraw_request",
	"approve_request",
	"reject_request",
	"get_expense_payment_details",
	"pay_expense_claim",
	"get_checkin_status",
	"get_shift_assignment_checkins",
	"employee_checkin",
	"create_attendance_request",
	"get_my_employee_checkins",
	"get_my_checkin_correction_requests",
	"create_checkin_correction_request",
	"get_dashboard",
	"get_employee_planning",
	"get_approvals_inbox",
	"get_employees",
	"get_planning_employees",
	"get_org_children",
	"set_reports_to",
	"get_employee_file",
	"get_employee_file_tab",
	"get_profile_settings",
	"save_profile_settings",
	"get_record",
	"get_appraisal_workflow_actions",
	"get_record_figures",
	"get_expense_claim_type_account_settings",
	"search_expense_claim_tax_templates",
	"get_doctype_form_fields",
	"get_list_view_fields",
	"save_area_doc",
	"get_record_comments",
	"get_record_versions",
	"get_single_settings",
	"save_single_settings",
	"get_recruitment_summary",
	"get_leaves_summary",
	"get_attendance_summary",
	"get_people_summary",
	"get_expenses_summary",
	"get_expense_claims_admin",
	"get_lifecycle_summary",
	"get_performance_summary",
	"get_performance_dashboard",
	"get_my_performance_tasks",
	"save_self_appraisal",
	"save_assigned_feedback",
	"submit_assigned_feedback",
	"get_skills_summary",
	"get_my_documents",
	"get_hr_documents_overview",
	"get_hr_documents",
	"get_employee_document_type",
	"get_training_summary",
	"get_training_dashboard",
	"get_skill_gap",
	"get_onboarding_dashboard",
	"get_recruitment_pipeline",
	"get_job_openings",
	"get_hr_summary",
	"get_my_training",
	"submit_training_feedback",
	"get_training_catalogue",
	"get_training_program_detail",
	"request_training",
	"get_employee_user_roles",
	"set_employee_user_roles",
}

POST_ONLY_ENDPOINTS = {
	"submit_expense_claim_for_approval",
	"pay_expense_claim",
	"create_checkin_correction_request",
}

EXPECTED_SIGNATURES = {
	"get_translations": "",
	"apply_leave": "leave_type: str, from_date: str, to_date: str, half_day: int=0, half_day_date: str | None=None, half_day_type: str | None=None, description: str | None=None, leave_approver: str | None=None",
	"create_expense_claim": "expenses: list | str, expense_approver: str | None=None, cost_center: str | None=None, payable_account: str | None=None",
	"create_expense_claim_ex": "expenses: list | str, expense_approver: str | None=None, cost_center: str | None=None, payable_account: str | None=None, save_draft: bool=False",
	"get_expense_claim_lines": "name: str",
	"get_expense_receipt": "expense_claim: str, expense_detail: str",
	"update_expense_claim_ex": "name: str, expenses: list | str, expense_approver: str | None=None",
	"submit_expense_claim_for_approval": "name: str",
	"withdraw_request": "doctype: str, name: str",
	"approve_request": "doctype: str, name: str",
	"reject_request": "doctype: str, name: str, reason: str | None=None",
	"get_expense_payment_details": "name: str",
	"pay_expense_claim": "name: str, reference: str, payment_date: str, mode_of_payment: str, amount: float",
	"get_checkin_status": "",
	"get_shift_assignment_checkins": "assignment: str",
	"employee_checkin": "log_type: str, latitude: float | None=None, longitude: float | None=None",
	"create_attendance_request": "from_date: str, to_date: str, reason: str, explanation: str | None=None, half_day: int=0, half_day_date: str | None=None, shift: str | None=None",
	"get_my_employee_checkins": "limit: int=50",
	"get_my_checkin_correction_requests": "limit: int=20",
	"create_checkin_correction_request": "correction_type: str, requested_time: str, explanation: str, employee_checkin: str | None=None, log_type: str | None=None",
	"get_dashboard": "",
	"get_employee_planning": "month_start: str, month_end: str",
	"get_approvals_inbox": "include_history: bool=False",
	"get_employees": "filters: dict | str | None=None, include_contract_hours: bool=False",
	"get_planning_employees": "filters: dict | str | None=None, include_contract_hours: bool=False",
	"get_org_children": "parent: str | None=None",
	"set_reports_to": "employee: str, reports_to: str | None=None",
	"get_employee_file": "employee: str",
	"get_employee_file_tab": "employee: str, tab: str",
	"get_profile_settings": "",
	"save_profile_settings": "user_values: dict | None=None, employee_values: dict | None=None",
	"get_record": "doctype: str, name: str",
	"get_appraisal_workflow_actions": "name: str",
	"get_record_figures": "doctype: str, name: str",
	"get_expense_claim_type_account_settings": "",
	"search_expense_claim_tax_templates": "doctype: str, txt: str='', filters: dict | str | None=None",
	"get_doctype_form_fields": "doctype: str, name: str | None=None",
	"get_list_view_fields": "doctype: str",
	"save_area_doc": "doctype: str, name: str | None=None, values: dict | str | None=None, children: dict | str | None=None, modified: str | None=None",
	"get_record_comments": "doctype: str, name: str",
	"get_record_versions": "doctype: str, name: str",
	"get_single_settings": "doctype: str",
	"save_single_settings": "doctype: str, values: dict | str | None=None",
	"get_recruitment_summary": "",
	"get_leaves_summary": "",
	"get_attendance_summary": "",
	"get_people_summary": "",
	"get_expenses_summary": "",
	"get_expense_claims_admin": "filters: list | dict | str | None=None, or_filters: list | dict | str | None=None, order_by: str | None=None, limit_start: int | str=0, limit_page_length: int | str=100",
	"get_lifecycle_summary": "",
	"get_performance_summary": "",
	"get_performance_dashboard": "",
	"get_my_performance_tasks": "",
	"save_self_appraisal": "name: str, ratings: list | str, reflections: str | None=None",
	"save_assigned_feedback": "name: str, ratings: list | str, feedback: str | None=None",
	"submit_assigned_feedback": "name: str",
	"get_skills_summary": "",
	"get_my_documents": "",
	"get_hr_documents_overview": "",
	"get_hr_documents": "",
	"get_employee_document_type": "document_type: str",
	"get_training_summary": "",
	"get_training_dashboard": "",
	"get_skill_gap": "department: str | None=None, designation: str | None=None, job_profile: str | None=None, employee: str | None=None, essential_only: int | None=0, limit: int | None=200",
	"get_onboarding_dashboard": "",
	"get_recruitment_pipeline": "",
	"get_job_openings": "filters: dict | None=None, fields: list[str] | None=None, limit_start: int=0, limit_page_length: int=20",
	"get_hr_summary": "",
	"get_my_training": "",
	"submit_training_feedback": "training_event: str, feedback: str",
	"get_training_catalogue": "search: str | None=None",
	"get_training_program_detail": "training_program: str",
	"request_training": "training_program: str, training_event: str | None=None",
	"get_employee_user_roles": "employee: str",
	"set_employee_user_roles": "employee: str, roles: list",
}


class TestDokosRHContract(unittest.TestCase):
	def test_public_route_inventory_and_explicit_methods_are_stable(self):
		module_path = Path(__file__).parents[1] / "dokosrh.py"
		tree = ast.parse(module_path.read_text())
		endpoints = {}

		for node in tree.body:
			if not isinstance(node, ast.FunctionDef):
				continue
			whitelist = [
				decorator
				for decorator in node.decorator_list
				if isinstance(decorator, ast.Call)
				and ast.unparse(decorator.func) == "frappe.whitelist"
			]
			if whitelist:
				methods = next(
					(keyword.value for keyword in whitelist[0].keywords if keyword.arg == "methods"),
					None,
				)
				endpoints[node.name] = ast.literal_eval(methods) if methods else None

		self.assertEqual(set(endpoints), EXPECTED_ENDPOINTS)
		self.assertEqual(len(endpoints), 75)
		self.assertEqual(
			{name for name, methods in endpoints.items() if methods == ["POST"]},
			POST_ONLY_ENDPOINTS,
		)
		self.assertTrue(all(endpoints[name] is None for name in EXPECTED_ENDPOINTS - POST_ONLY_ENDPOINTS))

	def test_public_signatures_match_snapshot(self):
		module_path = Path(__file__).parents[1] / "dokosrh.py"
		tree = ast.parse(module_path.read_text())
		actual = {
			node.name: node.args
			for node in tree.body
			if isinstance(node, ast.FunctionDef)
			and any(
				isinstance(decorator, ast.Call)
				and ast.unparse(decorator.func) == "frappe.whitelist"
				for decorator in node.decorator_list
			)
		}
		self.assertEqual(set(actual), EXPECTED_ENDPOINTS)
		self.assertEqual(set(EXPECTED_SIGNATURES), EXPECTED_ENDPOINTS)
		for name, signature in EXPECTED_SIGNATURES.items():
			expected = ast.parse(f"def {name}({signature}): pass").body[0].args
			self.assertEqual(ast.dump(expected), ast.dump(actual[name]), name)


if __name__ == "__main__":
	unittest.main()
