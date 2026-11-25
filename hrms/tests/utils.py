import frappe
from frappe.utils import getdate

from erpnext.accounts.utils import get_fiscal_year
from erpnext.tests.utils import ERPNextTestSuite


def get_test_employee_name(first_name: str = "_Test Employee") -> str:
	"""Resolve a standard test employee without relying on its naming-series number."""
	employee = frappe.db.get_value(
		"Employee", {"first_name": first_name, "company": "_Test Company"}, "name"
	)
	if not employee:
		frappe.throw(f"Missing standard test Employee: {first_name}")
	return employee


class BootStrapTestData:
	def __init__(self):
		frappe.flags.country = "India"
		self.make_presets()
		self.make_master_data()

	def make_presets(self):
		self.make_designations()

	def make_master_data(self):
		self.make_company()
		self.make_exchange_rate()
		self.make_holiday_list()
		self.make_holiday_list_assignment()
		self.make_leave_types()
		self.make_leave_period()
		self.make_leave_block_lists()
		self.make_leave_allocations()
		self.make_leave_applications()
		self.make_salary_components()
		self.update_email_account_settings()
		self.update_system_settings()
		self.update_hr_settings()
		# TODO: clean up
		if frappe.db.get_value("Holiday List Assignment", {"assigned_to": "_Test Company"}, "docstatus") == 0:
			frappe.get_doc("Holiday List Assignment", {"assigned_to": "_Test Company"}).submit()
		frappe.db.commit()  # nosemgrep

	def make_designations(self):
		designations = [
			"Engineer",
			"Project Manager",
			"Researcher",
			"Accountant",
			"Manager",
			"Software Developer",
			"UX Designer",
			"Designer",
		]
		records = [{"doctype": "Designation", "designation_name": x} for x in designations]
		self.make_records(["designation_name"], records)

	def make_exchange_rate(self):
		records = [
			{
				"doctype": "Currency Exchange",
				"date": "2016-01-01",
				"exchange_rate": 60.0,
				"from_currency": "USD",
				"to_currency": "INR",
				"for_buying": 1,
				"for_selling": 0,
			},
			{
				"doctype": "Currency Exchange",
				"date": "2016-01-10",
				"exchange_rate": 65.1,
				"from_currency": "USD",
				"to_currency": "INR",
				"for_buying": 1,
				"for_selling": 0,
			},
			{
				"doctype": "Currency Exchange",
				"date": "2016-01-30",
				"exchange_rate": 62.9,
				"from_currency": "USD",
				"to_currency": "INR",
				"for_buying": 1,
				"for_selling": 1,
			},
		]
		self.make_records(["date", "from_currency", "to_currency"], records)

	def make_salary_components(self):
		records = [
			{
				"doctype": "Salary Component",
				"salary_component": "_Test Basic Salary",
				"type": "Earning",
				"is_tax_applicable": 1,
			},
			{
				"doctype": "Salary Component",
				"salary_component": "_Test Allowance",
				"type": "Earning",
				"is_tax_applicable": 1,
			},
			{
				"doctype": "Salary Component",
				"salary_component": "_Test Professional Tax",
				"type": "Deduction",
			},
			{"doctype": "Salary Component", "salary_component": "_Test TDS", "type": "Deduction"},
			{
				"doctype": "Salary Component",
				"salary_component": "Basic",
				"type": "Earning",
				"is_tax_applicable": 1,
			},
			{
				"doctype": "Salary Component",
				"salary_component": "Leave Encashment",
				"type": "Earning",
				"is_tax_applicable": 1,
			},
		]
		self.make_records(["salary_component"], records)

	def make_company(self):
		records = [
			{
				"abbr": "_TC",
				"company_name": "_Test Company",
				"country": "India",
				"default_currency": "INR",
				"doctype": "Company",
				"chart_of_accounts": "Standard",
			}
		]
		self.make_records(["company_name"], records)

	def make_holiday_list_assignment(self):
		fiscal_year = get_fiscal_year(getdate())
		records = [
			{
				"doctype": "Holiday List Assignment",
				"applicable_for": "Company",
				"assigned_to": "_Test Company",
				"holiday_list": "Salary Slip Test Holiday List",
				"from_date": fiscal_year[1],
				"to_date": fiscal_year[2],
			}
		]
		self.make_records(["assigned_to", "from_date"], records)

	def make_holiday_list(self):
		fiscal_year = get_fiscal_year(getdate())
		records = [
			{
				"doctype": "Holiday List",
				"from_date": fiscal_year[1],
				"to_date": fiscal_year[2],
				"holiday_list_name": "Salary Slip Test Holiday List",
				"weekly_off": "Sunday",
			}
		]
		self.make_records(["from_date", "to_date", "holiday_list_name"], records)

	def make_leave_types(self):
		"""Create test leave types"""
		# Create test leave types here
		records = [
			{"doctype": "Leave Type", "leave_type_name": "Casual Leave", "include_holiday": 1},
			{"doctype": "Leave Type", "leave_type_name": "_Test Leave Type", "include_holiday": 1},
			{
				"doctype": "Leave Type",
				"is_lwp": 1,
				"leave_type_name": "_Test Leave Type LWP",
				"include_holiday": 1,
			},
			{
				"doctype": "Leave Type",
				"leave_type_name": "_Test Leave Type Encashment",
				"include_holiday": 1,
				"allow_encashment": 1,
				"non_encashable_leaves": 5,
				"earning_component": "Leave Encashment",
			},
			{
				"doctype": "Leave Type",
				"leave_type_name": "_Test Leave Type Earned",
				"include_holiday": 1,
				"is_earned_leave": 1,
			},
		]
		self.make_records(["leave_type_name"], records)

	def make_leave_period(self):
		records = [
			{
				"doctype": "Leave Period",
				"company": "_Test Company",
				"from_date": "2013-01-01",
				"to_date": "2019-12-31",
				"leave_types": [
					{"leave_type": "_Test Leave Type"},
					{"leave_type": "_Test Leave Type LWP"},
					{"leave_type": "_Test Leave Type Encashment"},
					{"leave_type": "_Test Leave Type Earned"},
				],
			}
		]
		self.make_records(["from_date", "to_date", "company"], records)

	def make_leave_allocations(self):
		"""Create test leave applications"""
		# Create test leave applications here
		employee_1 = get_test_employee_name("_Test Employee")
		employee_2 = get_test_employee_name("_Test Employee 1")
		records = [
			{
				"docstatus": 1,
				"doctype": "Leave Allocation",
				"employee": employee_1,
				"from_date": "2013-01-01",
				"to_date": "2019-12-31",
				"leave_type": "_Test Leave Type",
				"new_leaves_allocated": 15,
			},
			{
				"docstatus": 1,
				"doctype": "Leave Allocation",
				"employee": employee_2,
				"from_date": "2013-01-01",
				"to_date": "2013-12-31",
				"leave_type": "_Test Leave Type",
				"new_leaves_allocated": 15,
			},
		]
		self.make_records(["employee", "from_date", "to_date"], records)

	def make_leave_applications(self):
		employee_1 = get_test_employee_name("_Test Employee")
		employee_2 = get_test_employee_name("_Test Employee 1")
		records = [
			{
				"company": "_Test Company",
				"doctype": "Leave Application",
				"employee": employee_1,
				"from_date": "2013-05-01",
				"description": "_Test Reason",
				"leave_type": "_Test Leave Type",
				"posting_date": "2013-01-02",
				"to_date": "2013-05-05",
				"leave_approver": "Administrator",
			},
			{
				"company": "_Test Company",
				"doctype": "Leave Application",
				"employee": employee_2,
				"from_date": "2013-05-01",
				"description": "_Test Reason",
				"leave_type": "_Test Leave Type",
				"posting_date": "2013-01-02",
				"to_date": "2013-05-05",
				"leave_approver": "Administrator",
			},
			{
				"company": "_Test Company",
				"doctype": "Leave Application",
				"employee": employee_1,
				"from_date": "2013-01-15",
				"description": "_Test Reason",
				"leave_type": "_Test Leave Type LWP",
				"posting_date": "2013-01-02",
				"to_date": "2013-01-15",
				"leave_approver": "Administrator",
			},
		]
		self.make_records(["employee", "from_date"], records)

	def make_leave_block_lists(self):
		records = [
			{
				"company": "_Test Company",
				"doctype": "Leave Block List",
				"leave_block_list_allowed": [
					{
						"allow_user": "test1@example.com",
						"doctype": "Leave Block List Allow",
						"parent": "_Test Leave Block List",
						"parentfield": "leave_block_list_allowed",
						"parenttype": "Leave Block List",
					}
				],
				"leave_block_list_dates": [
					{
						"block_date": "2013-01-02",
						"doctype": "Leave Block List Date",
						"parent": "_Test Leave Block List",
						"parentfield": "leave_block_list_dates",
						"parenttype": "Leave Block List",
						"reason": "First work day",
					}
				],
				"leave_block_list_name": "_Test Leave Block List",
				"year": "_Test Fiscal Year 2013",
				"applies_to_all_departments": 1,
			},
			{
				"company": "_Test Company",
				"doctype": "Leave Block List",
				"leave_type": "Casual Leave",
				"leave_block_list_allowed": [
					{
						"allow_user": "test1@example.com",
						"doctype": "Leave Block List Allow",
						"parent": "_Test Leave Block List Casual Leave 1",
						"parentfield": "leave_block_list_allowed",
						"parenttype": "Leave Block List",
					}
				],
				"leave_block_list_dates": [
					{
						"block_date": "2013-01-16",
						"doctype": "Leave Block List Date",
						"parent": "_Test Leave Block List Casual Leave 1",
						"parentfield": "leave_block_list_dates",
						"parenttype": "Leave Block List",
						"reason": "First work day",
					}
				],
				"leave_block_list_name": "_Test Leave Block List Casual Leave 1",
				"year": "_Test Fiscal Year 2013",
				"applies_to_all_departments": 1,
			},
			{
				"company": "_Test Company",
				"doctype": "Leave Block List",
				"leave_type": "Casual Leave",
				"leave_block_list_allowed": [],
				"leave_block_list_dates": [
					{
						"block_date": "2013-01-19",
						"doctype": "Leave Block List Date",
						"parent": "_Test Leave Block List Casual Leave 2",
						"parentfield": "leave_block_list_dates",
						"parenttype": "Leave Block List",
						"reason": "First work day",
					}
				],
				"leave_block_list_name": "_Test Leave Block List Casual Leave 2",
				"year": "_Test Fiscal Year 2013",
				"applies_to_all_departments": 1,
			},
		]
		self.make_records(["leave_block_list_name"], records)

	def update_email_account_settings(self):
		if not frappe.db.exists("Email Account", "Jobs"):
			frappe.get_doc(
				{
					"doctype": "Email Account",
					"email_id": "jobs@example.com",
					"append_to": "Job Applicant",
					"email_account_name": "Jobs",
				}
			).insert(ignore_if_duplicate=True)

		frappe.db.set_value("Email Account", "Jobs", "enable_outgoing", 1)
		frappe.db.set_value("Email Account", "Jobs", "default_outgoing", 1)

	def update_system_settings(self):
		system_settings = frappe.get_doc("System Settings")
		system_settings.country = "India"
		system_settings.save()

	def update_hr_settings(self):
		frappe.db.set_single_value("HR Settings", "leave_approver_mandatory_in_leave_application", 0)

	def make_records(self, key, records):
		doctype = records[0].get("doctype")

		def get_filters(record):
			filters = {}
			for x in key:
				filters[x] = record.get(x)
			return filters

		for x in records:
			filters = get_filters(x)
			if not frappe.db.exists(doctype, filters):
				doc = frappe.get_doc(x).insert()
				if doctype == "Holiday List":
					doc.get_weekly_off_dates()
					doc.save()


BootStrapTestData()


class HRMSTestSuite(ERPNextTestSuite):
	"""Class for creating HRMS test records"""

	# @dokos: frappe.flags.current_date / current_datetime are Dodock-only time-travel
	# flags read by frappe.utils.today()/nowdate(). Whole modules (e.g.
	# leave_allocation/test_earned_leave_schedule.py) set them per test and never reset
	# them, relying on this tearDown. Upstream has no such flags, so its tearDown only
	# clears the local caches: replaying it lets the flag leak into every later test of
	# the same runner shard and silently breaks every date-sensitive suite downstream.
	def tearDown(self):
		frappe.flags.current_date = None  # @dokos
		frappe.flags.current_datetime = None  # @dokos
		try:
			super().tearDown()
		finally:
			# Cached values and document defaults can refer to records rolled back by the test.
			frappe.local.cache.clear()
			frappe.local.new_doc_templates.clear()


def make_user(email: str, role: str = "HR Manager") -> str:
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"send_welcome_email": 0,
			}
		).insert()
	frappe.get_doc("User", email).add_roles(role)
	return email


def make_company_restricted_user(email: str, company: str, role: str = "HR Manager") -> str:
	make_user(email, role)
	if not frappe.db.exists("User Permission", {"user": email, "allow": "Company", "for_value": company}):
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": email,
				"allow": "Company",
				"for_value": company,
				"apply_to_all_doctypes": 1,
			}
		).insert()
	return email
