# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import datetime
from unittest.mock import patch

import frappe
from frappe.utils import add_days, getdate, now_datetime, today

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.regional.france.integrations.payfit import absences
from hrms.regional.france.integrations.payfit.client import flatten_absence
from hrms.regional.france.integrations.payfit.connection import get_setup_status
from hrms.regional.france.tests.test_payfit_accounting import (
	COMPANY,
	REQUEST,
	make_connection,
	mock_response,
)
from hrms.tests.utils import HRMSTestSuite

LEAVE_TYPE = "_Test Leave Type LWP"


def next_monday(after_days: int = 7) -> datetime.date:
	day = getdate(add_days(today(), after_days))
	return day + datetime.timedelta(days=(7 - day.weekday()) % 7)


def absence(
	absence_id,
	start,
	end=None,
	contract="ctr_1",
	type_="fr_unpaid",
	start_moment="beginning-of-day",
	end_moment="end-of-day",
):
	"""An absence as the PayFit API lists it."""
	return {
		"id": absence_id,
		"contractId": contract,
		"type": type_,
		"status": "approved",
		"startDate": {"date": str(start), "moment": start_moment},
		"endDate": {"date": str(end or start), "moment": end_moment},
	}


class TestPayfitAbsences(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		frappe.db.delete("Payfit Absence Sync", {"company": COMPANY})
		self.employee = make_employee("payfit.absences@example.com", company=COMPANY)
		self.other_employee = make_employee("payfit.absences2@example.com", company=COMPANY)
		self.connection = make_connection(
			enable_leave_sync=1,
			leave_sync_from_date=add_days(today(), -90),
			employee_mappings=[
				{"payfit_contract_id": "ctr_1", "employee": self.employee},
				{"payfit_contract_id": "ctr_2", "employee": self.other_employee},
			],
			absence_types=[
				{"payfit_type": "fr_unpaid", "leave_type": LEAVE_TYPE},
				{"payfit_type": "fr_ignored", "ignore": 1},
			],
		)
		self.monday = next_monday()

	def sync(self, payfit_absences):
		with patch(REQUEST, return_value=mock_response({"absences": payfit_absences, "meta": {}})):
			return absences.sync_absences(self.connection)

	def get_sync(self, absence_id):
		return frappe.get_doc("Payfit Absence Sync", {"company": COMPANY, "payfit_absence_id": absence_id})

	def test_creates_approved_leave_and_is_idempotent(self):
		summary = self.sync([absence("abs_1", self.monday, self.monday + datetime.timedelta(days=1))])
		self.assertEqual(summary["created"], 1)

		sync = self.get_sync("abs_1")
		self.assertEqual(sync.status, "Synced")
		leave = frappe.get_doc("Leave Application", sync.leave_application)
		self.assertEqual((leave.docstatus, leave.status), (1, "Approved"))
		self.assertEqual((leave.employee, leave.leave_type), (self.employee, LEAVE_TYPE))
		self.assertEqual(leave.total_leave_days, 2)

		summary = self.sync([absence("abs_1", self.monday, self.monday + datetime.timedelta(days=1))])
		self.assertEqual(summary["unchanged"], 1)
		self.assertEqual(frappe.db.count("Leave Application", {"employee": self.employee, "docstatus": 1}), 1)
		self.assertTrue(frappe.db.get_value("Payfit Connection", COMPANY, "last_leave_sync"))

	def test_single_half_day(self):
		self.sync([absence("abs_half", self.monday, end_moment="middle-of-day")])
		leave = frappe.get_doc("Leave Application", self.get_sync("abs_half").leave_application)
		self.assertTrue(leave.half_day)
		self.assertEqual(getdate(leave.half_day_date), self.monday)

	def test_changed_absence_amends_the_leave(self):
		self.sync([absence("abs_move", self.monday)])
		first = self.get_sync("abs_move").leave_application

		summary = self.sync([absence("abs_move", self.monday + datetime.timedelta(days=1))])
		self.assertEqual(summary["updated"], 1)
		second = self.get_sync("abs_move").leave_application
		self.assertNotEqual(first, second)
		self.assertEqual(frappe.db.get_value("Leave Application", first, "docstatus"), 2)
		self.assertEqual(frappe.db.get_value("Leave Application", second, "amended_from"), first)

	def test_absence_removed_from_payfit_cancels_the_leave(self):
		self.sync([absence("abs_keep", self.monday), absence("abs_drop", self.monday, contract="ctr_2")])
		dropped = self.get_sync("abs_drop").leave_application

		summary = self.sync([absence("abs_keep", self.monday)])
		self.assertEqual(summary["cancelled"], 1)
		self.assertEqual(self.get_sync("abs_drop").status, "Cancelled")
		self.assertEqual(frappe.db.get_value("Leave Application", dropped, "docstatus"), 2)

	def test_empty_answer_cancels_nothing(self):
		self.sync([absence("abs_safe", self.monday)])
		summary = self.sync([])
		self.assertEqual(summary["cancelled"], 0)
		self.assertEqual(self.get_sync("abs_safe").status, "Synced")

	def test_unmapped_and_ignored_are_skipped(self):
		summary = self.sync(
			[
				absence("abs_no_contract", self.monday, contract="ctr_unknown"),
				absence("abs_no_type", self.monday, type_="fr_unknown"),
				absence("abs_ignored", self.monday, type_="fr_ignored"),
			]
		)
		self.assertEqual(summary["skipped"], 3)
		self.assertIn("ctr_unknown", self.get_sync("abs_no_contract").error)
		self.assertIn("fr_unknown", self.get_sync("abs_no_type").error)
		self.assertFalse(self.get_sync("abs_ignored").leave_application)

	def test_refused_leave_is_reported_without_stopping_the_batch(self):
		frappe.get_doc(
			{
				"doctype": "Leave Application",
				"employee": self.employee,
				"leave_type": LEAVE_TYPE,
				"from_date": self.monday,
				"to_date": self.monday,
				"status": "Approved",
				"company": COMPANY,
			}
		).insert()

		summary = self.sync(
			[absence("abs_overlap", self.monday), absence("abs_fine", self.monday, contract="ctr_2")]
		)
		self.assertEqual((summary["failed"], summary["created"]), (1, 1))
		failed = self.get_sync("abs_overlap")
		self.assertEqual(failed.status, "Failed")
		self.assertTrue(failed.error)
		self.assertFalse(failed.leave_application)
		self.assertEqual(self.get_sync("abs_fine").status, "Synced")

	def test_out_of_window_absences_are_ignored(self):
		old = getdate(add_days(today(), -200))
		summary = self.sync([absence("abs_old", old)])
		self.assertEqual(sum(summary.values()), 0)
		self.assertFalse(frappe.db.exists("Payfit Absence Sync", {"payfit_absence_id": "abs_old"}))

	def test_first_synchronisation_goes_back_to_the_start_date(self):
		start = getdate(add_days(today(), -200))
		self.connection.db_set("leave_sync_from_date", start)
		self.assertEqual(absences.default_window(self.connection)[0], start)

		self.connection.db_set("last_leave_sync", now_datetime())
		rolling = getdate(add_days(today(), -absences.LOOKBACK_DAYS))
		self.assertEqual(absences.default_window(self.connection)[0], rolling)

		recent = getdate(add_days(today(), -10))
		self.connection.db_set("leave_sync_from_date", recent)
		self.assertEqual(absences.default_window(self.connection)[0], recent)

	def test_leaves_step_is_not_done_before_the_first_synchronisation(self):
		def leaves_status():
			return next(s for s in get_setup_status(self.connection) if s["key"] == "leaves")["status"]

		self.assertEqual(leaves_status(), "todo")
		self.connection.db_set("last_leave_sync", now_datetime())
		self.assertEqual(leaves_status(), "done")

	def test_connection_step_does_not_list_the_scopes(self):
		self.connection.db_set(
			{"last_health_message": "Connected — scopes: time:read", "last_health_check": now_datetime()}
		)
		self.assertNotIn("time:read", get_setup_status(self.connection)[0]["detail"])

	def test_get_half_day(self):
		day, next_day = self.monday, self.monday + datetime.timedelta(days=2)
		full = {"startMoment": "beginning-of-day", "endMoment": "end-of-day"}
		self.assertEqual(absences.get_half_day(full, day, next_day), (False, None))
		self.assertEqual(
			absences.get_half_day({**full, "startMoment": "middle-of-day"}, day, next_day), (True, day)
		)
		self.assertEqual(
			absences.get_half_day({**full, "endMoment": "middle-of-day"}, day, next_day), (True, next_day)
		)
		with self.assertRaises(frappe.ValidationError):
			absences.get_half_day(
				{"startMoment": "middle-of-day", "endMoment": "middle-of-day"}, day, next_day
			)

	def test_flatten_absence(self):
		listed = absence("abs_1", "2020-01-01", "2020-01-02", end_moment="middle-of-day")
		flat = flatten_absence(listed)
		self.assertEqual((flat["startDate"], flat["startMoment"]), ("2020-01-01", "beginning-of-day"))
		self.assertEqual((flat["endDate"], flat["endMoment"]), ("2020-01-02", "middle-of-day"))
		# an absence that is already flat stays as it is
		self.assertEqual(flatten_absence(flat), flat)

	def test_fetch_absence_types(self):
		payload = {
			"absences": [absence("a", self.monday, type_="fr_new"), absence("b", self.monday)],
			"meta": {},
		}
		with patch(REQUEST, return_value=mock_response(payload)):
			result = absences.fetch_absence_types(self.connection)
		self.assertEqual(result["added"], 1)
		self.assertIn("fr_new", [row.payfit_type for row in self.connection.absence_types])
