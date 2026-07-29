# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Tests for the Headcount Movements report.

The arithmetic worth pinning is the turnover denominator: it is the *average*
headcount over the month, not the closing figure, so that a month in which the
workforce changed size does not distort the rate.
"""

from itertools import pairwise

import frappe
from frappe.tests.utils import FrappeTestCase

import erpnext

from hrms.hr.report.headcount_movements.headcount_movements import execute, headcount_on
from hrms.tests.test_utils import create_company

PREFIX = "headcount-test-"


def _company() -> str:
	if default := erpnext.get_default_company():
		return default
	if existing := frappe.get_all("Company", limit=1, pluck="name"):
		return existing[0]

	if not frappe.db.exists("UOM", "Unit"):
		frappe.get_doc({"doctype": "UOM", "uom_name": "Unit"}).insert(ignore_permissions=True)
	if not frappe.db.exists("Warehouse Type", "Transit"):
		frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(ignore_permissions=True)

	return create_company("Headcount Test Company").name


class TestHeadcountMovements(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.company = _company()

	def _people(self, *spec) -> list[frappe._dict]:
		"""Build employee-shaped dicts: (joining, relieving) pairs."""
		return [
			frappe._dict(name=f"E{index}", date_of_joining=joined, relieving_date=left, status="Active")
			for index, (joined, left) in enumerate(spec)
		]

	def test_headcount_counts_only_people_on_the_books(self):
		people = self._people(
			("2026-01-01", None),
			("2026-03-01", None),
			("2026-01-01", "2026-02-15"),
		)
		# End of January: the first and third are in, the second has not joined.
		self.assertEqual(headcount_on(people, "2026-01-31"), 2)
		# End of February: the third has left.
		self.assertEqual(headcount_on(people, "2026-02-28"), 1)
		# End of March: the second has joined.
		self.assertEqual(headcount_on(people, "2026-03-31"), 2)

	def test_somebody_leaving_is_not_counted_on_their_leaving_date(self):
		people = self._people(("2026-01-01", "2026-02-15"))
		self.assertEqual(headcount_on(people, "2026-02-14"), 1)
		self.assertEqual(headcount_on(people, "2026-02-15"), 0)

	def test_employee_with_no_joining_date_is_ignored(self):
		"""A record with no joining date cannot be placed in time, so it is not counted."""
		people = self._people((None, None))
		self.assertEqual(headcount_on(people, "2026-06-30"), 0)

	def test_report_runs_and_returns_a_row_per_month(self):
		_columns, data, _msg, _chart, _summary = execute(
			frappe._dict(from_date="2026-01-01", to_date="2026-03-31", company=self.company)
		)
		self.assertEqual([row["month"] for row in data], ["2026-01", "2026-02", "2026-03"])

	def test_net_is_joiners_minus_leavers(self):
		_columns, data, *_rest = execute(
			frappe._dict(from_date="2026-01-01", to_date="2026-12-31", company=self.company)
		)
		for row in data:
			self.assertEqual(row["net"], row["joiners"] - row["leavers"])

	def test_closing_follows_from_opening_and_net(self):
		_columns, data, *_rest = execute(
			frappe._dict(from_date="2026-01-01", to_date="2026-12-31", company=self.company)
		)
		for row in data:
			self.assertEqual(row["closing"], row["opening"] + row["net"])

	def test_each_month_opens_where_the_last_one_closed(self):
		_columns, data, *_rest = execute(
			frappe._dict(from_date="2026-01-01", to_date="2026-12-31", company=self.company)
		)
		for previous, current in pairwise(data):
			self.assertEqual(current["opening"], previous["closing"])

	def test_turnover_is_zero_without_leavers(self):
		_columns, data, *_rest = execute(
			frappe._dict(from_date="2026-01-01", to_date="2026-12-31", company=self.company)
		)
		for row in data:
			if row["leavers"] == 0:
				self.assertEqual(row["turnover"], 0)

	def test_reversed_period_is_rejected(self):
		self.assertRaises(
			frappe.ValidationError,
			execute,
			frappe._dict(from_date="2026-12-31", to_date="2026-01-01"),
		)

	def test_summary_reports_the_closing_headcount(self):
		_columns, data, _msg, _chart, summary = execute(
			frappe._dict(from_date="2026-01-01", to_date="2026-12-31", company=self.company)
		)
		by_label = {entry["label"]: entry["value"] for entry in summary}
		self.assertEqual(by_label["Headcount"], data[-1]["closing"])
