# Copyright (c) 2026, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt
"""Withdrawal of a pending Leave Application from DokosRH ("Retirer").

The Employee role has no delete right on Leave Application. These tests run
against the database, as the employee, so that the permission check is really
exercised (the contract tests in test_dokosrh_behavior_contract.py mock
frappe.get_doc and never reach it).
"""

import frappe
from frappe.exceptions import PermissionError as FrappePermissionError

from hrms.api.dokosrh import withdraw_request
from hrms.api.test._manager_approval_test_helpers import create_employee_for_user, make_user_with_roles
from hrms.hr.doctype.leave_application.test_leave_application import make_allocation_record
from hrms.tests.utils import HRMSTestSuite

LEAVE_TYPE = "_Test Leave Type"
FROM_DATE = "2026-01-01"
TO_DATE = "2026-12-31"


class TestLeaveWithdrawal(HRMSTestSuite):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")

		if not frappe.db.exists("Leave Type", LEAVE_TYPE):
			frappe.get_doc(
				{"doctype": "Leave Type", "leave_type_name": LEAVE_TYPE, "include_holiday": True}
			).insert(ignore_permissions=True)

		# Production profile of an employee who is not a leave approver.
		cls.employee_user = "withdraw_leave_employee@example.com"
		cls.other_user = "withdraw_leave_other@example.com"
		make_user_with_roles(cls.employee_user, "Employee")
		make_user_with_roles(cls.other_user, "Employee")
		cls.employee = create_employee_for_user(cls.employee_user)
		cls.other_employee = create_employee_for_user(cls.other_user)

		# Fixtures are committed (see test_manager_leave_approval.py): clean up
		# allocations left by a previous run before creating them again.
		for employee in (cls.employee, cls.other_employee):
			for name in frappe.get_all(
				"Leave Allocation",
				filters={
					"employee": employee,
					"leave_type": LEAVE_TYPE,
					"from_date": FROM_DATE,
					"to_date": TO_DATE,
				},
				pluck="name",
			):
				allocation = frappe.get_doc("Leave Allocation", name)
				if allocation.docstatus == 1:
					allocation.cancel()
				frappe.delete_doc("Leave Allocation", name, force=True, ignore_permissions=True)
			make_allocation_record(
				employee=employee,
				leave_type=LEAVE_TYPE,
				from_date=FROM_DATE,
				to_date=TO_DATE,
				leaves=30,
			)

		frappe.db.commit()  # nosemgrep

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def make_leave_application(self, employee: str, status: str = "Open") -> str:
		doc = frappe.get_doc(
			{
				"doctype": "Leave Application",
				"employee": employee,
				"leave_type": LEAVE_TYPE,
				"from_date": "2026-03-02",
				"to_date": "2026-03-04",
				"description": "Withdrawal test",
				"status": status,
				"company": "_Test Company",
				"leave_approver": "Administrator",
			}
		)
		doc.insert()
		return doc.name

	def test_employee_can_withdraw_own_pending_leave(self):
		name = self.make_leave_application(self.employee)

		frappe.set_user(self.employee_user)
		self.assertIsNone(withdraw_request("Leave Application", name))

		frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists("Leave Application", name))
		self.assertTrue(
			frappe.db.exists(
				"Deleted Document", {"deleted_doctype": "Leave Application", "deleted_name": name}
			),
			"the withdrawn request must stay recoverable",
		)

	def test_employee_cannot_withdraw_leave_no_longer_pending(self):
		# A draft whose status was already decided (saved but not submitted).
		name = self.make_leave_application(self.employee, status="Approved")

		frappe.set_user(self.employee_user)
		with self.assertRaises(frappe.ValidationError):
			withdraw_request("Leave Application", name)

		frappe.set_user("Administrator")
		self.assertTrue(frappe.db.exists("Leave Application", name))

	def test_employee_cannot_withdraw_another_employees_leave(self):
		name = self.make_leave_application(self.other_employee)

		frappe.set_user(self.employee_user)
		with self.assertRaises(FrappePermissionError):
			withdraw_request("Leave Application", name)

		frappe.set_user("Administrator")
		self.assertTrue(frappe.db.exists("Leave Application", name))
