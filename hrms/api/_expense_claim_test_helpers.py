# Copyright (c) 2026, Dokos SAS and contributors
# License: GNU General Public License v3. See license.txt

"""Fixtures shared by the Expense Claim API test modules."""

import frappe
from frappe.utils import today


# The ERPNext test helper bootstrap tries to create the unnumbered "_Test Company"
# and fails on sites that only have numbered test companies.
company_name = "_Test Company 3"


def _line(amount=100, **kwargs):
	line = {"expense_date": today(), "expense_type": "Travel", "amount": amount}
	line.update(kwargs)
	return line


def _user(email, roles=("Employee",)):
	"""Create or update the User behind an employee."""
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
	else:
		# Update roles if user already exists
		user_doc = frappe.get_doc("User", email)
		user_doc.set("roles", [{"role": r} for r in roles])
		user_doc.save(ignore_permissions=True)
	return email


def _employee(email, roles=("Employee",)):
	"""An active employee of _Test Company 3, created if absent.

	Written out rather than imported from erpnext's test_employee: importing that
	module executes erpnext.tests.utils' bootstrap, which tries to build
	"_Test Company" (no numeric suffix) and fails on a site that only carries
	the numbered ones. Same reason company_name is a literal above.

	The User has to exist first -- Employee.user_id is a Link, so a dangling one
	fails validation -- and the Employee role is what grants the ``if_owner``
	permissions the endpoint relies on.
	"""
	_user(email, roles)

	existing = frappe.db.get_value("Employee", {"user_id": email})
	if existing:
		return existing

	if not frappe.db.exists("Gender", "Other"):
		frappe.get_doc({"doctype": "Gender", "gender": "Other"}).insert(ignore_permissions=True)

	doc = frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": email,
			"company": company_name,
			"status": "Active",
			"gender": "Other",
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2015-01-01",
			"user_id": email,
		}
	).insert(ignore_permissions=True)
	return doc.name
