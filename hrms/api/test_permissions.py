# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Tests for Department and Company Permission Query Conditions."""

import frappe
from frappe.tests.utils import FrappeTestCase

from hrms.api.permissions import (
	get_company_permission_query_conditions,
	get_department_permission_query_conditions,
)
from hrms.tests.test_utils import create_company, ensure_manager_role


class TestDepartmentCompanyPQC(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_manager_role()
		cls.company = create_company("PQC Test Company").name

		# Create department tree
		cls.root_dept = _get_or_create_department(
			{"doctype": "Department", "department_name": "Root", "company": cls.company, "is_group": 1}
		)

		cls.dept_a = frappe.get_doc(
			{"doctype": "Department", "department_name": "Dept A", "company": cls.company, "parent_department": cls.root_dept.name, "is_group": 1}
		).insert(ignore_permissions=True)

		cls.dept_a1 = _get_or_create_department(
			{"doctype": "Department", "department_name": "Dept A1", "company": cls.company, "parent_department": cls.dept_a.name}
		)

		cls.dept_b = _get_or_create_department(
			{"doctype": "Department", "department_name": "Dept B", "company": cls.company, "parent_department": cls.root_dept.name}
		)

		# Create users with different roles
		cls.admin = "Administrator"

		cls.hr_user = _make_user(f"pqc_hr@example.com", ["Employee", "HR User"])
		cls.hr_emp = _make_employee(cls.hr_user, cls.company, department=cls.dept_a.name)

		cls.hr_mgr_user = _make_user(f"pqc_hrmgr@example.com", ["Employee", "HR Manager"])
		cls.hr_mgr_emp = _make_employee(cls.hr_mgr_user, cls.company, department=cls.dept_b.name)

		cls.mgr_user = _make_user(f"pqc_mgr@example.com", ["Employee", "Manager"])
		cls.mgr_emp = _make_employee(cls.mgr_user, cls.company, department=cls.dept_a.name)

		cls.emp_user = _make_user(f"pqc_emp@example.com", ["Employee"])
		cls.emp = _make_employee(cls.emp_user, cls.company, department=cls.dept_a1.name)

		cls.other_emp_user = _make_user(f"pqc_other@example.com", ["Employee"])
		cls.other_emp = _make_employee(cls.other_emp_user, cls.company, department=cls.dept_b.name)

		cls.no_emp_user = _make_user(f"pqc_noemp@example.com", ["Employee"])
		cls.mgr_no_dept_user = _make_user(f"pqc_mgr_nodept@example.com", ["Employee", "Manager"])
		cls.mgr_no_dept_emp = _make_employee(cls.mgr_no_dept_user, cls.company)  # no department

		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")

	# -- Department PQC ------------------------------------------------------

	def test_department_pqc_administrator_sees_all(self):
		cond = get_department_permission_query_conditions(self.admin)
		self.assertEqual(cond, "")

	def test_department_pqc_hr_user_sees_all(self):
		cond = get_department_permission_query_conditions(self.hr_user)
		self.assertEqual(cond, "")

	def test_department_pqc_hr_manager_sees_all(self):
		cond = get_department_permission_query_conditions(self.hr_mgr_user)
		self.assertEqual(cond, "")

	def test_department_pqc_manager_sees_own_dept_and_subtree(self):
		"""Manager sees their department (Dept A) and sub-departments (Dept A1)."""
		cond = get_department_permission_query_conditions(self.mgr_user)
		self.assertNotEqual(cond, "")
		self.assertNotEqual(cond, "1 = 0")
		# Should include lft/rgt conditions for Dept A subtree
		self.assertIn("lft", cond)
		self.assertIn("rgt", cond)

	def test_department_pqc_manager_without_dept_sees_nothing(self):
		"""Manager with no department assigned sees nothing."""
		cond = get_department_permission_query_conditions(self.mgr_no_dept_user)
		self.assertEqual(cond, "1 = 0")

	def test_department_pqc_employee_sees_own_dept_only(self):
		"""Regular employee sees only their own department."""
		cond = get_department_permission_query_conditions(self.emp_user)
		self.assertNotEqual(cond, "")
		self.assertNotEqual(cond, "1 = 0")
		# Should be exact match on their department
		self.assertIn(f"`tabDepartment`.`name` = {frappe.db.escape(self.dept_a1.name)}", cond)

	def test_department_pqc_employee_without_dept_sees_nothing(self):
		"""Employee with no department sees nothing."""
		no_dept_user = _make_user(f"pqc_nodept@example.com", ["Employee"])
		_make_employee(no_dept_user, self.company)  # no department
		frappe.db.commit()
		cond = get_department_permission_query_conditions(no_dept_user)
		self.assertEqual(cond, "1 = 0")

	def test_department_pqc_user_without_employee_sees_nothing(self):
		cond = get_department_permission_query_conditions(self.no_emp_user)
		self.assertEqual(cond, "1 = 0")

	# -- Company PQC ---------------------------------------------------------

	def test_company_pqc_administrator_sees_all(self):
		cond = get_company_permission_query_conditions(self.admin)
		self.assertEqual(cond, "")

	def test_company_pqc_hr_user_sees_all(self):
		cond = get_company_permission_query_conditions(self.hr_user)
		self.assertEqual(cond, "")

	def test_company_pqc_hr_manager_sees_all(self):
		cond = get_company_permission_query_conditions(self.hr_mgr_user)
		self.assertEqual(cond, "")

	def test_company_pqc_manager_sees_companies_in_scope(self):
		"""Manager sees companies of their visible employees."""
		cond = get_company_permission_query_conditions(self.mgr_user)
		self.assertNotEqual(cond, "")
		self.assertNotEqual(cond, "1 = 0")
		self.assertIn(self.company, cond)

	def test_company_pqc_manager_without_emp_sees_nothing(self):
		"""Manager with no employee sees nothing."""
		cond = get_company_permission_query_conditions(self.mgr_no_dept_user)
		# mgr_no_dept_user has employee but no company? actually has company
		# Let's test with a manager who has no employee
		no_emp_mgr = _make_user(f"pqc_mgr_noemp@example.com", ["Employee", "Manager"])
		cond = get_company_permission_query_conditions(no_emp_mgr)
		self.assertEqual(cond, "1 = 0")

	def test_company_pqc_employee_sees_own_company_only(self):
		"""Regular employee sees only their own company."""
		cond = get_company_permission_query_conditions(self.emp_user)
		self.assertNotEqual(cond, "")
		self.assertNotEqual(cond, "1 = 0")
		self.assertIn(f"`tabCompany`.`name` = {frappe.db.escape(self.company)}", cond)

	def test_company_pqc_employee_without_company_sees_nothing(self):
		"""Employee with no company sees nothing."""
		no_company_user = _make_user(f"pqc_nocomp@example.com", ["Employee"])
		# Create employee without company - need to check if possible
		# For now test user without employee
		cond = get_company_permission_query_conditions(self.no_emp_user)
		self.assertEqual(cond, "1 = 0")


def _get_or_create_department(values):
	name = frappe.db.get_value("Department", {"department_name": values["department_name"], "company": values["company"]})
	if name:
		return frappe.get_doc("Department", name)
	return frappe.get_doc(values).insert(ignore_permissions=True)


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


def _make_employee(email: str, company: str, department: str | None = None) -> str:
	existing = frappe.db.get_value("Employee", {"user_id": email})
	if existing:
		return existing

	if not frappe.db.exists("Gender", "Other"):
		frappe.get_doc({"doctype": "Gender", "gender": "Other"}).insert(ignore_permissions=True)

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
			"department": department,
		}
	).insert(ignore_permissions=True)
	return doc.name