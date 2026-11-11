import frappe
from frappe.utils import add_days, getdate

from erpnext.setup.doctype.employee.test_employee import make_employee

from hrms.api.roster import (
	FILTER_DOCTYPES,
	get_permitted_filter_doctypes,
	get_shifts,
	insert_shift,
	update_shift_status_for_date,
)
from hrms.tests.utils import HRMSTestSuite


class TestRoster(HRMSTestSuite):
	def test_get_shifts_returns_shift_type_details(self):
		date = getdate()
		employee_name = f"_Test Roster Employee {frappe.generate_hash(length=8)}"
		employee = create_employee(employee_name)
		shift_type = create_shift_type(
			f"_Test Roster Shift {frappe.generate_hash(length=8)}",
			start_time="10:00:00",
			end_time="18:00:00",
			color="Violet",
		)
		shift_assignment = create_shift_assignment(shift_type.name, employee.name, date)

		shifts = get_shifts(add_days(date, -1), add_days(date, 1), {"employee_name": employee_name}, {})

		self.assertEqual(len(shifts[employee.name]), 1)
		self.assertEqual(shifts[employee.name][0]["name"], shift_assignment.name)
		self.assertEqual(str(shifts[employee.name][0]["start_time"]), "10:00:00")
		self.assertEqual(str(shifts[employee.name][0]["end_time"]), "18:00:00")
		self.assertEqual(shifts[employee.name][0]["color"], "Violet")

	def test_insert_shift_ignores_cancelled_assignment(self):
		"""Cancelled Shift Assignments should not block or be mutated by insert_shift."""
		employee_name = f"_Test Roster Cancel {frappe.generate_hash(length=8)}"
		employee = create_employee(employee_name)
		shift_type = create_shift_type(
			f"_Test Cancel Shift {frappe.generate_hash(length=8)}",
			start_time="08:00:00",
			end_time="17:00:00",
			color="Red",
		)

		# Create a shift assignment with a date range, submit it, then cancel it
		original = frappe.get_doc(
			{
				"doctype": "Shift Assignment",
				"employee": employee.name,
				"company": "_Test Company",
				"shift_type": shift_type.name,
				"start_date": "2026-07-01",
				"end_date": "2026-07-10",
			}
		)
		original.submit()
		original.cancel()
		original.reload()
		self.assertEqual(original.docstatus, 2)
		original_end_date = original.end_date

		# Attempt to insert an adjacent shift (Jul 11 = day after Jul 10)
		insert_shift(
			employee=employee.name,
			company="_Test Company",
			shift_type=shift_type.name,
			start_date="2026-07-11",
			end_date="2026-07-20",
			status="Active",
		)

		# The cancelled record must remain untouched
		original.reload()
		self.assertEqual(original.end_date, original_end_date)

		# A new, non-cancelled assignment must exist for the new range
		new_assignment = frappe.db.exists(
			"Shift Assignment",
			{
				"employee": employee.name,
				"start_date": "2026-07-11",
				"end_date": "2026-07-20",
				"docstatus": ["!=", 2],
			},
		)
		self.assertTrue(new_assignment)

	def test_permitted_filter_doctypes(self):
		"""The roster loads only filters the user can list, so a user without HR roles
		gets no permission errors from filter doctypes like Branch and Designation."""
		self.assertEqual(get_permitted_filter_doctypes(), list(FILTER_DOCTYPES))

		user = "roster_filters@test.com"
		make_employee(user, company="_Test Company")
		self.assertNotIn("HR User", frappe.get_roles(user))

		frappe.set_user(user)
		self.addCleanup(frappe.set_user, "Administrator")
		permitted = get_permitted_filter_doctypes()

		self.assertNotIn("Branch", permitted)
		self.assertNotIn("Designation", permitted)
		self.assertIn("Shift Type", permitted)
		for doctype in permitted:
			frappe.get_list(doctype, fields=["name"], limit=1)


class TestRosterManagerScope(HRMSTestSuite):
	"""FE-15 : insert_shift() must enforce the Manager team scope.

	insert_shift() used to call frappe.has_permission("Shift Assignment", ...)
	without a document. That path never reaches the
	ShiftAssignment.has_permission() guard and rejected every Manager, even for
	their own reports.

	These tests cover the create path, the write path (extend a shift), the
	write+delete path (replace a shift between two others) and the
	prepend path, then check that HR users and non-Manager employees keep their
	existing behaviour.
	"""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")

		cls.shift_type = create_shift_type(
			f"_Test Scope Shift {frappe.generate_hash(length=8)}",
			start_time="08:00:00",
			end_time="17:00:00",
			color="Blue",
		)

		# The "Employee" role is what grants the Employee read check at the top of
		# insert_shift(); Manager/HR User are layered on top of it.
		cls.manager_user = "test_scope_manager@example.com"
		cls.hr_user = "test_scope_hr_user@example.com"
		cls.plain_user = "test_scope_plain@example.com"

		make_user_with_roles(cls.manager_user, "Employee", "Manager")
		make_user_with_roles(cls.hr_user, "Employee", "HR User")
		make_user_with_roles(cls.plain_user, "Employee")
		make_user_with_roles("test_scope_report@example.com", "Employee")
		make_user_with_roles("test_scope_outsider@example.com", "Employee")

		cls.manager_employee = create_employee_for_user(cls.manager_user)
		cls.report = create_employee_for_user("test_scope_report@example.com", cls.manager_employee)
		# Same company, but not below the manager: outside of its visible subtree.
		cls.outsider = create_employee_for_user("test_scope_outsider@example.com")

		# ERPNextTestSuite.tearDown() ends every test with frappe.db.rollback(), which
		# would also discard the Shift Type / User / Employee records created above:
		# the first test to finish would wipe the fixtures for all the following ones,
		# surfacing as "Employee HR-EMP-0000x not found" in insert_shift() and as a
		# LinkValidationError on Shift Assignment. Commit the shared fixtures so they
		# outlive the per-test transaction, as the other setUpClass-based HRMS tests do.
		frappe.db.commit()  # nosemgrep

	def tearDown(self):
		frappe.set_user("Administrator")
		super().tearDown()

	def insert_shift_for(self, employee: str, start_date: str, end_date: str) -> None:
		insert_shift(
			employee=employee,
			company="_Test Company",
			shift_type=self.shift_type.name,
			start_date=start_date,
			end_date=end_date,
			status="Active",
		)

	def test_manager_changes_only_selected_day_of_shift_range(self):
		shift = seed_shift_range(self.report, self.shift_type.name, "2026-10-10", "2026-10-12")
		frappe.set_user(self.manager_user)
		update_shift_status_for_date(shift.name, "2026-10-11", "Inactive")
		rows = frappe.get_all(
			"Shift Assignment",
			filters={"employee": self.report, "shift_type": self.shift_type.name, "docstatus": 1},
			fields=["start_date", "end_date", "status"],
			order_by="start_date",
		)
		self.assertEqual(
			[(str(r.start_date), str(r.end_date), r.status) for r in rows],
			[
				("2026-10-10", "2026-10-10", "Active"),
				("2026-10-11", "2026-10-11", "Inactive"),
				("2026-10-12", "2026-10-12", "Active"),
			],
		)

	def test_manager_changes_first_day_of_open_ended_shift(self):
		shift = seed_shift_range(self.report, self.shift_type.name, "2026-10-20", None)
		frappe.set_user(self.manager_user)
		update_shift_status_for_date(shift.name, "2026-10-20", "Inactive")
		rows = frappe.get_all(
			"Shift Assignment",
			filters={"employee": self.report, "shift_type": self.shift_type.name, "docstatus": 1},
			fields=["start_date", "end_date", "status"],
			order_by="start_date",
		)
		self.assertEqual(
			[(str(r.start_date), str(r.end_date) if r.end_date else None, r.status) for r in rows],
			[("2026-10-20", "2026-10-20", "Inactive"), ("2026-10-21", None, "Active")],
		)

	def test_manager_cannot_change_shift_outside_team(self):
		shift = seed_shift_range(self.outsider, self.shift_type.name, "2026-10-10", "2026-10-12")
		frappe.set_user(self.manager_user)
		with self.assertRaises(frappe.PermissionError):
			update_shift_status_for_date(shift.name, "2026-10-11", "Inactive")
		self.assertEqual(frappe.db.get_value("Shift Assignment", shift.name, "status"), "Active")

	def test_manager_can_insert_shift_for_report_in_scope(self):
		frappe.set_user(self.manager_user)
		self.insert_shift_for(self.report, "2026-08-03", "2026-08-07")

		self.assertTrue(
			frappe.db.exists(
				"Shift Assignment",
				{
					"employee": self.report,
					"shift_type": self.shift_type.name,
					"start_date": "2026-08-03",
					"end_date": "2026-08-07",
					"docstatus": 1,
				},
			)
		)

	def test_manager_cannot_insert_shift_for_employee_outside_scope(self):
		# A shift already exists for the outsider, so the refusal must happen
		# before any mutation rather than after it.
		outsider_shift = seed_shift_range(self.outsider, self.shift_type.name, "2026-11-01", "2026-11-10")

		frappe.set_user(self.manager_user)
		with self.assertRaises(frappe.PermissionError):
			self.insert_shift_for(self.outsider, "2026-11-11", "2026-11-20")

		self.assertEqual(
			frappe.db.get_value("Shift Assignment", outsider_shift.name, "end_date"),
			getdate("2026-11-10"),
		)
		# The only shift the outsider has is still the seeded one: nothing was created.
		self.assertEqual(
			frappe.get_all(
				"Shift Assignment",
				filters={"employee": self.outsider, "docstatus": ["!=", 2]},
				pluck="name",
			),
			[outsider_shift.name],
		)

	def test_manager_can_extend_existing_shift(self):
		prev_shift = seed_shift_range(self.report, self.shift_type.name, "2026-08-10", "2026-08-14")

		frappe.set_user(self.manager_user)
		self.insert_shift_for(self.report, "2026-08-15", "2026-08-21")

		self.assertEqual(
			frappe.db.get_value("Shift Assignment", prev_shift.name, "end_date"), getdate("2026-08-21")
		)

	def test_manager_can_replace_shift_between_two_shifts(self):
		# The inserted shift is contiguous on both sides: the previous one must be
		# extended and the next one deleted.
		prev_shift = seed_shift_range(self.report, self.shift_type.name, "2026-09-01", "2026-09-10")
		next_shift = seed_shift_range(self.report, self.shift_type.name, "2026-09-20", "2026-09-30")

		frappe.set_user(self.manager_user)
		self.insert_shift_for(self.report, "2026-09-11", "2026-09-19")

		self.assertEqual(
			frappe.db.get_value("Shift Assignment", prev_shift.name, "end_date"), getdate("2026-09-30")
		)
		self.assertFalse(frappe.db.exists("Shift Assignment", next_shift.name))

	def test_manager_can_prepend_shift_before_existing_shift(self):
		next_shift = seed_shift_range(self.report, self.shift_type.name, "2026-10-20", "2026-10-31")

		frappe.set_user(self.manager_user)
		self.insert_shift_for(self.report, "2026-10-10", "2026-10-19")

		self.assertEqual(
			frappe.db.get_value("Shift Assignment", next_shift.name, "start_date"), getdate("2026-10-10")
		)

	def test_hr_user_can_insert_shift_outside_manager_scope(self):
		frappe.set_user(self.hr_user)
		self.insert_shift_for(self.outsider, "2026-12-01", "2026-12-07")

		self.assertTrue(
			frappe.db.exists(
				"Shift Assignment",
				{"employee": self.outsider, "start_date": "2026-12-01", "docstatus": 1},
			)
		)

	def test_employee_without_manager_role_is_still_refused(self):
		# Guards against a global bypass: an Employee can read Employee records but
		# has no Shift Assignment create permission, so the standard check must run.
		frappe.set_user(self.plain_user)
		with self.assertRaises(frappe.PermissionError):
			self.insert_shift_for(self.outsider, "2026-12-11", "2026-12-17")

		self.assertFalse(
			frappe.db.exists(
				"Shift Assignment",
				{"employee": self.outsider, "start_date": "2026-12-11", "docstatus": ["!=", 2]},
			)
		)

	def test_administrator_can_insert_shift(self):
		frappe.set_user("Administrator")
		self.insert_shift_for(self.outsider, "2026-12-21", "2026-12-27")

		self.assertTrue(
			frappe.db.exists(
				"Shift Assignment",
				{"employee": self.outsider, "start_date": "2026-12-21", "docstatus": 1},
			)
		)

	def test_manager_cannot_bypass_insert_shift_with_direct_submit(self):
		# insert_shift() is not the only way in: ShiftAssignment.has_permission()
		# must also refuse a Manager submitting a document for an outsider.
		frappe.set_user(self.manager_user)
		with self.assertRaises(frappe.PermissionError):
			seed_shift_range(self.outsider, self.shift_type.name, "2027-01-01", "2027-01-10")

		self.assertFalse(
			frappe.db.exists(
				"Shift Assignment",
				{"employee": self.outsider, "start_date": "2027-01-01", "docstatus": ["!=", 2]},
			)
		)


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


def seed_shift_range(employee: str, shift_type: str, start_date: str, end_date: str):
	shift_assignment = frappe.get_doc(
		{
			"doctype": "Shift Assignment",
			"employee": employee,
			"company": "_Test Company",
			"shift_type": shift_type,
			"start_date": start_date,
			"end_date": end_date,
			"status": "Active",
		}
	)
	shift_assignment.submit()
	return shift_assignment


def create_employee(employee_name: str):
	create_company()
	if not frappe.db.exists("Gender", "Female"):
		frappe.get_doc({"doctype": "Gender", "gender": "Female"}).insert()

	return frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": employee_name,
			"company": "_Test Company",
			"gender": "Female",
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2020-01-01",
			"status": "Active",
		}
	).insert()


def create_company():
	if frappe.db.exists("Company", "_Test Company"):
		return

	frappe.get_doc(
		{
			"doctype": "Company",
			"company_name": "_Test Company",
			"default_currency": "INR",
			"country": "India",
		}
	).insert()


def create_shift_type(shift_type: str, start_time: str, end_time: str, color: str):
	return frappe.get_doc(
		{
			"doctype": "Shift Type",
			"__newname": shift_type,
			"start_time": start_time,
			"end_time": end_time,
			"color": color,
		}
	).insert()


def create_shift_assignment(shift_type: str, employee: str, date: str):
	shift_assignment = frappe.get_doc(
		{
			"doctype": "Shift Assignment",
			"employee": employee,
			"company": "_Test Company",
			"shift_type": shift_type,
			"start_date": date,
			"end_date": date,
		}
	)
	shift_assignment.submit()
	return shift_assignment
