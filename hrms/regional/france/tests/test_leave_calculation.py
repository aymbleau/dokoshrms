import frappe
from frappe.utils import flt, get_last_day, getdate, month_diff

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.hr.doctype.holiday_list_assignment.test_holiday_list_assignment import (
	create_holiday_list_assignment,
)
from hrms.hr.doctype.leave_ledger_entry.leave_ledger_entry import process_expired_allocation
from hrms.regional.france.hr.utils import allocate_earned_leaves, daterange
from hrms.regional.france.tests.utils import setup_tests_for_france
from hrms.tests.utils import HRMSTestSuite

PERIODS = [
	("2018-06-01", "2019-05-31"),
	("2019-06-01", "2020-05-31"),
	("2020-06-01", "2021-05-31"),
	("2021-06-01", "2022-05-31"),
	("2022-06-01", "2023-05-31"),
	("2023-06-01", "2024-05-31"),
	("2024-06-01", "2025-05-31"),
	("2025-06-01", "2026-05-31"),
	("2026-06-01", "2027-05-31"),
]


class TestFranceLeavesCalculation(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		setup_tests_for_france()
		self.employee = make_employee("testfranceleavesemp@example.com", company="_Test Company")

		frappe.db.delete("Leave Ledger Entry")
		frappe.db.delete("Leave Allocation")
		frappe.db.delete("Leave Application")

	def tearDown(self):
		frappe.db.delete("Holiday List Assignment")
		frappe.flags.country = None
		frappe.flags.current_date = None
		super().tearDown()

	def add_holiday_list(self, holiday_list_type):
		for year in [2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027]:
			holiday_list = f"_Test France Holiday List {year} - {holiday_list_type}"
			create_holiday_list_assignment("Employee", self.employee, holiday_list)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_conges_payes_sur_jours_ouvrables(self):
		self.add_holiday_list("Jours ouvrables")

		contract = frappe.get_doc(
			{
				"doctype": "Employment Contract",
				"employee": self.employee,
				"company": "_Test Company",
				"date_of_joining": frappe.db.get_value("Employee", self.employee, "date_of_joining"),
				"contract_type": "Temps plein",
				"designation": "Engineer",
				"monday": 7,
				"tuesday": 7,
				"wednesday": 7,
				"thursday": 7,
				"friday": 7,
			}
		)
		contract.append("leave_types", {"leave_type": "Congés Payés sur jours ouvrables"})
		contract.insert(ignore_if_duplicate=True)

		self.calculate_leaves("Congés Payés sur jours ouvrables", 2.5, 30)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_conges_payes_sur_jours_ouvres(self):
		self.add_holiday_list("Jours ouvrés")

		contract = frappe.get_doc(
			{
				"doctype": "Employment Contract",
				"employee": self.employee,
				"company": "_Test Company",
				"date_of_joining": frappe.db.get_value("Employee", self.employee, "date_of_joining"),
				"contract_type": "Temps plein",
				"designation": "Engineer",
				"monday": 7,
				"tuesday": 7,
				"wednesday": 7,
				"thursday": 7,
				"friday": 7,
			}
		)
		contract.append("leave_types", {"leave_type": "Congés Payés sur jours ouvrés"})
		contract.insert(ignore_if_duplicate=True)

		self.calculate_leaves("Congés Payés sur jours ouvrés", 2.08, 25)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_conges_payes_sur_jours_ouvrables_temps_partiel(self):
		self.add_holiday_list("Jours ouvrables")

		contract = frappe.get_doc(
			{
				"doctype": "Employment Contract",
				"employee": self.employee,
				"company": "_Test Company",
				"date_of_joining": frappe.db.get_value("Employee", self.employee, "date_of_joining"),
				"contract_type": "Temps plein",
				"designation": "Engineer",
				"monday": 7,
				"tuesday": 7,
				"wednesday": 0,
				"thursday": 0,
				"friday": 0,
			}
		)
		contract.append("leave_types", {"leave_type": "Congés Payés sur jours ouvrables"})
		contract.insert(ignore_if_duplicate=True)

		self.calculate_leaves("Congés Payés sur jours ouvrables", 2.5, 30)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_conges_payes_sur_jours_ouvres_temps_partiel(self):
		self.add_holiday_list("Jours ouvrés")

		contract = frappe.get_doc(
			{
				"doctype": "Employment Contract",
				"employee": self.employee,
				"company": "_Test Company",
				"date_of_joining": frappe.db.get_value("Employee", self.employee, "date_of_joining"),
				"contract_type": "Temps plein",
				"designation": "Engineer",
				"monday": 7,
				"tuesday": 7,
				"wednesday": 0,
				"thursday": 0,
				"friday": 0,
			}
		).insert(ignore_if_duplicate=True)

		contract.append("leave_types", {"leave_type": "Congés Payés sur jours ouvrés"})

		self.calculate_leaves("Congés Payés sur jours ouvrés", 2.08, 25)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def calculate_leaves(self, leave_type, monthly, yearly, periods=None):
		for period in periods or PERIODS:
			for date in daterange(getdate(period[0]), getdate(period[1])):
				frappe.flags.current_date = date
				allocate_earned_leaves(date)
				leave_allocations = get_leave_allocations_for_employee(date, self.employee, leave_type)
				if not leave_allocations:
					continue
				leave_allocation = frappe.get_doc("Leave Allocation", leave_allocations[0])
				if date == get_last_day(date):
					if date == getdate(period[1]):
						self.assertEqual(
							flt(leave_allocation.total_leaves_allocated - leave_allocation.unused_leaves, 2),
							yearly,
						)
					else:
						self.assertEqual(
							flt(leave_allocation.total_leaves_allocated - leave_allocation.unused_leaves, 2),
							flt(monthly * month_diff(date, getdate(period[0])), 2),
						)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_leave_application_jours_ouvrables(self):
		emp = make_employee("testfranceleavesappro@example.com", company="_Test Company")
		approver = frappe.db.get_value("Employee", emp, "user_id")
		frappe.db.set_value("Employee", self.employee, "leave_approver", approver)

		contract = frappe.get_doc(
			{
				"doctype": "Employment Contract",
				"employee": self.employee,
				"company": "_Test Company",
				"date_of_joining": frappe.db.get_value("Employee", self.employee, "date_of_joining"),
				"contract_type": "Temps plein",
				"designation": "Engineer",
				"monday": 7,
				"tuesday": 7,
				"wednesday": 0,
				"thursday": 0,
				"friday": 0,
			}
		)
		contract.append("leave_types", {"leave_type": "Congés Payés sur jours ouvrables"})
		contract.insert(ignore_if_duplicate=True)

		self.add_holiday_list("Jours ouvrables")
		self.calculate_leaves("Congés Payés sur jours ouvrables", 2.5, 30, PERIODS[1:2])

		leaves = [
			("2019-08-05", "2019-08-09"),
			("2019-10-31", "2019-11-01"),
			("2020-01-02", "2020-01-03"),
			("2020-04-06", "2020-04-10"),
		]

		total_leaves = {0: 6, 1: 2, 2: 3, 3: 6}
		for index, leave in enumerate(leaves):
			doc = frappe.get_doc(
				{
					"doctype": "Leave Application",
					"employee": self.employee,
					"leave_type": "Congés Payés sur jours ouvrables",
					"from_date": leave[0],
					"to_date": leave[1],
					"leave_approver": frappe.db.get_value("Employee", approver, "user_id"),
					"status": "Approved",
				}
			).insert()
			self.assertEqual(total_leaves.get(index), doc.total_leave_days)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_leave_application_jours_ouvres(self):
		emp = make_employee("testfranceleavesappro@example.com", company="_Test Company")
		approver = frappe.db.get_value("Employee", emp, "user_id")
		frappe.db.set_value("Employee", self.employee, "leave_approver", approver)

		contract = frappe.get_doc(
			{
				"doctype": "Employment Contract",
				"employee": self.employee,
				"company": "_Test Company",
				"date_of_joining": frappe.db.get_value("Employee", self.employee, "date_of_joining"),
				"contract_type": "Temps plein",
				"designation": "Engineer",
				"monday": 7,
				"tuesday": 7,
				"wednesday": 0,
				"thursday": 0,
				"friday": 0,
			}
		)
		contract.append("leave_types", {"leave_type": "Congés Payés sur jours ouvrés"})
		contract.insert(ignore_if_duplicate=True)

		self.add_holiday_list("Jours ouvrés")
		self.calculate_leaves("Congés Payés sur jours ouvrés", 2.08, 25, PERIODS[1:2])

		leaves = [
			("2019-08-05", "2019-08-09"),
			("2019-10-31", "2019-11-01"),
			("2020-01-02", "2020-01-03"),
			("2020-04-06", "2020-04-10"),
		]

		total_leaves = {0: 5, 1: 1, 2: 2, 3: 5}
		for index, leave in enumerate(leaves):
			doc = frappe.get_doc(
				{
					"doctype": "Leave Application",
					"employee": self.employee,
					"leave_type": "Congés Payés sur jours ouvrés",
					"from_date": leave[0],
					"to_date": leave[1],
					"leave_approver": frappe.db.get_value("Employee", approver, "user_id"),
				}
			).insert()
			self.assertEqual(total_leaves.get(index), doc.total_leave_days)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_carry_forward(self):
		emp = make_employee("testfranceleavesappro@example.com", company="_Test Company")
		approver = frappe.db.get_value("Employee", emp, "user_id")
		frappe.db.set_value("Employee", self.employee, "leave_approver", approver)
		leave_type = "Congés Payés sur jours ouvrables"

		self.add_holiday_list("Jours ouvrables")

		contract = frappe.get_doc(
			{
				"doctype": "Employment Contract",
				"employee": self.employee,
				"company": "_Test Company",
				"date_of_joining": frappe.db.get_value("Employee", self.employee, "date_of_joining"),
				"contract_type": "Temps plein",
				"designation": "Engineer",
				"monday": 7,
				"tuesday": 7,
				"wednesday": 0,
				"thursday": 0,
				"friday": 0,
			}
		)
		contract.append("leave_types", {"leave_type": leave_type})
		contract.insert(ignore_if_duplicate=True)

		leaves = {
			2018: [
				("2018-06-11", "2018-06-15"),
				("2018-08-06", "2018-08-17"),
				("2019-01-02", "2019-01-04"),
			],
			2019: [
				("2019-08-05", "2019-08-09"),
				("2019-10-31", "2019-11-01"),
				("2020-01-02", "2020-01-03"),
				("2020-04-06", "2020-04-10"),
			],
			2020: [],
		}

		unused_leaves = {
			2018: 0,
			2019: 9,
			2020: 22,
		}

		for period in PERIODS[0:3]:
			current_year = getdate(period[0]).year
			for leave in leaves[current_year]:
				doc = frappe.get_doc(
					{
						"doctype": "Leave Application",
						"employee": self.employee,
						"leave_type": leave_type,
						"from_date": leave[0],
						"to_date": leave[1],
						"leave_approver": frappe.db.get_value("Employee", approver, "user_id"),
					}
				).insert()
				doc.status = "Approved"
				doc.submit()

			self.calculate_leaves(leave_type, 2.5, 30, [period])

			for date in daterange(getdate(period[0]), getdate(period[1])):
				allocate_earned_leaves(date)
				leave_allocations = get_leave_allocations_for_employee(date, self.employee, leave_type)
				if not leave_allocations:
					continue
				leave_allocation = frappe.get_doc("Leave Allocation", leave_allocations[0])

				process_expired_allocation()

			self.assertEqual(leave_allocation.unused_leaves, unused_leaves[current_year])

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_calculate_non_earned_leaves_in_business_days(self):
		self.add_holiday_list("Jours ouvrables")
		leave_type = "Mariage - Non cadres"

		contract = frappe.get_doc(
			{
				"doctype": "Employment Contract",
				"employee": self.employee,
				"company": "_Test Company",
				"date_of_joining": frappe.db.get_value("Employee", self.employee, "date_of_joining"),
				"contract_type": "Temps plein",
				"designation": "Accountant",
				"monday": 7,
				"tuesday": 7,
				"wednesday": 7,
				"thursday": 7,
				"friday": 7,
			}
		)
		contract.append("leave_types", {"leave_type": leave_type})
		contract.insert(ignore_if_duplicate=True)

		frappe.flags.current_date = "2026-04-01"
		try:
			contract.run_method("update_leaves")
		finally:
			frappe.flags.current_date = None

		leave_application = frappe.new_doc("Leave Application")
		leave_application.employee = self.employee
		leave_application.leave_type = leave_type
		# Mon 20/04 → Thu 23/04/2026: bookend_from=Sat 18/04, bookend_to=Fri 24/04 → 4 ouvrables
		leave_application.from_date = "2026-04-20"
		leave_application.to_date = "2026-04-23"
		leave_application.insert()
		self.assertEqual(leave_application.total_leave_days, 4)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": True, "calculate_attendances": True}
	)
	def test_calculate_non_earned_leaves_in_working_days(self):
		self.add_holiday_list("Jours ouvrés")
		leave_type = "Mariage - Cadres"

		contract = frappe.get_doc(
			{
				"doctype": "Employment Contract",
				"employee": self.employee,
				"company": "_Test Company",
				"date_of_joining": frappe.db.get_value("Employee", self.employee, "date_of_joining"),
				"contract_type": "Temps plein",
				"designation": "Accountant",
				"monday": 7,
				"tuesday": 7,
				"wednesday": 7,
				"thursday": 7,
				"friday": 7,
			}
		)
		contract.append("leave_types", {"leave_type": leave_type})
		contract.insert(ignore_if_duplicate=True)

		frappe.flags.current_date = "2026-01-01"
		try:
			contract.run_method("update_leaves")
		finally:
			frappe.flags.current_date = None

		leave_application = frappe.new_doc("Leave Application")
		leave_application.employee = self.employee
		leave_application.leave_type = leave_type
		leave_application.from_date = "2026-01-06"  # Tue — real first day of leave
		leave_application.to_date = "2026-01-08"  # Thu — real last day of leave
		leave_application.insert()
		self.assertEqual(leave_application.total_leave_days, 3)


def get_leave_allocations_for_employee(date, employee, leave_type):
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
