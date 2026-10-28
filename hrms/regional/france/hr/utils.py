# Copyright (c) 2022, Dokos SAS and Contributors
# License: See license.txt

import datetime
import math
from datetime import timedelta
from typing import Optional

import frappe
from frappe import _
from frappe.query_builder.functions import IfNull
from frappe.utils import (
	add_days,
	cint,
	date_diff,
	flt,
	format_date,
	get_first_day,
	get_last_day,
	getdate,
	month_diff,
	nowdate,
)

import erpnext

from hrms.hr.doctype.leave_policy_assignment.leave_policy_assignment import (
	calculate_pro_rated_leaves,
)
from hrms.hr.utils import (
	allocate_leaves_from_contracts_enabled,
	create_additional_leave_ledger_entry,
	get_earned_leaves,
	get_expected_allocation_date_for_period,
	get_holidays_for_employee,
	get_leave_allocations,
	get_sub_period_start_and_end,
	round_earned_leaves,
)

BDAY_MAP = {
	"monday": 0,
	"tuesday": 1,
	"wednesday": 2,
	"thursday": 3,
	"friday": 4,
	"saturday": 5,
	"sunday": 6,
}


def allocate_earned_leaves(date=None, contract=None):
	if contract:
		EarnedLeaveAllocator(date, allocate_immediately=True).allocate_leaves_from_contract(contract)
	else:
		EarnedLeaveAllocator(date).allocate()


class EarnedLeaveAllocator:
	def __init__(self, date=None, allocate_immediately=False):
		self.e_leave_types = get_earned_leaves()
		self.today = getdate(date or nowdate())
		self.allocate_immediately = allocate_immediately

	def allocate(self):
		EC = frappe.qb.DocType("Employment Contract")
		if allocate_leaves_from_contracts_enabled():
			for contract in frappe.get_all(
				"Employment Contract", filters={IfNull(EC.relieving_date, "3999-12-31"): (">=", nowdate())}
			):
				self.allocate_leaves_from_contract(contract.name)

		else:
			for e_leave_type in self.e_leave_types:
				leave_allocations = get_leave_allocations(self.today, e_leave_type.name)
				for allocation in leave_allocations:
					EarnedLeaveCalculator(self, e_leave_type, allocation).calculate_allocation()

	def allocate_leaves_from_contract(self, contract):
		earned_leaves = [e.name for e in self.e_leave_types]
		doc = frappe.get_doc("Employment Contract", contract)
		for leave_type in doc.leave_types:
			leave_allocations = self.get_employee_leave_allocations(
				self.today, leave_type.leave_type, doc.employee
			)
			if leave_type.leave_type in earned_leaves:
				if not leave_allocations:
					leave_allocations = self.create_leave_allocation(doc, leave_type.leave_type, self.today)

				for allocation in leave_allocations:
					EarnedLeaveCalculator(
						self,
						frappe.get_doc("Leave Type", leave_type.leave_type),
						allocation,
						allocate_immediately=self.allocate_immediately,
					).calculate_allocation()

			elif not leave_allocations and not frappe.db.get_value(
				"Leave Type", leave_type.leave_type, "is_lwp"
			):
				leave_allocations = self.create_leave_allocation(doc, leave_type.leave_type, self.today)

	def get_employee_leave_allocations(self, date, leave_type, employee):
		return frappe.get_all(
			"Leave Allocation",
			filters={
				"from_date": ("<=", date),
				"to_date": (">=", date),
				"employee": employee,
				"docstatus": 1,
				"leave_type": leave_type,
			},
			fields=[
				"name",
				"employee",
				"from_date",
				"to_date",
				"leave_policy_assignment",
				"leave_policy",
				"company",
				"leave_type",
				"new_leaves_allocated",
				"total_leaves_allocated",
			],
		)

	def create_leave_allocation(self, contract, leave_type, date):
		leave_type_doc = frappe.get_doc("Leave Type", leave_type)
		allocation = frappe.get_doc(
			dict(
				doctype="Leave Allocation",
				employee=contract.employee,
				leave_type=leave_type_doc.name,
				from_date=leave_type_doc.get_period_start_date(date),
				to_date=leave_type_doc.get_period_end_date(date),
				new_leaves_allocated=0
				if leave_type_doc.is_earned_leave
				else leave_type_doc.max_leaves_allowed,
				carry_forward=leave_type_doc.is_carry_forward,
			)
		)
		allocation.flags.no_max_leaves_validation = True  # TODO: re-design the whole allocation logic
		allocation.insert(ignore_permissions=True)
		allocation.submit()

		return [allocation]


class EarnedLeaveCalculator:
	def __init__(self, parent, leave_type, allocation, allocate_immediately=False):
		self.parent = parent
		self.leave_type = leave_type
		self.allocation = allocation
		self.period_start = self.allocation.from_date or self.leave_type.get_period_start_date()
		self.period_end = min(
			self.parent.today, self.allocation.to_date or self.leave_type.get_period_end_date()
		)
		self.annual_allocation = []
		self.attendance = {}
		self.earneable_leaves = 0
		self.earned_leaves = 0
		self.allocate_immediately = allocate_immediately

		# Number of accrual events per year. Must match hrms.hr.utils.get_monthly_earned_leave
		# and get_monthly_earned_leave() below — a divergence here silently changes the rate.
		self.divide_by_frequency = {"Yearly": 1, "Half-Yearly": 2, "Quarterly": 4, "Monthly": 12}

	def is_allocation_date(self, today):
		"""Whether `today` is the day this leave type is due to accrue on.

		Gated on the date being processed, not on the wall clock: allocate_earned_leaves(date=X)
		is how a missed run is backfilled, and comparing against nowdate() made that a silent
		no-op unless the caller also set frappe.flags.current_date (which only tests do).

		The shipped frequencies delegate to the core helper, which knows a Quarterly type accrues
		on a quarter boundary — the previous day-only gate fired at every month end for them, so
		a quarterly type accrued its full quarterly amount twelve times a year. The congés payés
		modes accrue monthly by law and stay on the plain allocate_on_day gate.
		"""
		allocate_on_day = self.leave_type.allocate_on_day
		frequency = self.leave_type.earned_leave_frequency

		if frequency in self.divide_by_frequency:
			try:
				return (
					get_expected_allocation_date_for_period(
						frequency, allocate_on_day, today, self.get_date_of_joining()
					)
					== today
				)
			except KeyError:
				# e.g. Quarterly + "Date of Joining": not a combination core supports. Fall
				# through to the day-based gate rather than skipping the accrual entirely.
				pass

		if allocate_on_day == "First Day":
			return today == get_first_day(today)

		if allocate_on_day == "Last Day":
			return today == get_last_day(today)

		if allocate_on_day == "Date of Joining":
			return today.day == getdate(self.get_date_of_joining()).day

		return True

	def get_date_of_joining(self):
		return frappe.db.get_value("Employee", self.allocation.employee, "date_of_joining")

	def calculate_allocation(self):
		if not self.allocate_immediately and not self.is_allocation_date(self.parent.today):
			return

		if self.allocation.leave_policy_assignment and self.allocation.leave_policy:
			leave_policy = (
				self.allocation.leave_policy
				if self.allocation.leave_policy
				else frappe.db.get_value(
					"Leave Policy Assignment", self.allocation.leave_policy_assignment, ["leave_policy"]
				)
			)

			self.annual_allocation = frappe.db.get_value(
				"Leave Policy Detail",
				filters={"parent": leave_policy, "leave_type": self.leave_type.name},
				fieldname=["annual_allocation"],
			)
		else:
			self.annual_allocation = self.leave_type.max_leaves_allowed

		if self.annual_allocation:
			self.earneable_leaves = flt(flt(self.annual_allocation) / 12, 2)

			# Only the congés payés modes read self.attendance; gathering it for the shipped
			# frequencies was dead work, and it reads the France-only HR Settings field
			# `calculate_attendances`, which crashes on a site where the regional setup never ran.
			if self.leave_type.earned_leave_frequency == "Congés payés sur jours ouvrables":
				self.get_attendance()
				self.conges_payes_ouvrables()

			elif self.leave_type.earned_leave_frequency == "Congés payés sur jours ouvrés":
				self.get_attendance()
				self.conges_payes_ouvres()

			elif self.leave_type.earned_leave_frequency in self.divide_by_frequency:
				# Delegate to the shared helper so pro-rating on the joining sub-period and the
				# documented `rounding` values ("", "0.25", "0.5", "1.0") behave exactly as they
				# do outside France. The previous inline computation compared `rounding` against
				# "None" — never a stored value — so an *unrounded* leave type fell through to
				# the else branch and was silently rounded to a whole day, and "0.25" was ignored.
				period_start, period_end = get_sub_period_start_and_end(
					self.parent.today, self.leave_type.earned_leave_frequency
				)
				self.earned_leaves = get_monthly_earned_leave(
					self.get_date_of_joining(),
					self.annual_allocation,
					self.leave_type.earned_leave_frequency,
					self.leave_type.rounding,
					period_start_date=period_start,
					period_end_date=period_end,
				)

				self.allocate_earned_leaves()

	def allocate_earned_leaves(self):
		# TODO: merge with allocate_earned_leaves_based_on_formula
		#
		# `new_leaves_allocated` is never written back by the scheduler — only
		# `total_leaves_allocated` is (see create_additional_leave_ledger_entry, which mutates
		# the in-memory doc only). Deriving the target from it therefore froze the counter at
		# one sub-period's worth: from the second run on, the recomputed target equalled
		# `total_leaves_allocated` and the method returned early. Accrue *incrementally*
		# instead, mirroring hrms.hr.utils.update_previous_leave_allocation, and read what has
		# already been earned from the ledger via get_existing_leave_count() (excludes CF).
		allocation = frappe.get_doc("Leave Allocation", self.allocation.name)
		precision = allocation.precision("total_leaves_allocated")

		earned_leaves = flt(self.earned_leaves, precision)
		if earned_leaves <= 0:
			return

		# The annual allocation from the leave policy is a hard ceiling on what may be *earned*
		# over the period; only Yearly types are allowed to exceed it (upstream convention).
		annual_allocation = flt(self.annual_allocation, precision)
		if annual_allocation and self.leave_type.earned_leave_frequency != "Yearly":
			already_earned = flt(allocation.get_existing_leave_count(), precision)
			earned_leaves = min(earned_leaves, max(annual_allocation - already_earned, 0))

		# max_leaves_allowed caps the whole allocation, carry-forward included.
		max_leaves_allowed = flt(self.leave_type.max_leaves_allowed, precision)
		if max_leaves_allowed > 0:
			room = max(max_leaves_allowed - flt(allocation.total_leaves_allocated, precision), 0)
			earned_leaves = min(earned_leaves, room)

		if earned_leaves <= 0:
			return

		allocation.db_set(
			"total_leaves_allocated",
			flt(flt(allocation.total_leaves_allocated) + earned_leaves, precision),
			update_modified=False,
		)
		create_additional_leave_ledger_entry(allocation, earned_leaves, self.parent.today)

		allocation.add_comment(
			comment_type="Info",
			text=_("allocated {0} leave(s) via scheduler on {1}").format(
				frappe.bold(earned_leaves), frappe.bold(format_date(self.parent.today))
			),
		)

	def get_elapsed_months(self):
		# Months of presence in the period: bounded by the joining and relieving dates, so that an
		# employee hired (or leaving) during the period is not credited for months outside the
		# contract. The current month only counts once it is over.
		start, end = getdate(self.period_start), getdate(self.period_end)
		if end != get_last_day(end):
			end = add_days(get_first_day(end), -1)

		date_of_joining, relieving_date = frappe.db.get_value(
			"Employee", self.allocation.employee, ["date_of_joining", "relieving_date"]
		)
		if date_of_joining:
			start = max(start, getdate(date_of_joining))
		if relieving_date:
			end = min(end, getdate(relieving_date))

		return month_diff(end, start) if end >= start else 0

	def conges_payes_ouvrables(self):
		months = self.get_elapsed_months()

		self.earned_leaves = min(
			self.earneable_leaves
			* flt(max(len(self.attendance.get("dates", [])) / 24, self.attendance.get("weeks", 0) / 4)),
			months * self.earneable_leaves,
		)
		self.allocate_earned_leaves_based_on_formula()

	def conges_payes_ouvres(self):
		months = self.get_elapsed_months()

		self.earned_leaves = min(
			self.earneable_leaves
			* flt(max(len(self.attendance.get("dates", [])) / 20, self.attendance.get("weeks", 0) / 4)),
			months * self.earneable_leaves,
		)

		if (
			self.parent.today == get_last_day(self.parent.today)
			and self.earned_leaves < months * self.earneable_leaves
			and not self.attendance.get("leaves", [])
		):
			self.earned_leaves = months * self.earneable_leaves

		self.allocate_earned_leaves_based_on_formula()

	def allocate_earned_leaves_based_on_formula(self):
		allocation = frappe.get_doc("Leave Allocation", self.allocation.name)
		new_allocation = flt(allocation.new_leaves_allocated) + flt(self.earned_leaves, precision=2)

		if new_allocation > self.leave_type.max_leaves_allowed and self.leave_type.max_leaves_allowed > 0:
			new_allocation = self.leave_type.max_leaves_allowed

		if new_allocation == allocation.total_leaves_allocated:
			return

		if getdate(self.parent.today) >= getdate(allocation.to_date):
			new_allocation = math.ceil(flt(new_allocation))

		allocation_difference = (
			flt(new_allocation) - flt(allocation.total_leaves_allocated) + flt(allocation.unused_leaves)
		)

		# On-demand runs (contract "Update leaves") can happen mid-month, before the month's
		# attendance is known: they must not take back leaves already earned.
		if self.allocate_immediately and allocation_difference < 0:
			return

		allocation.db_set(
			"total_leaves_allocated",
			flt(new_allocation, 2) + flt(allocation.unused_leaves, 2),
			update_modified=False,
		)

		create_additional_leave_ledger_entry(allocation, allocation_difference, self.parent.today)

		text = _("allocated {0} leave(s) via scheduler on {1}").format(
			frappe.bold(self.earned_leaves), frappe.bold(format_date(self.parent.today))
		)

		allocation.add_comment(comment_type="Info", text=text)

	def get_attendance(self):
		self.excluded_leave_types = [
			x.name for x in frappe.get_all("Leave Type", filters={"exclude_from_leave_acquisition": 1})
		]

		attendance = frappe.get_all(
			"Attendance",
			filters={
				"docstatus": 1,
				"employee": self.allocation.employee,
				"attendance_date": (
					"between",
					[self.period_start, add_days(get_first_day(self.period_end), -1)],
				),
			},
			fields=["name", "attendance_date", "status", "leave_type"],
		)

		if frappe.db.get_single_value("HR Settings", "calculate_attendances"):
			return self.calculate_attendance(attendance)

		registered_attendance = [
			x
			for x in attendance
			if not (
				(x.status == "On Leave" and x.leave_type in self.excluded_leave_types) or x.status == "Absent"
			)
		]

		leaves = [
			x
			for x in attendance
			if (
				(x.status == "On Leave" and x.leave_type in self.excluded_leave_types) or x.status == "Absent"
			)
		]

		self.attendance = {
			"dates": registered_attendance,
			"weeks": len([x.attendance_date for x in registered_attendance]) / 7,
			"leaves": leaves,
		}

	def calculate_attendance(self, attendance):
		employee_doc = frappe.db.get_value(
			"Employee", self.allocation.employee, ["date_of_joining", "relieving_date"], as_dict=True
		)
		start_date = self.period_start
		calculation_end_date = min(self.parent.today, self.allocation.to_date)
		# Calculate attendance only until end of previous month
		end_date = (
			add_days(get_first_day(calculation_end_date), -1)
			if calculation_end_date != get_last_day(calculation_end_date)
			else calculation_end_date
		)

		if employee_doc.date_of_joining:
			start_date = max(start_date, employee_doc.date_of_joining)
		if employee_doc.relieving_date:
			end_date = min(end_date, employee_doc.relieving_date)

		# Not yet hired (or already gone) over the whole window: nothing to count, and an inverted
		# range makes the holiday list lookup throw, aborting the run for every other contract.
		if end_date < start_date:
			self.attendance = {"dates": [], "weeks": 0, "leaves": []}
			return

		attendance_dates = [
			x.attendance_date
			for x in attendance
			if not (
				(x.status == "On Leave" and x.leave_type in self.excluded_leave_types) or x.status == "Absent"
			)
		]

		EC = frappe.qb.DocType("Employment Contract")
		contracts_working_days = [
			BDAY_MAP.get(key)
			for x in frappe.get_all(
				"Employment Contract",
				filters={
					"employee": self.allocation.employee,
					"company": self.allocation.company,
					"date_of_joining": ("<=", start_date),
					IfNull(EC.relieving_date, "2999-12-31"): (">=", end_date),
				},
				fields=["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"],
			)
			for key, value in x.items()
			if value
		]
		if contracts_working_days:
			attendance_dates = [x for x in attendance_dates if x.weekday() in contracts_working_days]
		absence_dates = [
			x.attendance_date
			for x in attendance
			if (
				(x.status == "On Leave" and x.leave_type in self.excluded_leave_types) or x.status == "Absent"
			)
		]

		if self.leave_type.earned_leave_frequency == "Congés payés sur jours ouvrables":
			holidays = [
				d.holiday_date
				for d in get_holidays_for_employee(self.allocation.employee, start_date, end_date)
				if not (d.weekly_off and d.holiday_date.weekday() == 5)
			]
		else:
			holidays = [
				d.holiday_date
				for d in get_holidays_for_employee(self.allocation.employee, start_date, end_date)
			]

		attendances = []
		for date in daterange(start_date, end_date):
			current_date = getdate(date)

			if current_date in attendance_dates:
				attendances.append(current_date)
			elif (current_date in holidays) or (current_date in absence_dates):
				continue
			else:
				attendances.append(current_date)

		self.attendance = {"dates": attendances, "weeks": len(attendances) / 7, "leaves": absence_dates}


def get_bookend_dates(real_from, real_to, leave_type_doc, employee):
	"""
	Converts real leave start/end dates to bookend dates expected by
	get_regional_number_of_leave_days():

	  bookend_from = last workable day strictly BEFORE real_from
	  bookend_to   = first Mon-Fri day strictly AFTER real_to

	Saturdays are treated as workable (not skipped) for jours ouvrables because the
	holidays list for that mode does not include Saturday weekly-offs.  For jours ouvrés,
	Saturday IS in the holidays list so it gets skipped automatically.

	bookend_to always lands on a Mon-Fri day (standard return-to-work day) regardless
	of the leave-type frequency, keeping the Saturday of the leave week inside the
	bookend range so it is counted by the date_diff formula.
	"""
	extended_from = add_days(getdate(real_from), -7)
	extended_to = add_days(getdate(real_to), 1)
	holidays = get_holidays_for_leave_type(leave_type_doc, employee, extended_from, extended_to)

	bookend_from = _get_previous_bookend_day(holidays, real_from)
	bookend_to = _get_next_bookend_day(real_to)
	return bookend_from, bookend_to


def _get_previous_bookend_day(holidays, from_date):
	"""
	Walk backward from from_date-1 skipping Sundays (always) and any day present in
	the holidays list.  For jours ouvrables, Saturday is absent from holidays so it
	becomes the natural last workable day before a Monday leave start.  For jours
	ouvrés, Saturday is in holidays and is therefore skipped to land on Friday.
	"""
	day = add_days(getdate(from_date), -1)
	while day.weekday() == 6 or day in holidays:
		day = add_days(day, -1)
	return day


def _get_next_bookend_day(from_date):
	"""
	Walk forward from from_date+1 skipping Saturday (5) and Sunday (6).
	Always returns a Mon-Fri day regardless of leave type, so that the last
	Saturday of the leave week stays inside the bookend range and is counted.
	"""
	day = add_days(getdate(from_date), 1)
	while day.weekday() >= 5:
		day = add_days(day, 1)
	return day


def get_regional_number_of_leave_days(
	employee: str,
	leave_type: str,
	from_date: str,
	to_date: str,
	half_day: int | None = None,
	half_day_date: str | None = None,
	holiday_list: str | None = None,
) -> float:
	"""Returns number of leave days between 2 dates after considering half day and holidays
	(Based on the include_holiday setting in Leave Type)"""

	real_from, real_to = getdate(from_date), getdate(to_date)

	leave_type_doc = frappe.db.get_value(
		"Leave Type",
		leave_type,
		["include_holiday", "is_earned_leave", "earned_leave_frequency", "calculate_in_business_days"],
		as_dict=True,
	)

	# The bookend window is what drives the working-day count (jours ouvrables /
	# ouvrés). The real dates are kept aside: FE-14 (hrms75) the half-day decision
	# was taken on the bookend dates, so `from_date == to_date` was dead code and
	# the half day was *added* to the count instead of deducted.
	bookend_from, bookend_to = get_bookend_dates(real_from, real_to, leave_type_doc, employee)

	holidays = get_holidays_for_leave_type(leave_type_doc, employee, bookend_from, bookend_to)

	next_expected_working_day = get_next_expected_working_day(holidays, bookend_from)

	number_of_days = date_diff(bookend_to, next_expected_working_day)

	if cint(half_day) == 1:
		# A half day is only deducted when it lands on a working day for this leave
		# type. get_holidays_for_leave_type() encodes the France rule (a Saturday is
		# leave under "jours ouvrables"), so it is preferred over the generic
		# is_holiday(), which would treat a Saturday as a holiday. to_date is passed
		# one day further because that helper stops at `to_date - 1`.
		half_day_date = getdate(half_day_date) if half_day_date else None
		is_valid_half_day = (
			half_day_date
			and real_from <= half_day_date <= real_to
			and half_day_date
			not in get_holidays_for_leave_type(
				leave_type_doc, employee, half_day_date, add_days(half_day_date, 1)
			)
		)
		if is_valid_half_day:
			number_of_days -= 0.5

	if not leave_type_doc.include_holiday:
		number_of_days = max(
			flt(number_of_days) - flt(len([h for h in holidays if getdate(h) > next_expected_working_day])),
			0,
		)

	return number_of_days, True


def is_holiday(employee, date, holidays=None):
	if holidays is None:
		holidays = [d.holiday_date for d in get_holidays_for_employee(employee, date, date)]

	return getdate(date) in holidays


def get_holidays_for_leave_type(leave_type, employee, from_date, to_date):
	from hrms.utils.holiday_list import get_holiday_lists_for_employee

	ouvrables = (
		leave_type.is_earned_leave and leave_type.earned_leave_frequency == "Congés payés sur jours ouvrables"
	) or leave_type.calculate_in_business_days

	adjusted_to = add_days(to_date, -1)

	holiday_lists = get_holiday_lists_for_employee(
		employee, raise_exception=False, from_date=from_date, to_date=adjusted_to
	)

	if not holiday_lists:
		# Fall back to the default_holiday_list field on the Company record
		company = frappe.db.get_value("Employee", employee, "company")
		default_list = frappe.db.get_value("Company", company, "default_holiday_list")
		if default_list:
			holiday_lists = [(default_list,)]

	if not holiday_lists:
		return []

	list_names = [h[0] if isinstance(h, list | tuple) else h for h in holiday_lists]
	raw = frappe.get_all(
		"Holiday",
		filters={"parent": ("in", list_names), "holiday_date": ("between", [from_date, adjusted_to])},
		fields=["holiday_date", "weekly_off"],
	)

	if ouvrables:
		return [d.holiday_date for d in raw if not (d.weekly_off and d.holiday_date.weekday() == 5)]
	return [d.holiday_date for d in raw]


def get_next_expected_working_day(holidays, from_date):
	next_expected_working_day = add_days(getdate(from_date), 1)
	# If the first day is a saturday, it doesn't count as a leave
	if next_expected_working_day.weekday() == 5:
		next_expected_working_day = add_days(getdate(next_expected_working_day), 1)
	while next_expected_working_day in holidays:
		next_expected_working_day = add_days(getdate(next_expected_working_day), 1)

	return next_expected_working_day


def get_previous_expected_working_day(holidays, from_date):
	previous_expected_working_day = add_days(getdate(from_date), -1)
	# If the previous day is a sunday, it doesn't count as a leave
	if previous_expected_working_day.weekday() == 6:
		previous_expected_working_day = add_days(getdate(previous_expected_working_day), -2)
	while previous_expected_working_day in holidays:
		previous_expected_working_day = add_days(getdate(previous_expected_working_day), -1)

	return previous_expected_working_day


def daterange(start_date, end_date):
	for n in range(int((end_date - start_date).days) + 1):
		yield start_date + timedelta(n)


@erpnext.allow_regional
def validate_leave_overlap(leave_application):
	from hrms.hr.doctype.leave_application.leave_application import throw_overlap_error

	if not leave_application.name:
		# hack! if name is null, it could cause problems with !=
		leave_application.name = "New Leave Application"

	# FE-14 (hrms76 + hrms77): this override used to run its own query on the
	# bookend window (get_next_expected_working_day / get_previous_expected_working_day)
	# with strict `>` / `<` bounds and without filtering docstatus/status. That made
	# it miss every overlap sitting exactly on the last (or first) day of an existing
	# leave, and it kept blocking new requests against cancelled or rejected leaves.
	# The bounds and the status filters below are now the same as the standard
	# implementation in hrms/hr/doctype/leave_application/leave_application.py; the
	# bookend logic only belongs to the leave-day count, not to overlap detection.
	LeaveApplication = frappe.qb.DocType("Leave Application")
	overlapping_applications = (
		frappe.qb.from_(LeaveApplication)
		.select(
			LeaveApplication.name,
			LeaveApplication.leave_type,
			LeaveApplication.posting_date,
			LeaveApplication.from_date,
			LeaveApplication.to_date,
			LeaveApplication.total_leave_days,
			LeaveApplication.half_day,
			LeaveApplication.half_day_date,
		)
		.where(
			(LeaveApplication.employee == leave_application.employee)
			& (LeaveApplication.docstatus < 2)
			& (LeaveApplication.status.isin(["Open", "Approved"]))
			& (LeaveApplication.to_date >= leave_application.from_date)
			& (LeaveApplication.from_date <= leave_application.to_date)
			& (LeaveApplication.name != leave_application.name)
		)
	).run(as_dict=1)

	for d in overlapping_applications:
		if (
			cint(leave_application.half_day) == 1
			and cint(d.half_day) == 1
			and getdate(leave_application.half_day_date) == getdate(d.half_day_date)
			and (
				flt(leave_application.total_leave_days) == 0.5
				or getdate(leave_application.from_date) == getdate(d.to_date)
				or getdate(leave_application.to_date) == getdate(d.from_date)
			)
		):
			total_leaves_on_half_day = leave_application.get_total_leaves_on_half_day()
			if total_leaves_on_half_day >= 1:
				throw_overlap_error(leave_application, d)
		else:
			throw_overlap_error(leave_application, d)


@erpnext.allow_regional
def create_leave_application_ledger_entry(
	leave_application, total_leave_days, from_date, to_date, lwp, submit, raise_exception=True
):
	"""France FIFO: consume carry-forward (N-1) leaves before current-period (N) leaves."""
	from hrms.hr.doctype.leave_application.leave_application import (
		get_holiday_list_for_employee,
		get_leave_allocation_records,
	)
	from hrms.hr.doctype.leave_ledger_entry.leave_ledger_entry import create_leave_ledger_entry

	is_cf_leave_type = frappe.db.get_value("Leave Type", leave_application.leave_type, "is_carry_forward")

	if not is_cf_leave_type or lwp:
		args = dict(
			leaves=flt(total_leave_days) * -1,
			from_date=from_date,
			to_date=to_date,
			is_lwp=lwp,
			holiday_list=get_holiday_list_for_employee(
				leave_application.employee, raise_exception=raise_exception, as_on=from_date
			)
			or "",
		)
		create_leave_ledger_entry(leave_application, args, submit)
		return

	records = get_leave_allocation_records(
		leave_application.employee, from_date, leave_application.leave_type
	)
	alloc = records.get(leave_application.leave_type, frappe._dict())
	cf_available = flt(alloc.get("cf_leaves", 0))
	holiday_list = (
		get_holiday_list_for_employee(
			leave_application.employee, raise_exception=raise_exception, as_on=from_date
		)
		or ""
	)

	if cf_available <= 0:
		args = dict(
			leaves=flt(total_leave_days) * -1,
			from_date=from_date,
			to_date=to_date,
			is_lwp=lwp,
			is_carry_forward=0,
			holiday_list=holiday_list,
		)
		create_leave_ledger_entry(leave_application, args, submit)
	elif cf_available >= flt(total_leave_days):
		args = dict(
			leaves=flt(total_leave_days) * -1,
			from_date=from_date,
			to_date=to_date,
			is_lwp=lwp,
			is_carry_forward=1,
			holiday_list=holiday_list,
		)
		create_leave_ledger_entry(leave_application, args, submit)
	else:
		args_cf = dict(
			leaves=cf_available * -1,
			from_date=from_date,
			to_date=to_date,
			is_lwp=lwp,
			is_carry_forward=1,
			holiday_list=holiday_list,
		)
		create_leave_ledger_entry(leave_application, args_cf, submit)
		remaining = flt(total_leave_days) - cf_available
		args_new = dict(
			leaves=remaining * -1,
			from_date=from_date,
			to_date=to_date,
			is_lwp=lwp,
			is_carry_forward=0,
			holiday_list=holiday_list,
		)
		create_leave_ledger_entry(leave_application, args_new, submit)


@frappe.whitelist()
def get_monthly_earned_leave(
	# Annotations must mirror hrms.hr.utils.get_monthly_earned_leave: this is a whitelisted
	# regional override, and frappe enforces type checking on whitelisted callables in request
	# and test contexts — an unannotated argument raises FrappeTypeError before the body runs.
	date_of_joining: str | datetime.date,
	annual_leaves: float,
	frequency: str,
	rounding: str | float,
	period_start_date: str | datetime.date | None = None,
	period_end_date: str | datetime.date | None = None,
	pro_rated: bool = True,
):
	if frequency in ["Congés payés sur jours ouvrables", "Congés payés sur jours ouvrés"]:
		frequency = "Monthly"

	earned_leaves = 0.0
	divide_by_frequency = {"Yearly": 1, "Half-Yearly": 2, "Quarterly": 4, "Monthly": 12}
	if annual_leaves:
		earned_leaves = flt(annual_leaves) / divide_by_frequency[frequency]

		if pro_rated:
			if not (period_start_date or period_end_date):
				today_date = frappe.flags.current_date or getdate()
				period_end_date = get_last_day(today_date)
				period_start_date = get_first_day(today_date)

			earned_leaves = calculate_pro_rated_leaves(
				earned_leaves, date_of_joining, period_start_date, period_end_date, is_earned_leave=True
			)

		earned_leaves = round_earned_leaves(earned_leaves, rounding)

	return earned_leaves
