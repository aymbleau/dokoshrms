# Copyright (c) 2026, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt

"""Fixtures shared by manager approval API tests."""

import frappe

from hrms.tests.test_utils import create_company


def make_user_with_roles(email: str, *roles: str) -> str:
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"send_welcome_email": 0,
			}
		).insert()
	frappe.get_doc("User", email).add_roles(*roles)
	return email


def create_employee_for_user(email: str, reports_to: str | None = None) -> str:
	"""Create an Employee linked to ``email``, optionally under ``reports_to``.

	Unlike erpnext's make_employee() this leaves ``department`` empty: this site
	stores Departments in French while the test records are English, and linking
	the first Department breaks the Employee link validation.

	Idempotent: setUpClass commits these records so they survive the per-test
	rollback, so a re-run against the same database finds them already there.
	Employee.validate_duplicate_user_id() would otherwise reject a second Active
	Employee for the same user_id.
	"""
	create_company()
	if not frappe.db.exists("Gender", "Female"):
		frappe.get_doc({"doctype": "Gender", "gender": "Female"}).insert()

	existing = frappe.db.get_value("Employee", {"user_id": email, "status": "Active"}, "name")
	if existing:
		return existing

	employee = frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": email.split("@")[0],
			"company": "_Test Company",
			"gender": "Female",
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2020-01-01",
			"status": "Active",
			"user_id": email,
			"reports_to": reports_to,
		}
	).insert()
	return employee.name
