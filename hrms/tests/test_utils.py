import json

import frappe
from frappe.utils import add_months, get_first_day, get_last_day, getdate, now_datetime

from erpnext.setup.doctype.department.department import get_abbreviated_name
from erpnext.setup.doctype.designation.test_designation import create_designation
from erpnext.setup.utils import enable_all_roles_and_domains


def before_tests():
	frappe.clear_cache()
	# complete setup if missing
	from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

	year = now_datetime().year
	if not frappe.get_list("Company"):
		setup_complete(
			{
				"currency": "INR",
				"full_name": "Test User",
				"company_name": "_Test Company",
				"timezone": "Asia/Kolkata",
				"company_abbr": "_TC",
				"industry": "Manufacturing",
				"country": "India",
				"fy_start_date": f"{year}-01-01",
				"fy_end_date": f"{year}-12-31",
				"language": "english",
				"company_tagline": "Testing",
				"email": "test@erpnext.com",
				"password": "test",
				"chart_of_accounts": "Standard",
			}
		)

	prepare_test_fiscal_years()
	enable_all_roles_and_domains()
	set_defaults()
	frappe.db.commit()  # nosemgrep



def prepare_test_fiscal_years():
	"""Create ERPNext fiscal-year fixtures for the test company before fixture loading.

	ERPNext's global fixtures overlap real global years on an existing site. Scoped
	test years can coexist with those records without changing their companies.
	"""
	if not frappe.db.exists("Company", "_Test Company"):
		create_company(abbr="_TC")

	fixture_path = frappe.get_app_path("erpnext", "accounts", "doctype", "fiscal_year", "test_records.json")
	with open(fixture_path, encoding="utf-8") as fixture_file:
		records = json.load(fixture_file)

	year = now_datetime().year
	records.append({
		"year": f"_Test Fiscal Year {year}",
		"year_start_date": f"{year}-01-01",
		"year_end_date": f"{year}-12-31",
	})
	for record in records:
		if frappe.db.exists("Fiscal Year", record["year"]):
			continue
		frappe.get_doc({
			"doctype": "Fiscal Year",
			"year": record["year"],
			"year_start_date": record["year_start_date"],
			"year_end_date": record["year_end_date"],
			"companies": [{"company": "_Test Company"}],
		}).insert(ignore_permissions=True)


def set_defaults():
	from hrms.hr.doctype.holiday_list_assignment.test_holiday_list_assignment import (
		create_holiday_list_assignment,
	)
	from hrms.payroll.doctype.salary_slip.test_salary_slip import make_holiday_list

	make_holiday_list("Salary Slip Test Holiday List")
	frappe.db.set_value("Company", "_Test Company", "default_holiday_list", "Salary Slip Test Holiday List")
	create_holiday_list_assignment("Company", "_Test Company", "Salary Slip Test Holiday List")

	frappe.db.set_single_value(
		"Stock Settings", "enable_serial_and_batch_no_for_item", 1
	)  # @dokos: Temporary


def get_first_sunday(holiday_list="Salary Slip Test Holiday List", for_date=None, find_after_for_date=False):
	date = for_date or getdate()
	month_start_date = get_first_day(date)

	if find_after_for_date:
		# explictly find first sunday after for_date
		# useful when DOJ is after the month start
		month_start_date = date

	month_end_date = get_last_day(date)
	first_sunday = frappe.get_value(
		"Holiday",
		{"parent": holiday_list, "holiday_date": ("between", (month_start_date, month_end_date))},
		"holiday_date",
		order_by="holiday_date asc",
	)

	return first_sunday


def get_first_day_for_prev_month():
	prev_month = add_months(getdate(), -1)
	prev_month_first = prev_month.replace(day=1)
	return prev_month_first


def get_non_holiday_date(employee: str, for_date=None):
	"""Return the most recent date on or before `for_date` that is a working day for
	the employee. Tests that mark attendance/leave for "today" use this so they do not
	fail when the suite happens to run on a weekend or holiday."""
	from frappe.utils import add_days

	from erpnext.setup.doctype.employee.employee import is_holiday

	date = getdate(for_date)
	while is_holiday(employee=employee, date=date):
		date = add_days(date, -1)
	return date


def add_date_to_holiday_list(date: str, holiday_list: str, is_half_day: bool = 0) -> None:
	if frappe.db.exists("Holiday", {"parent": holiday_list, "holiday_date": date}):
		frappe.db.set_value(
			"Holiday", {"parent": holiday_list, "holiday_date": date}, "is_half_day", is_half_day
		)
		return

	holiday_list_doc = frappe.get_doc("Holiday List", holiday_list)
	holiday_list_doc.append(
		"holidays",
		{"holiday_date": date, "description": "test", "is_half_day": is_half_day},
	)
	holiday_list_doc.save()


def create_company(
	name: str = "_Test Company",
	is_group: 0 | 1 = 0,
	parent_company: str | None = None,
	abbr: str | None = None,
):
	if frappe.db.exists("Company", name):
		return frappe.get_doc("Company", name)

	return frappe.get_doc(
		{
			"doctype": "Company",
			"company_name": name,
			"abbr": abbr,
			"default_currency": "INR",
			"country": "India",
			"is_group": is_group,
			"parent_company": parent_company,
		}
	).insert()


def create_department(name: str, company: str = "_Test Company") -> str:
	docname = get_abbreviated_name(name, company)

	if frappe.db.exists("Department", docname):
		return docname

	department = frappe.new_doc("Department")
	department.update({"doctype": "Department", "department_name": name, "company": "_Test Company"})
	department.insert()
	return department.name


def create_employee_grade(grade: str, default_structure: str | None = None, default_base: float = 50000):
	if frappe.db.exists("Employee Grade", grade):
		return frappe.get_doc("Employee Grade", grade)
	return frappe.get_doc(
		{
			"doctype": "Employee Grade",
			"__newname": grade,
			"default_salary_structure": default_structure,
			"default_base_pay": default_base,
		}
	).insert()


def create_job_applicant(**args):
	args = frappe._dict(args)
	filters = {
		"applicant_name": args.applicant_name or "_Test Applicant",
		"email_id": args.email_id or "test_applicant@example.com",
	}

	if frappe.db.exists("Job Applicant", filters):
		return frappe.get_doc("Job Applicant", filters)

	job_applicant = frappe.get_doc(
		{
			"doctype": "Job Applicant",
			"status": args.status or "Open",
			"designation": create_designation().name,
		}
	)
	job_applicant.update(filters)
	job_applicant.save()
	return job_applicant


def get_email_by_subject(subject: str) -> str | None:
	return frappe.db.exists("Email Queue", {"message": ("like", f"%{subject}%")})


def ensure_manager_role():
	"""Ensure the Manager role exists for tests that need it."""
	if not frappe.db.exists("Role", "Manager"):
		frappe.get_doc({"doctype": "Role", "role_name": "Manager"}).insert(ignore_permissions=True)


def ensure_expense_claim_setup(company: str, expense_type: str = "Travel") -> None:
	"""Give ``expense_type`` a default account for ``company`` and the company a
	default expense claim payable account, so claims can be saved and submitted."""
	expense_account = frappe.db.get_value(
		"Account", {"account_name": "Travel Expenses", "company": company, "is_group": 0}
	)
	if not expense_account:
		parent_account = frappe.db.get_value(
			"Account", {"account_name": "Indirect Expenses", "company": company, "is_group": 1}
		) or frappe.db.get_value(
			"Account", {"root_type": "Expense", "company": company, "is_group": 1}, order_by="lft"
		)
		expense_account = (
			frappe.get_doc(
				{
					"doctype": "Account",
					"account_name": "Travel Expenses",
					"company": company,
					"parent_account": parent_account,
					"account_type": "Expense Account",
					"root_type": "Expense",
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	if frappe.db.exists("Expense Claim Type", expense_type):
		claim_type = frappe.get_doc("Expense Claim Type", expense_type)
	else:
		claim_type = frappe.get_doc({"doctype": "Expense Claim Type", "expense_type": expense_type})

	row = next((d for d in claim_type.accounts if d.company == company), None)
	if not row:
		claim_type.append("accounts", {"company": company, "default_account": expense_account})
	elif not row.default_account:
		row.default_account = expense_account
	claim_type.save(ignore_permissions=True)

	if not frappe.db.get_value("Company", company, "default_expense_claim_payable_account"):
		frappe.db.set_value(
			"Company",
			company,
			"default_expense_claim_payable_account",
			frappe.db.get_value("Company", company, "default_payable_account"),
		)
