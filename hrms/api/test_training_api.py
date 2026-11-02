from inspect import signature
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

import frappe
from frappe.tests.utils import FrappeTestCase

from hrms.api import dokosrh, training
from hrms.api.test_dokosrh import _company, _make_employee, _make_user


class TestTrainingRoutes(TestCase):
	def test_routes_preserve_signatures_and_http_methods(self):
		for name in ("get_my_training", "get_training_catalogue", "get_training_program_detail", "request_training", "get_training_summary", "get_training_dashboard"):
			with self.subTest(name=name):
				old, new = getattr(dokosrh, name), getattr(training, name)
				self.assertEqual(signature(old), signature(new))
				self.assertIn(old, frappe.whitelisted)
				self.assertIn(new, frappe.whitelisted)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])

	def test_legacy_routes_delegate_arguments_and_responses(self):
		for name, args, expected in (
			("get_my_training", (), ()),
			("get_training_catalogue", (), (None,)),
			("get_training_program_detail", ("PROGRAM-1",), ("PROGRAM-1",)),
			("request_training", ("PROGRAM-1",), ("PROGRAM-1",)),
			("get_training_summary", (), ()),
			("get_training_dashboard", (), ()),
		):
			with self.subTest(name=name), patch.object(training, name, return_value={"result": 1}) as endpoint:
				self.assertEqual(getattr(dokosrh, name)(*args), {"result": 1})
				endpoint.assert_called_once_with(*expected)

	def test_training_request_uses_session_employee_and_reuses_active_request(self):
		with (
			patch.object(training, "_require_employee", return_value="EMP-1"),
			patch.object(training.frappe, "db", Mock()) as db,
			patch.object(training.frappe, "get_doc") as get_doc,
		):
			db.exists.side_effect = [True, "REQUEST-1"]
			db.get_value.return_value = "Company"
			self.assertEqual(training.request_training("PROGRAM-1"), "REQUEST-1")
			self.assertEqual(db.exists.call_args.args[1]["employee"], "EMP-1")
			get_doc.assert_not_called()


class TestTrainingRequestIntegration(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.company = _company()
		cls.user = _make_user("api-training-migration@example.com", ["Employee"])
		cls.employee = _make_employee(cls.user, cls.company)
		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_request_is_created_for_the_session_employee_and_reused_by_both_routes(self):
		program = frappe.get_doc({
			"doctype": "Training Program",
			"training_program": f"API test {uuid4().hex}",
			"company": self.company,
			"description": "Test training",
		}).insert(ignore_permissions=True)
		frappe.set_user(self.user)
		name = training.request_training(program.name)
		self.assertEqual(dokosrh.request_training(program.name), name)
		row = frappe.db.get_value("Training Request", name, ["employee", "training_program", "source", "status"], as_dict=True)
		self.assertEqual((row.employee, row.training_program, row.source, row.status), (self.employee, program.name, "Employee", "Open"))

	def test_hr_training_dashboards_and_non_hr_denial(self):
		frappe.set_user("Administrator")
		self.assertIn("open_requests", training.get_training_summary())
		self.assertIn("upcoming_events", training.get_training_dashboard())
		frappe.set_user(self.user)
		for endpoint in (training.get_training_summary, training.get_training_dashboard, dokosrh.get_training_summary, dokosrh.get_training_dashboard):
			with self.subTest(endpoint=endpoint.__name__), self.assertRaises(frappe.PermissionError):
				endpoint()
