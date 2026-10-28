# Copyright (c) 2026, Dokos SAS and Contributors
# License: See license.txt

from unittest.mock import patch

import frappe
from frappe.email.doctype.notification.notification import clear_notification_cache
from frappe.modules.import_file import import_file_by_path
from frappe.utils.user import add_role

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.hr.doctype.expense_claim.test_expense_claim import get_payable_account, make_expense_claim
from hrms.tests.utils import HRMSTestSuite

NOTIFICATION = "Expense Claim Pending Approval"


class TestExpenseClaimPendingApprovalNotification(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		# Some benches mute notifications in common_site_config
		self.enterContext(patch.dict(frappe.conf, {"mute_notifications": 0}))
		self.sync_standard_notification()
		self.approver = self.make_approver("test_ec_notification_approver@example.com")
		self.employee = make_employee(
			"test_ec_notification_employee@example.com",
			company="_Test Company",
			expense_approver=self.approver,
		)

	def test_approver_is_notified_when_the_claim_is_created(self):
		claim = self.make_claim(self.approver)

		self.assertEqual(self.get_recipients(claim), [self.approver])

	def test_saving_again_does_not_notify_twice(self):
		claim = self.make_claim(self.approver)
		claim.remark = "Updated"
		claim.save()

		self.assertEqual(self.get_recipients(claim), [self.approver])

	def test_new_approver_is_notified(self):
		other_approver = self.make_approver("test_ec_notification_approver2@example.com")
		claim = self.make_claim(self.approver)
		claim.expense_approver = other_approver
		claim.save()

		self.assertEqual(sorted(self.get_recipients(claim)), sorted([self.approver, other_approver]))

	def test_claim_without_approver_sends_nothing(self):
		claim = self.make_claim(None)

		self.assertEqual(self.get_recipients(claim), [])

	def sync_standard_notification(self):
		path = frappe.get_app_path(
			"hrms",
			"hr",
			"notification",
			"expense_claim_pending_approval",
			"expense_claim_pending_approval.json",
		)
		import_file_by_path(path, force=True)
		frappe.db.set_value("Notification", NOTIFICATION, "enabled", 1)
		clear_notification_cache()

	def make_approver(self, email):
		make_employee(email, company="_Test Company")
		add_role(email, "Expense Approver")
		return email

	def make_claim(self, approver):
		claim = make_expense_claim(
			get_payable_account("_Test Company"),
			300,
			200,
			"_Test Company",
			"Travel Expenses - _TC",
			do_not_submit=True,
			employee=self.employee,
			approval_status="Draft",
		)
		claim.expense_approver = approver
		claim.insert()
		return claim

	def get_recipients(self, claim):
		queues = frappe.get_all(
			"Email Queue",
			filters={"reference_doctype": "Expense Claim", "reference_name": claim.name},
			pluck="name",
		)
		return frappe.get_all("Email Queue Recipient", filters={"parent": ("in", queues)}, pluck="recipient")
