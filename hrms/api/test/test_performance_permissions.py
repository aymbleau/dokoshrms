# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from erpnext.setup.doctype.designation.test_designation import create_designation

from hrms.api.dokosrh import (
	get_my_performance_tasks,
	get_record,
	save_assigned_feedback,
	save_self_appraisal,
	submit_assigned_feedback,
)
from hrms.api.permissions import (
	get_appraisal_permission_query_conditions,
	get_employee_feedback_permission_query_conditions,
	has_performance_record_permission,
)
from hrms.api.test.test_dokosrh import _company, _make_employee, _make_user, PREFIX
from hrms.hr.doctype.appraisal.appraisal import Appraisal
from hrms.hr.doctype.appraisal_cycle.test_appraisal_cycle import create_appraisal_cycle
from hrms.hr.doctype.appraisal_template.test_appraisal_template import create_appraisal_template
from hrms.hr.doctype.employee_performance_feedback.test_employee_performance_feedback import (
	create_performance_feedback,
)


class TestPerformanceTaskPermissions(FrappeTestCase):
	def setUp(self):
		self.original_user = frappe.session.user
		frappe.set_user("Administrator")
		test_id = frappe.generate_hash(length=8)
		self.user = _make_user(f"{PREFIX}performance-{test_id}@example.com", ["Employee"])
		self.other_user = _make_user(f"{PREFIX}performance-other-{test_id}@example.com", ["Employee"])
		company = _company()
		self.employee = _make_employee(self.user, company)
		self.other_employee = _make_employee(self.other_user, company)
		template = create_appraisal_template(title=f"{PREFIX}performance-template")
		designation = create_designation(designation_name=f"{PREFIX}performance-designation")
		designation.appraisal_template = template.name
		designation.save()
		frappe.db.set_value("Employee", self.employee, "designation", designation.name)
		frappe.db.set_value("Employee", self.other_employee, "designation", designation.name)
		cycle = create_appraisal_cycle(
			name=f"{PREFIX}performance-cycle-{frappe.generate_hash(length=8)}",
			company=company,
			designation=designation.name,
		)
		cycle.create_appraisals()
		self.appraisal = frappe.db.get_value("Appraisal", {"employee": self.employee, "appraisal_cycle": cycle.name})
		self.other_appraisal = frappe.db.get_value(
			"Appraisal", {"employee": self.other_employee, "appraisal_cycle": cycle.name}
		)
		frappe.set_user("Administrator")
		self.assigned_feedback = create_performance_feedback(
			self.other_employee, self.employee, self.other_appraisal
		).name
		self.other_feedback = create_performance_feedback(
			self.employee, self.other_employee, self.appraisal
		).name

	def tearDown(self):
		frappe.set_user(self.original_user)

	def test_performance_lists_are_scoped_to_task_owner(self):
		frappe.set_user(self.user)
		self.assertIn(self.employee, get_appraisal_permission_query_conditions())
		self.assertIn("`tabAppraisal`.`employee`", get_appraisal_permission_query_conditions())
		self.assertIn(self.employee, get_employee_feedback_permission_query_conditions())
		self.assertIn("`tabEmployee Performance Feedback`.`reviewer`", get_employee_feedback_permission_query_conditions())
		self.assertEqual(
			frappe.get_list("Appraisal", filters={"docstatus": 0}, pluck="name"), [self.appraisal]
		)

	def test_record_api_rejects_another_employees_appraisal_and_feedback(self):
		frappe.set_user(self.user)
		self.assertEqual(get_record("Appraisal", self.appraisal)["name"], self.appraisal)
		self.assertEqual(get_record("Employee Performance Feedback", self.assigned_feedback)["name"], self.assigned_feedback)
		for doctype, name in (
			("Appraisal", self.other_appraisal),
			("Employee Performance Feedback", self.other_feedback),
		):
			with self.assertRaises(frappe.PermissionError):
				get_record(doctype, name)

	def test_appraisal_direct_access_is_own_and_readable_for_employee(self):
		frappe.set_user(self.user)
		own = frappe._dict(doctype="Appraisal", employee=self.employee)
		other = frappe._dict(doctype="Appraisal", employee=self.other_employee)
		self.assertTrue(has_performance_record_permission(own, "read"))
		self.assertTrue(has_performance_record_permission(own, "write"))
		self.assertFalse(has_performance_record_permission(other, "read"))
		self.assertFalse(has_performance_record_permission(other, "write"))
		self.assertFalse(has_performance_record_permission(own, "submit"))

	def test_employee_cannot_create_an_appraisal(self):
		frappe.set_user(self.user)
		appraisal = frappe.get_doc({"doctype": "Appraisal", "employee": self.employee})
		with self.assertRaises(frappe.PermissionError):
			Appraisal.validate_employee_edits(appraisal)

	def test_feedback_direct_access_is_only_assigned_reviewer_and_draft(self):
		frappe.set_user(self.user)
		own = frappe._dict(doctype="Employee Performance Feedback", reviewer=self.employee, docstatus=0)
		other = frappe._dict(doctype="Employee Performance Feedback", reviewer=self.other_employee, docstatus=0)
		submitted = frappe._dict(doctype="Employee Performance Feedback", reviewer=self.employee, docstatus=1)
		self.assertTrue(has_performance_record_permission(own, "read"))
		self.assertTrue(has_performance_record_permission(own, "write"))
		self.assertTrue(has_performance_record_permission(own, "submit"))
		self.assertFalse(has_performance_record_permission(other, "read"))
		self.assertFalse(has_performance_record_permission(submitted, "write"))

	def test_task_endpoint_queries_only_the_current_employees_tasks(self):
		frappe.set_user(self.user)
		with patch("hrms.api.dokosrh.frappe.get_list", return_value=[]) as get_list:
			result = get_my_performance_tasks()
		self.assertEqual(result, {"self_appraisals": [], "reviewer_feedback": []})
		self.assertEqual(
			get_list.call_args_list[0].kwargs["filters"],
			{"docstatus": 0},
		)
		self.assertEqual(
			get_list.call_args_list[1].kwargs["filters"],
			{"reviewer": self.employee, "docstatus": 0},
		)

	def test_task_endpoint_excludes_completed_self_appraisals(self):
		frappe.set_user(self.user)
		pending = frappe._dict(name="APR-PENDING", employee=self.employee, self_score=0)
		other_pending = frappe._dict(name="APR-OTHER", employee=self.other_employee, self_score=0)
		completed = frappe._dict(name="APR-COMPLETED", employee=self.employee, self_score=4.5)
		with patch(
			"hrms.api.dokosrh.frappe.get_list", side_effect=[[pending, other_pending, completed], []]
		):
			result = get_my_performance_tasks()

		self.assertEqual([task.name for task in result["self_appraisals"]], ["APR-PENDING"])

	def test_task_endpoint_returns_only_owned_and_assigned_records(self):
		frappe.set_user(self.user)
		result = get_my_performance_tasks()
		self.assertEqual([task.name for task in result["self_appraisals"]], [self.appraisal])
		self.assertEqual([task.name for task in result["reviewer_feedback"]], [self.assigned_feedback])

	def test_employee_can_save_only_their_own_self_appraisal(self):
		frappe.set_user(self.user)
		appraisal = frappe.get_doc("Appraisal", self.appraisal)
		ratings = [{"name": row.name, "rating": 0.2} for row in appraisal.self_ratings]
		save_self_appraisal(self.appraisal, ratings, "My reflection")
		self.assertEqual(frappe.db.get_value("Appraisal", self.appraisal, "reflections"), "My reflection")
		with self.assertRaises(frappe.PermissionError):
			save_self_appraisal(self.other_appraisal, ratings, "Not mine")

	def test_reviewer_can_save_and_submit_only_assigned_feedback(self):
		frappe.set_user(self.user)
		feedback = frappe.get_doc("Employee Performance Feedback", self.assigned_feedback)
		ratings = [{"name": row.name, "rating": 0.6} for row in feedback.feedback_ratings]
		save_assigned_feedback(self.assigned_feedback, ratings, "Reviewed")
		result = submit_assigned_feedback(self.assigned_feedback)
		self.assertEqual(result["docstatus"], 1)
		with self.assertRaises(frappe.PermissionError):
			save_assigned_feedback(self.other_feedback, ratings, "Not assigned")

	def test_hr_permissions_remain_with_docperm(self):
		frappe.set_user("Administrator")
		self.assertEqual(get_appraisal_permission_query_conditions(), "")
		self.assertEqual(get_employee_feedback_permission_query_conditions(), "")
		self.assertTrue(
			has_performance_record_permission(
				frappe._dict(doctype="Appraisal", employee=self.other_employee), "read"
			)
		)
