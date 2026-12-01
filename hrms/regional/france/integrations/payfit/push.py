# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""@dokos: push approved Dokos leaves to PayFit.

A leave application submitted as Approved becomes an approved PayFit absence when its
leave type is mapped with "Push to PayFit". Cancelling it cancels the absence. PayFit
cannot update an absence, so an amendment is a cancellation and a new absence, which is
also what amending a leave does.

The side a leave comes from owns it (``origin`` of its ``Payfit Absence Sync`` row):
a leave imported from PayFit cannot be cancelled in Dokos, and a pushed absence that is
cancelled in PayFit cancels the leave at the next pull (see :mod:`.absences`).

The work runs in a background job after the commit (the job commits when it ends). What
the job does follows from the state, so a failed row is retried by the nightly
synchronisation:

- leave submitted, no PayFit id yet: create the absence;
- leave cancelled, PayFit id set: cancel the absence;
- leave cancelled before it reached PayFit: nothing to do.
"""

import frappe
from frappe import _
from frappe.utils import getdate, now_datetime

from hrms.hr.doctype.hr_integration_log.hr_integration_log import record_run
from hrms.regional.france.integrations.payfit.absences import (
	absence_type,
	absence_value,
	get_error_message,
	payload_hash,
	set_status,
	to_moments,
)
from hrms.regional.france.integrations.payfit.client import PayfitClient
from hrms.regional.france.integrations.payfit.connection import PROVIDER
from hrms.regional.france.integrations.payfit.employees import contract_for

SYNC = "Payfit Absence Sync"


# ---------------------------------------------------------------------------
# Leave Application hooks
# ---------------------------------------------------------------------------


def on_leave_submit(doc, method=None):
	if doc.flags.from_payfit or doc.status != "Approved":
		return
	connection = get_push_connection(doc.company)
	if not connection:
		return
	payfit_type = pushable_type(connection, doc.leave_type)
	if not payfit_type:
		return

	sync = frappe.new_doc(SYNC)
	sync.update(
		{
			"company": doc.company,
			"origin": "Dokos",
			"status": "Queued",
			"payfit_type": payfit_type,
			"employee": doc.employee,
			"leave_type": doc.leave_type,
			"leave_application": doc.name,
			"from_date": doc.from_date,
			"to_date": doc.to_date,
		}
	)
	sync.insert(ignore_permissions=True)
	enqueue(sync.name)


def on_leave_cancel(doc, method=None):
	if doc.flags.from_payfit:
		return
	sync = frappe.db.get_value(SYNC, {"leave_application": doc.name}, ["name", "origin"], as_dict=True)
	if not sync:
		return
	if sync.origin != "Dokos":
		# without an active synchronisation, PayFit can no longer cancel it for us
		if not is_pull_active(doc.company):
			return
		frappe.throw(
			_(
				"This leave comes from PayFit. Cancel the absence in PayFit: Dokos follows at the next synchronisation."
			),
			title=_("Managed in PayFit"),
		)
	frappe.db.set_value(SYNC, sync.name, {"status": "Queued", "error": None})
	enqueue(sync.name)


def is_pull_active(company: str) -> bool:
	return bool(
		frappe.db.exists(
			"Payfit Connection",
			{"company": company, "enabled": 1, "enable_leave_sync": 1, "company_id": ("is", "set")},
		)
	)


def get_push_connection(company: str):
	name = frappe.db.get_value(
		"Payfit Connection",
		{
			"company": company,
			"enabled": 1,
			"enable_leave_sync": 1,
			"enable_leave_push": 1,
			"company_id": ("is", "set"),
		},
	)
	return name and frappe.get_doc("Payfit Connection", name)


def pushable_type(connection, leave_type: str) -> str | None:
	for row in connection.absence_types:
		if row.push_to_payfit and not row.ignore and row.leave_type == leave_type:
			return row.payfit_type
	return None


def enqueue(sync_name: str) -> None:
	frappe.enqueue(
		process_sync,
		queue="short",
		job_id=f"payfit_leave_push::{sync_name}",
		deduplicate=True,
		enqueue_after_commit=True,
		sync_name=sync_name,
	)


# ---------------------------------------------------------------------------
# background work
# ---------------------------------------------------------------------------


def process_sync(sync_name: str) -> str:
	"""Bring PayFit in line with one pushed leave; return the row's new status."""
	sync = frappe.get_doc(SYNC, sync_name)
	if sync.origin != "Dokos" or sync.status not in ("Queued", "Failed"):
		return sync.status

	leave = frappe.db.get_value(
		"Leave Application",
		sync.leave_application,
		["name", "docstatus", "from_date", "to_date", "half_day", "half_day_date"],
		as_dict=True,
	)
	connection = frappe.get_doc("Payfit Connection", sync.company)
	frappe.db.savepoint("payfit_push")
	try:
		if not leave or leave.docstatus == 2:
			cancel_absence(connection, sync)
		else:
			create_absence(connection, sync, leave)
	except Exception as e:
		frappe.db.rollback(save_point="payfit_push")
		frappe.clear_messages()
		sync.reload()
		set_status(sync, "Failed", get_error_message(e))

	sync.last_synced_at = now_datetime()
	sync.flags.ignore_permissions = True
	sync.save()
	record_run(
		sync.company,
		PROVIDER,
		"Leaves Push",
		"Failed" if sync.status == "Failed" else "Success",
		describe(sync),
		reference=("Leave Application", sync.leave_application),
		error=sync.error if sync.status == "Failed" else None,
	)
	return sync.status


def create_absence(connection, sync, leave) -> None:
	contract = contract_for(connection, sync.employee, leave.from_date)
	start_moment, end_moment = to_moments(leave.from_date, leave.to_date, leave.half_day, leave.half_day_date)
	absence = {
		"contractId": contract,
		"type": sync.payfit_type,
		"startDate": str(getdate(leave.from_date)),
		"startMoment": start_moment,
		"endDate": str(getdate(leave.to_date)),
		"endMoment": end_moment,
	}

	client = PayfitClient(connection)
	# a previous attempt may have reached PayFit before failing: do not create it twice
	absence_id = find_absence(client, absence)
	if not absence_id:
		created = client.create_absence(
			contract,
			sync.payfit_type,
			{"date": absence["startDate"], "moment": start_moment},
			{"date": absence["endDate"], "moment": end_moment},
		)
		absence_id = absence_value(created, "id", "absenceId")
	if not absence_id:
		frappe.throw(_("PayFit created the absence but did not return its id"))

	sync.update(
		{
			"payfit_absence_id": str(absence_id),
			"payfit_contract_id": contract,
			"from_date": leave.from_date,
			"to_date": leave.to_date,
			"start_moment": start_moment,
			"end_moment": end_moment,
			"payload_hash": payload_hash(absence),
		}
	)
	set_status(sync, "Synced")


def find_absence(client: PayfitClient, absence: dict) -> str | None:
	for existing in client.list_absences(contract_id=absence["contractId"]):
		same = (
			existing.get("contractId") == absence["contractId"]
			and absence_type(existing) == absence["type"]
			and str(existing.get("startDate")) == absence["startDate"]
			and str(existing.get("endDate") or existing.get("startDate")) == absence["endDate"]
		)
		if same and not linked_elsewhere(existing):
			return str(absence_value(existing, "id", "absenceId"))
	return None


def linked_elsewhere(absence: dict) -> bool:
	return bool(frappe.db.exists(SYNC, {"payfit_absence_id": str(absence_value(absence, "id", "absenceId"))}))


def cancel_absence(connection, sync) -> None:
	if not sync.payfit_absence_id:
		set_status(sync, "Cancelled", _("Cancelled in Dokos before it reached PayFit"))
		return
	found = PayfitClient(connection).cancel_absence(
		sync.payfit_absence_id, _("Leave application {0} cancelled in Dokos").format(sync.leave_application)
	)
	set_status(
		sync,
		"Cancelled",
		_("Cancelled in Dokos") if found else _("Cancelled in Dokos; PayFit no longer had the absence"),
	)


def describe(sync) -> str:
	what = {
		"Synced": _("{0}: absence created in PayFit"),
		"Cancelled": _("{0}: absence cancelled in PayFit"),
		"Failed": _("{0}: could not be sent to PayFit"),
	}.get(sync.status, _("{0}: queued"))
	return what.format(sync.employee_name or sync.employee)


def retry_pending(connection) -> dict:
	"""Retry the pushed leaves that are queued or failed; return counts per status."""
	rows = frappe.get_all(
		SYNC,
		filters={"company": connection.company, "origin": "Dokos", "status": ("in", ("Queued", "Failed"))},
		pluck="name",
		order_by="creation asc",
	)
	counts = {}
	for name in rows:
		status = process_sync(name)
		counts[status] = counts.get(status, 0) + 1
	return counts
