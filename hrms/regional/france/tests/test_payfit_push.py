# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import datetime
from unittest.mock import patch

import frappe
from frappe.utils import add_days, getdate, today

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.regional.france.integrations.payfit import absences, push
from hrms.regional.france.integrations.payfit.employees import contract_for
from hrms.regional.france.tests.test_payfit_absences import LEAVE_TYPE, absence, next_monday
from hrms.regional.france.tests.test_payfit_accounting import (
	COMPANY,
	REQUEST,
	make_connection,
	mock_response,
)
from hrms.tests.utils import HRMSTestSuite


class FakePayfit:
	"""The PayFit absences API: lists ``absences``, records what Dokos sends."""

	def __init__(self, listed=None):
		self.absences = list(listed or [])
		self.created = []
		self.cancelled = []

	def __call__(self, method, url, **kwargs):
		if method == "POST":
			payload = kwargs["json"]
			absence_id = f"abs_new_{len(self.created) + 1}"
			self.created.append(payload)
			self.absences.append(
				absence(
					absence_id,
					payload["startDate"]["date"],
					payload["endDate"]["date"],
					contract=payload["contractId"],
					type_=payload["type"],
					start_moment=payload["startDate"]["moment"],
					end_moment=payload["endDate"]["moment"],
				)
			)
			return mock_response({"id": absence_id}, status_code=201)
		if method == "DELETE":
			absence_id = url.rsplit("/", 1)[-1]
			self.cancelled.append(absence_id)
			self.absences = [a for a in self.absences if a["id"] != absence_id]
			return mock_response(None, status_code=204)
		contract = (kwargs.get("params") or {}).get("contractId")
		listed = [a for a in self.absences if not contract or a["contractId"] == contract]
		return mock_response({"absences": listed, "meta": {}})


class TestPayfitPush(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		frappe.db.delete("Payfit Absence Sync", {"company": COMPANY})
		self.employee = make_employee("payfit.push@example.com", company=COMPANY)
		self.connection = make_connection(
			enable_leave_sync=1,
			enable_leave_push=1,
			has_write_scope=1,
			leave_sync_from_date=add_days(today(), -90),
			employee_mappings=[{"payfit_contract_id": "ctr_1", "employee": self.employee}],
			absence_types=[{"payfit_type": "fr_unpaid", "leave_type": LEAVE_TYPE, "push_to_payfit": 1}],
		)
		self.monday = next_monday()
		self.queued = []
		enqueue = patch.object(push, "enqueue", side_effect=self.queued.append)
		enqueue.start()
		self.addCleanup(enqueue.stop)

	def make_leave(self, from_date=None, to_date=None, submit=True, **values):
		leave = frappe.get_doc(
			{
				"doctype": "Leave Application",
				"employee": self.employee,
				"leave_type": LEAVE_TYPE,
				"from_date": from_date or self.monday,
				"to_date": to_date or from_date or self.monday,
				"status": "Approved",
				"company": COMPANY,
				**values,
			}
		).insert()
		if submit:
			leave.submit()
		return leave

	def run_jobs(self, payfit):
		with patch(REQUEST, side_effect=payfit):
			while self.queued:
				push.process_sync(self.queued.pop(0))

	def pull(self, payfit):
		with patch(REQUEST, side_effect=payfit):
			return absences.sync_absences(frappe.get_doc("Payfit Connection", COMPANY))

	def get_sync(self, leave):
		return frappe.get_doc("Payfit Absence Sync", {"leave_application": leave})

	def test_approved_leave_is_created_in_payfit(self):
		leave = self.make_leave(self.monday, self.monday + datetime.timedelta(days=1))
		sync = self.get_sync(leave.name)
		self.assertEqual((sync.origin, sync.status), ("Dokos", "Queued"))

		payfit = FakePayfit()
		self.run_jobs(payfit)
		self.assertEqual(
			payfit.created,
			[
				{
					"contractId": "ctr_1",
					"type": "fr_unpaid",
					"startDate": {"date": str(self.monday), "moment": "beginning-of-day"},
					"endDate": {
						"date": str(self.monday + datetime.timedelta(days=1)),
						"moment": "end-of-day",
					},
				}
			],
		)
		sync.reload()
		self.assertEqual((sync.status, sync.payfit_absence_id), ("Synced", "abs_new_1"))
		self.assertTrue(
			frappe.db.exists("HR Integration Log", {"company": COMPANY, "exchange": "Leaves Push"})
		)

	def test_half_day_is_sent_as_a_morning(self):
		self.make_leave(self.monday, half_day=1, half_day_date=self.monday)
		payfit = FakePayfit()
		self.run_jobs(payfit)
		self.assertEqual(payfit.created[0]["startDate"]["moment"], "beginning-of-day")
		self.assertEqual(payfit.created[0]["endDate"]["moment"], "middle-of-day")

	def test_cancelled_leave_is_cancelled_in_payfit(self):
		leave = self.make_leave()
		payfit = FakePayfit()
		self.run_jobs(payfit)

		leave.reload()
		leave.cancel()
		self.run_jobs(payfit)
		self.assertEqual(payfit.cancelled, ["abs_new_1"])
		self.assertEqual(self.get_sync(leave.name).status, "Cancelled")

	def test_amended_leave_is_cancelled_then_created_again(self):
		leave = self.make_leave()
		payfit = FakePayfit()
		self.run_jobs(payfit)

		leave.reload()
		leave.cancel()
		next_day = self.monday + datetime.timedelta(days=1)
		amended = frappe.copy_doc(leave)
		amended.update(
			{
				"amended_from": leave.name,
				"from_date": next_day,
				"to_date": next_day,
				"docstatus": 0,
				"status": "Approved",
			}
		)
		amended.insert()
		amended.submit()
		self.run_jobs(payfit)

		self.assertEqual(payfit.cancelled, ["abs_new_1"])
		self.assertEqual(len(payfit.created), 2)
		self.assertEqual(self.get_sync(amended.name).payfit_absence_id, "abs_new_2")

	def test_leave_cancelled_before_the_job_never_reaches_payfit(self):
		leave = self.make_leave()
		leave.cancel()
		payfit = FakePayfit()
		self.run_jobs(payfit)
		self.assertEqual((payfit.created, payfit.cancelled), ([], []))
		self.assertEqual(self.get_sync(leave.name).status, "Cancelled")

	def test_leave_types_not_pushed_stay_in_dokos(self):
		self.connection.reload()
		self.connection.absence_types[0].push_to_payfit = 0
		self.connection.save()
		leave = self.make_leave()
		self.assertFalse(frappe.db.exists("Payfit Absence Sync", {"leave_application": leave.name}))

	def test_push_disabled_sends_nothing(self):
		frappe.db.set_value("Payfit Connection", COMPANY, "enable_leave_push", 0)
		leave = self.make_leave()
		self.assertFalse(frappe.db.exists("Payfit Absence Sync", {"leave_application": leave.name}))

	def test_imported_leave_is_not_pushed_back_and_cannot_be_cancelled_in_dokos(self):
		payfit = FakePayfit([absence("abs_payfit", self.monday)])
		self.assertEqual(self.pull(payfit)["created"], 1)
		self.assertEqual(self.queued, [])

		sync = frappe.get_doc("Payfit Absence Sync", {"payfit_absence_id": "abs_payfit"})
		self.assertEqual(sync.origin, "PayFit")
		leave = frappe.get_doc("Leave Application", sync.leave_application)
		with self.assertRaises(frappe.ValidationError):
			leave.cancel()

	def test_imported_leave_can_be_cancelled_without_an_active_synchronisation(self):
		for field in ("enabled", "enable_leave_sync"):
			with self.subTest(field=field):
				absence_id = f"abs_{field}"
				self.pull(FakePayfit([absence(absence_id, self.monday)]))
				frappe.db.set_value("Payfit Connection", COMPANY, field, 0)
				sync = frappe.get_doc("Payfit Absence Sync", {"payfit_absence_id": absence_id})
				leave = frappe.get_doc("Leave Application", sync.leave_application)
				leave.cancel()
				self.assertEqual(leave.docstatus, 2)
				self.assertEqual(self.queued, [])
				frappe.db.set_value("Payfit Connection", COMPANY, field, 1)

	def test_pushed_absence_is_not_imported_again(self):
		leave = self.make_leave()
		payfit = FakePayfit()
		self.run_jobs(payfit)

		summary = self.pull(payfit)
		self.assertEqual((summary["created"], summary["unchanged"]), (0, 1))
		self.assertEqual(frappe.db.count("Leave Application", {"employee": self.employee, "docstatus": 1}), 1)
		self.assertEqual(self.get_sync(leave.name).status, "Synced")

	def test_pushed_absence_cancelled_in_payfit_cancels_the_leave(self):
		leave = self.make_leave()
		payfit = FakePayfit([absence("abs_other", self.monday + datetime.timedelta(days=3))])
		self.run_jobs(payfit)

		payfit.absences = [a for a in payfit.absences if a["id"] != "abs_new_1"]
		self.assertEqual(self.pull(payfit)["cancelled"], 1)
		self.assertEqual(frappe.db.get_value("Leave Application", leave.name, "docstatus"), 2)
		self.assertEqual(self.get_sync(leave.name).status, "Cancelled")

	def test_retry_adopts_an_absence_already_created(self):
		self.make_leave()
		# the first attempt reached PayFit, but its answer was lost
		payfit = FakePayfit([absence("abs_lost", self.monday)])
		self.run_jobs(payfit)
		self.assertEqual(payfit.created, [])
		self.assertEqual(
			frappe.db.get_value("Payfit Absence Sync", {"origin": "Dokos"}, "payfit_absence_id"), "abs_lost"
		)

	def test_pull_adopts_an_absence_whose_push_failed(self):
		leave = self.make_leave()
		self.queued.clear()
		summary = self.pull(FakePayfit([absence("abs_lost", self.monday)]))
		self.assertEqual(summary["created"], 0)
		sync = self.get_sync(leave.name)
		self.assertEqual((sync.status, sync.payfit_absence_id), ("Synced", "abs_lost"))

	def test_pull_keeps_a_cancellation_waiting_for_its_job(self):
		leave = self.make_leave()
		payfit = FakePayfit()
		self.run_jobs(payfit)

		leave.reload()
		leave.cancel()
		# the nightly pull runs before the cancellation job
		self.pull(payfit)
		self.assertEqual(self.get_sync(leave.name).status, "Queued")
		self.run_jobs(payfit)
		self.assertEqual(payfit.cancelled, ["abs_new_1"])

	def test_pull_does_not_adopt_for_a_leave_cancelled_meanwhile(self):
		leave = self.make_leave()
		leave.cancel()
		payfit = FakePayfit([absence("abs_lost", self.monday)])
		self.pull(payfit)
		sync = self.get_sync(leave.name)
		self.assertEqual((sync.status, sync.payfit_absence_id), ("Queued", "abs_lost"))
		self.run_jobs(payfit)
		self.assertEqual(payfit.cancelled, ["abs_lost"])

	def test_failure_is_reported_and_retried(self):
		leave = self.make_leave()

		def refuse(method, url, **kwargs):
			if method == "POST":
				return mock_response({"error": "missing scope"}, ok=False, status_code=403)
			return mock_response({"absences": [], "meta": {}})

		with patch("hrms.regional.france.integrations.payfit.client.frappe.log_error"):
			self.run_jobs(refuse)
		sync = self.get_sync(leave.name)
		self.assertEqual(sync.status, "Failed")
		self.assertIn("403", sync.error)

		with patch(REQUEST, side_effect=FakePayfit()):
			self.assertEqual(push.retry_pending(self.connection), {"Synced": 1})

	def test_to_moments(self):
		day, last = self.monday, self.monday + datetime.timedelta(days=2)
		self.assertEqual(absences.to_moments(day, last, 0, None), ("beginning-of-day", "end-of-day"))
		self.assertEqual(absences.to_moments(day, last, 1, day), ("middle-of-day", "end-of-day"))
		self.assertEqual(absences.to_moments(day, last, 1, last), ("beginning-of-day", "middle-of-day"))
		with self.assertRaises(frappe.ValidationError):
			absences.to_moments(day, last, 1, day + datetime.timedelta(days=1))

	def test_contract_covering_the_leave_is_used(self):
		self.connection.reload()
		self.connection.employee_mappings[0].contract_end_date = add_days(today(), -1)
		self.connection.append(
			"employee_mappings",
			{"payfit_contract_id": "ctr_new", "employee": self.employee, "contract_start_date": today()},
		)
		self.assertEqual(contract_for(self.connection, self.employee, add_days(today(), -10)), "ctr_1")
		self.assertEqual(contract_for(self.connection, self.employee, getdate(today())), "ctr_new")

	def test_a_leave_type_is_pushed_as_one_payfit_type(self):
		self.connection.reload()
		self.connection.append(
			"absence_types", {"payfit_type": "fr_other", "leave_type": LEAVE_TYPE, "push_to_payfit": 1}
		)
		with self.assertRaises(frappe.ValidationError):
			self.connection.save()
