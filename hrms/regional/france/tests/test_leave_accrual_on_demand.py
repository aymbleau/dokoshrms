# Copyright (c) 2026, Dokos SAS and Contributors
# License: See license.txt
"""On-demand congés payés accrual: the "Update leaves" button of an Employment Contract.

The button runs the France allocator immediately, on any day. Mid-month, without recorded
attendance, the jours ouvrés formula yields 0 (the "no absence" fallback only applies at month
end) and the difference with what was already earned was written as a negative ledger entry.
"""

import frappe
from frappe.utils import flt

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.hr.doctype.leave_type.test_leave_type import create_leave_type
from hrms.regional.france.tests.utils import setup_tests_for_france
from hrms.tests.utils import HRMSTestSuite


class TestFranceCongesPayesOnDemand(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		setup_tests_for_france()
		self.leave_type = create_leave_type(
			leave_type_name="_Test FR CP ouvrés on demand",
			is_earned_leave=True,
			earned_leave_frequency="Congés payés sur jours ouvrés",
			max_leaves_allowed=25,
		).name

		self.employee = make_employee("testfrcpondemand@example.com", company="_Test Company")
		frappe.db.set_value("Employee", self.employee, "date_of_joining", "2020-01-01")
		for doctype in ("Leave Ledger Entry", "Leave Allocation", "Employment Contract"):
			frappe.db.delete(doctype, {"employee": self.employee})

		self.contract = frappe.get_doc(
			{
				"doctype": "Employment Contract",
				"employee": self.employee,
				"company": "_Test Company",
				"date_of_joining": "2020-01-01",
				"contract_type": "Temps plein",
				"designation": "Engineer",
				**{day: 7 for day in ("monday", "tuesday", "wednesday", "thursday", "friday")},
				"leave_types": [{"leave_type": self.leave_type}],
			}
		).insert()

	def tearDown(self):
		frappe.flags.country = None
		frappe.flags.current_date = None
		super().tearDown()

	def update_leaves(self, date):
		frappe.flags.current_date = date
		self.contract.update_leaves()
		return flt(
			frappe.db.get_value(
				"Leave Allocation",
				{"employee": self.employee, "leave_type": self.leave_type, "docstatus": 1},
				"total_leaves_allocated",
			)
		)

	def ledger(self):
		return frappe.get_all(
			"Leave Ledger Entry",
			filters={"employee": self.employee, "leave_type": self.leave_type, "docstatus": 1},
			pluck="leaves",
		)

	@HRMSTestSuite.change_settings(
		"HR Settings", {"allocate_leaves_from_contracts": 1, "calculate_attendances": 0}
	)
	def test_update_leaves_mid_month_keeps_earned_leaves(self):
		self.assertEqual(self.update_leaves("2026-06-30"), 12.48)

		self.assertEqual(self.update_leaves("2026-07-15"), 12.48, "mid-month run took back earned leaves")
		self.assertFalse([leaves for leaves in self.ledger() if leaves < 0], "negative accrual entry")

		self.assertEqual(self.update_leaves("2026-07-31"), 14.56)
		self.assertEqual(flt(sum(self.ledger()), 2), 14.56)
