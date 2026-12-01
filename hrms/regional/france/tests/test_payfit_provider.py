# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from frappe.utils import add_days, add_months, get_first_day, now_datetime, today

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

	def sync_periods(self):
		card = next(c for c in self.payfit()["exchanges"] if c["id"] == "leaves_import")
		return [p["value"] for p in card["actions"][0]["periods"]]

	def test_first_synchronisation_offers_the_start_date_first(self):
		self.assertEqual(self.sync_periods(), ["rolling"])
		self.connection.db_set("leave_sync_from_date", add_days(today(), -200))
		self.assertEqual(self.sync_periods(), ["start", "rolling"])
		self.connection.db_set("last_leave_sync", now_datetime())
		self.assertEqual(self.sync_periods(), ["rolling", "start"])

	def make_run(self, months_ago):
		period_start = get_first_day(add_months(today(), -months_ago))
		run = frappe.new_doc("Payfit Accounting Run")
		run.update({"company": COMPANY, "period_start": period_start, "status": "Submitted"})
		run.insert(ignore_mandatory=True, ignore_links=True)

	def test_missing_month_needs_attention(self):
		def is_missing():
			return "missing_month" in [item["id"] for item in self.payfit()["attention"]]

		frappe.db.delete("Payfit Accounting Run", {"company": COMPANY})
		# a company that books no payroll here misses nothing
		self.assertFalse(is_missing())
		self.make_run(months_ago=2)
		self.assertTrue(is_missing())
		self.make_run(months_ago=1)
		self.assertFalse(is_missing())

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
