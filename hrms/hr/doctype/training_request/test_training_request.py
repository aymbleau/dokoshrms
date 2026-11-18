# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Training requests are decided by the employee's manager, or by HR."""

import frappe
from frappe.tests.utils import FrappeTestCase

from hrms.hr.doctype.training_request.training_request import (
	can_decide_request,
	decide,
	get_approver,
	get_awaiting_decision,
	get_permission_query_conditions,
	has_permission,
)
from hrms.tests.test_utils import create_company

MANAGER = "training-manager@example.com"
LEARNER = "training-learner@example.com"
OUTSIDER = "training-outsider@example.com"
HR = "training-hr@example.com"


def _user(email: str, roles: list[str]) -> str:
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0}
		).insert(ignore_permissions=True)
	user = frappe.get_doc("User", email)
	user.add_roles(*roles)
	return email


def _employee(first_name: str, user: str | None, reports_to: str | None = None) -> str:
	return (
		frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": first_name,
				"company": frappe.db.get_value("Company", {}, "name") or create_company().name,
				"status": "Active",
				"gender": "Other",
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2015-01-01",
				"user_id": user,
				"reports_to": reports_to,
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


class TestTrainingRequest(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.flags.in_test = True
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc({"doctype": "Gender", "gender": "Other"}).insert(ignore_permissions=True)

		_user(MANAGER, ["Employee"])
		_user(LEARNER, ["Employee"])
		_user(OUTSIDER, ["Employee"])
		_user(HR, ["Employee", "HR Manager"])
		self.manager = _employee("Trainingmanager", MANAGER)
		self.learner = _employee("Traininglearner", LEARNER, self.manager)
		self.orphan = _employee("Trainingorphan", None)
		_employee("Trainingoutsider", OUTSIDER)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _request(self, employee: str | None = None):
		return frappe.get_doc(
			{
				"doctype": "Training Request",
				"employee": employee or self.learner,
				"training_need": "Learn something useful",
			}
		).insert(ignore_permissions=True)

	def test_approver_is_the_manager_user(self):
		self.assertEqual(get_approver(self.learner), MANAGER)
		self.assertIsNone(get_approver(self.orphan))

	def test_manager_approves_a_report(self):
		request = self._request()
		frappe.set_user(MANAGER)
		self.assertTrue(can_decide_request(request.name))
		self.assertEqual(decide(request.name, 1), "Approved")
		self.assertEqual(frappe.db.get_value("Training Request", request.name, "status"), "Approved")

	def test_manager_rejects_with_reason(self):
		request = self._request()
		frappe.set_user(MANAGER)
		self.assertEqual(decide(request.name, 0, "No budget"), "Rejected")
		self.assertTrue(
			frappe.db.exists(
				"Comment", {"reference_doctype": "Training Request", "reference_name": request.name}
			)
		)

	def test_other_users_cannot_decide(self):
		request = self._request()
		for user in (LEARNER, OUTSIDER):
			frappe.set_user(user)
			with self.assertRaises(frappe.PermissionError):
				decide(request.name, 1)
		self.assertEqual(frappe.db.get_value("Training Request", request.name, "status"), "Open")

	def test_direct_status_write_is_refused_for_a_non_approver(self):
		request = self._request()
		request.status = "Approved"
		request.flags.ignore_permissions = True
		frappe.set_user(OUTSIDER)
		with self.assertRaises(frappe.PermissionError):
			request.save()

	def test_hr_manager_decides_when_there_is_no_manager(self):
		request = self._request(self.orphan)
		frappe.set_user(HR)
		self.assertEqual(decide(request.name, 1), "Approved")

	def test_nobody_decides_their_own_request(self):
		request = self._request(self.manager)
		frappe.set_user(MANAGER)
		with self.assertRaises(frappe.PermissionError):
			decide(request.name, 1)

	def test_decided_request_cannot_be_decided_again(self):
		request = self._request()
		frappe.set_user(MANAGER)
		decide(request.name, 1)
		with self.assertRaises(frappe.ValidationError):
			decide(request.name, 0)

	def test_awaiting_decision_lists_reports_and_unmanaged_for_hr(self):
		mine = self._request()
		orphan = self._request(self.orphan)
		self.assertEqual([r.name for r in get_awaiting_decision(MANAGER)], [mine.name])
		self.assertIn(orphan.name, [r.name for r in get_awaiting_decision(HR)])
		self.assertNotIn(mine.name, [r.name for r in get_awaiting_decision(HR)])
		self.assertEqual(get_awaiting_decision(OUTSIDER), [])

	def test_visibility_follows_the_reporting_line(self):
		request = self._request()
		self.assertTrue(has_permission(request, "read", MANAGER))
		self.assertTrue(has_permission(request, "read", LEARNER))
		self.assertFalse(has_permission(request, "read", OUTSIDER))
		self.assertTrue(has_permission(request, "read", HR))
		self.assertEqual(get_permission_query_conditions(HR), "")
		condition = get_permission_query_conditions(MANAGER)
		visible = frappe.db.sql(f"select name from `tabTraining Request` where {condition}", pluck=True)
		self.assertIn(request.name, visible)
		hidden = frappe.db.sql(
			f"select name from `tabTraining Request` where {get_permission_query_conditions(OUTSIDER)}",
			pluck=True,
		)
		self.assertNotIn(request.name, hidden)
