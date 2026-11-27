# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_datetime, now_datetime

from hrms.api.security_utils import _assert_can_approve
from hrms.hr.doctype.leave_application.leave_application import get_employee_leave_approver
from hrms.hr.utils import share_doc_with_approver, validate_active_employee
from hrms.mixins.pwa_notifications import PWANotificationsMixin


class EmployeeCheckinCorrectionRequest(Document, PWANotificationsMixin):
	"""Track an employee's request to correct or add an Employee Checkin."""

	def before_validate(self):
		if self.is_new():
			self.set_request_owner()
		self.set_request_snapshot()

	def set_request_owner(self):
		"""Derive employee, company, and approver instead of trusting the client."""
		employee = frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"})
		if not employee:
			frappe.throw(_("Only an active employee can request a check-in correction."), frappe.PermissionError)
		self.employee = employee
		self.company = frappe.db.get_value("Employee", employee, "company")
		self.approver = get_employee_leave_approver(employee)
		if not self.approver:
			frappe.throw(_("No leave approver is configured for your employee profile."))
		self.status = "Draft"
		self.original_time = None
		self.applied_checkin = None
		self.decision_by = None
		self.decision_on = None
		self.decision_comment = None

	def set_request_snapshot(self):
		"""Capture the original punch time and preserve its log direction."""
		if self.correction_type != "Correct Existing Check-in" or not self.employee_checkin:
			return
		checkin = frappe.db.get_value("Employee Checkin", self.employee_checkin, ["employee", "log_type", "time"])
		if not checkin or checkin[0] != self.employee:
			frappe.throw(_("Choose one of your own check-ins to correct."), frappe.PermissionError)
		self.log_type = checkin[1]
		if self.is_new():
			self.original_time = checkin[2]

	def validate(self):
		validate_active_employee(self.employee)
		if self.is_new():
			self.validate_new_request()
		else:
			self.validate_decision()

	def validate_new_request(self):
		"""Accept only a complete, pending request created by its employee."""
		if self.status not in (None, "", "Draft"):
			frappe.throw(_("A check-in correction request must start in Draft."))
		self.status = "Draft"
		if self.correction_type not in ("Correct Existing Check-in", "Report Missing Check-in"):
			frappe.throw(_("Choose whether to correct or report a missing check-in."))
		if not self.requested_time or get_datetime(self.requested_time) > now_datetime():
			frappe.throw(_("The requested check-in time must be in the past."))
		if self.log_type not in ("IN", "OUT"):
			frappe.throw(_("Choose a check-in type: IN or OUT."))
		if not (self.explanation or "").strip():
			frappe.throw(_("Explain why this check-in needs correction."))
		self.validate_existing_punch()
		self.validate_duplicate_request()

	def validate_existing_punch(self):
		"""Ensure a correction still targets the unchanged punch from its request."""
		if self.correction_type != "Correct Existing Check-in":
			return
		current_time = frappe.db.get_value("Employee Checkin", self.employee_checkin, "time")
		if not current_time or get_datetime(current_time) != get_datetime(self.original_time):
			frappe.throw(_("This check-in has changed since the correction was requested."))

	def validate_duplicate_request(self):
		"""Prevent multiple pending requests for one punch or identical missing log."""
		filters = {"employee": self.employee, "docstatus": 0, "status": "Draft"}
		filters["employee_checkin" if self.employee_checkin else "requested_time"] = (
			self.employee_checkin or self.requested_time
		)
		if frappe.db.exists(self.doctype, filters):
			frappe.throw(_("A pending correction request already exists for this check-in."))

	def validate_decision(self):
		"""Allow only an authorised submit to change a pending decision."""
		previous = self.get_doc_before_save()
		if not previous:
			frappe.throw(_("This correction request cannot be changed."), frappe.PermissionError)
		changed = {
			field.fieldname
			for field in self.meta.fields
			if field.fieldname and previous.get(field.fieldname) != self.get(field.fieldname)
		}
		if not changed:
			return
		allowed = {"status", "decision_by", "decision_on", "decision_comment"}
		if changed - allowed or self._action != "submit" or previous.status != "Draft":
			frappe.throw(_("A submitted check-in correction request cannot be edited."), frappe.PermissionError)
		_assert_can_approve(self)
		if self.status not in ("Approved", "Rejected") or self.decision_by != frappe.session.user:
			frappe.throw(_("Only an authorised approver can decide this request."), frappe.PermissionError)
		if not self.decision_on:
			frappe.throw(_("The decision time is required."))

	def on_update(self):
		share_doc_with_approver(self, self.approver)
		self.notify_approval_status()

	def after_insert(self):
		share_doc_with_approver(self, self.approver)
		self.notify_approver()

	def on_submit(self):
		if self.status == "Approved":
			self.apply_correction()
		self.add_comment("Info", self.get_decision_message())

	def get_decision_message(self):
		"""Build an audit comment recording the approver's decision."""
		message = _("Check-in correction {0} by {1}.").format(
			_(self.status), frappe.get_desk_link("User", self.decision_by)
		)
		return f"{message} {self.decision_comment}" if self.decision_comment else message

	def apply_correction(self):
		"""Apply an approved time change or create the missing check-in."""
		if self.correction_type == "Correct Existing Check-in":
			checkin = frappe.get_doc("Employee Checkin", self.employee_checkin)
			self.update_checkin_time(checkin)
		else:
			checkin = self.create_missing_checkin()
		self.db_set("applied_checkin", checkin.name)
		self.add_comment("Info", _("Applied to Employee Checkin {0}.").format(checkin.name))

	def update_checkin_time(self, checkin):
		"""Save the corrected punch and refresh its linked Attendance, if any."""
		attendance_name = checkin.attendance
		self.validate_same_shift(checkin)
		checkin.time = self.requested_time
		checkin.flags.approved_correction_request = self.name
		checkin.save(ignore_permissions=True)
		self.add_checkin_audit_comment(checkin, self.original_time)
		if attendance_name:
			self.refresh_linked_attendance(checkin, attendance_name)

	def validate_same_shift(self, checkin):
		"""Keep a linked punch inside the shift and Attendance it was recorded for."""
		if not checkin.attendance:
			return
		if not checkin.shift or not checkin.shift_actual_start or not checkin.shift_actual_end:
			frappe.throw(_("A linked check-in without shift timings must be corrected by HR."))
		if not get_datetime(checkin.shift_actual_start) <= get_datetime(self.requested_time) <= get_datetime(
			checkin.shift_actual_end
		):
			frappe.throw(_("The corrected time must remain within the assigned shift."))
		attendance = frappe.get_doc("Attendance", checkin.attendance)
		self.validate_attendance_is_editable(attendance)

	def validate_attendance_is_editable(self, attendance):
		"""Leave and attendance requests remain under their own approval controls."""
		if (
			attendance.status in ("On Leave", "Work From Home")
			or attendance.leave_application
			or attendance.attendance_request
			or attendance.modify_half_day_status
		):
			frappe.throw(_("This attendance is controlled by a leave or attendance request and must be reviewed by HR."))

	def create_missing_checkin(self):
		"""Insert an approved missing punch and attach it to a matching Attendance."""
		checkin = frappe.get_doc(
			{
				"doctype": "Employee Checkin",
				"employee": self.employee,
				"log_type": self.log_type,
				"time": self.requested_time,
			}
		)
		checkin.flags.approved_correction_request = self.name
		checkin.insert(ignore_permissions=True)
		attendance = self.get_matching_attendance(checkin)
		if attendance:
			self.validate_attendance_is_editable(attendance)
			checkin.db_set("attendance", attendance.name)
			self.refresh_linked_attendance(checkin, attendance.name)
		self.add_checkin_audit_comment(checkin)
		return checkin

	def get_matching_attendance(self, checkin):
		"""Find the submitted attendance for this employee's shift date."""
		if not checkin.shift or not checkin.shift_actual_start:
			return None
		attendance_name = frappe.db.get_value(
			"Attendance",
			{
				"employee": self.employee,
				"attendance_date": get_datetime(checkin.shift_actual_start).date(),
				"shift": checkin.shift,
				"docstatus": 1,
			},
			"name",
		)
		return frappe.get_doc("Attendance", attendance_name) if attendance_name else None

	def refresh_linked_attendance(self, checkin, attendance_name):
		"""Recalculate derived attendance values with HRMS' standard shift rules."""
		attendance = frappe.get_doc("Attendance", attendance_name)
		shift = frappe.get_doc("Shift Type", checkin.shift)
		logs = frappe.get_all(
			"Employee Checkin",
			filters={"attendance": attendance_name, "shift": checkin.shift},
			fields=["name", "employee", "log_type", "time", "shift_start", "shift_end", "overtime_type"],
			order_by="time asc",
		)
		values = self.get_attendance_values(shift, attendance, logs)
		attendance.db_set(values)
		attendance.add_comment("Info", self.get_attendance_audit_comment(checkin))

	def get_attendance_values(self, shift, attendance, logs):
		"""Return status and time fields using the shift's configured calculation."""
		absent = flt(shift.working_hours_threshold_for_absent)
		half_day = flt(shift.working_hours_threshold_for_half_day)
		if shift.is_half_holiday(self.employee, attendance.attendance_date):
			absent, half_day = absent / 2, half_day / 2
		status, hours, late, early, in_time, out_time = shift.get_attendance(logs, absent, half_day)
		return {
			"status": status,
			"working_hours": hours,
			"late_entry": late,
			"early_exit": early,
			"in_time": in_time,
			"out_time": out_time,
		}

	def add_checkin_audit_comment(self, checkin, old_time=None):
		"""Link the Employee Checkin timeline to the approved request."""
		if old_time:
			text = _("Time corrected from {0} to {1}.").format(old_time, checkin.time)
		else:
			text = _("Missing {0} check-in recorded at {1}.").format(checkin.log_type, checkin.time)
		checkin.add_comment("Info", f"{text} {self.get_request_link()}")

	def get_attendance_audit_comment(self, checkin):
		"""Return the audit text attached to a recalculated Attendance."""
		return _("Attendance recalculated after the approved correction of Employee Checkin {0}.").format(
			checkin.name
		)

	def get_request_link(self):
		return frappe.get_desk_link(self.doctype, self.name)
