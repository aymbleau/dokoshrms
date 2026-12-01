# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""@dokos: synchronise PayFit absences into approved leave applications.

PayFit is the source of truth: an approved absence becomes a submitted, approved
Leave Application; a changed absence cancels and amends it; an absence that is no
longer listed (cancelled or deleted in PayFit) cancels it. Each absence is tracked in
a ``Payfit Absence Sync`` row and processed under its own savepoint, so a leave that
Dokos refuses (no allocation, overlap...) is reported without stopping the others.
Leave Application validation is never bypassed.
"""

import datetime
import hashlib
import json
from typing import TYPE_CHECKING

import frappe
from frappe import _
from frappe.utils import add_days, getdate, now_datetime, today

from hrms.regional.france.integrations.payfit.client import PayfitClient
from hrms.regional.france.integrations.payfit.employees import get_contract_employees

if TYPE_CHECKING:
	from hrms.hr.doctype.payfit_connection.payfit_connection import PayfitConnection

# PayFit describes each end of an absence with a moment of the day; any value naming
# the middle of the day is a half day.
HALF_DAY_MARKER = "middle"
LOOKBACK_DAYS = 90
LOOKAHEAD_DAYS = 365

# Default suggestions for the absence type mapping, matched against the PayFit code.
LEAVE_TYPE_SUGGESTIONS = (
	("conge", "Congés Payés"),
	("paid", "Congés Payés"),
	("rtt", "RTT"),
	("maladie", "Arrêt Maladie"),
	("sick", "Arrêt Maladie"),
)


def absence_value(absence: dict, *keys: str):
	for key in keys:
		if absence.get(key) not in (None, ""):
			return absence[key]
	return None


def absence_type(absence: dict) -> str | None:
	return absence_value(absence, "type", "absenceType")


def default_window(connection: "PayfitConnection") -> tuple[datetime.date, datetime.date]:
	"""The first synchronisation goes back to the start date; the next ones look back 90 days."""
	from_date = getdate(add_days(today(), -LOOKBACK_DAYS))
	if connection.leave_sync_from_date:
		start = getdate(connection.leave_sync_from_date)
		from_date = max(from_date, start) if connection.last_leave_sync else start
	return from_date, getdate(add_days(today(), LOOKAHEAD_DAYS))


def sync_absences(
	connection: "PayfitConnection",
	from_date: datetime.date | str | None = None,
	to_date: datetime.date | str | None = None,
) -> dict:
	"""Synchronise the absences overlapping ``[from_date, to_date]``; return counts per outcome."""
	default_from, default_to = default_window(connection)
	from_date = getdate(from_date) if from_date else default_from
	to_date = getdate(to_date) if to_date else default_to
	if connection.leave_sync_from_date:
		from_date = max(from_date, getdate(connection.leave_sync_from_date))

	absences = PayfitClient(connection).list_absences()
	context = {
		"employees": get_contract_employees(connection),
		"types": {row.payfit_type: row for row in connection.absence_types},
	}

	summary = {"created": 0, "updated": 0, "cancelled": 0, "unchanged": 0, "skipped": 0, "failed": 0}
	listed = set()
	for absence in absences:
		absence_id = absence_value(absence, "id", "absenceId")
		if not absence_id:
			continue
		listed.add(str(absence_id))
		start, end = (
			getdate(absence.get("startDate")),
			getdate(absence.get("endDate") or absence.get("startDate")),
		)
		if end < from_date or start > to_date:
			continue
		summary[sync_absence(connection, absence, context)] += 1

	# An absence PayFit no longer lists was cancelled or deleted there. An empty answer
	# is not trusted: it is more likely a scope or API problem than a company without
	# any absence.
	if listed:
		summary["cancelled"] += cancel_missing_absences(connection, listed, from_date, to_date)

	connection.db_set(
		{
			"last_leave_sync": now_datetime(),
			"last_leave_sync_summary": format_summary(summary),
		}
	)
	return summary


def format_summary(summary: dict) -> str:
	labels = {
		"created": _("created"),
		"updated": _("updated"),
		"cancelled": _("cancelled"),
		"unchanged": _("unchanged"),
		"skipped": _("skipped"),
		"failed": _("failed"),
	}
	return ", ".join(f"{summary[key]} {label}" for key, label in labels.items())


def payload_hash(absence: dict) -> str:
	relevant = {
		key: absence.get(key)
		for key in ("contractId", "type", "absenceType", "startDate", "startMoment", "endDate", "endMoment")
	}
	return hashlib.sha1(json.dumps(relevant, sort_keys=True, default=str).encode()).hexdigest()


def get_sync_doc(company: str, absence_id: str):
	name = frappe.db.get_value("Payfit Absence Sync", {"company": company, "payfit_absence_id": absence_id})
	if name:
		return frappe.get_doc("Payfit Absence Sync", name)
	return frappe.new_doc("Payfit Absence Sync").update({"company": company, "payfit_absence_id": absence_id})


def sync_absence(connection: "PayfitConnection", absence: dict, context: dict) -> str:
	"""Bring one absence up to date; return the summary key of the outcome."""
	sync = get_sync_doc(connection.company, str(absence_value(absence, "id", "absenceId")))
	digest = payload_hash(absence)
	current = active_leave_application(sync)
	if sync.status == "Synced" and sync.payload_hash == digest and current:
		return "unchanged"

	payfit_type = absence_type(absence)
	type_row = context["types"].get(payfit_type)
	sync.update(
		{
			"payfit_contract_id": absence.get("contractId"),
			"payfit_type": payfit_type,
			"from_date": getdate(absence.get("startDate")),
			"to_date": getdate(absence.get("endDate") or absence.get("startDate")),
			"start_moment": absence.get("startMoment"),
			"end_moment": absence.get("endMoment"),
			"employee": context["employees"].get(absence.get("contractId")),
			"leave_type": type_row.leave_type if type_row and not type_row.ignore else None,
			"payload": json.dumps(absence, indent=1, default=str),
			"payload_hash": digest,
			"last_synced_at": now_datetime(),
		}
	)

	if type_row and type_row.ignore:
		outcome = "skipped"
		set_status(sync, "Skipped", _("Absence type {0} is ignored").format(payfit_type))
	elif not sync.employee:
		outcome = "skipped"
		set_status(
			sync,
			"Skipped",
			_("PayFit contract {0} is not linked to an employee").format(sync.payfit_contract_id),
		)
	elif not sync.leave_type:
		outcome = "skipped"
		set_status(sync, "Skipped", _("Absence type {0} is not mapped to a leave type").format(payfit_type))
	else:
		outcome = apply_leave_application(sync, absence, current)

	sync.flags.ignore_permissions = True
	sync.save()
	return outcome


def apply_leave_application(sync, absence: dict, current: str | None) -> str:
	frappe.db.savepoint("payfit_absence")
	try:
		half_day, half_day_date = get_half_day(absence, sync.from_date, sync.to_date)
		if current:
			cancel_leave_application(current)
		leave_application = make_leave_application(sync, half_day, half_day_date, amended_from=current)
	except Exception as e:
		frappe.db.rollback(save_point="payfit_absence")
		frappe.clear_messages()
		set_status(sync, "Failed", get_error_message(e))
		return "failed"

	sync.leave_application = leave_application
	set_status(sync, "Synced")
	return "updated" if current else "created"


def make_leave_application(sync, half_day: bool, half_day_date, amended_from: str | None = None) -> str:
	leave_application = frappe.new_doc("Leave Application")
	leave_application.update(
		{
			"employee": sync.employee,
			"leave_type": sync.leave_type,
			"from_date": sync.from_date,
			"to_date": sync.to_date,
			"half_day": int(half_day),
			"half_day_date": half_day_date,
			"status": "Approved",
			"follow_via_email": 0,
			"leave_approver": frappe.db.get_value("Employee", sync.employee, "leave_approver"),
			"description": _("PayFit absence {0}").format(sync.payfit_absence_id),
			"amended_from": amended_from,
		}
	)
	leave_application.flags.ignore_permissions = True
	leave_application.insert()
	leave_application.submit()
	return leave_application.name


def get_half_day(absence: dict, from_date, to_date) -> tuple[bool, datetime.date | None]:
	"""Translate PayFit start/end moments into the single half day a leave can carry."""
	starts_midday = HALF_DAY_MARKER in str(absence.get("startMoment") or "").lower()
	ends_midday = HALF_DAY_MARKER in str(absence.get("endMoment") or "").lower()
	if from_date == to_date:
		return (starts_midday or ends_midday), (from_date if starts_midday or ends_midday else None)
	if starts_midday and ends_midday:
		frappe.throw(
			_("The absence starts and ends on a half day; a leave application can only carry one half day")
		)
	if starts_midday:
		return True, from_date
	if ends_midday:
		return True, to_date
	return False, None


def active_leave_application(sync) -> str | None:
	if (
		sync.leave_application
		and frappe.db.get_value("Leave Application", sync.leave_application, "docstatus") == 1
	):
		return sync.leave_application
	return None


def cancel_leave_application(name: str) -> None:
	leave_application = frappe.get_doc("Leave Application", name)
	leave_application.flags.ignore_permissions = True
	leave_application.cancel()


def cancel_missing_absences(connection: "PayfitConnection", listed: set[str], from_date, to_date) -> int:
	"""Cancel the leaves of synced absences that PayFit no longer returns."""
	cancelled = 0
	rows = frappe.get_all(
		"Payfit Absence Sync",
		filters={
			"company": connection.company,
			"status": "Synced",
			"to_date": (">=", from_date),
			"from_date": ("<=", to_date),
		},
		fields=["name", "payfit_absence_id"],
	)
	for row in rows:
		if row.payfit_absence_id in listed:
			continue
		sync = frappe.get_doc("Payfit Absence Sync", row.name)
		frappe.db.savepoint("payfit_absence")
		try:
			if current := active_leave_application(sync):
				cancel_leave_application(current)
		except Exception as e:
			frappe.db.rollback(save_point="payfit_absence")
			frappe.clear_messages()
			set_status(sync, "Failed", get_error_message(e))
		else:
			set_status(sync, "Cancelled", _("Cancelled or deleted in PayFit"))
			cancelled += 1
		sync.last_synced_at = now_datetime()
		sync.flags.ignore_permissions = True
		sync.save()
	return cancelled


def set_status(sync, status: str, message: str | None = None) -> None:
	sync.status = status
	sync.error = message


def get_error_message(error: Exception) -> str:
	return frappe.utils.strip_html(str(error)) or error.__class__.__name__


# ---------------------------------------------------------------------------
# setup helper
# ---------------------------------------------------------------------------


def fetch_absence_types(connection: "PayfitConnection") -> dict:
	"""Add every absence type seen in PayFit to the mapping table, with a suggestion."""
	seen = {}
	for absence in PayfitClient(connection).list_absences():
		if payfit_type := absence_type(absence):
			seen[payfit_type] = seen.get(payfit_type, 0) + 1

	known = {row.payfit_type for row in connection.absence_types}
	leave_types = set(frappe.get_all("Leave Type", pluck="name"))
	added = 0
	for payfit_type in sorted(seen):
		if payfit_type in known:
			continue
		connection.append(
			"absence_types",
			{"payfit_type": payfit_type, "leave_type": suggest_leave_type(payfit_type, leave_types)},
		)
		added += 1

	connection.save()
	unmapped = sum(1 for row in connection.absence_types if not row.leave_type and not row.ignore)
	return {"added": added, "total": len(connection.absence_types), "unmapped": unmapped}


def suggest_leave_type(payfit_type: str, leave_types: set[str]) -> str | None:
	code = payfit_type.lower()
	for marker, leave_type in LEAVE_TYPE_SUGGESTIONS:
		if marker in code and leave_type in leave_types:
			return leave_type
	return None
