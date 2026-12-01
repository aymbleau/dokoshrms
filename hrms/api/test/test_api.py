from unittest.mock import Mock, patch

import frappe

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.api import (
	get_company_currencies,
	get_expense_approval_details,
	get_holidays_for_employee,
	get_leave_approval_details,
	get_shift_request_approvers,
	get_timesheet_workflow_actions,
	submit_timesheets,
)
from hrms.api.dokosrh import get_appraisal_workflow_actions, get_doctype_form_fields
from hrms.overrides.employee_master import get_timeline_data
from hrms.tests.utils import HRMSTestSuite, make_company_restricted_user
from hrms.utils.holiday_list import get_holiday_list_for_employee


class TestAPI(HRMSTestSuite):
	@patch("hrms.api.dokosrh_records._assert_record_access")
	@patch("hrms.api.dokosrh.frappe.get_doc")
	@patch("hrms.api.dokosrh_records.get_workflow", return_value=Mock())
	@patch("hrms.api.dokosrh_records.get_transitions", return_value=[{"action": "Review"}])
	def test_appraisal_actions_use_workflow_applicable_to_record(
		self, get_transitions, get_workflow, get_doc, assert_access
	):
		self.assertEqual(
			get_appraisal_workflow_actions("APR-1"),
			{"has_workflow": True, "transitions": [{"action": "Review"}]},
		)
		assert_access.assert_called_once_with("Appraisal", "APR-1", "read")
		get_workflow.assert_called_once_with("Appraisal", get_doc.return_value)
		get_transitions.assert_called_once_with(get_doc.return_value, get_workflow.return_value)

	def test_appraisal_form_exposes_evaluation_fields_and_tables(self):
		schema = get_doctype_form_fields("Appraisal")
		fields = {field["fieldname"] for field in schema["fields"]}
		tables = {table["fieldname"] for table in schema["child_tables"]}
		self.assertTrue({"remarks", "reflections", "self_score"}.issubset(fields))
		self.assertTrue({"appraisal_kra", "goals", "self_ratings"}.issubset(tables))

	@patch("hrms.api.get_current_employee", return_value="EMP-1")
	@patch("hrms.api.frappe.get_roles", return_value=["Employee"])
	@patch("hrms.api.frappe.get_doc")
	@patch("hrms.api.get_workflow_name", return_value="Timesheet Workflow")
	@patch("hrms.api.get_transitions", return_value=[{"action": "Approve"}])
	def test_timesheet_workflow_actions_are_limited_to_own_timesheet(
		self, get_transitions, get_workflow_name, get_doc, get_roles, get_employee
	):
		get_doc.return_value = Mock(employee="EMP-1")
		self.assertEqual(
			get_timesheet_workflow_actions("TS-1"),
			{"has_workflow": True, "actions": [{"action": "Approve"}]},
		)
		get_doc.return_value.employee = "EMP-2"
		with self.assertRaises(frappe.PermissionError):
			get_timesheet_workflow_actions("TS-2")

	@patch("hrms.api.get_current_employee", return_value="EMP-1")
	@patch("hrms.api.frappe.get_roles", return_value=["Employee"])
	@patch("hrms.api.frappe.get_doc")
	@patch("hrms.api.get_workflow_name", return_value="Timesheet Workflow")
	@patch("hrms.api.apply_workflow")
	def test_submit_timesheet_applies_selected_server_workflow_action(
		self, apply_workflow, get_workflow_name, get_doc, get_roles, get_employee
	):
		get_doc.return_value = Mock(employee="EMP-1")
		submit_timesheets(["TS-1"], {"TS-1": "Approve"})
		apply_workflow.assert_called_once_with({"doctype": "Timesheet", "name": "TS-1"}, "Approve")
		get_doc.return_value.submit.assert_not_called()

	@patch("hrms.api.get_current_employee", return_value="EMP-1")
	@patch("hrms.api.frappe.get_roles", return_value=["Employee"])
	@patch("hrms.api.frappe.get_doc")
	@patch("hrms.api.get_workflow_name", return_value=None)
	def test_submit_timesheet_without_workflow_keeps_standard_submit(
		self, get_workflow_name, get_doc, get_roles, get_employee
	):
		get_doc.return_value = Mock(employee="EMP-1")
		submit_timesheets(["TS-1"])
		get_doc.return_value.submit.assert_called_once_with()

	def test_get_company_currencies_respects_company_scope(self):
		companies = get_company_currencies()
		self.assertIn("_Test Company", companies)
		self.assertIn("_Test Company 1", companies)
		self.assertEqual(
			companies["_Test Company"][0], frappe.db.get_value("Company", "_Test Company", "default_currency")
		)

		user = "test_scoped_employee@example.com"
		make_employee(user, company="_Test Company")
		make_company_restricted_user(user, "_Test Company", role="Employee")
		frappe.set_user(user)
		try:
			companies = get_company_currencies()
		finally:
			frappe.set_user("Administrator")

		self.assertEqual(list(companies), ["_Test Company"])

	def test_get_timeline_data_only_for_employee(self):
		employee = make_employee("test_timeline_employee@example.com", company="_Test Company")
		self.assertIn("timeline_data", get_timeline_data("Employee", employee))
		self.assertRaises(frappe.ValidationError, get_timeline_data, "Company", "_Test Company")

	def test_employee_can_load_own_holidays_and_approvers(self):
		user = "test_pwa_employee@example.com"
		employee = make_employee(user, company="_Test Company")
		self.assertTrue(frappe.db.get_value("Employee", employee, "department"))
		self.assertTrue(get_holiday_list_for_employee(employee, raise_exception=False))

		frappe.set_user(user)
		try:
			self.assertIsInstance(get_holidays_for_employee(employee), list)
			self.assertIn("department_approvers", get_leave_approval_details(employee))
			self.assertIn("department_approvers", get_expense_approval_details(employee))
			get_shift_request_approvers(employee)
		finally:
			frappe.set_user("Administrator")
