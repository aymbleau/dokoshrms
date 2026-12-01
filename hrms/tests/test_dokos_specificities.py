# Copyright (c) 2026, Dokos SAS and Contributors
# License: GNU General Public License v3. See license.txt
"""Regression guard for Dokos-specific (``@dokos`` / ``@lne``) customizations in hrms.

This module asserts the *behaviour* of fork customizations directly, so a future
upstream port or refactor cannot drop them again without a red test.

Coverage catalog — every identified specificity and where it is guarded.
"HERE" = a test in this module; otherwise the existing test file that exercises it,
or "inline // @dokos in <path>" for JS/Vue/HTML behaviour that has no Python test.

Employee Advance
- repay_unclaimed_amount_from_salary -> "Paid" status (not "Partially Paid")  -> HERE (TestEmployeeAdvanceDokos)

Expense Claim
- /dokosrh renders status badges through the fork-only semantic map
  dokosrh/src/data/statusColors.js; a status value an upstream port adds to the Select
  (ft-pr-5071 added "Partially Paid") is not in BUCKET_OF_STATUS and degrades to a silent
  gray badge  -> HERE (TestDokosRHStatusVocabularyDokos)
  + inline // @dokos in dokosrh/src/data/statusColors.js

Leave Application
- Leave notifications (upstream PR #5178, ft-pr-5178 / MR !3023, moved to 3 standard
  Notifications on one shared Email Template): (1) the shared template keeps the fork card
  layout (c0b9826b10) and gains a Cancelled branch; (2) the template is created under its
  untranslated name, the one the Notifications link to, and its subject is translated at
  render time; (3) the upgrade patch treats every default the fork shipped as
  *not customized* and also cleans the old templates under their translated names
  -> HERE (TestLeaveNotificationTemplateDokos, TestLeaveNotificationMigrationDokos)
- get_number_of_leave_days routes through the regional hook (FR jours ouvrables/ouvrés
  bookend counting) instead of a naive date_diff  -> HERE (TestLeaveDaysRegionalHookDokos)
- LeaveApplication.validate_leave_overlap delegates to the module-level @allow_regional
  validate_leave_overlap (France override in hooks.py regional_overrides); a port inlining
  the upstream method body bypasses the FR override (ft-pr-4974 did exactly this)
  -> HERE (TestLeaveOverlapRegionalHookDokos)
- LeaveApplication.create_leave_ledger_entry's plain (single-allocation) branch books the
  entry through the module-level create_leave_application_ledger_entry, overridden for
  France in hooks.py regional_overrides (carry-forward N-1 leaves consumed before N). The
  holiday-list port ft-pr-5275 (MR !2798) replaced the call with an unused `args` dict, so
  no ledger entry was booked at all  -> HERE (TestLeaveLedgerEntryRegionalHookDokos)
- The France leave-day count (regional/france/hr/utils.get_holidays_for_leave_type) relies
  on the fork-only multi-list helpers hrms.utils.holiday_list.get_holiday_lists_for_employee /
  get_assigned_holiday_lists. ft-pr-5275 deleted them while this caller (and a module-level
  import in hrms/hr/utils.py, which made the whole app unimportable) survived
  -> HERE (TestFranceHolidayListHelpersDokos)

Leave Ledger Entry
- process_expired_allocation expiry query: (1) `to_date <=` boundary, (2) excludes plain
  allocation entries for carry-forward leave types, (3) cutoff honours
  frappe.flags.current_date  -> HERE (TestProcessExpiredAllocationDokos)

Employee master override
- get_timeline_data only counts docstatus=1 attendance in the sidebar heatmap
  -> HERE (TestEmployeeTimelineDokos)

Self-service API (hrms.api)
- get_holidays_for_employee lets the session employee read their own holidays without any
  permission check (/dokosrh leave calendar, f472bcc61); other employees still need Employee
  read. The upstream PWA port ft-commit-190d3f274758e9 (MR !2967) replaced the bypass with an
  unconditional Employee read check  -> HERE (TestSelfServiceHolidaysDokos)

Monthly Attendance Sheet report
- get_employee_holiday_map resolves holidays through the dokos-only Holiday List Assignment
  doctype (per-employee effective date ranges, with company-level assignments filling the
  gaps) instead of upstream's flat Employee.holiday_list link. A port that reinstates the
  upstream single-holiday-list lookup silently ignores mid-period holiday list switches
  -> hrms/hr/report/monthly_attendance_sheet/test_monthly_attendance_sheet.py
  (test_multiple_holiday_list_assignments_in_detailed_view / _in_summarized_view)

Department Approver
- get_approvers excludes disabled users (User.enabled=1) from the department approver
  query  -> HERE (TestDepartmentApproverDokos)

Vehicle Expenses report
- get_service_expense only sums expenses of submitted (docstatus=1) vehicle logs
  -> HERE (TestVehicleExpensesDokos)

Upload Attendance
- the doctype was deprecated (ft-pr-4948 + delete_upload_attendance_doctype patch); a
  port of an upstream change touching it must not resurrect the module (ft-pr-4974
  re-created upload_attendance.py)  -> HERE (TestUploadAttendanceStaysDeleted)

hooks.py doc_events
- Task.after_delete -> employee_boarding_controller.update_task (boarding status refresh
  on task deletion), File.on_trash -> expense.on_file_deletion (Expense receipt cleanup,
  dokos-only Expense doctype) and Company.on_update ->
  company.sync_default_holiday_list_assignment (creates the dokos-only Holiday List
  Assignment for a company's default holiday list). Clobbered by the telemetry port
  ft-pr-4928 rewriting the doc_events dict, and by ft-pr-4912 replacing the Company entry
  with upstream's set_expense_claim_type_accounts  -> HERE (TestDocEventsHooksDokos)

HR Setup sidebar (navigation)
- The HR Setup Sidebar fixture (hrms/hr_setup/sidebar/hr_setup/hr_setup.json), the one the
  dock opens, keeps an « Integrations » section with the HR Integrations page link, where
  PayFit is set up and run. The per-module Sidebar fixtures (e149a6691) replaced the legacy
  Workspace Sidebar, and the PayFit commit 063779a62 only added the link to the legacy file
  -> HERE (TestHRSetupSidebarPayfitDokos)

France regional setup
- hide_payroll_workspace hides every Workspace of the modules French companies do not use:
  Payroll and Tax and Benefits. The per-module Sidebar fixtures (e149a6691) moved the
  Tax & Benefits workspace from Payroll to its own module, so a filter on Payroll alone
  shows it again  -> HERE (TestHidePayrollWorkspacesFranceDokos)

Organizational Chart
- The empty-state Add Employee action requires Employee create permission
  -> inline // @dokos in hrms/hr/page/organizational_chart/organizational_chart.vue
- /dokosrh Directory (hrms.api.dokosrh.get_org_children) counts each node's active
  descendants to mark it expandable. It imported get_connections from the org chart page,
  which ft-pr-5535 (MR !3053) deleted when it rebuilt the chart; the count now lives in
  dokosrh itself  -> HERE (TestDokosRHOrgChildrenDokos)

patches.txt
- The trailing `#@dokos` block registers fork-only migrations (hide payroll for France,
  expense-structure migration, employee self-service removal, redundant desktop-icon
  cleanup, ...). A port that appends a new upstream patch by rewriting the file tail can
  drop the whole block (ft-pr-4948 deprecating Upload Attendance did exactly this), so a
  fresh dokos install would never run them  -> HERE (TestPatchesTxtDokosBlock)
- `hrms.patches.dokos.v5_0.sync_permission_type_columns` must stay registered *first* in
  `[post_model_sync]`: it repairs Custom DocPerm / DocPerm / DocShare when a Permission Type
  column is in the meta but missing from the table, which otherwise breaks every patch below
  that saves one of those documents  -> HERE (TestPatchesTxtDokosBlock,
  TestPermissionTypeColumnDriftDokos)

Employee Self Service
- The user type is deprecated in dokos (removed by remove_employee_self_service). The upstream
  patch add_leave_type_permission_for_ess must no-op when no user relies on it, instead of
  re-saving every Custom DocPerm of the ESS role  -> HERE (TestEssPatchSkippedWithoutEssUsers)

Expense Claim
- ExpenseClaim.set_expense_account() populates the fork-only per-expense-type tax_template
  via the module-level get_tax_template() helper, and expense_claim.js's "Grand total with
  tax included" call pulls the tax accounts through the whitelisted
  get_expense_claim_tax_account() API. Both are dropped wholesale by a port that mirrors
  upstream's expense_claim.py while their call sites survive (MR !2623 backporting commit
  41357569a3), producing a NameError on every Expense Claim validate and a dangling frappe.call
  target  -> HERE (TestExpenseClaimTaxTemplateDokos)
- ExpenseClaim.validate_employee_scope() stands down on an *existing* claim when
  `flags.ignore_employee_scope` is set — only by `hrms.api.dokosrh_workflows._decide_request()`, after
  `_assert_can_approve()` authorised a Manager (no write DocPerm) to decide a team member's
  claim. The upstream port of 46e2ca1245 (MR !2954, can_claim_for_others) dropped the early
  return while the flag setter survived, so every Manager decision 403'd again
  -> HERE (TestExpenseClaimDecisionScopeFlagDokos)
  + hrms/api/test/test_manager_expense_claim_approval.py
- ExpenseClaim.reverse_gl_entries() cancels by reversing the GL Entries actually posted,
  one make_reverse_gl_entries() call per accounting_entry_number. The port of upstream
  commit f7c8e8e4c0 (ft-commit-f7c8e8e4c009e6 / MR !3243) resolved its conflict to
  upstream's import line and dropped the fork-only make_reverse_gl_entries import:
  NameError on every Expense Claim cancellation  -> HERE (TestExpenseClaimReverseGLEntriesDokos)

Attendance calendar events (get_events)
- get_events must not gate on `frappe.db.get_value("Employee", {"user_id": frappe.session.user})`
  / `if not employee: return []` — dokos disables that upstream restriction because
  permission filtering is done via the `employees` list built from the query filters (any
  user permitted to see the records, not only Employee-linked session users, e.g. HR/managers
  viewing a team calendar). get_events must also add holidays for every employee in that
  `employees` list, not just the session user's own. A textual port merge (MR !2676 / ft-pr-5088,
  commit b3144bb28) silently reactivated the gate and collapsed the holiday loop to a single
  employee  -> HERE (TestAttendanceCalendarEventsDokos)

Payment Entry override (employee_payment_entry.py)
- get_payment_reference_details and get_reference_details_for_employee must skip
  frappe.has_permission when frappe.flags.ignore_permissions is set, exactly as the erpnext
  get_reference_details they sit alongside (70da7f2bd48). EmployeePaymentEntry replaces the
  Payment Entry class site-wide (not just for employee payments), so an unconditional check
  here breaks every payment booked server-side on the payer's behalf — e.g.
  PaymentRequest.create_payment_entry settling a portal gateway payment as the Customer user,
  who reaches their own Sales Order via has_website_permission, not the desk permission this
  checks  -> HERE (TestReferenceDetailsIgnorePermissionsDokos)

Employee Attendance Tool
- mark_employee_attendance carries the chosen Leave Type onto every created Attendance, for
  "On Leave" *and* "Half Day", via the fork's `lt` holding variable, and stamps `company` on
  the document. Upstream shadows its own `leave_type` argument with a local None
  (`leave_type = None; if status == "On Leave" and leave_type: leave_type = leave_type`), so
  replaying that loop head drops the fork behaviour — and ft-pr-5287 (MR !2803) did so while
  leaving `leave_type=lt` in the get_doc payload, raising NameError on the first employee
  -> HERE (TestEmployeeAttendanceToolLeaveTypeDokos)

Test bootstrap (hrms/tests/utils.py)
- HRMSTestSuite.tearDown resets frappe.flags.current_date / current_datetime, the Dodock-only
  time-travel flags frappe.utils.today()/nowdate() honour. Whole modules set them per test and
  never clean up, so the reset lives in the base class. Upstream's HRMSTestSuite body is a bare
  `pass`; a port that replays it to add helpers drops the tearDown, the flag leaks across the
  runner shard and every date-sensitive suite downstream turns red (ft-pr-5287 / MR !2803 broke
  13 tests this way in modules it never touched). Upstream later gave the class its own
  tearDown (local cache clearing, ft-commit-cd131589403eef / MR !2925), whose replay overwrote
  the reset while keeping a tearDown in place: both must coexist
  -> HERE (TestHRMSTestSuiteTearDownDokos)

Frontend translation helper (Vue)
- `__` reaches templates only, via app.config.globalProperties in
  translationsPlugin.install; a <script setup> block must import it from
  @/plugins/translationsPlugin or inject("$translate"). Upstream PR frappe/hrms#5222
  (ft-pr-5222 / MR !2725) wrapped script-block strings in expense_claim/List.vue and
  salary_slip/Detail.vue without the import -> ReferenceError at setup time
  -> HERE (TestFrontendTranslationBindingDokos) + inline // @dokos in those two files
- translationsPlugin.js must export `__` exactly once. The fork had `export const __` at
  the bottom of the file since ft-pr-2416; the same PR added it again next to the
  destructure, and the duplicate top-level declaration aborts the vite build
  ("Identifier \"__\" has already been declared"), failing `bench build --app hrms` and
  every CI job before any test runs  -> HERE (TestFrontendTranslationBindingDokos)
setup.py app-install hooks
- after_app_install sets up every companion-app integration (lending custom fields + ESS
  docperms, the lms Training Program course link, the helpdesk HR service desk), mirrored
  by before_app_uninstall. Upstream's version is lending-only with an early return; the
  Insights-dashboards port ft-pr-5320 (MR !2845) resolved its conflict by keeping upstream's
  shape, dropping the lms/helpdesk branches and stranding `setup_hr_desk()` behind the
  `return` (F821)  -> HERE (TestAfterAppInstallDokos)

/dokosrh settings screens
- every field a `kind: "single"` section lists must exist on that Single. Ports that remove
  settings fields upstream (ft-pr-5178 dropped send_leave_notification and
  leave_approval_notification_template from HR Settings) never touch dokosrh/src/data/config.js
  -> HERE (TestDokosRHSingleSettingsFieldsDokos)

job_applicant.py web form
- the web-form default source is the *translated* "Website Listing" fixture and is only
  set when that record exists. develop lost it in a port (hard-coded english label, link
  validation error on non-english sites)  -> HERE (TestJobApplicantWebFormSourceDokos)

Job Offer
- the CTC break-up shows the "Take Home* (Income Tax applicable as per IT Act)" row for
  Indian companies only, because it refers to the Indian Income Tax Act. ft-pr-5671
  (MR !3219) brought back upstream's unconditional row when it resolved its conflict
  -> hrms/hr/doctype/job_offer/test_job_offer.py
  (test_take_home_row_is_only_shown_for_indian_companies)

hooks.py apps screen
- add_to_apps_screen keeps the Dokos HR branding (dokos-hr-logo.svg, title "HR") and
  points at a logo that actually ships in hrms/public/images. The setup-wizard-text port
  ft-pr-5345 (MR !2867) reverted it to upstream's "Frappe HR" + frappe-hr-logo.svg, a file
  the fork does not ship (broken image on the apps screen)  -> HERE (TestAppsScreenBrandingDokos)

Employee document vault
- the dokos vault is the standalone doctype Employee Vault Document, with row-level
  permission hooks and a daily expiry reminder. Upstream PR #5628 (ft-pr-5628 / MR !3216)
  added a child table named Employee Document, the vault's former name; the -Xtheirs port
  overwrote the vault with it and every vault import crashed. Employee Document Type
  keeps the dokos fields (side, retention_months) next to upstream's is_required and
  has_number  -> HERE (TestEmployeeVaultDocumentDokos)
"""

import json
import os
import re
import typing
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import getdate

import hrms
import hrms.hr.doctype.job_applicant.job_applicant as job_applicant
import hrms.hr.doctype.leave_application.leave_application as leave_application
import hrms.hr.doctype.leave_ledger_entry.leave_ledger_entry as leave_ledger_entry
import hrms.patches.dokos.v5_0.sync_permission_type_columns as sync_permission_type_columns
import hrms.patches.v15_0.add_leave_type_permission_for_ess as add_leave_type_permission_for_ess


class TestEmployeeAdvanceDokos(FrappeTestCase):
	"""@dokos: a partially-paid advance whose unclaimed remainder is recovered from
	salary is considered fully "Paid". Upstream set_status has no such condition, so a
	port mirroring upstream (e.g. MR !2295) silently drops it and the advance is left
	"Partially Paid"."""

	def test_repay_unclaimed_from_salary_marks_advance_paid(self):
		advance = frappe.new_doc("Employee Advance")
		advance.docstatus = 1
		advance.advance_amount = 1000
		advance.paid_amount = 700  # strictly less than advance_amount
		advance.claimed_amount = 0
		advance.return_amount = 0
		advance.repay_unclaimed_amount_from_salary = 1

		advance.set_status(update=False)

		# Without the @dokos condition this would fall through to "Partially Paid".
		self.assertEqual(advance.status, "Paid")

	def test_partially_paid_without_repay_flag(self):
		# Control: same amounts, flag off -> the new upstream "Partially Paid" status.
		advance = frappe.new_doc("Employee Advance")
		advance.docstatus = 1
		advance.advance_amount = 1000
		advance.paid_amount = 700
		advance.claimed_amount = 0
		advance.return_amount = 0
		advance.repay_unclaimed_amount_from_salary = 0

		advance.set_status(update=False)

		self.assertEqual(advance.status, "Partially Paid")


class TestLeaveDaysRegionalHookDokos(FrappeTestCase):
	"""@dokos: get_number_of_leave_days must delegate to the regional hook
	get_regional_number_of_leave_days(), which France overrides to count leave in
	jours ouvrables / jours ouvrés using bookend dates (hrms/regional/france/hr/utils.py,
	wired in hooks.py). A port that mirrors upstream (e.g. the permission-check PR #4768,
	then again upstream commit 303c43b1 / MR !2794 adding the leave_application arg)
	inlines `number_of_days = date_diff(to_date, from_date) + 1` and silently bypasses the
	regional calculation, breaking FR leave-day counts."""

	def test_get_number_of_leave_days_routes_through_regional_hook(self):
		regional_result = 3.5  # value the regional bookend logic would return, != date_diff
		with (
			patch.object(leave_application, "validate_leave_access", return_value=None),
			patch.object(
				leave_application,
				"get_regional_number_of_leave_days",
				return_value=(regional_result, True),
			) as mock_regional,
		):
			result = leave_application.get_number_of_leave_days(
				"EMP-TEST", "Casual Leave", "2026-01-01", "2026-01-05"
			)

		# The regional hook must be consulted...
		mock_regional.assert_called_once()
		# ...and when it reports has_been_calculated=True its result is returned verbatim.
		# The broken (inlined) version never calls the hook and returns date_diff+1 == 5.
		self.assertEqual(result, regional_result)


class TestLeaveLedgerEntryRegionalHookDokos(FrappeTestCase):
	"""@dokos: when no separate/expiry ledger entries are needed, create_leave_ledger_entry
	must delegate to the module-level create_leave_application_ledger_entry, which France
	overrides (hooks.py regional_overrides) to consume carry-forward leaves first. ft-pr-5275
	(MR !2798) inlined upstream's `args = dict(...)` without the create call: the leave was
	approved but never debited from the balance."""

	def test_plain_branch_routes_through_regional_ledger_entry(self):
		doc = frappe.new_doc("Leave Application")
		doc.update(
			{
				"employee": "EMP-TEST",
				"leave_type": "_Test Dokos Leave Type",
				"status": "Approved",
				"from_date": getdate("2026-03-02"),
				"to_date": getdate("2026-03-03"),
				"total_leave_days": 2,
			}
		)
		cls = leave_application.LeaveApplication
		with (
			patch.object(cls, "get_allocation_based_on_application_dates", return_value=(None, None)),
			patch.object(cls, "is_separate_ledger_entry_required", return_value=False),
			patch.object(leave_application, "get_allocation_expiry_for_cf_leaves", return_value=None),
			patch.object(leave_application, "get_holiday_list_for_employee", return_value="_Test HL"),
			patch.object(leave_application, "create_leave_application_ledger_entry") as mock_entry,
		):
			doc.create_leave_ledger_entry()

		mock_entry.assert_called_once()
		self.assertEqual(mock_entry.call_args.args[:4], (doc, 2, doc.from_date, doc.to_date))


class TestFranceHolidayListHelpersDokos(FrappeTestCase):
	"""@dokos: the France leave-day count resolves holidays across every holiday list
	assigned to the employee (or their company) through the fork-only helpers
	get_holiday_lists_for_employee / get_assigned_holiday_lists. ft-pr-5275 deleted them
	while get_holidays_for_leave_type (and an import in hrms/hr/utils.py) still used them."""

	def test_get_holidays_for_leave_type_resolves_holiday_lists(self):
		from hrms.regional.france.hr.utils import get_holidays_for_leave_type

		leave_type = frappe._dict(is_earned_leave=0, calculate_in_business_days=0)
		# No assignment for an unknown employee: the helper must resolve to "no list", not crash.
		self.assertEqual(
			get_holidays_for_leave_type(leave_type, "EMP-DOES-NOT-EXIST", "2026-01-01", "2026-01-31"), []
		)


class TestProcessExpiredAllocationDokos(FrappeTestCase):
	"""@dokos: process_expired_allocation's expiry query carries three fork specificities
	that query-builder refactors (branches ft-pr-4891, then ft-pr-4974 which did convert it
	to the query builder) silently reverted to upstream:
	  1. `to_date <=` (not `<`) so carry-forward entries expire on the first day of the
	     new period.
	  2. a `NOT (is_carry_forward = 0 AND leave_type IN <carry-forward types>)` clause that
	     excludes plain allocation entries for CF leave types — their remainder is carried
	     forward to the next allocation, not expired.
	  3. the cutoff date is `getdate(frappe.flags.current_date or today())`, honouring the
	     test flag, not a bare `today()`.
	The guard intercepts frappe.db.sql (which the query builder's .run() also routes
	through) and inspects the generated expiry query."""

	def test_expiry_query_keeps_dokos_specificities(self):
		calls = []

		def fake_sql(query, values=None, *args, **kwargs):
			calls.append((str(query), values))
			return []

		# A cutoff far from today() so a bare today() would produce a different param.
		flag_date = "2020-06-15"
		previous = frappe.flags.current_date
		try:
			frappe.flags.current_date = flag_date
			with patch.object(leave_ledger_entry.frappe.db, "sql", side_effect=fake_sql):
				leave_ledger_entry.process_expired_allocation()
		finally:
			frappe.flags.current_date = previous

		# Isolate the expiry query among any other sql calls the function triggered.
		expiry = [(q, v) for q, v in calls if "EXISTS" in q and "Leave Ledger Entry" in q]
		self.assertTrue(expiry, "process_expired_allocation did not issue its expiry query")
		query, values = expiry[0]
		compact = "".join(query.split())

		# (1) inclusive boundary — the reverted version compares with a strict `<`
		self.assertIn("`to_date`<=", compact)
		self.assertIsNone(
			re.search(r"`to_date`<(?!=)", compact),
			"expiry cutoff uses a strict `<` — CF entries no longer expire on day one of the new period",
		)

		# (2) plain allocations of carry-forward leave types are excluded via a subquery
		# on Leave Type — upstream's query never references that table
		self.assertIn("tabLeaveType", compact.replace("`", ""))

		# (3) cutoff honours frappe.flags.current_date, not a bare today()
		if isinstance(values, dict):
			params = list(values.values())
		else:
			params = list(values or [])
		self.assertTrue(
			getdate(flag_date) in params or flag_date in str(query) or flag_date in str(params),
			"expiry cutoff ignores frappe.flags.current_date",
		)


class TestDocEventsHooksDokos(FrappeTestCase):
	"""@dokos: two fork-only doc_events wirings that upstream ports rewriting the
	doc_events dict (e.g. the telemetry port of PR #4928) tend to clobber, because
	upstream's dict has neither entry:
	  1. Task.after_delete -> update_task, so deleting an onboarding/separation task
	     refreshes the employee boarding status (commit 88151bc4d).
	  2. File.on_trash -> expense.on_file_deletion, so deleting the receipt File of a
	     (dokos-only) Expense clears its receipt/amount/expense_type (commit 162931b37).
	  3. Company.on_update -> company.sync_default_holiday_list_assignment, so setting a
	     company's default holiday list creates the matching (dokos-only) Holiday List
	     Assignment (commit c0b9826b1). ft-pr-4912 *replaced* this entry with upstream's
	     new set_expense_claim_type_accounts instead of appending it, leaving the function
	     defined but unwired.
	Hooks are string-wired, so a drop is silent: nothing crashes, the behaviour just
	stops happening. Guard the wiring itself."""

	@staticmethod
	def _handlers(doc_events, doctype, event):
		handlers = doc_events.get(doctype, {}).get(event, [])
		return [handlers] if isinstance(handlers, str) else list(handlers)

	def test_task_after_delete_updates_boarding_status(self):
		from hrms import hooks

		self.assertIn(
			"hrms.controllers.employee_boarding_controller.update_task",
			self._handlers(hooks.doc_events, "Task", "after_delete"),
		)

	def test_file_on_trash_cleans_expense_receipt(self):
		from hrms import hooks

		self.assertIn(
			"hrms.hr.doctype.expense.expense.on_file_deletion",
			self._handlers(hooks.doc_events, "File", "on_trash"),
		)

	def test_company_on_update_syncs_default_holiday_list_assignment(self):
		from hrms import hooks

		self.assertIn(
			"hrms.overrides.company.sync_default_holiday_list_assignment",
			self._handlers(hooks.doc_events, "Company", "on_update"),
			"Company.on_update no longer syncs the default Holiday List Assignment — "
			"an upstream port replaced the dokos entry instead of appending to it.",
		)


class TestJobApplicantWebFormSourceDokos(FrappeTestCase):
	"""@dokos: dokos installs the Job Applicant Source fixtures *translated*
	(`frappe._("Website Listing")` in hrms/setup.py, commit f8ce727e5), so on a non-english
	site the record is named e.g. "Annonce sur le site web" — "Website Listing" simply does
	not exist. Upstream's web-form default (`self.source = "Website Listing"`) hardcodes the
	english label and makes every web-form application fail link validation. The fork
	translates the label and only assigns it if the record exists. develop lost this fix in a
	port; it is restored here (already guarded on v5-dev)."""

	@staticmethod
	def _apply_web_form_source(translations, exists):
		doc = frappe.new_doc("Job Applicant")
		doc.job_title = None  # skip the Job Opening block, we only exercise the source default
		doc.source = None
		previous = frappe.flags.in_web_form
		try:
			frappe.flags.in_web_form = True
			with (
				patch.object(job_applicant, "_", side_effect=lambda text, *a, **kw: translations[text]),
				patch.object(job_applicant.frappe.db, "exists", return_value=exists),
			):
				doc.before_insert()
		finally:
			frappe.flags.in_web_form = previous
		return doc

	def test_source_assigned_when_translated_fixture_exists(self):
		doc = self._apply_web_form_source({"Website Listing": "Annonce sur le site web"}, exists=True)
		self.assertEqual(doc.source, "Annonce sur le site web")

	def test_source_left_unset_when_translated_fixture_missing(self):
		# Upstream's hardcoded `self.source = "Website Listing"` would set this unconditionally,
		# breaking link validation once the fixture is only installed under its translated name.
		doc = self._apply_web_form_source({"Website Listing": "Annonce sur le site web"}, exists=False)
		self.assertIsNone(doc.source)


class TestPatchesTxtDokosBlock(FrappeTestCase):
	"""@dokos: patches.txt carries a trailing ``#@dokos`` block of fork-only migrations.
	When a port appends a new upstream patch by rewriting the file tail (ft-pr-4948, which
	deprecated the Upload Attendance doctype, deleted the whole block while adding
	delete_upload_attendance_doctype; ft-pr-5350 did it again while adding
	delete_old_salary_slip_print_formats; ft-pr-5536 again while adding
	reset_salary_slip_print_format_renderer; ft-pr-5607 again while adding
	move_appointment_letter_terms_to_letter_body; ft-pr-5628 again while adding
	add_employee_profile_fields), the fork patches silently vanish from the registry
	and never run on a fresh dokos install. Guard that every dokos patch is still listed."""

	# The fork-only patches that must remain registered in patches.txt.
	DOKOS_PATCHES = (
		"hrms.patches.v1_0.hide_payroll_module_for_france",
		"hrms.patches.v2_0.migrate_expense_structure",
		"hrms.patches.v2_0.set_cancelled_expenses_status",
		"hrms.patches.v2_0.migrate_leave_application_bookend_to_real_dates",
		"hrms.patches.v2_0.remove_stale_france_property_setters",
		"hrms.patches.v15_0.remove_employee_self_service",
		"hrms.patches.v16_0.cleanup_redundant_hr_desktop_icons",
		"hrms.patches.v16_0.create_job_profile_field_in_employee_master",
		"hrms.patches.v16_0.setup_training_plan_fields",
		"hrms.patches.v16_0.create_employee_document_types",
		"hrms.patches.v16_0.create_manager_role",
		"hrms.patches.dokos.v5_0.point_hr_icon_to_hr_setup",
		"hrms.patches.dokos.v5_0.create_expense_claim_payable_account_field",
		"hrms.patches.dokos.v5_0.add_hr_payment_permissions",
		"hrms.patches.v16_0.hide_org_chart_from_employees_on_existing_sites",
		"hrms.patches.v16_0.reset_salary_slip_print_format_renderer",
		"hrms.patches.dokos.v5_0.sync_permission_type_columns",
		"hrms.patches.dokos.v5_0.rename_employee_document_to_vault",
		"hrms.patches.dokos.v5_0.merge_employee_document_type_fields",
		# Upstream patch whose fork behaviour is guarded in TestLeaveNotificationMigrationDokos;
		# ft-pr-5536 dropped its registration together with the #@dokos block.
		"hrms.patches.v16_0.migrate_leave_notification_customizations",
	)

	REPAIR_PATCH = "hrms.patches.dokos.v5_0.sync_permission_type_columns"

	@staticmethod
	def _entries():
		path = os.path.join(os.path.dirname(hrms.__file__), "patches.txt")
		with open(path, encoding="utf-8") as f:
			return [line.split("#")[0].strip() for line in f]

	def test_dokos_patch_block_present(self):
		entries = set(self._entries())

		for patch_name in self.DOKOS_PATCHES:
			self.assertIn(
				patch_name,
				entries,
				f"Dokos patch {patch_name} dropped from patches.txt — the #@dokos block was lost.",
			)

	def test_permission_type_repair_patch_runs_first(self):
		"""@dokos: the repair patch must be the first entry of [post_model_sync]. Any patch
		listed before it that saves a Custom DocPerm (setup_customizations_for_france,
		add_leave_type_permission_for_ess, add_default_hr_role_permissions, ...) would still
		crash with `Unknown column '<ptype>' in 'SET'` on a site whose permission tables drifted."""
		entries = self._entries()
		post_model_sync = entries[entries.index("[post_model_sync]") + 1 :]
		patches = [entry for entry in post_model_sync if entry and not entry.startswith("[")]

		self.assertEqual(
			patches[0],
			self.REPAIR_PATCH,
			f"{self.REPAIR_PATCH} must be the first [post_model_sync] patch, got {patches[0]}.",
		)


class TestEmployeeVaultDocumentDokos(FrappeTestCase):
	"""@dokos: the vault and upstream's Employee Document child table must stay two doctypes.
	ft-pr-5628 overwrote the vault, then named Employee Document, with upstream's child table."""

	VAULT_MODULE = "hrms.hr.doctype.employee_vault_document.employee_vault_document"

	def test_vault_is_a_standalone_doctype(self):
		self.assertFalse(frappe.get_meta("Employee Vault Document").istable)
		self.assertTrue(frappe.get_meta("Employee Document").istable)

	def test_vault_permission_hooks_registered(self):
		hooks = frappe.get_hooks()
		self.assertEqual(
			hooks["permission_query_conditions"]["Employee Vault Document"],
			[f"{self.VAULT_MODULE}.get_permission_query_conditions"],
		)
		self.assertEqual(
			hooks["has_permission"]["Employee Vault Document"],
			[f"{self.VAULT_MODULE}.has_permission"],
		)
		self.assertIn(f"{self.VAULT_MODULE}.notify_expiring_documents", hooks["scheduler_events"]["daily"])

	def test_document_type_keeps_dokos_fields(self):
		meta = frappe.get_meta("Employee Document Type")
		for fieldname in ("side", "retention_months", "is_required", "has_number", "has_expiry"):
			self.assertTrue(meta.has_field(fieldname), f"Employee Document Type lost {fieldname}")


class TestLeaveOverlapRegionalHookDokos(FrappeTestCase):
	"""@dokos/@lne: LeaveApplication.validate_leave_overlap must delegate to the
	module-level, @erpnext.allow_regional validate_leave_overlap so the France override
	(regional_overrides["France"] in hooks.py -> hrms/regional/france/hr/utils.py) still
	applies. A port that inlines the upstream method body (ft-pr-4974) silently bypasses
	the regional override."""

	def test_validate_leave_overlap_routes_through_regional_hook(self):
		doc = frappe.new_doc("Leave Application")

		with patch.object(leave_application, "validate_leave_overlap") as mock_overlap:
			doc.validate_leave_overlap()

		# The inlined (broken) version runs its own query loop and never consults the
		# module-level function that carries the regional dispatch.
		mock_overlap.assert_called_once_with(doc)


class TestEmployeeTimelineDokos(FrappeTestCase):
	"""@dokos: get_timeline_data must only count submitted (docstatus=1) attendance in the
	employee sidebar heatmap (fix 127f7dc70). The query-builder rewrite ft-pr-4974 dropped
	the filter, counting draft and cancelled attendance."""

	def test_get_timeline_data_filters_on_docstatus(self):
		from hrms.overrides import employee_master

		captured = []

		def fake_sql(query, *args, **kwargs):
			captured.append(str(query))
			return []

		with (
			patch("frappe.desk.notifications.get_open_count", return_value={"count": []}),
			patch.object(frappe.db, "sql", side_effect=fake_sql),
		):
			employee_master.get_timeline_data("Employee", "EMP-GUARD-TEST")

		timeline_queries = [q for q in captured if "tabAttendance" in q]
		self.assertTrue(timeline_queries, "get_timeline_data did not issue its attendance query")
		self.assertIn(
			"docstatus",
			" ".join(timeline_queries),
			"attendance heatmap query lost its docstatus=1 filter",
		)


class TestSelfServiceHolidaysDokos(FrappeTestCase):
	"""@dokos: get_holidays_for_employee skips the permission check for the session employee
	(/dokosrh leave calendar, f472bcc61). The port of upstream 190d3f27 (MR !2967) made the
	Employee read check unconditional."""

	def _call(self, employee):
		import hrms.api as api

		with (
			patch.object(api, "_session_employee", return_value="EMP-SELF"),
			patch.object(api, "get_holiday_list_for_employee", return_value=None),
			patch("frappe.has_permission", side_effect=frappe.PermissionError),
		):
			return api.get_holidays_for_employee(employee)

	def test_session_employee_bypasses_permission_check(self):
		self.assertEqual(self._call("EMP-SELF"), [])

	def test_other_employee_still_checked(self):
		with self.assertRaises(frappe.PermissionError):
			self._call("EMP-OTHER")


class TestDepartmentApproverDokos(FrappeTestCase):
	"""@dokos: get_approvers must exclude disabled users from the department approver list
	(fix 1de827c32) and join Department Approver to User on a scalar parent value. The
	query-builder rewrite ft-pr-4974 dropped the User.enabled filter and compared parent
	to a whole result row (a list), generating invalid SQL."""

	def test_department_approver_query_keeps_enabled_filter(self):
		from hrms.hr.doctype.department_approver import department_approver

		captured = []

		def fake_sql(query, *args, **kwargs):
			text = str(query)
			captured.append(text)
			if "tabDepartment`" in text or "tabDepartment " in text:
				return [["_Guard Department"]]
			return []

		employee_row = frappe._dict(
			employee_name="Guard Employee",
			department="_Guard Department",
			leave_approver=None,
			expense_approver=None,
			shift_request_approver=None,
		)

		with (
			patch.object(department_approver.frappe, "get_value", return_value=employee_row),
			patch.object(frappe.db, "get_value", return_value=frappe._dict(lft=1, rgt=2)),
			patch.object(frappe.db, "sql", side_effect=fake_sql),
			patch.object(frappe, "throw"),
		):
			department_approver.get_approvers(
				"Department Approver",
				"",
				"name",
				0,
				20,
				{"employee": "EMP-GUARD-TEST", "doctype": "Leave Application"},
			)

		approver_queries = [q for q in captured if "tabDepartment Approver" in q]
		self.assertTrue(approver_queries, "get_approvers did not issue its approver query")
		self.assertIn(
			"enabled",
			" ".join(approver_queries),
			"approver query lost its User.enabled=1 filter — disabled users become approvers",
		)
		self.assertNotIn(
			"[", "".join(approver_queries), "approver query compares parent to a list — invalid SQL"
		)


class TestVehicleExpensesDokos(FrappeTestCase):
	"""@dokos: get_service_expense must only sum service expenses of submitted
	(docstatus=1) vehicle logs (fix 493ad0132). The query-builder rewrite ft-pr-4974
	dropped the filter."""

	def test_get_service_expense_filters_on_docstatus(self):
		from hrms.hr.report.vehicle_expenses import vehicle_expenses

		captured = []

		def fake_sql(query, *args, **kwargs):
			captured.append(str(query))
			return [[0]]

		with patch.object(frappe.db, "sql", side_effect=fake_sql):
			vehicle_expenses.get_service_expense("VLOG-GUARD-TEST")

		self.assertTrue(captured, "get_service_expense did not issue its query")
		self.assertIn(
			"docstatus",
			captured[0],
			"service expense query lost its docstatus=1 filter — draft/cancelled logs are counted",
		)


class TestUploadAttendanceStaysDeleted(FrappeTestCase):
	"""@dokos: the Upload Attendance doctype was deprecated (ft-pr-4948 + the
	delete_upload_attendance_doctype patch). A port of an upstream change that touches the
	old controller must not resurrect the module (ft-pr-4974 re-created
	upload_attendance.py without the doctype json)."""

	def test_upload_attendance_module_not_resurrected(self):
		path = os.path.join(os.path.dirname(hrms.__file__), "hr", "doctype", "upload_attendance")
		self.assertFalse(
			os.path.exists(path),
			"hrms/hr/doctype/upload_attendance was resurrected — the doctype is deprecated on dokos",
		)


class TestPermissionTypeColumnDriftDokos(FrappeTestCase):
	"""@dokos: a `Permission Type` adds a Custom Field (e.g. `impersonate`) to Custom DocPerm /
	DocPerm / DocShare. When the Custom Field row exists but the ALTER TABLE never ran, the
	column is in the doctype meta yet missing from the table, and every full save of one of
	those documents dies with `Unknown column '<ptype>' in 'SET'` — which is what broke
	`bench migrate` on akyer.dokos.cloud. Guard that the repair patch puts the column back."""

	FIELDNAME = "dokos_test_permission_type_drift"

	def setUp(self):
		self.custom_field = frappe.get_doc(
			{
				"doctype": "Custom Field",
				"dt": "Custom DocPerm",
				"fieldname": self.FIELDNAME,
				"label": "Dokos Test Permission Type Drift",
				"fieldtype": "Check",
				"insert_after": "append",
			}
		).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.delete_doc("Custom Field", self.custom_field.name, force=True, ignore_permissions=True)
		if frappe.db.has_column("Custom DocPerm", self.FIELDNAME):
			self._drop_column()

	def _drop_column(self):
		# ALTER TABLE, like the missing one this patch compensates for: not transactional
		frappe.db.sql_ddl(f"ALTER TABLE `tabCustom DocPerm` DROP COLUMN `{self.FIELDNAME}`")
		frappe.client_cache.delete_value("table_columns::tabCustom DocPerm")
		frappe.clear_cache(doctype="Custom DocPerm")

	def test_patch_restores_the_missing_column(self):
		self._drop_column()
		self.assertFalse(frappe.db.has_column("Custom DocPerm", self.FIELDNAME))

		sync_permission_type_columns.execute()

		self.assertTrue(frappe.db.has_column("Custom DocPerm", self.FIELDNAME))

	def test_custom_docperm_can_be_saved_after_the_repair(self):
		from frappe.permissions import setup_custom_perms

		setup_custom_perms("Leave Type")
		name = frappe.db.get_value("Custom DocPerm", {"parent": "Leave Type"}, "name")
		self.assertTrue(name, "no Custom DocPerm to exercise the full-document save with")

		self._drop_column()
		sync_permission_type_columns.execute()

		# raises OperationalError 1054 without the repair
		frappe.get_doc("Custom DocPerm", name).save(ignore_permissions=True)


class TestEssPatchSkippedWithoutEssUsers(FrappeTestCase):
	"""@dokos: the Employee Self Service user type is deprecated and deleted by
	hrms.patches.v15_0.remove_employee_self_service once no user relies on it. The upstream
	patch add_leave_type_permission_for_ess must not re-save every Custom DocPerm of the ESS
	role on those sites — a port dropping the guard brings the migrate failure back."""

	def test_patch_is_a_noop_when_no_user_relies_on_ess(self):
		"""The user type still exists but nobody uses it: the patch must bail out before
		loading it, so `User Type.on_update` never re-saves the ESS Custom DocPerms."""
		with (
			patch.object(frappe, "get_all", return_value=[frappe._dict(name="Employee Self Service")]),
			patch.object(frappe.db, "exists", return_value=False) as exists,
			patch.object(frappe, "get_doc") as get_doc,
		):
			add_leave_type_permission_for_ess.execute()

		exists.assert_called_once_with("User", dict(user_type="Employee Self Service"))
		get_doc.assert_not_called()

	def test_patch_still_runs_when_ess_users_exist(self):
		"""Upstream behaviour is preserved where the user type is genuinely in use."""
		doc = frappe._dict(user_doctypes=[], flags=frappe._dict(), append=lambda *a: None, save=lambda: None)

		with (
			patch.object(frappe, "get_all", return_value=[frappe._dict(name="Employee Self Service")]),
			patch.object(frappe.db, "exists", return_value=True),
			patch.object(frappe, "get_doc", return_value=doc) as get_doc,
		):
			add_leave_type_permission_for_ess.execute()

		get_doc.assert_called_once_with("User Type", "Employee Self Service")


class TestExpenseClaimTaxTemplateDokos(FrappeTestCase):
	"""@dokos: Expense Claims carry a fork-only per-expense-type tax_template (not present
	upstream). set_expense_account() populates it via the module-level get_tax_template()
	helper, and the Desk form pulls the resulting tax accounts through the whitelisted
	get_expense_claim_tax_account() API (expense_claim.js's "Grand total with tax included"
	frappe.call). A port that mirrors upstream's expense_claim.py can delete both wholesale
	while their call sites survive: set_expense_account() still calls get_tax_template()
	(NameError on every Expense Claim validate) and expense_claim.js still calls
	get_expense_claim_tax_account over frappe.call (dangling method, silent failure on the
	Desk form whenever the company changes)."""

	def test_get_tax_template_helper_exists(self):
		from hrms.hr.doctype.expense_claim import expense_claim

		self.assertTrue(
			callable(getattr(expense_claim, "get_tax_template", None)),
			"get_tax_template was dropped — ExpenseClaim.set_expense_account calls it unguarded",
		)

	def test_set_expense_account_calls_get_tax_template(self):
		from hrms.hr.doctype.expense_claim import expense_claim

		doc = frappe.new_doc("Expense Claim")
		doc.append("expenses", {"expense_type": "_Test Expense Type", "amount": 100})

		with (
			patch.object(expense_claim, "get_expense_claim_account", return_value={"account": "Cash - _TC"}),
			patch.object(expense_claim, "get_tax_template") as mock_tax_template,
		):
			doc.set_expense_account()

		mock_tax_template.assert_called_once()

	def test_get_expense_claim_tax_account_is_whitelisted(self):
		from hrms.hr.doctype.expense_claim import expense_claim

		fn = getattr(expense_claim, "get_expense_claim_tax_account", None)
		self.assertTrue(
			callable(fn),
			"get_expense_claim_tax_account was dropped — expense_claim.js's frappe.call target is dangling",
		)
		self.assertIn(
			fn,
			frappe.whitelisted,
			"get_expense_claim_tax_account lost @frappe.whitelist() — the Desk frappe.call would 403",
		)


class TestAttendanceCalendarEventsDokos(FrappeTestCase):
	"""@dokos: get_events (the Attendance calendar's whitelisted event source) must not
	restrict results to the session user's own Employee record — dokos disables the
	upstream "employee = frappe.db.get_value(Employee, {user_id: ...}) / if not employee:
	return []" gate, because permission filtering is already handled by the `employees`
	list built from the query filters. get_events must also add holidays for every
	employee in that list, not just one. ft-pr-5088's textual port merge (commit
	b3144bb28) reactivated the gate and collapsed the holiday loop to a single employee."""

	def test_get_events_does_not_bail_out_for_non_employee_session_user(self):
		from hrms.hr.doctype.attendance import attendance

		with (
			patch.object(attendance.frappe.db, "get_list", return_value=["EMP-A", "EMP-B"]),
			patch.object(attendance, "add_attendance", return_value=[]) as mock_add_attendance,
			patch.object(attendance, "add_holidays"),
		):
			result = attendance.get_events(start=getdate(), end=getdate())

		# The upstream gate (`if not employee: return []`) would return [] before ever
		# building the employees list or calling add_attendance.
		mock_add_attendance.assert_called_once()
		self.assertEqual(result, [])

	def test_get_events_adds_holidays_for_every_permitted_employee(self):
		from hrms.hr.doctype.attendance import attendance

		with (
			patch.object(attendance.frappe.db, "get_list", return_value=["EMP-A", "EMP-B"]),
			patch.object(attendance, "add_attendance", return_value=[]),
			patch.object(attendance, "add_holidays") as mock_add_holidays,
		):
			attendance.get_events(start=getdate(), end=getdate())

		# The reverted (single-employee) version only calls add_holidays once, for the
		# session user's own employee, so a team calendar loses every teammate's holidays.
		called_employees = [call.args[3] for call in mock_add_holidays.call_args_list]
		self.assertEqual(sorted(called_employees), ["EMP-A", "EMP-B"])


class TestEmployeeAttendanceToolLeaveTypeDokos(FrappeTestCase):
	"""@dokos: mark_employee_attendance must carry the chosen Leave Type onto every
	Attendance it creates, for "On Leave" *and* "Half Day", and must stamp the chosen
	company on the document.

	Upstream (frappe/hrms) writes the loop head as
	``leave_type = None; if status == "On Leave" and leave_type: leave_type = leave_type``,
	which shadows the function argument with None on the first iteration: the Leave Type
	is never propagated, and "Half Day" is not considered at all. The fork keeps the
	argument in a separate ``lt`` holding variable and passes ``company=company``.

	ft-pr-5287 (MR !2803) replayed upstream's loop head verbatim while leaving the fork's
	``leave_type=lt`` in the get_doc payload, so the very first employee raised
	``NameError: name 'lt' is not defined`` — the whole Employee Attendance Tool was dead.
	"""

	def _capture_attendance_payloads(self, **kwargs) -> list[dict]:
		from hrms.hr.doctype.employee_attendance_tool import employee_attendance_tool as tool

		payloads = []

		def fake_get_doc(**payload):
			payloads.append(payload)
			return MagicMock()

		with (
			patch.object(tool, "validate_employee_access"),
			patch.object(tool.frappe, "has_permission"),
			patch.object(tool.frappe, "get_doc", side_effect=fake_get_doc),
		):
			tool.mark_employee_attendance(**kwargs)

		return payloads

	def test_leave_type_is_carried_onto_every_attendance(self):
		payloads = self._capture_attendance_payloads(
			employee_list=["EMP-A", "EMP-B"],
			status="On Leave",
			date=getdate(),
			leave_type="_Test Leave Type",
			company="_Test Company",
		)

		self.assertEqual(len(payloads), 2)
		# Upstream's shadowed local yields None here; the pre-fix port raised NameError.
		for payload in payloads:
			self.assertEqual(payload["leave_type"], "_Test Leave Type")
			self.assertEqual(payload["company"], "_Test Company")

	def test_half_day_status_also_carries_the_leave_type(self):
		payloads = self._capture_attendance_payloads(
			employee_list=["EMP-A"],
			status="Half Day",
			date=getdate(),
			leave_type="_Test Leave Type",
		)

		# Upstream only tests `status == "On Leave"`, so a half-day booked against a
		# leave type would silently lose it.
		self.assertEqual(payloads[0]["leave_type"], "_Test Leave Type")

	def test_no_leave_type_is_set_for_a_plain_present_marking(self):
		payloads = self._capture_attendance_payloads(
			employee_list=["EMP-A"],
			status="Present",
			date=getdate(),
			leave_type="_Test Leave Type",
		)

		self.assertIsNone(payloads[0]["leave_type"])


class TestHRMSTestSuiteTearDownDokos(FrappeTestCase):
	"""@dokos: HRMSTestSuite.tearDown must reset frappe.flags.current_date /
	current_datetime — Dodock-only time-travel flags that frappe.utils.today() and
	nowdate() honour.

	Whole modules set them per test and never clean up (leave_allocation/
	test_earned_leave_schedule.py does it in ~17 tests), so the reset lives here.
	Upstream has no such flags and its HRMSTestSuite body is a bare `pass`; ft-pr-5287
	(MR !2803) replayed that body to add make_user()/make_company_restricted_user() and
	dropped the tearDown with it. The flag then leaked across the whole runner shard and
	took out 13 date-sensitive tests (leave encashment, salary slip payment days,
	gratuity, vehicle expenses by fiscal year) in suites the MR never touched.
	"""

	def test_teardown_resets_the_time_travel_flags(self):
		from hrms.tests.utils import ERPNextTestSuite, HRMSTestSuite

		self.assertIn("tearDown", HRMSTestSuite.__dict__, "HRMSTestSuite.tearDown was dropped")

		class _Probe(HRMSTestSuite):
			def runTest(self):
				pass

		frappe.flags.current_date = getdate("2020-01-01")
		frappe.flags.current_datetime = "2020-01-01 00:00:00"
		try:
			# The parent teardown rolls back and resets the session: keep it out of this test.
			with patch.object(ERPNextTestSuite, "tearDown") as parent_teardown:
				_Probe().tearDown()
			leaked = (frappe.flags.current_date, frappe.flags.current_datetime)
		finally:
			frappe.flags.current_date = None
			frappe.flags.current_datetime = None

		parent_teardown.assert_called_once()
		self.assertEqual(leaked, (None, None), "time-travel flags leak into every later test in the shard")

	def test_teardown_chains_to_super(self):
		"""The reset must not replace the parent teardown (db rollback, user reset)."""
		import inspect

		from hrms.tests.utils import HRMSTestSuite

		source = inspect.getsource(HRMSTestSuite.tearDown)
		self.assertIn("super().tearDown()", source)


class TestReferenceDetailsIgnorePermissionsDokos(FrappeTestCase):
	"""@dokos: get_payment_reference_details and get_reference_details_for_employee must skip
	frappe.has_permission when frappe.flags.ignore_permissions is set, mirroring the guard
	erpnext's own get_reference_details carries (70da7f2bd48). PaymentRequest.create_payment_entry
	sets that flag while booking a payment on the payer's behalf, and EmployeePaymentEntry
	replaces the Payment Entry class site-wide, so every payment (not just employee ones) is
	routed through this dispatcher. A portal Customer reaches their own Sales Order through
	has_website_permission, not the desk frappe.has_permission this checks, so an unconditional
	check throws PermissionError even on the payer's own document — reintroducing this (e.g. by
	copying the still-unconditional upstream frappe/hrms version) silently breaks gateway
	settlement (Payment Entry + Sales Invoice creation) for every portal payer."""

	REFERENCE_DOCTYPE = "Sales Order"
	REFERENCE_NAME = "SO-GUARD-TEST"

	def test_get_payment_reference_details_skips_check_when_ignore_permissions_is_set(self):
		from hrms.overrides import employee_payment_entry

		previous = frappe.flags.ignore_permissions
		frappe.flags.ignore_permissions = True
		try:
			with (
				patch.object(employee_payment_entry.frappe, "has_permission") as mock_has_permission,
				patch.object(
					employee_payment_entry, "get_reference_details", return_value={}
				) as mock_get_reference_details,
			):
				employee_payment_entry.get_payment_reference_details(
					self.REFERENCE_DOCTYPE, self.REFERENCE_NAME, "EUR", "Customer", "_Test Customer"
				)
		finally:
			frappe.flags.ignore_permissions = previous

		# The broken (unconditional) version calls has_permission regardless of the flag and
		# throws PermissionError for a payer with no desk read on their own Sales Order.
		mock_has_permission.assert_not_called()
		mock_get_reference_details.assert_called_once()

	def test_get_payment_reference_details_enforces_check_by_default(self):
		from hrms.overrides import employee_payment_entry

		previous = frappe.flags.ignore_permissions
		frappe.flags.ignore_permissions = False
		try:
			with (
				patch.object(employee_payment_entry.frappe, "has_permission") as mock_has_permission,
				patch.object(employee_payment_entry, "get_reference_details", return_value={}),
			):
				employee_payment_entry.get_payment_reference_details(
					self.REFERENCE_DOCTYPE, self.REFERENCE_NAME, "EUR", "Customer", "_Test Customer"
				)
		finally:
			frappe.flags.ignore_permissions = previous

		# Control: the guard must not swallow the check for ordinary (non-system) callers.
		mock_has_permission.assert_called_once_with(
			self.REFERENCE_DOCTYPE, "read", self.REFERENCE_NAME, throw=True
		)

	@staticmethod
	def _gratuity_ref_doc():
		return frappe._dict(
			doctype="Gratuity",
			amount=100,
			paid_amount=0,
			company_currency="EUR",
			company="_Test Company",
			# stated so the helper never reaches for a live exchange rate
			conversion_rate=1,
		)

	def test_get_reference_details_for_employee_skips_check_when_ignore_permissions_is_set(self):
		from hrms.overrides import employee_payment_entry

		previous = frappe.flags.ignore_permissions
		frappe.flags.ignore_permissions = True
		try:
			with (
				patch.object(employee_payment_entry.frappe, "has_permission") as mock_has_permission,
				patch.object(employee_payment_entry.frappe, "get_doc", return_value=self._gratuity_ref_doc()),
			):
				result = employee_payment_entry.get_reference_details_for_employee(
					"Gratuity", "GRT-GUARD-TEST", "EUR"
				)
		finally:
			frappe.flags.ignore_permissions = previous

		mock_has_permission.assert_not_called()
		self.assertEqual(result.outstanding_amount, 100)

	def test_get_reference_details_for_employee_enforces_check_by_default(self):
		from hrms.overrides import employee_payment_entry

		previous = frappe.flags.ignore_permissions
		frappe.flags.ignore_permissions = False
		try:
			with (
				patch.object(employee_payment_entry.frappe, "has_permission") as mock_has_permission,
				patch.object(employee_payment_entry.frappe, "get_doc", return_value=self._gratuity_ref_doc()),
			):
				employee_payment_entry.get_reference_details_for_employee("Gratuity", "GRT-GUARD-TEST", "EUR")
		finally:
			frappe.flags.ignore_permissions = previous

		mock_has_permission.assert_called_once_with("Gratuity", "read", "GRT-GUARD-TEST", throw=True)


class TestPeopleDocumentsRouteRequiresHR(FrappeTestCase):
	"""@dokos: SEC-020 - The `/people/documents` route must be protected by `requiresHR: true`
	so that only users with HR roles (HR User, HR Manager) can access it. A port or refactor
	that removes the guard would silently expose the administrative People Documents surface
	to regular Employee users."""

	def test_people_documents_route_has_requires_hr(self):
		router_path = os.path.join(os.path.dirname(hrms.__file__), "..", "dokosrh", "src", "router.js")
		with open(router_path, encoding="utf-8") as f:
			content = f.read()

		# Find the PeopleDocuments route definition
		# It should have meta: { requiresHR: true }
		import re

		# Pattern to match the PeopleDocuments route with requiresHR
		pattern = r'path:\s*"/people/documents"[\s\S]*?name:\s*"PeopleDocuments"[\s\S]*?meta:\s*\{[\s\S]*?requiresHR:\s*true'
		match = re.search(pattern, content)
		self.assertIsNotNone(
			match,
			"Route /people/documents must have meta: { requiresHR: true } to protect it from non-HR users",
		)


class TestFrontendTranslationBindingDokos(FrappeTestCase):
	"""@dokos: in the hrms Vue frontend, ``__`` is only exposed to *templates* —
	``translationsPlugin.install`` sets ``app.config.globalProperties.__``, which a
	``<script setup>`` block never sees. A script block must therefore ``inject("$translate")``
	or ``import { __ } from "@/plugins/translationsPlugin"``.

	Upstream PR frappe/hrms#5222 ("wrap strings in translation function", ported as
	ft-pr-5222 / MR !2725) wrapped strings inside the script blocks of
	``views/expense_claim/List.vue`` and ``views/salary_slip/Detail.vue`` without adding
	the import. ``FILTER_CONFIG`` is built at setup time, so the Expense Claim list dies on
	mount with ``ReferenceError: __ is not defined``; the Salary Slip case only fires on the
	PDF-download error path. Neither is visible to a Python test suite or to the bundler,
	so guard the invariant statically over the whole frontend tree.
	"""

	# `__(` not preceded by a word char, `$` or a `.` (so `props.__(`/`i18n.__(` don't count).
	CALL_RE = re.compile(r"(?<![\w$.])__\(")
	BINDING_RE = re.compile(r"(?:const|let|var)\s+__\s*=|import\s*\{[^}]*\b__\b[^}]*\}\s*from")
	SCRIPT_RE = re.compile(r"<script[^>]*>(.*?)</script>", re.S)
	COMMENT_RE = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)

	@staticmethod
	def _frontend_src():
		# hrms/tests/ -> hrms/ -> <app root>/frontend/src
		return os.path.join(os.path.dirname(os.path.dirname(hrms.__file__)), "frontend", "src")

	@classmethod
	def _script_bodies(cls):
		"""Yield (path, script source) for every .vue script block and every .js/.ts module."""
		root = cls._frontend_src()
		for dirpath, _dirnames, filenames in os.walk(root):
			for filename in sorted(filenames):
				if not filename.endswith((".vue", ".js", ".ts")):
					continue
				path = os.path.join(dirpath, filename)
				with open(path, encoding="utf-8") as f:
					text = f.read()
				if filename.endswith(".vue"):
					for match in cls.SCRIPT_RE.finditer(text):
						yield path, match.group(1)
				else:
					yield path, text

	def test_every_script_block_translation_call_has_a_binding(self):
		root = self._frontend_src()
		self.assertTrue(os.path.isdir(root), f"frontend sources not found at {root}")

		unbound = set()
		for path, body in self._script_bodies():
			# Comments carry `__("...")` markers for the POT extractor; they bind nothing.
			code = self.COMMENT_RE.sub("", body)
			if self.CALL_RE.search(code) and not self.BINDING_RE.search(code):
				unbound.add(os.path.relpath(path, root))

		self.assertEqual(
			unbound,
			set(),
			"these frontend script blocks call __() with no binding in scope — they will raise "
			f"ReferenceError at runtime: {sorted(unbound)}. Add "
			'`import { __ } from "@/plugins/translationsPlugin"` or `inject("$translate")`.',
		)

	def test_translations_plugin_exports_the_helper_exactly_once(self):
		"""A second `export const __` (upstream added one while the fork already had it at the
		bottom of the file) is a duplicate top-level declaration: rollup aborts the whole
		frontend build with `Identifier "__" has already been declared`, so `bench build --app
		hrms` — and every CI job that runs it — fails before a single test executes."""
		path = os.path.join(self._frontend_src(), "plugins", "translationsPlugin.js")
		with open(path, encoding="utf-8") as f:
			source = f.read()

		exports = re.findall(r"^export\s+(?:const|let|var)\s+__\b", source, re.M)
		self.assertEqual(
			len(exports),
			1,
			f"translationsPlugin.js declares `export const __` {len(exports)} time(s); exactly one "
			"is required (0 breaks every `import { __ }` call site, 2+ breaks the vite build).",
		)


class TestDokosRHStatusVocabularyDokos(FrappeTestCase):
	"""@dokos: /dokosrh renders every status badge through the fork-only semantic map
	``dokosrh/src/data/statusColors.js``. A status missing from ``BUCKET_OF_STATUS`` falls
	back to a silent gray "neutral" badge — the exact regression that file was written to
	end (its header names Expense Claim's Unpaid/Partly Paid).

	An upstream port that adds a *new* value to a status Select never touches that map, so
	the badge degrades without any test going red: frappe/hrms#5071 (ported as ft-pr-5071 /
	MR !2743) added "Partially Paid" to Expense Claim and left it gray. Guard that the map
	covers the full status vocabulary of the doctypes /dokosrh shows through StatusBadge.
	"""

	# doctype -> the Select field whose values reach StatusBadge (dokosrh/src/data/areas/*).
	STATUS_FIELDS: typing.ClassVar[dict] = {("hr", "expense_claim"): "status"}

	@staticmethod
	def _known_statuses():
		"""The keys of BUCKET_OF_STATUS in the fork-only status colour map."""
		path = os.path.join(
			os.path.dirname(os.path.dirname(hrms.__file__)), "dokosrh", "src", "data", "statusColors.js"
		)
		with open(path, encoding="utf-8") as f:
			source = f.read()

		block = re.search(r"const BUCKET_OF_STATUS = \{(.*?)\n\};", source, re.S)
		assert block, f"BUCKET_OF_STATUS not found in {path} — the status colour map was renamed."
		# Keys are either bare identifiers or quoted strings: `Paid: "positive",`.
		return {
			match.group(1) or match.group(2)
			for match in re.finditer(r'^\t(?:"([^"]+)"|(\w+))\s*:', block.group(1), re.M)
		}

	@classmethod
	def _select_options(cls, module, doctype, fieldname):
		path = os.path.join(os.path.dirname(hrms.__file__), module, "doctype", doctype, f"{doctype}.json")
		with open(path, encoding="utf-8") as f:
			meta = json.load(f)

		for field in meta["fields"]:
			if field.get("fieldname") == fieldname:
				return [option for option in field["options"].split("\n") if option]

		raise AssertionError(f"{doctype}.json has no `{fieldname}` field")

	def test_status_colour_map_covers_every_status_option(self):
		known = self._known_statuses()

		for (module, doctype), fieldname in self.STATUS_FIELDS.items():
			for status in self._select_options(module, doctype, fieldname):
				self.assertIn(
					status,
					known,
					f'"{status}" ({doctype}.{fieldname}) is missing from BUCKET_OF_STATUS in '
					"dokosrh/src/data/statusColors.js — /dokosrh will render it as a gray "
					"neutral badge instead of its semantic colour.",
				)


class TestAfterAppInstallDokos(FrappeTestCase):
	"""@dokos: after_app_install wires lending, lms and helpdesk, not lending only."""

	def test_each_companion_app_is_set_up(self):
		import hrms.setup as setup

		with (
			patch.object(setup, "create_custom_fields") as create_custom_fields,
			patch.object(setup, "add_lending_docperms_to_ess") as add_docperms,
			patch("hrms.integrations.helpdesk.setup_hr_desk") as setup_hr_desk,
		):
			setup.after_app_install("lending")
			create_custom_fields.assert_called_once_with(
				setup.get_salary_slip_loan_fields(), ignore_validate=True
			)
			add_docperms.assert_called_once()

			create_custom_fields.reset_mock()
			setup.after_app_install("lms")
			create_custom_fields.assert_called_once_with(
				setup.get_lms_training_fields(), ignore_validate=True
			)

			setup.after_app_install("helpdesk")
			setup_hr_desk.assert_called_once()


class TestAppsScreenBrandingDokos(FrappeTestCase):
	"""@dokos: the apps-screen entry keeps the Dokos HR branding, not upstream's Frappe HR."""

	def test_apps_screen_entry_uses_dokos_branding(self):
		from hrms.hooks import add_to_apps_screen

		entry = next(app for app in add_to_apps_screen if app["name"] == "hrms")
		self.assertEqual(entry["title"], "HR")
		self.assertEqual(entry["logo"], "/assets/hrms/images/dokos-hr-logo.svg")

	def test_apps_screen_logo_is_shipped(self):
		from hrms.hooks import add_to_apps_screen

		for entry in add_to_apps_screen:
			logo = entry["logo"].removeprefix("/assets/hrms/")
			self.assertTrue(
				os.path.exists(os.path.join(os.path.dirname(hrms.__file__), "public", logo)),
				f"{entry['logo']} is not shipped in hrms/public — broken apps-screen logo.",
			)


class TestExpenseClaimDecisionScopeFlagDokos(FrappeTestCase):
	"""@dokos: `flags.ignore_employee_scope` lifts the employee-scope check on an existing
	Expense Claim (the dokosrh Manager decision workflow), and only on an existing one."""

	def _claim(self, is_new):
		from hrms.hr.doctype.expense_claim import expense_claim

		claim = frappe.new_doc("Expense Claim")
		claim.employee = "EMP-GUARD"
		claim.company = "_Guard Co"
		claim.flags.ignore_employee_scope = True
		patches = (
			patch.object(
				expense_claim.frappe.db, "get_value", return_value=("_Guard Co", "someone-else@example.com")
			),
			patch.object(type(claim), "can_claim_for_others", return_value=False),
			patch.object(type(claim), "is_new", return_value=is_new),
		)
		return claim, patches

	def test_flag_lifts_the_scope_check_on_an_existing_claim(self):
		claim, (p1, p2, p3) = self._claim(is_new=False)
		with p1, p2, p3:
			claim.validate_employee_scope()  # must not raise

	def test_flag_is_inert_on_a_new_claim(self):
		claim, (p1, p2, p3) = self._claim(is_new=True)
		with p1, p2, p3, self.assertRaises(frappe.PermissionError):
			claim.validate_employee_scope()


LEAVE_EMAIL_TEMPLATE_PATH = os.path.join(
	os.path.dirname(hrms.__file__),
	"hr",
	"doctype",
	"leave_application",
	"leave_application_email_template.html",
)


def render_leave_email(status, lang="en"):
	from hrms.setup import LEAVE_APPLICATION_EMAIL_SUBJECT

	context = {
		"name": "HR-LAP-TEST-0001",
		"status": status,
		"employee_name": "Jeanne Martin",
		"leave_type": "Congés payés",
		"from_date": "2026-11-02",
		"to_date": "2026-11-06",
		"total_leave_days": 5,
		"description": "",
	}
	previous_lang = frappe.local.lang
	frappe.local.lang = lang
	try:
		body = frappe.render_template(frappe.read_file(LEAVE_EMAIL_TEMPLATE_PATH), context)
		subject = frappe.render_template(LEAVE_APPLICATION_EMAIL_SUBJECT, context)
	finally:
		frappe.local.lang = previous_lang
	return subject, body


class TestLeaveNotificationTemplateDokos(FrappeTestCase):
	"""@dokos: the shared Leave Application email keeps the fork layout and stays French-safe."""

	def test_template_keeps_the_fork_card_layout(self):
		_subject, body = render_leave_email("Approved")
		self.assertIn("View Leave Application", body)
		self.assertIn("#e6f5ec", body, "fork status badge colours are gone — template clobbered")

	def test_cancellation_has_its_own_wording(self):
		_subject, body = render_leave_email("Cancelled")
		self.assertIn("Leave Application Cancelled", body)
		self.assertNotIn("awaiting review", body)

	def test_subject_is_translated_at_render_time(self):
		subject, _body = render_leave_email("Cancelled", lang="fr")
		self.assertEqual(subject, "Demande de congés HR-LAP-TEST-0001: Annulé")

	def test_template_name_matches_the_notifications_and_is_not_translated(self):
		import hrms.setup as hrms_setup

		with (
			patch.object(hrms_setup, "_", lambda message: f"[fr] {message}"),
			patch.object(hrms_setup, "make_records") as make_records,
		):
			hrms_setup.setup_notifications()

		names = {record["name"] for record in make_records.call_args.args[0]}
		self.assertIn(hrms_setup.LEAVE_APPLICATION_EMAIL_TEMPLATE, names)

		notification_dir = os.path.join(os.path.dirname(hrms.__file__), "hr", "notification")
		for notification in (
			"leave_application_pending_approval",
			"leave_application_status_update",
			"leave_application_cancelled",
		):
			with open(os.path.join(notification_dir, notification, f"{notification}.json")) as f:
				self.assertEqual(json.load(f)["email_template"], hrms_setup.LEAVE_APPLICATION_EMAIL_TEMPLATE)


class TestLeaveNotificationMigrationDokos(FrappeTestCase):
	"""@dokos: the #5178 upgrade patch must not mistake the fork defaults for customizations.

	Otherwise every dokos site gets "(Custom)" clones on the old templates and the standard
	Notifications disabled.
	"""

	def _insert_template(self, response):
		return frappe.get_doc(
			{
				"doctype": "Email Template",
				"name": f"Dokos legacy leave template {frappe.generate_hash(length=8)}",
				"subject": "Leave Approval Notification",
				"response": response,
			}
		).insert(ignore_permissions=True)

	def test_every_fork_default_is_not_customized(self):
		from hrms.patches.v16_0 import migrate_leave_notification_customizations as patch_module

		legacy_dir = patch_module.DOKOS_LEGACY_TEMPLATES_DIR
		filenames = sorted(f for f in os.listdir(legacy_dir) if f.endswith(".html"))
		self.assertEqual(len(filenames), 3)

		for filename in filenames:
			template = self._insert_template(frappe.read_file(os.path.join(legacy_dir, filename)))
			self.assertFalse(patch_module.is_customized(template.name), filename)

		edited = self._insert_template("<p>Our own leave email</p>")
		self.assertTrue(patch_module.is_customized(edited.name))

	def test_old_templates_are_cleaned_under_their_french_names(self):
		from hrms.patches.v16_0 import migrate_leave_notification_customizations as patch_module

		with patch.object(frappe.db, "get_single_value", return_value="fr"):
			names = patch_module.get_old_default_template_names()

		self.assertIn("Leave Approval Notification", names)
		self.assertIn("Notification d'approbation de congés", names)
		self.assertIn("Notification de statut des congés", names)


class TestDokosRHSingleSettingsFieldsDokos(FrappeTestCase):
	"""@dokos: /dokosrh settings sections only list fields that exist on their Single."""

	def test_single_sections_list_existing_fields(self):
		path = os.path.join(
			os.path.dirname(os.path.dirname(hrms.__file__)), "dokosrh", "src", "data", "config.js"
		)
		with open(path, encoding="utf-8") as f:
			source = f.read()

		sections = re.findall(r'kind: "single",\s*doctype: "([^"]+)",\s*fields: \[(.*?)\]', source, re.S)
		self.assertTrue(sections, "no single settings section found in dokosrh/src/data/config.js")
		for doctype, fields in sections:
			meta = frappe.get_meta(doctype)
			for fieldname in re.findall(r'"(\w+)"', fields):
				self.assertTrue(
					meta.has_field(fieldname),
					f"dokosrh/src/data/config.js lists {doctype}.{fieldname}, which no longer exists",
				)


class TestDokosRHOrgChildrenDokos(FrappeTestCase):
	"""The /dokosrh Directory must not depend on helpers of the desk org chart page."""

	def test_org_children_counts_active_descendants(self):
		from hrms.api import dokosrh

		node = frappe._dict(id="EMP-ROOT", name="Root", lft=1, rgt=6)
		with (
			patch.object(dokosrh, "_visible_employee_names", return_value=None),
			patch.object(frappe, "get_all", return_value=[node]),
			patch.object(frappe.db, "count", return_value=2) as count,
		):
			nodes = dokosrh.get_org_children()

		self.assertEqual(nodes[0]["connections"], 2)
		self.assertTrue(nodes[0]["expandable"])
		count.assert_called_once_with("Employee", {"lft": [">", 1], "rgt": ["<", 6], "status": "Active"})


class TestApprovalsRouteAllowsExpenseApprover(FrappeTestCase):
	"""@dokos: the "Mes validations" sidebar entry is visible to Expense Approvers, so the
	`requiresApprover` route guard must let them in too. Without the role check, an Expense
	Approver who opens the page is sent back to Home."""

	def test_requires_approver_guard_checks_expense_approver(self):
		router_path = os.path.join(os.path.dirname(hrms.__file__), "..", "dokosrh", "src", "router.js")
		with open(router_path, encoding="utf-8") as f:
			content = f.read()

		guard = re.search(r"if \(to\.meta\?\.requiresApprover\) \{[\s\S]*?\n\s*\}", content)
		self.assertIsNotNone(guard, "The requiresApprover route guard is missing from router.js")
		self.assertIn('"Expense Approver"', guard.group(0))


class TestHRSetupSidebarPayfitDokos(FrappeTestCase):
	"""@dokos: the HR Setup Sidebar fixture keeps the HR Integrations link in an Integrations section."""

	def test_hr_setup_sidebar_links_hr_integrations(self):
		path = os.path.join(
			os.path.dirname(hrms.__file__), "hr_setup", "sidebar", "hr_setup", "hr_setup.json"
		)
		with open(path) as f:
			items = json.load(f)["items"]
		labels = [item["label"] for item in items]
		self.assertIn("Integrations", labels)
		self.assertIn("hr-integrations", [item.get("link_to") for item in items])
		self.assertLess(labels.index("Integrations"), labels.index("HR Integrations"))


class TestHidePayrollWorkspacesFranceDokos(FrappeTestCase):
	"""@dokos: the France setup hides the Payroll and the Tax & Benefits workspaces."""

	def test_tax_and_benefits_workspace_is_hidden(self):
		from hrms.regional.france.setup import hide_payroll_workspace

		workspaces = frappe.get_all(
			"Workspace", filters={"module": ("in", ("Payroll", "Tax and Benefits"))}, pluck="name"
		)
		self.assertIn("Tax & Benefits", workspaces)
		for workspace in workspaces:
			frappe.db.set_value("Workspace", workspace, "is_hidden", 0)

		hide_payroll_workspace()

		for workspace in workspaces:
			self.assertEqual(frappe.db.get_value("Workspace", workspace, "is_hidden"), 1, workspace)


class TestExpenseClaimReverseGLEntriesDokos(FrappeTestCase):
	"""@dokos: cancelling an Expense Claim reverses the GL Entries actually posted, one
	make_reverse_gl_entries() call per accounting entry number (MR !3243 dropped the import)."""

	def test_reversal_runs_once_per_accounting_entry_number(self):
		import hrms.hr.doctype.expense_claim.expense_claim as expense_claim

		posted = [
			frappe._dict(name="GLE-1", accounting_entry_number="AEN-1"),
			frappe._dict(name="GLE-2", accounting_entry_number="AEN-1"),
			frappe._dict(name="GLE-3", accounting_entry_number="AEN-2"),
		]
		query = MagicMock()
		query.select.return_value = query
		query.where.return_value = query
		query.orderby.return_value = query
		query.for_update.return_value = query
		query.run.return_value = posted
		doc = frappe._dict(doctype="Expense Claim", name="HR-EXP-TEST")

		with (
			patch.object(frappe.qb, "from_", return_value=query),
			patch.object(expense_claim, "make_reverse_gl_entries", create=True) as reverse,
		):
			expense_claim.ExpenseClaim.reverse_gl_entries(doc)

		self.assertTrue(
			hasattr(expense_claim, "make_reverse_gl_entries"),
			"expense_claim.py no longer imports make_reverse_gl_entries",
		)
		self.assertEqual(
			[[entry.name for entry in call.kwargs["gl_entries"]] for call in reverse.call_args_list],
			[["GLE-1", "GLE-2"], ["GLE-3"]],
		)
