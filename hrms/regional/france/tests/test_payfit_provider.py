# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe

from hrms.hr.integrations import api
from hrms.regional.france.tests.test_payfit_absences import LEAVE_TYPE
from hrms.regional.france.tests.test_payfit_accounting import (
	COMPANY,
	REQUEST,
	make_connection,
	mock_response,
)
from hrms.tests.utils import HRMSTestSuite


class TestPayfitProvider(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		frappe.db.delete("Payfit Absence Sync", {"company": COMPANY})
		frappe.db.delete("HR Integration Log", {"company": COMPANY})
		self.connection = make_connection(
			enable_leave_sync=1,
			enable_leave_push=1,
			leave_sync_from_date=frappe.utils.today(),
			absence_types=[{"payfit_type": "fr_unpaid", "leave_type": LEAVE_TYPE, "push_to_payfit": 1}],
		)

	def payfit(self):
		return next(p for p in api.get_overview(COMPANY)["providers"] if p["name"] == "payfit")

	def test_overview(self):
		provider = self.payfit()
		self.assertEqual(provider["status"]["state"], "connected")
		self.assertEqual(
			[card["id"] for card in provider["exchanges"]], ["leaves_import", "leaves_push", "payroll"]
		)
		self.assertEqual(
			[row["id"] for row in provider["setup"]], ["connection", "accounting", "employees", "leaves"]
		)
		# the key was never checked for the write scope
		self.assertIn("write_scope", [item["id"] for item in provider["attention"]])

	def test_test_connection_reads_the_write_scope(self):
		introspection = {"active": True, "company_id": "comp_123", "scope": "time:read time:write"}
		with patch(REQUEST, return_value=mock_response(introspection)):
			result = api.run_action(COMPANY, "payfit", "test_connection")
		self.assertEqual(result["indicator"], "green")
		self.assertTrue(frappe.db.get_value("Payfit Connection", COMPANY, "has_write_scope"))
		self.assertNotIn("write_scope", [item["id"] for item in self.payfit()["attention"]])
		self.assertEqual(api.get_activity(COMPANY, "payfit", exchange="Connection")[0]["status"], "Success")

	def test_settings_never_send_the_api_key(self):
		fields = [field for section in api.get_settings(COMPANY, "payfit") for field in section["fields"]]
		api_key = next(field for field in fields if field["fieldname"] == "api_key")
		self.assertEqual(api_key, api_key | {"is_set": True})
		self.assertNotIn("value", api_key)
		self.assertIn("enable_leave_push", [field["fieldname"] for field in fields])

	def test_unknown_action_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			api.run_action(COMPANY, "payfit", "delete_everything")

	def test_reader_without_access_is_refused(self):
		user = "payfit.reader@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc(
				{"doctype": "User", "email": user, "first_name": "Reader", "send_welcome_email": 0}
			).insert()
		frappe.get_doc("User", user).add_roles("Employee")
		frappe.set_user(user)
		try:
			with self.assertRaises(frappe.PermissionError):
				api.get_overview(COMPANY)
		finally:
			frappe.set_user("Administrator")
