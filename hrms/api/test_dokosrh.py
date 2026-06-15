# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Tests for the Dokos RH (/dokosrh) employee-visibility scoping.

Administrator and HR roles see every employee; everyone else sees their own
Employee plus the whole reports_to subtree below them (the people they manage).
The drill-down endpoints authorise the caller against that visible set.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

import erpnext

from hrms.api import get_leave_balance_map
from hrms.api.dokosrh import (
	_assert_can_view_employee,
	_sees_all_employees,
	_visible_employee_names,
	get_dashboard,
	get_employee_profile,
	get_employees,
	get_org_children,
	set_reports_to,
)

PREFIX = "dokosrh-test-"


def _make_user(email: str, roles: list[str]) -> str:
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email,
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
	return email


def _make_employee(email: str, company: str, reports_to: str | None = None) -> str:
	existing = frappe.db.get_value("Employee", {"user_id": email})
	if existing:
		return existing
	doc = frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": email,
			"company": company,
			"status": "Active",
			"gender": "Other",
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2015-01-01",
			"user_id": email,
			"reports_to": reports_to,
		}
	).insert(ignore_permissions=True)
	return doc.name


class TestDokosRHVisibility(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		company = erpnext.get_default_company() or frappe.get_all("Company", pluck="name")[0]

		# A non-HR management chain: mgr -> rep1 -> rep2, plus an unrelated leaf.
		cls.mgr_user = _make_user(f"{PREFIX}mgr@example.com", ["Employee"])
		cls.rep1_user = _make_user(f"{PREFIX}rep1@example.com", ["Employee"])
		cls.rep2_user = _make_user(f"{PREFIX}rep2@example.com", ["Employee"])
		cls.other_user = _make_user(f"{PREFIX}other@example.com", ["Employee"])
		cls.hr_user = _make_user(f"{PREFIX}hr@example.com", ["Employee", "HR User"])

		cls.mgr = _make_employee(cls.mgr_user, company)
		cls.rep1 = _make_employee(cls.rep1_user, company, reports_to=cls.mgr)
		cls.rep2 = _make_employee(cls.rep2_user, company, reports_to=cls.rep1)
		cls.other = _make_employee(cls.other_user, company)
		cls.hr = _make_employee(cls.hr_user, company)
		frappe.db.commit()  # nosemgrep

	def tearDown(self):
		frappe.set_user("Administrator")

	# -- "sees all" gate -----------------------------------------------------

	def test_administrator_sees_all(self):
		frappe.set_user("Administrator")
		self.assertTrue(_sees_all_employees())
		self.assertIsNone(_visible_employee_names())

	def test_hr_sees_all(self):
		frappe.set_user(self.hr_user)
		self.assertTrue(_sees_all_employees())
		self.assertIsNone(_visible_employee_names())

	def test_manager_does_not_see_all(self):
		frappe.set_user(self.mgr_user)
		self.assertFalse(_sees_all_employees())

	# -- subtree scoping -----------------------------------------------------

	def test_manager_sees_whole_subtree(self):
		frappe.set_user(self.mgr_user)
		visible = set(_visible_employee_names())
		self.assertEqual(visible, {self.mgr, self.rep1, self.rep2})
		self.assertNotIn(self.other, visible)

	def test_leaf_sees_only_self(self):
		frappe.set_user(self.rep2_user)
		self.assertEqual(_visible_employee_names(), [self.rep2])

	def test_get_employees_is_scoped(self):
		frappe.set_user(self.mgr_user)
		names = {e["name"] for e in get_employees()}
		self.assertEqual(names, {self.mgr, self.rep1, self.rep2})

	def test_get_employees_unscoped_for_hr(self):
		frappe.set_user(self.hr_user)
		names = {e["name"] for e in get_employees()}
		self.assertTrue({self.mgr, self.rep1, self.rep2, self.other, self.hr} <= names)

	# -- drill-down authorisation -------------------------------------------

	def test_assert_can_view_subordinate(self):
		frappe.set_user(self.mgr_user)
		_assert_can_view_employee(self.rep2)  # should not raise

	def test_assert_cannot_view_unrelated(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			_assert_can_view_employee(self.other)

	def test_get_employee_profile_shape(self):
		frappe.set_user(self.mgr_user)
		profile = get_employee_profile(self.rep1)
		self.assertEqual(profile["employee"]["name"], self.rep1)
		for key in ("leave_balances", "leaves", "expenses", "attendance_requests"):
			self.assertIn(key, profile)

	def test_get_employee_profile_blocks_unrelated(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			get_employee_profile(self.other)

	# -- org chart -----------------------------------------------------------

	def test_org_root_is_self_for_manager(self):
		frappe.set_user(self.mgr_user)
		roots = get_org_children()
		self.assertEqual([r["id"] for r in roots], [self.mgr])
		self.assertTrue(roots[0]["expandable"])

	def test_org_expand_returns_direct_reports(self):
		frappe.set_user(self.mgr_user)
		kids = get_org_children(parent=self.mgr)
		self.assertEqual([k["id"] for k in kids], [self.rep1])

	def test_org_expand_unrelated_parent_blocked(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			get_org_children(parent=self.other)

	# -- leave-balance IDOR guard -------------------------------------------

	def test_leave_balance_explicit_subordinate_allowed(self):
		frappe.set_user(self.mgr_user)
		# Should authorise (subordinate) and return a dict, not raise PermissionError.
		self.assertIsInstance(get_leave_balance_map(self.rep1), dict)

	def test_leave_balance_explicit_unrelated_blocked(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			get_leave_balance_map(self.other)

	# -- dashboard team overview --------------------------------------------

	def test_dashboard_team_for_admin(self):
		frappe.set_user("Administrator")
		team = get_dashboard()["team"]
		self.assertIsNotNone(team)
		self.assertTrue(team["is_manager_view"])
		self.assertGreaterEqual(team["headcount"], 5)
		self.assertIn("on_leave_today", team)

	def test_dashboard_team_for_manager(self):
		frappe.set_user(self.mgr_user)
		team = get_dashboard()["team"]
		self.assertIsNotNone(team)
		self.assertTrue(team["is_manager_view"])
		# Manager sees their own subtree: mgr + rep1 + rep2.
		self.assertEqual(team["headcount"], 3)

	def test_dashboard_no_team_for_leaf(self):
		frappe.set_user(self.rep2_user)
		self.assertIsNone(get_dashboard()["team"])

	# -- set_reports_to (org-chart drag-and-drop) ---------------------------

	def test_set_reports_to_by_hr(self):
		frappe.set_user(self.hr_user)
		set_reports_to(self.rep2, self.mgr)
		self.assertEqual(frappe.db.get_value("Employee", self.rep2, "reports_to"), self.mgr)

	def test_set_reports_to_clear_promotes_to_top(self):
		frappe.set_user(self.hr_user)
		set_reports_to(self.rep1, None)
		self.assertFalse(frappe.db.get_value("Employee", self.rep1, "reports_to"))

	def test_set_reports_to_blocked_for_non_hr(self):
		frappe.set_user(self.mgr_user)
		with self.assertRaises(frappe.PermissionError):
			set_reports_to(self.rep1, self.other)

	def test_set_reports_to_rejects_self(self):
		frappe.set_user(self.hr_user)
		with self.assertRaises(frappe.ValidationError):
			set_reports_to(self.mgr, self.mgr)

	def test_set_reports_to_rejects_cycle(self):
		frappe.set_user(self.hr_user)
		# rep2 is a descendant of mgr; making mgr report to it would be cyclic.
		with self.assertRaises(frappe.ValidationError):
			set_reports_to(self.mgr, self.rep2)
