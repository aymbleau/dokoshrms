# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Focused, database-free characterization of DokosRH API behavior."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

import frappe

from hrms.api.dokosrh import (
	employee_checkin,
	get_expense_payment_details,
	get_expense_receipt,
	get_shift_assignment_checkins,
	get_my_checkin_correction_requests,
	get_my_employee_checkins,
	get_record_versions,
	pay_expense_claim,
	request_training,
	withdraw_request,
	create_attendance_request,
	approve_request,
	reject_request,
)


def _raise_validation_error(message, exc=frappe.ValidationError):
	raise exc(message)


class TestExpenseReceiptContract(TestCase):
	def setUp(self):
		self.detail = SimpleNamespace(name="DETAIL-1", expense="EXPENSE-1")
		self.claim = MagicMock()
		self.claim.get.return_value = [self.detail]
		self.file_doc = MagicMock(
			attached_to_doctype="Expense",
			attached_to_name="EXPENSE-1",
			file_name="receipt.pdf",
		)
		self.file_doc.get_content.return_value = b"private receipt bytes"

	def test_authorized_receipt_sets_download_response_and_returns_filename(self):
		response = SimpleNamespace()
		with (
			patch("hrms.api.dokosrh._assert_record_access") as access,
			patch("hrms.api.dokosrh.frappe.get_doc", side_effect=[self.claim, self.file_doc]),
			patch(
				"hrms.api.dokosrh.frappe.db",
				new=MagicMock(get_value=MagicMock(return_value="/private/receipt.pdf")),
			),
			patch("hrms.api.dokosrh.frappe.local", SimpleNamespace(response=response)),
		):
			result = get_expense_receipt("CLAIM-1", "DETAIL-1")

		access.assert_called_once_with("Expense Claim", "CLAIM-1", "read")
		self.assertEqual(result, {"file_name": "receipt.pdf"})
		self.assertEqual(response.filename, "receipt.pdf")
		self.assertEqual(response.filecontent, b"private receipt bytes")
		self.assertEqual(response.type, "download")

	def test_forbidden_claim_does_not_load_or_disclose_receipt(self):
		with (
			patch("hrms.api.dokosrh._assert_record_access", side_effect=frappe.PermissionError),
			patch("hrms.api.dokosrh.frappe.get_doc") as get_doc,
		):
			with self.assertRaises(frappe.PermissionError):
				get_expense_receipt("CLAIM-1", "DETAIL-1")

		get_doc.assert_not_called()

	def test_file_attached_to_another_expense_is_never_served(self):
		self.file_doc.attached_to_name = "OTHER-EXPENSE"
		response = SimpleNamespace()
		with (
			patch("hrms.api.dokosrh._assert_record_access"),
			patch("hrms.api.dokosrh.frappe.get_doc", side_effect=[self.claim, self.file_doc]),
			patch(
				"hrms.api.dokosrh.frappe.db",
				new=MagicMock(get_value=MagicMock(return_value="/private/receipt.pdf")),
			),
			patch("hrms.api.dokosrh.frappe.local", SimpleNamespace(response=response)),
			patch("hrms.api.dokosrh.frappe._", side_effect=lambda text: text),
			patch("hrms.api.dokosrh.frappe.throw", side_effect=_raise_validation_error),
		):
			with self.assertRaises(frappe.ValidationError):
				get_expense_receipt("CLAIM-1", "DETAIL-1")

		self.assertFalse(hasattr(response, "filecontent"))


class TestEmployeeCheckinContract(TestCase):
	def test_checkin_writes_current_employee_and_location_and_returns_created_row(self):
		now = "2026-11-30 09:15:00"
		doc = SimpleNamespace(name="CHECKIN-1", log_type="IN", time=now, insert=MagicMock())
		with (
			patch(
				"hrms.api.dokosrh.frappe.db",
				new=MagicMock(get_single_value=MagicMock(return_value=1)),
			),
			patch("hrms.api.dokosrh._require_employee", return_value="EMP-1"),
			patch("hrms.api.dokosrh.now_datetime", return_value=now),
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=doc) as get_doc,
		):
			result = employee_checkin("IN", latitude=48.85, longitude=2.35)

		self.assertEqual(result, {"name": "CHECKIN-1", "log_type": "IN", "time": now})
		payload = get_doc.call_args.args[0]
		self.assertEqual(payload["employee"], "EMP-1")
		self.assertEqual(payload["latitude"], 48.85)
		self.assertEqual(payload["longitude"], 2.35)
		doc.insert.assert_called_once_with()

	def test_disabled_or_invalid_checkin_has_no_insert_side_effect(self):
		with (
			patch(
				"hrms.api.dokosrh.frappe.db",
				new=MagicMock(get_single_value=MagicMock(return_value=0)),
			),
			patch("hrms.api.dokosrh.frappe._", side_effect=lambda text: text),
			patch("hrms.api.dokosrh.frappe.throw", side_effect=_raise_validation_error),
			patch("hrms.api.dokosrh.frappe.get_doc") as get_doc,
		):
			with self.assertRaises(frappe.ValidationError):
				employee_checkin("IN")
			get_doc.assert_not_called()

		with (
			patch(
				"hrms.api.dokosrh.frappe.db",
				new=MagicMock(get_single_value=MagicMock(return_value=1)),
			),
			patch("hrms.api.dokosrh.frappe._", side_effect=lambda text: text),
			patch("hrms.api.dokosrh.frappe.throw", side_effect=_raise_validation_error),
			patch("hrms.api.dokosrh._require_employee") as require_employee,
			patch("hrms.api.dokosrh.frappe.get_doc") as get_doc,
		):
			with self.assertRaises(frappe.ValidationError):
				employee_checkin("BREAK")
			require_employee.assert_not_called()
			get_doc.assert_not_called()


class TestPersonalCheckinListContracts(TestCase):
	def test_lists_are_employee_scoped_and_limits_are_capped(self):
		checkins = [frappe._dict(name="CHECKIN-1", time="checkin-time")]
		corrections = [frappe._dict(name="CORRECTION-1")]
		with (
			patch("hrms.api.dokosrh._require_employee", return_value="EMP-1"),
			patch("hrms.api.dokosrh.frappe.get_list", side_effect=[checkins, corrections]) as get_list,
			patch("hrms.api.dokosrh._format_datetime_for_user", return_value="localized-time") as format_time,
		):
			self.assertEqual(get_my_employee_checkins(500), checkins)
			self.assertEqual(get_my_checkin_correction_requests(500), corrections)

		self.assertEqual(checkins[0].user_time, "localized-time")
		format_time.assert_called_once_with("checkin-time")
		self.assertEqual(get_list.call_args_list[0].kwargs["filters"], {"employee": "EMP-1"})
		self.assertEqual(get_list.call_args_list[0].kwargs["limit"], 100)
		self.assertEqual(get_list.call_args_list[1].kwargs["filters"], {"employee": "EMP-1"})
		self.assertEqual(get_list.call_args_list[1].kwargs["limit"], 50)


class TestExpensePaymentDetailsContract(TestCase):
	def test_payment_details_return_only_enabled_modes_with_outstanding_balance(self):
		claim = SimpleNamespace(
			name="CLAIM-1", company="ACME", currency="EUR", docstatus=1,
			approval_status="Approved", status="Unpaid",
		)
		claim.check_permission = MagicMock()
		accounts = [frappe._dict(parent="Bank Transfer", default_account="BANK-1")]
		with (
			patch("hrms.api.dokosrh._sees_all_employees", return_value=True),
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=claim),
			patch("hrms.api.dokosrh.frappe.get_all", side_effect=[accounts, ["Bank Transfer"]]),
			patch("hrms.api.dokosrh.frappe.db", new=MagicMock()),
			patch(
				"hrms.hr.doctype.expense_claim.expense_claim.get_outstanding_amount_for_claim",
				return_value=125.5,
			create=True,
			),
		):
			result = get_expense_payment_details("CLAIM-1")

		self.assertEqual(result, {"outstanding": 125.5, "currency": "EUR", "modes": ["Bank Transfer"]})

	def test_non_hr_cannot_read_payment_details(self):
		with (
			patch("hrms.api.dokosrh._sees_all_employees", return_value=False),
			patch("hrms.api.dokosrh.frappe._", side_effect=lambda text: text),
			patch("hrms.api.dokosrh.frappe.throw", side_effect=_raise_validation_error),
			patch("hrms.api.dokosrh.frappe.get_doc") as get_doc,
		):
			with self.assertRaises(frappe.PermissionError):
				get_expense_payment_details("CLAIM-1")

		get_doc.assert_not_called()

	def test_disabled_payment_method_is_rejected_before_payment_entry_creation(self):
		claim = MagicMock(
			name="CLAIM-1", docstatus=1, approval_status="Approved", status="Unpaid",
			currency="EUR", company="ACME", payable_account="PAYABLE",
		)
		claim.precision.return_value = 2
		db = MagicMock()
		db.exists.return_value = False
		claim.check_permission = MagicMock()
		payment_factory = MagicMock()
		with (
			patch("hrms.api.dokosrh._sees_all_employees", return_value=True),
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=claim),
			patch("hrms.api.dokosrh.frappe.db", new=db),
			patch(
				"hrms.api.dokosrh.flt",
				side_effect=lambda value, precision=None: round(float(value), precision)
				if precision is not None
				else float(value),
			),
			patch("hrms.api.dokosrh.frappe._", side_effect=lambda text: text),
			patch("hrms.api.dokosrh.frappe.throw", side_effect=_raise_validation_error),
			patch(
				"hrms.hr.doctype.expense_claim.expense_claim.get_outstanding_amount_for_claim",
				return_value=100,
			),
			patch(
				"hrms.overrides.employee_payment_entry.get_payment_entry_for_employee",
				payment_factory,
			),
		):
			with self.assertRaises(frappe.ValidationError) as error:
				pay_expense_claim("CLAIM-1", "REF-1", "2026-11-30", "Disabled", 100)

		self.assertEqual(str(error.exception), "Please select an enabled payment method.")
		self.assertFalse(payment_factory.called)
		payment_factory.assert_not_called()


class TestTrainingRequestContract(TestCase):
	def test_existing_active_request_is_returned_without_duplicate_insert(self):
		db = MagicMock()
		db.get_value.side_effect = ["Scheduled", "ACME"]
		db.exists.return_value = "TRAINING-REQUEST-1"
		with (
			patch("hrms.api.dokosrh._require_employee", return_value="EMP-1"),
			patch("hrms.api.dokosrh.frappe.db", new=db),
			patch("hrms.api.dokosrh.frappe.get_doc") as get_doc,
		):
			result = request_training("PROGRAM-1")

		self.assertEqual(result, "TRAINING-REQUEST-1")
		get_doc.assert_not_called()


class TestWithdrawalContract(TestCase):
	def test_submitted_owned_request_is_cancelled(self):
		doc = MagicMock(docstatus=1)
		doc.get.return_value = "EMP-1"
		with (
			patch("hrms.api.dokosrh._require_employee", return_value="EMP-1"),
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=doc),
		):
			self.assertIsNone(withdraw_request("Leave Application", "LEAVE-1"))

		doc.cancel.assert_called_once_with()
		doc.delete.assert_not_called()

	def test_other_employee_cannot_withdraw_request(self):
		doc = MagicMock(docstatus=0)
		doc.get.return_value = "EMP-OTHER"
		with (
			patch("hrms.api.dokosrh._require_employee", return_value="EMP-1"),
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=doc),
			patch("hrms.api.dokosrh.frappe._", side_effect=lambda text: text),
			patch("hrms.api.dokosrh.frappe.throw", side_effect=_raise_validation_error),
		):
			with self.assertRaises(frappe.PermissionError):
				withdraw_request("Leave Application", "LEAVE-1")

		doc.delete.assert_not_called()
		doc.cancel.assert_not_called()

	def test_unsupported_doctype_is_refused_before_loading_record(self):
		with (
			patch("hrms.api.dokosrh.frappe._", side_effect=lambda text: text),
			patch("hrms.api.dokosrh.frappe.throw", side_effect=_raise_validation_error),
			patch("hrms.api.dokosrh.frappe.get_doc") as get_doc,
		):
			with self.assertRaises(frappe.ValidationError):
				withdraw_request("Employee", "EMP-1")

		get_doc.assert_not_called()


class TestAttendanceContracts(TestCase):
	def test_attendance_request_uses_current_employee_and_half_day_default(self):
		doc = SimpleNamespace(name="ATTENDANCE-1", insert=MagicMock())
		with (
			patch("hrms.api.dokosrh._require_employee", return_value="EMP-1"),
			patch("hrms.api.dokosrh.frappe.db", new=MagicMock(get_value=MagicMock(return_value="ACME"))),
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=doc) as get_doc,
		):
			result = create_attendance_request("2026-11-30", "2026-11-30", "Work From Home", half_day=1)

		self.assertEqual(result, "ATTENDANCE-1")
		payload = get_doc.call_args.args[0]
		self.assertEqual(payload["employee"], "EMP-1")
		self.assertEqual(payload["company"], "ACME")
		self.assertEqual(payload["half_day_date"], "2026-11-30")
		doc.insert.assert_called_once_with()

	def test_shift_checkins_refuse_record_access_before_loading_assignment(self):
		with (
			patch("hrms.api.dokosrh._assert_record_access", side_effect=frappe.PermissionError) as access,
			patch("hrms.api.dokosrh.frappe.get_doc") as get_doc,
			patch("hrms.api.dokosrh.frappe.get_list") as get_list,
		):
			with self.assertRaises(frappe.PermissionError):
				get_shift_assignment_checkins("SHIFT-1")

		access.assert_called_once_with("Shift Assignment", "SHIFT-1", "read")
		get_doc.assert_not_called()
		get_list.assert_not_called()

	def test_approval_of_attendance_request_submits_without_decision_field(self):
		doc = MagicMock(docstatus=0)
		doc.flags = SimpleNamespace()
		with (
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=doc),
			patch("hrms.api.dokosrh_workflows._assert_can_approve"),
		):
			self.assertEqual(approve_request("Attendance Request", "ATTENDANCE-1"), "Approved")
			doc.submit.assert_called_once_with()

	def test_rejection_of_draft_attendance_request_deletes_it(self):
		doc = MagicMock(docstatus=0)
		doc.flags = SimpleNamespace()
		with (
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=doc),
			patch("hrms.api.dokosrh_workflows._assert_can_approve"),
		):
			self.assertEqual(reject_request("Attendance Request", "ATTENDANCE-1"), "Rejected")
			doc.delete.assert_called_once_with()
			doc.submit.assert_not_called()


class TestRecordVersionPrivacyContract(TestCase):
	def test_anonymous_feedback_never_queries_or_returns_version_details(self):
		feedback = SimpleNamespace(is_anonymous=1, status="Launched")
		with (
			patch("hrms.api.dokosrh_records._assert_record_access") as access,
			patch("hrms.api.dokosrh_records.is_anonymous_feedback", return_value=True),
			patch("hrms.api.dokosrh.frappe.get_doc", return_value=feedback),
			patch("hrms.api.dokosrh.frappe.get_meta") as get_meta,
			patch("hrms.api.dokosrh.frappe.get_all") as get_all,
		):
			result = get_record_versions("Employee Performance Feedback", "FEEDBACK-1")

		self.assertEqual(result, [])
		access.assert_called_once_with("Employee Performance Feedback", "FEEDBACK-1", "read")
		self.assertEqual(feedback.is_anonymous, 1)
		get_meta.assert_not_called()
		get_all.assert_not_called()


if __name__ == "__main__":
	from unittest import main

	main()
