# Copyright (c) 2026, Dokos SAS and Contributors
# License: GNU General Public License v3. See license.txt

"""
Migration: Leave Application bookend dates → real leave dates

Context
-------
Until this patch, French leave applications stored "bookend" dates:
  from_date = last working/workable day BEFORE the leave
  to_date   = first working/workable day AFTER the leave

This patch:
1. Tags all *submitted* leave applications as legacy_bookend_dates=True so that
   historical records are clearly marked and left untouched.
2. Converts *draft* leave applications (docstatus=0) to real leave dates by
   inverting the bookend convention:
     real_from = first_working_day_after(stored_from_date)
     real_to   = last_working_day_before(stored_to_date)
   and recomputes total_leave_days.

The patch is idempotent: records already carrying legacy_bookend_dates=1 or
real dates (detected by from_date == to_date edge case guard) are skipped.

Prerequisites
-------------
- The legacy_bookend_dates field must exist on Leave Application (deployed in
  the same release as this patch).
- This patch must run in the same release as the bookend-to-real-date code change.
  get_regional_number_of_leave_days always applies the bookend conversion after
  this release, so all draft records must be converted before users save them.
"""

import frappe
from frappe.utils import getdate

from hrms.regional.france.hr.utils import (
	_get_next_bookend_day,
	_get_previous_bookend_day,
	get_holidays_for_leave_type,
	get_regional_number_of_leave_days,
)


def execute():
	if not frappe.db.has_column("Leave Application", "legacy_bookend_dates"):
		frappe.log_error(
			"legacy_bookend_dates column missing — run bench migrate before this patch",
			"Leave Bookend Migration",
		)
		return

	_tag_submitted_records()
	_convert_draft_records()


def _tag_submitted_records():
	"""Mark all submitted/cancelled records as legacy so their dates are never reinterpreted."""
	frappe.db.sql(
		"""
		UPDATE `tabLeave Application`
		SET legacy_bookend_dates = 1
		WHERE docstatus IN (1, 2)
		  AND legacy_bookend_dates = 0
		"""
	)
	frappe.db.commit()


def _convert_draft_records():
	"""Convert draft records that have not yet been tagged."""
	drafts = frappe.get_all(
		"Leave Application",
		filters={
			"docstatus": 0,
			"legacy_bookend_dates": 0,
			"company": ["in", _get_french_companies()],
		},
		fields=["name", "employee", "leave_type", "from_date", "to_date", "half_day", "half_day_date"],
	)

	for row in drafts:
		try:
			_convert_draft(row)
		except Exception:
			frappe.log_error(
				frappe.get_traceback(),
				f"Leave Bookend Migration — failed for {row.name}",
			)


def _convert_draft(row):
	leave_type_doc = frappe.db.get_value(
		"Leave Type",
		row.leave_type,
		["include_holiday", "is_earned_leave", "earned_leave_frequency", "calculate_in_business_days"],
		as_dict=True,
	)
	if not leave_type_doc:
		return

	from_date = getdate(row.from_date)
	to_date = getdate(row.to_date)

	# Derive holidays for the surrounding week to feed the bookend helpers
	extended_from = frappe.utils.add_days(from_date, -1)
	extended_to = frappe.utils.add_days(to_date, 1)
	holidays = get_holidays_for_leave_type(leave_type_doc, row.employee, extended_from, extended_to)

	# Invert the bookend convention to recover real dates
	real_from = _get_next_bookend_day_strict(holidays, from_date)
	real_to = _get_previous_bookend_day_strict(holidays, to_date)

	if real_from > real_to:
		# Malformed record (e.g. single-day leave entered under broken path)
		frappe.log_error(
			f"real_from ({real_from}) > real_to ({real_to}) — skipped",
			f"Leave Bookend Migration — {row.name}",
		)
		return

	if real_from == from_date and real_to == to_date:
		# Dates unchanged — already in real-date format or no conversion needed
		return

	# Recompute total_leave_days using the bookend of the recovered real dates
	# (use_real_leave_dates is OFF during migration so get_regional_number_of_leave_days
	# receives the bookend dates directly)
	new_bookend_from = _get_previous_bookend_day(holidays, real_from)
	new_bookend_to = _get_next_bookend_day(real_to)
	new_total, _ = get_regional_number_of_leave_days(
		row.employee,
		row.leave_type,
		new_bookend_from,
		new_bookend_to,
		row.half_day,
		row.half_day_date,
	)

	frappe.db.set_value(
		"Leave Application",
		row.name,
		{
			"from_date": real_from,
			"to_date": real_to,
			"total_leave_days": new_total,
			"legacy_bookend_dates": 0,
		},
		update_modified=False,
	)


def _get_next_bookend_day_strict(holidays, date):
	"""First working day strictly after date (inverts bookend_from to recover real_from)."""
	from hrms.regional.france.hr.utils import get_next_expected_working_day

	return get_next_expected_working_day(holidays, date)


def _get_previous_bookend_day_strict(holidays, date):
	"""Last working day strictly before date (inverts bookend_to to recover real_to)."""
	from hrms.regional.france.hr.utils import _get_previous_bookend_day

	return _get_previous_bookend_day(holidays, date)


def _get_french_companies():
	return frappe.get_all(
		"Company",
		filters={"country": "France"},
		pluck="name",
	) or [""]
