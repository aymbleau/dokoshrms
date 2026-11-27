# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_to_date, now_datetime

from hrms.api.dokosrh import _decide_request, create_checkin_correction_request
from hrms.api.test.test_dokosrh import PREFIX, _company, _make_employee, _make_user


class TestCheckinCorrectionRequest(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		company = _company()
		cls.employee_user = _make_user(f"{PREFIX}correction-employee@example.com", ["Employee"])
		cls.approver_user = _make_user(f"{PREFIX}correction-approver@example.com", ["Employee", "HR Manager"])
		cls.other_user = _make_user(f"{PREFIX}correction-other@example.com", ["Employee"])
		cls.employee = _make_employee(cls.employee_user, company)
		cls.other_employee = _make_employee(cls.other_user, company)
		frappe.db.set_value("Employee", cls.employee, "leave_approver", cls.approver_user)
		# class fixtures (users, employees) must outlive the per-test rollback
		frappe.db.commit()  # nosemgrep

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def make_checkin(self, employee=None):
		return frappe.get_doc(
			{
				"doctype": "Employee Checkin",
				"employee": employee or self.employee,
				"time": add_to_date(now_datetime(), hours=-2),
				"log_type": "IN",
			}
		).insert(ignore_permissions=True)

	def request(self, checkin, requested_time=None):
		return create_checkin_correction_request(
			correction_type="Correct Existing Check-in",
			employee_checkin=checkin,
			requested_time=requested_time or add_to_date(now_datetime(), hours=-1).strftime("%Y-%m-%d %H:%M:%S"),
		explanation="Forgot to check in at the correct time",
		)

	def test_employee_cannot_target_another_employees_checkin(self):
		checkin = self.make_checkin(self.other_employee)
		frappe.set_user(self.employee_user)
		with self.assertRaises(frappe.PermissionError):
			self.request(checkin.name)

	def test_only_assigned_approver_can_apply_a_correction(self):
		checkin = self.make_checkin()
		frappe.set_user(self.employee_user)
		request_name = self.request(checkin.name)
		frappe.set_user(self.other_user)
		with self.assertRaises(frappe.PermissionError):
			_decide_request("Employee Checkin Correction Request", request_name, approve=True)

		frappe.set_user(self.approver_user)
		_decide_request("Employee Checkin Correction Request", request_name, approve=True)
		request = frappe.get_doc("Employee Checkin Correction Request", request_name)
		self.assertEqual(request.status, "Approved")
		self.assertEqual(request.applied_checkin, checkin.name)
		self.assertEqual(frappe.db.get_value("Employee Checkin", checkin.name, "time"), request.requested_time)
		self.assertTrue(frappe.db.exists("Comment", {"reference_doctype": request.doctype, "reference_name": request.name}))

	def test_approval_creates_missing_checkin_and_rejection_does_not(self):
		frappe.set_user(self.employee_user)
		requested_time = add_to_date(now_datetime(), hours=-1).strftime("%Y-%m-%d %H:%M:%S")
		missing_name = create_checkin_correction_request(
			correction_type="Report Missing Check-in",
			requested_time=requested_time,
			log_type="OUT",
			explanation="Forgot to check out",
		)
		frappe.set_user(self.approver_user)
		_decide_request("Employee Checkin Correction Request", missing_name, approve=True)
		approved = frappe.get_doc("Employee Checkin Correction Request", missing_name)
		self.assertTrue(frappe.db.exists("Employee Checkin", approved.applied_checkin))
		self.assertEqual(frappe.db.get_value("Employee Checkin", approved.applied_checkin, "log_type"), "OUT")

		frappe.set_user(self.employee_user)
		rejected_name = create_checkin_correction_request(
			correction_type="Report Missing Check-in",
			requested_time=requested_time,
			log_type="IN",
			explanation="Forgot to check in",
		)
		frappe.set_user(self.approver_user)
		_decide_request("Employee Checkin Correction Request", rejected_name, approve=False)
		rejected = frappe.get_doc("Employee Checkin Correction Request", rejected_name)
		self.assertEqual(rejected.status, "Rejected")
		self.assertFalse(rejected.applied_checkin)
