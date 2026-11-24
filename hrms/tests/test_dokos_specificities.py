# Copyright (c) 2026, Dokos SAS and Contributors
# License: GNU General Public License v3. See license.txt
"""Regression guard for Dokos-specific (``@dokos`` / ``@lne``) customizations in hrms.

This module asserts the *behaviour* of fork customizations directly, so a future
upstream port or refactor cannot drop them again without a red test.

Coverage catalog — every identified specificity and where it is guarded.
"HERE" = a test in this module; otherwise the existing test file that exercises it,
or "inline // @dokos in <path>" for JS/Vue/HTML behaviour that has no Python test.

Record page
- Expense claims keep the v5 record sections -> HERE (TestRecordPageExpenseSectionsDokos)

French translations
- PayFit translations survive catalog merges and the catalog compiles -> HERE (TestFrenchCatalogDokos)

Employee Advance
- repay_unclaimed_amount_from_salary -> "Paid" status (not "Partially Paid")  -> HERE (TestEmployeeAdvanceDokos)

Leave Application
- get_number_of_leave_days routes through the regional hook (FR jours ouvrables/ouvrés
  bookend counting) instead of a naive date_diff. Recurs on every upstream port that touches
  this function's prologue: PR #4768 inlined it, and MR !2805 (upstream 303c43b, the
  per-leave-application permission escape hatch) hit the very same lines and was merged with
  the conflict markers left in the file  -> HERE (TestLeaveDaysRegionalHookDokos)
- LeaveApplication.validate_leave_overlap delegates to the module-level
  @erpnext.allow_regional validate_leave_overlap(), so the France override (bookend
  expected-working-day overlap detection) is consulted  -> HERE (TestLeaveOverlapRegionalHookDokos)
- get_leave_details falls back to Employment Contract leave types when no allocation exists
  (HR Settings.allocate_leaves_from_contracts); needs the IfNull import that upstream's
  query_builder.functions import line does not carry  -> HERE (TestLeaveDetailsContractAllocationDokos)

Leave Allocation
- validate_leave_allocation_days skips the Leave Type max_leaves_allowed cap when the type has
  "Allow Over Allocation" (18292434d, untagged until then). Upstream PR #5435 (MR !2958) rewrote
  the function and -Xtheirs dropped the bypass  -> HERE (TestLeaveAllocationOverAllocationDokos)

Holiday lists (hrms/utils/holiday_list.py)
- the test helper assign_holiday_list() must override the company's assignment *in effect*
  (latest from_date). Holiday List Assignment is fork-only and a company routinely carries
  several (hrms.tests.test_utils adds a current-year one on top of the 2013 fixture); upstream's
  unordered `limit(1)` swapped the stale one, so the requested list never applied and tests
  relying on it hit the fork-only "Half Day Date cannot be a holiday" check on weekends
  (MR !2821 CI)  -> HERE (TestAssignHolidayListTestHelperDokos)
- the fork-only get_holiday_lists_for_employee() / get_assigned_holiday_lists() return the
  *union* of every Holiday List assigned to the employee or their company, which the France
  leave-day count (regional/france/hr/utils.get_holidays_for_leave_type) needs; the range
  resolver added by upstream PR #5275/#5284 answers a different question and both helpers were
  deleted, leaving a module-level import in hrms/hr/utils.py -> ImportError on the whole app
  -> HERE (TestHolidayListForkHelpersDokos)
- hrms.api.get_holidays_for_employee() lets an employee read their own holidays without Holiday
  List read (self-service via _session_employee), while a colleague's holidays still require
  Holiday List read. Upstream PR #5452 dropped the Holiday List gate for every caller, so the
  -Xtheirs resolution of MR !2974 made colleagues' holidays readable with only Employee read
  -> HERE (TestGetHolidaysForEmployeeSelfServiceDokos)
- LeaveApplication.create_leave_ledger_entry() routes the plain case through the
  @erpnext.allow_regional create_leave_application_ledger_entry(), so the France FIFO rule
  (consume carry-forward N-1 leaves before current-period N ones) runs. The same port replaced
  the call with an unused `args` dict (ruff F841): regional override dead *and* no ledger entry
  written  -> HERE (TestLeaveLedgerRegionalHookDokos)
- get_leaves_for_period sums the recorded ledger value of a Leave Application entry that
  lies wholly inside the period instead of recomputing its days from the dates. The France
  FIFO rule writes *two* entries (CF + new) over the same from/to range for one application,
  so recomputing counts the full leave once per entry (MR !2826, upstream b50980484a)
  -> HERE (TestLeavesForPeriodFifoSplitDokos)

Employee dashboard (overrides/dashboard_overrides.py)
- the Contract connection card resolves through the dynamic party_type/party_name pair
  ("Contract" -> "party_name" in non_standard_fieldnames + the "party_name" dynamic_link),
  because Contract has no `employee` field  -> HERE (TestEmployeeDashboardContractLinkDokos)

Package metadata
- hrms.__version__ stays on the fork's 3.x line; upstream release-bump commits carry a 16.x
  version that must not be replayed onto the fork  -> HERE (TestForkVersionLineDokos)
- hooks.py branding: required_apps = ["erpnext"] (not "frappe/erpnext"), the GitLab
  source_link and the Dokos HR logo / "HR" title on the apps screen. Release-merge ports
  resolved with -Xtheirs put the Frappe HR values back (ddbf6e9b1, then MR !3124)
  -> HERE (TestForkBrandingHooksDokos)

patches.txt
- The trailing `#@dokos` block registers fork-only migrations (hide payroll for France,
  expense-structure migration, employee self-service removal, redundant desktop-icon
  cleanup, ...). A port that appends a new upstream patch by rewriting the file tail can
  drop the whole block (MR !2633, ft-pr-4948, MR !2744 and MR !2905 all did exactly this), so a fresh
  dokos install would never run them  -> HERE (TestPatchesTxtDokosBlock)
- Every entry must resolve to an importable module: a conflict resolution that keeps the
  "ours" side of a patches.txt hunk can drag in a patch line whose module only exists on
  another, unmerged branch (ft-pr-5236 pulled in
  `v16_0.enable_multi_currency_expense_claim_for_existing_users`, which at the time lived
  only on the unmerged ft-pr-5219), and `bench migrate` then dies on the first site
  -> HERE (TestPatchesTxtDokosBlock)
- No entry may be registered twice: a backport whose patches.txt hunk is resolved to the
  develop side re-adds develop patches that the stable branch already lists (MR !3260 put
  three v16_0 appointment-letter/profile patches in twice), and configparser then refuses
  the whole file with DuplicateOptionError, so `bench install-app hrms` fails
  -> HERE (TestPatchesTxtDokosBlock)
- `hrms.patches.dokos.v5_0.sync_permission_type_columns` must stay registered *first* in
  `[post_model_sync]`: it repairs Custom DocPerm / DocPerm / DocShare when a Permission Type
  column is in the meta but missing from the table, which otherwise breaks every patch below
  that saves one of those documents  -> HERE (TestPatchesTxtDokosBlock,
  TestPermissionTypeColumnDriftDokos)

Expense Claim
- ExpenseClaim.set_expense_account() populates the fork-only per-expense-type tax_template
  via the module-level get_tax_template() helper, and expense_claim.js's "Grand total with
  tax included" call pulls the tax accounts through the whitelisted
  get_expense_claim_tax_account() API. Both are dropped wholesale by a port that mirrors
  upstream's expense_claim.py while their call sites survive (MR !2636 backporting commit
  41357569a3 to v5-dev), producing a NameError on every Expense Claim validate and a
  dangling frappe.call target  -> HERE (TestExpenseClaimTaxTemplateDokos)
- ExpenseClaim.validate_employee_scope() honours the `ignore_employee_scope` flag, set by
  dokosrh._decide_request() once _assert_can_approve() has authorised a Manager, but only on
  an existing claim (never on insert). Untagged until upstream 7d4abdba9a (role list derived
  from DocPerms, MR !2963) was cherry-picked with -Xtheirs and dropped it, so a Manager got a
  403 again on approve/reject  -> HERE (TestExpenseClaimEmployeeScopeFlagDokos) +
  hrms/tests/test_fe16_manager_expense_approval.py

Leave Ledger Entry
- process_expired_allocation expiry query: (1) `to_date <= cutoff` boundary, (2) excludes plain
  allocation entries for carry-forward leave types, (3) cutoff honours
  frappe.flags.current_date  -> HERE (TestProcessExpiredAllocationDokos)

Employee master override
- get_timeline_data only counts docstatus=1 attendance in the sidebar heatmap
  -> HERE (TestEmployeeTimelineDokos)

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
- Company.on_update -> overrides.company.sync_default_holiday_list_assignment, which turns
  Company.default_holiday_list into a submitted (fork-only) Holiday List Assignment. Upstream's
  Company.on_update list has no such entry, so a port that appends its own handler to upstream's
  list *replaces* the fork one (MR !2744 swapped it for set_expense_claim_type_accounts)
  -> HERE (TestCompanyHolidayListAssignmentHookDokos)
- Task.after_delete -> employee_boarding_controller.update_task (boarding status refresh
  on task deletion) and File.on_trash -> expense.on_file_deletion (Expense receipt cleanup,
  dokos-only Expense doctype). Both clobbered by the telemetry port ft-pr-4928 rewriting
  the doc_events dict  -> HERE (TestDocEventsHooksDokos)

Employee Self Service
- The user type is deprecated in dokos (removed by remove_employee_self_service). The upstream
  patch add_leave_type_permission_for_ess must no-op when no user relies on it, instead of
  re-saving every Custom DocPerm of the ESS role  -> HERE (TestEssPatchSkippedWithoutEssUsers)

Job Applicant
- the web-form default source ("Website Listing") is installed translated (hrms/setup.py,
  commit f8ce727e5), so it must be looked up and assigned via frappe._() and only if the
  record exists  -> HERE (TestJobApplicantWebFormSourceDokos)

Generated DocType annotations
- the fork generates the ``# begin: auto-generated types`` DF block for ~170 controllers where
  upstream ships ~7. The block sits at the top of the class body, right where a backport's
  conflict hunks land, so "take upstream's class body" deletes it silently (MR !2744 ate the
  HR Settings and Leave Adjustment blocks)  -> HERE (TestGeneratedDocTypeAnnotationsDokos)

DocType JSON `field_order`
- `field_order` is a flat list git merges line-by-line, so a field the fork moved and the port
  also moved is kept *twice* by a clean 3-way merge. Meta.sort_fields does not dedupe: the
  duplicate breaks its `len(field_order) == len(fields)` fast path and the field is then
  appended twice, rendering twice on the form (MR !2744 duplicated Leave Control Panel's
  fork-added `company`)  -> HERE (TestDocTypeFieldOrderIntegrityDokos)

DocType JSON `modified` stamps
- fork JSONs carry stamps newer than upstream's; taking an upstream file wholesale rolls the
  stamp backwards, and frappe.modules.import_file falls back to that stamp whenever it has no
  stored content hash, so the port's own changes can be skipped at migrate time (MR !2744 rolled
  Leave Encashment and Leave Control Panel back from 2026-08-06 to 2026-07-16)
  -> HERE (TestDocTypeJsonModifiedNotRolledBackDokos; also covers print_format/ and
  notification/ JSONs)

Notifications
- the standard "Training Feedback" notification goes to the trained employees
  (receiver_by_document_field = employee_emails) and its message links the Training Event
  through `doc.training_event` (3902ab1bd). Upstream's message uses `message`, `event_link`,
  `location`... which a Notification never receives, so it renders an empty mail. Release
  merges resolved with -Xtheirs put the upstream message back (MR !3179)
  -> HERE (TestTrainingFeedbackNotificationDokos)
- every standard Notification shipped by hrms carries a body: a non-empty JSON `message` or a
  non-empty sibling `<name>.html` template. The v5-dev backport of MR !3170 brought only the
  JSON of the develop-only "Expense Claim Pending Approval" notification (message "", no .html),
  so v5-dev would have mailed approvers an empty email (MR !3189)
  -> HERE (TestStandardNotificationsHaveABodyDokos)

PWA frontend translations (frontend/src)
- translationsPlugin.js exports the bare `__` once, at the end of the module. The fork added
  that export before upstream did (PR #5224 adds an identical one right after
  makeTranslationFunction()); replaying the upstream hunk yields two `export const __`
  declarations and rollup refuses to build the whole PWA
  -> HERE (TestPwaTranslationBindingDokos) + inline // @dokos in
  frontend/src/plugins/translationsPlugin.js
- `__()` is only auto-injected into *templates* (app.config.globalProperties). A port that
  wraps a string living in a <script setup> block or a plain .js module without also adding
  `inject("$translate")` / `import { __ }` compiles fine and throws ReferenceError the moment
  the code path runs (PR #5224 did this in expense_claim/List.vue and salary_slip/Detail.vue)
  -> HERE (TestPwaTranslationBindingDokos)
- expense_claim/List.vue status filter must offer every Expense Claim.status option; the fork
  added "Partially Paid" (7a56d6597) and upstream v16 release merges that predate it drop it
  again (MR !2793)  -> HERE (TestExpenseClaimPwaStatusFilterDokos) + inline // @dokos in
  frontend/src/views/expense_claim/List.vue

Salary Slip print formats
- the Classic / Compact / Detailed print formats show "Total Loan Repayment" (b7bcf900e). An
  upstream release merge built before that cherry-pick takes the older format_data wholesale
  and silently drops the row — and rolls the `modified` stamp back, so print_format JSONs are
  covered by the stamp guard too (MR !2793)
  -> HERE (TestSalarySlipPrintFormatLoanRepaymentDokos, TestDocTypeJsonModifiedNotRolledBackDokos)

- salary_slip.py re-exports SALARY_COMPONENT_VALUES (imported by test_salary_slip, and so by
  every test that builds a holiday list); upstream drops it as unused (MR !2793)
  -> HERE (TestSalarySlipCacheKeyReExportDokos)

- payroll/utils.py keeps its `DocType` / `Extract` query-builder imports, used by the salary
  register filters (get_conditions) and get_years. The "version-16 into hotfix" release merges
  replay an older utils.py that lacks them: ruff flags F821, but nothing fails until the
  report runs (MR !2908)  -> HERE (TestPayrollUtilsQueryBuilderImportsDokos)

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
  (the v5-dev backport ft-pr-5296 / MR !2833 replayed the same loop head again)
  -> HERE (TestEmployeeAttendanceToolLeaveTypeDokos)

Workspaces and sidebars (desk navigation JSON)
- the fork's Workspace JSONs still drive their cards from `links` (Card Break sections named
  by the `card` blocks of `content`); upstream emptied `links` when it moved navigation to
  `sidebar_items`, a field the fork's Workspace does not have. A port that takes upstream's
  `"links": []` leaves every card of the page empty (ft-pr-5349 / MR !2876 wiped the 37 links
  of the Payroll workspace, France Payroll Notice block aside)
  -> HERE (TestWorkspaceNavigationJsonDokos)
- the Payroll workspace keeps the France Payroll Notice custom block and its card sections.
  Upstream's `content` replaces them with onboarding + number cards only, which leaves no card
  for the check above to miss: ft-pr-5389 / MR !2909 dropped the notice, every card and all 35
  links together  -> HERE (TestWorkspaceNavigationJsonDokos.test_payroll_workspace_keeps_fork_layout)
- sidebars live in the app-level hrms/workspace_sidebar/ folder (Workspace Sidebar doctype),
  which Dodock 5.18 imports. Dodock v5-dev (5.55) imports per-module `Sidebar` documents
  instead. hrms ships one per old fixture, inside the fork modules: seven under hr/sidebar/ and
  two under payroll/sidebar/, plus the hrms `Dock` that lists them. One merged sidebar per
  module (MR !3185) put every HR area in one long menu. A `<module>/sidebar/` folder for a
  module hrms does not have comes from upstream: resolving its "deleted by us" conflict as
  "theirs" adds files for modules hrms does not have (MR !2876 added seven)
  -> HERE (TestWorkspaceNavigationJsonDokos)
- hooks.py has no `code_only_modules`. Upstream's {"HR": ["HR Setup"]} only works with its
  module split: on the fork it removed the HR module, and with it every HR sidebar, from the
  desk navigation. The HR app icon opened /desk/hr-setup under the previous app's sidebar
  -> HERE (TestWorkspaceNavigationJsonDokos.test_hr_module_is_navigable)

Test bootstrap (hrms/tests/utils.py)
- HRMSTestSuite.tearDown resets frappe.flags.current_date / current_datetime, the Dodock-only
  time-travel flags frappe.utils.today()/nowdate() honour. Whole modules set them per test and
  never clean up, so the reset lives in the base class. Upstream's HRMSTestSuite body is a bare
  `pass`; a port that replays it to add helpers drops the tearDown, the flag leaks across the
  runner shard and every date-sensitive suite downstream turns red (ft-pr-5287 / MR !2803 broke
  13 tests this way in modules it never touched; its v5-dev backport ft-pr-5296 / MR !2833
  did it again, breaking the leave encashment suite). Upstream later gave the class its own
  tearDown (local cache clearing, ft-commit-cd131589403eef / MR !2925), whose replay overwrote
  the reset while keeping a tearDown in place: both must coexist
  -> HERE (TestHRMSTestSuiteTearDownDokos)
- test_monthly_attendance_sheet picks the leave-backed half day with get_first_working_day(),
  which skips weekends as well as holidays; upstream's is_holiday()-only loop lands on a weekly
  off in some months (ft-pr-5343 / MR !2875 replayed it)
  -> inline # @dokos in hrms/hr/report/monthly_attendance_sheet/test_monthly_attendance_sheet.py

Desk navigation (hrms/workspace_sidebar, hrms/desktop_icon)
- v5 ships its sidebars as app-level "Workspace Sidebar" files and its module tiles as
  "Desktop Icon" files, under the two modules of modules.txt (HR, Payroll). Upstream develop
  moved to per-module `<module>/sidebar/` "Sidebar" files and a `dock/` "Dock" file, doctypes
  the v5 framework did not have. Dodock v5-dev now imports an app-rooted `dock/` and
  `<module>/sidebar/`. hrms ships one Sidebar per fork module (HR, Payroll) and no Dock:
  upstream's Dock links to Sidebars of modules hrms does not have (HR Setup, Leaves, ...). A backport that edits those files
  conflicts as "deleted by us" and the automatic resolution re-creates them whole
  (ft-pr-5343 / MR !2875 added ten, in eight directories that are not modules; ft-pr-5389 /
  MR !2909 added the Dock plus 70 workspace, sidebar and onboarding files in those directories;
  ft-pr-5406 / MR !2951 re-created the Dock to point its nine items at the soft icons)
  -> HERE (TestWorkspaceNavigationJsonDokos.test_no_upstream_module_level_sidebar_documents,
  test_no_upstream_dock_document)
- modules.txt stays on HR + Payroll, and every Workspace lives under one of those two module
  folders. Upstream's module split (#4818 / #5160: HR Setup, Tenure, Leaves, ... as modules,
  each owning its workspace) relies on the framework creating the Module Def rows on migrate,
  which Dodock v5 does not do, and on `sidebar_items`; the fork's France payroll hiding and
  desktop-icon patches also key on the two modules. ft-pr-5324 / MR !2877 replayed the split
  (eight new modules, the hr/ and payroll/ workspaces deleted and re-created elsewhere)
  -> HERE (TestWorkspaceNavigationJsonDokos.test_modules_stay_hr_and_payroll)

DocType JSON vs controller
- every field a controller's auto-generated type block declares must exist in its DocType
  JSON: a conflict resolution that takes upstream's JSON drops fork-only fields while the
  controller still reads them (ft-pr-5324 / MR !2877 dropped Leave Type's `is_compensatory`
  and the `@dokos` period_* fields -> AttributeError in LeaveType.validate before any test
  ran)  -> HERE (TestDocTypeJsonCoversControllerFieldsDokos)

Employee document vault
- the dokos vault is the standalone doctype Employee Vault Document, with row-level
  permission hooks and a daily expiry reminder. Upstream PR #5628 (ft-pr-5628 / MR !3216,
  and again in ft-pr-5668 / MR !3225) added a child table named Employee Document, the
  vault's former name; the -Xtheirs port overwrote the vault with it and every vault import
  crashed. Employee Document Type keeps the dokos fields (side, retention_months) next to
  upstream's is_required and has_number  -> HERE (TestEmployeeVaultDocumentDokos)

setup.py disable / enable hooks
- hooks.py registers before_disable / after_enable, which hide and show the app's custom
  fields, property setters and docperms (get_customizations). Upstream has neither; the
  ft-pr-5668 / MR !3225 conflict resolution on setup.py deleted all four functions while
  hooks.py kept pointing at them  -> HERE (TestAppDisableHooksDokos)

dokosrh.py lazy imports
- dokosrh imports many helpers inside functions, so a missing name only fails when the
  endpoint runs. ft-pr-5668 / MR !3225 (upstream #5535) rewrote the desk Organizational
  Chart page without get_connections, which get_org_children imported (the Directory org
  chart). The count now lives in dokosrh as _count_active_reports
  -> HERE (TestDokosRHLazyImportsResolveDokos)
"""

import importlib.util
import json
import os
import re
import unittest
from typing import ClassVar
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import getdate

import hrms
import hrms.api as hrms_api
import hrms.hr.doctype.department_approver.department_approver as department_approver
import hrms.hr.doctype.job_applicant.job_applicant as job_applicant
import hrms.hr.doctype.leave_application.leave_application as leave_application
import hrms.hr.doctype.leave_ledger_entry.leave_ledger_entry as leave_ledger_entry
import hrms.hr.report.vehicle_expenses.vehicle_expenses as vehicle_expenses
import hrms.overrides.employee_master as employee_master
import hrms.patches.dokos.v5_0.sync_permission_type_columns as sync_permission_type_columns
import hrms.patches.v15_0.add_leave_type_permission_for_ess as add_leave_type_permission_for_ess


def _as_date(value):
	"""Best-effort coercion of a bound SQL parameter to a date, for comparing query values
	whose driver-level type (str/date/datetime) isn't guaranteed."""
	try:
		return getdate(value)
	except Exception:
		return None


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
	wired in hooks.py). A port that mirrors upstream (e.g. the permission-check PR #4768)
	inlines `number_of_days = date_diff(to_date, from_date) + 1` and silently bypasses the
	regional calculation, breaking FR leave-day counts.

	MR !2805 (upstream 303c43b) added a `leave_application` permission parameter to the same
	prologue; the conflict was "resolved" by keeping upstream's inlined date_diff (and the
	conflict markers). Any port touching this prologue must keep validate_leave_access()
	*and* the regional hook call."""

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


class TestEmployeeVaultDocumentDokos(FrappeTestCase):
	"""@dokos: the vault and upstream's Employee Document child table must stay two doctypes.
	ft-pr-5628 and ft-pr-5668 overwrote the vault, then named Employee Document, with
	upstream's child table."""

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

	def test_pre_model_sync_rename_patch_registered(self):
		"""The vault rename must run before the model sync creates upstream's child table."""
		path = os.path.join(os.path.dirname(hrms.__file__), "patches.txt")
		with open(path, encoding="utf-8") as f:
			entries = [line.split("#")[0].strip() for line in f]
		pre_model_sync = entries[: entries.index("[post_model_sync]")]
		self.assertIn("hrms.patches.dokos.v5_0.rename_employee_document_to_vault", pre_model_sync)


class TestAppDisableHooksDokos(FrappeTestCase):
	"""@dokos: hooks.py wires before_disable / after_enable to hrms.setup, which hide and show
	the app's customizations. ft-pr-5668 (MR !3225) deleted them from setup.py while the hooks
	stayed, so disabling or enabling the app raised an AttributeError."""

	def test_disable_hooks_resolve(self):
		for hook in ("before_disable", "after_enable"):
			for path in frappe.get_hooks(hook, app_name="hrms"):
				self.assertTrue(callable(frappe.get_attr(path)), f"{hook} hook {path} does not resolve")

	def test_customizations_cover_custom_fields_and_docperms(self):
		from hrms.setup import get_customizations

		customizations = get_customizations()
		self.assertEqual(set(customizations), {"Custom Field", "Property Setter", "Custom DocPerm"})
		self.assertIn("Employee", {row["dt"] for row in customizations["Custom Field"]})
		self.assertTrue(customizations["Custom DocPerm"])


class TestDokosRHLazyImportsResolveDokos(FrappeTestCase):
	"""@dokos: every `from hrms... import name` in hrms/api/dokosrh.py, including the ones inside
	functions, must resolve. A lazy import only fails when its endpoint runs: ft-pr-5668
	(MR !3225) removed organizational_chart.get_connections, still imported by get_org_children."""

	def test_function_level_imports_resolve(self):
		import ast

		import hrms.api.dokosrh as dokosrh

		with open(dokosrh.__file__, encoding="utf-8") as f:
			tree = ast.parse(f.read())

		for node in ast.walk(tree):
			if not isinstance(node, ast.ImportFrom) or not (node.module or "").startswith("hrms."):
				continue
			module = importlib.import_module(node.module)
			for alias in node.names:
				self.assertTrue(
					hasattr(module, alias.name),
					f"dokosrh.py line {node.lineno}: {node.module} has no {alias.name}",
				)


class TestLeaveOverlapRegionalHookDokos(FrappeTestCase):
	"""@dokos: LeaveApplication.validate_leave_overlap must *delegate* to the module-level
	validate_leave_overlap(), which is decorated @erpnext.allow_regional and remapped by
	hooks.py to hrms.regional.france.hr.utils.validate_leave_overlap. The France version
	detects overlaps against the bookend expected-working-days (so a Friday→Monday leave
	conflicts with a Saturday one) instead of the raw from/to dates.

	The version-16 port (upstream PR #4851) inlined upstream's body straight into the method,
	which compiles and passes upstream tests while leaving the regional override — and its
	hooks.py wiring — dead code."""

	def test_method_delegates_to_regional_module_function(self):
		doc = frappe.new_doc("Leave Application")
		doc.employee = "EMP-TEST"
		doc.from_date = "2026-01-01"
		doc.to_date = "2026-01-05"

		sentinel = []
		with patch.object(leave_application, "validate_leave_overlap", side_effect=sentinel.append):
			doc.validate_leave_overlap()

		# The inlined version issues its own SQL and never touches the module-level function,
		# so `sentinel` would stay empty and the regional override would never run.
		self.assertEqual(len(sentinel), 1, "validate_leave_overlap() was not delegated to")
		self.assertIs(sentinel[0], doc)

	def test_module_function_is_regional_dispatchable(self):
		# allow_regional wraps the function; the hooks.py override target must stay resolvable.
		from hrms import hooks

		self.assertEqual(
			hooks.regional_overrides["France"][
				"hrms.hr.doctype.leave_application.leave_application.validate_leave_overlap"
			],
			"hrms.regional.france.hr.utils.validate_leave_overlap",
		)


class TestEmployeeDashboardContractLinkDokos(FrappeTestCase):
	"""@dokos: the Employee dashboard shows a Contract connection card (commit 18e8b2f5d).
	Contract has no `employee` field — it points at the Employee through the dynamic
	party_type/party_name pair — so the card only resolves if both the non_standard_fieldnames
	entry and the party_name dynamic_link are registered. A port replaying an older upstream
	dashboard_overrides drops the two mappings but keeps the card, leaving a broken link."""

	def test_contract_card_has_its_dynamic_link_mapping(self):
		from hrms.overrides.dashboard_overrides import get_dashboard_for_employee

		data = get_dashboard_for_employee(
			{"transactions": [], "non_standard_fieldnames": {}, "internal_links": {}}
		)

		carded = {item for group in data["transactions"] for item in group["items"]}
		self.assertIn("Contract", carded)
		self.assertEqual(data["non_standard_fieldnames"].get("Contract"), "party_name")
		self.assertEqual(data["dynamic_links"].get("party_name"), ["Employee", "party_type"])


class TestForkVersionLineDokos(FrappeTestCase):
	"""@dokos: dokos/hrms versions on its own 3.x line. Upstream's "chore(release): Bumped to
	Version 16.x" commits are pure noise for the fork, and replaying them (as the version-16
	port did) rewrites hrms.__version__ to 16.x — which silently breaks version gating,
	`bench version`, and Dokos Cloud release-group resolution."""

	def test_version_stays_on_fork_line(self):
		import hrms

		major = hrms.__version__.split(".")[0]
		self.assertNotEqual(
			major, "16", f"hrms.__version__ was clobbered with an upstream version: {hrms.__version__}"
		)


class TestForkBrandingHooksDokos(FrappeTestCase):
	"""@dokos: hooks.py carries the fork's identity. Upstream release merges replayed with
	-Xtheirs rewrite it to Frappe HR (required_apps "frappe/erpnext", GitHub source link,
	frappe-hr-logo.svg, "Frappe HR" title), which points the apps screen at a logo the fork
	does not ship and declares a dependency name Dokos Cloud cannot resolve."""

	def test_hooks_keep_dokos_branding(self):
		from hrms import hooks

		self.assertEqual(hooks.required_apps, ["erpnext"])
		self.assertIn("gitlab.com/dokos/hrms", hooks.source_link)
		self.assertEqual(hooks.app_logo_url, "/assets/hrms/images/dokos-hr-logo.svg")

		apps_screen = hooks.add_to_apps_screen[0]
		self.assertEqual(apps_screen["logo"], "/assets/hrms/images/dokos-hr-logo.svg")
		self.assertEqual(apps_screen["title"], "HR")


class TestProcessExpiredAllocationDokos(FrappeTestCase):
	"""@dokos: process_expired_allocation's expiry query carries three fork specificities that
	query-builder refactors keep reverting to upstream (branch ft-pr-4920/v5-dev MR !2457, then
	again ft-pr-4990/v5-dev):
	  1. `to_date <= <cutoff>` (not `<`) so carry-forward entries expire on the first day of the
	     new period.
	  2. a `NOT (is_carry_forward = 0 AND leave_type IN <carry-forward types>)` clause that
	     excludes plain allocation entries for CF leave types — their remainder is carried
	     forward to the next allocation, not expired.
	  3. the cutoff date is `getdate(frappe.flags.current_date or today())`, honouring the
	     test flag, not a bare `today()`.
	The function is now built with frappe.qb, so the guard inspects the SQL the builder hands to
	frappe.db.sql — written to accept both the raw-SQL and the query-builder rendering, so it
	survives the *next* refactor too."""

	@staticmethod
	def _squash(query: str) -> str:
		"""Strip backticks/quotes and all whitespace so raw SQL and query-builder output compare."""
		return re.sub(r"[\s`\"]+", "", query).lower()

	def _capture_expiry_query(self, flag_date):
		calls = []

		def fake_sql(query, values=None, *args, **kwargs):
			calls.append((query, values))
			return []

		previous = frappe.flags.current_date
		try:
			frappe.flags.current_date = flag_date
			with patch.object(leave_ledger_entry.frappe.db, "sql", side_effect=fake_sql):
				leave_ledger_entry.process_expired_allocation()
		finally:
			frappe.flags.current_date = previous

		# Isolate the expiry query among any other sql calls the function triggered.
		# (String literals are parameterized by the query builder, so match on the table only.)
		expiry = [(q, v) for q, v in calls if "NOT EXISTS" in q.upper() and "tabLeave Ledger Entry" in q]
		self.assertTrue(expiry, "process_expired_allocation did not issue its expiry query")
		return expiry[0]

	def test_expiry_query_keeps_dokos_specificities(self):
		# A cutoff far from today() so a bare today() would produce a different param.
		flag_date = "2020-06-15"
		query, values = self._capture_expiry_query(flag_date)
		squashed = self._squash(query)

		# (1) inclusive boundary — the reverted version used `to_date` < <cutoff>
		self.assertIn("to_date<=", squashed, "the `to_date <= cutoff` boundary was reverted to `<`")
		self.assertIsNone(re.search(r"to_date<[^=]", squashed), "an exclusive `to_date <` comparison is back")

		# (2) plain allocations of carry-forward leave types are excluded
		self.assertRegex(
			squashed,
			r"not\([^)]*is_carry_forward=0and[^)]*leave_typein\(select.*?is_carry_forward=1",
			"the NOT (is_carry_forward = 0 AND leave_type IN <CF types>) exclusion was dropped",
		)

		# (3) cutoff honours frappe.flags.current_date, not a bare today().
		# The date reaches the driver either inlined in the SQL or as a bound parameter.
		bound = list(values.values()) if isinstance(values, dict) else list(values or [])
		self.assertTrue(
			str(getdate(flag_date)) in query or getdate(flag_date) in [_as_date(v) for v in bound],
			"the expiry cutoff ignored frappe.flags.current_date",
		)


class TestLeaveDetailsContractAllocationDokos(FrappeTestCase):
	"""@dokos: get_leave_details() falls back to the employee's Employment Contract leave types
	when HR Settings.allocate_leaves_from_contracts is on and no Leave Allocation exists yet
	(the first month of a contract). That fork-only block filters on
	`IfNull(EC.relieving_date, "3999-12-31") >= date`, so the module must keep importing IfNull.

	Query-builder ports (ft-pr-4990/v5-dev) rewrite the import line from
	`frappe.query_builder.functions` for the symbols *they* need and drop IfNull, which the
	upstream file never uses. Nothing fails at import time — the block only runs on a site with
	the setting enabled, and then raises NameError."""

	def test_ifnull_is_available_for_the_contract_fallback(self):
		import inspect

		self.assertTrue(
			hasattr(leave_application, "IfNull"),
			"IfNull import dropped — the @dokos Employment Contract leave fallback raises NameError",
		)
		# ...and the fallback still uses it (so the import isn't just dead weight).
		source = inspect.getsource(leave_application.get_leave_details)
		self.assertIn("IfNull(EC.relieving_date", source)


class TestJobApplicantWebFormSourceDokos(FrappeTestCase):
	"""@dokos: dokos installs the Job Applicant Source fixtures *translated*
	(`frappe._("Website Listing")` in hrms/setup.py, commit f8ce727e5), so on a non-english
	site the record is named e.g. "Annonce sur le site web" — "Website Listing" simply does
	not exist. Upstream's web-form default (`self.source = "Website Listing"`, ported by the
	`chore: resolve conflicts` commit) hardcodes the english label and makes every web-form
	application fail link validation. The fork mirrors Employee Referral ->
	create_job_applicant: translate the label and only assign it if the record exists."""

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
	delete_upload_attendance_doctype), the fork patches silently vanish from the registry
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
		"hrms.patches.dokos.v5_0.sync_permission_type_columns",
		"hrms.patches.dokos.v5_0.merge_employee_document_type_fields",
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

	def test_every_patch_entry_is_importable(self):
		"""@dokos: a patches.txt entry whose module does not exist kills `bench migrate` on
		every site. Conflict resolutions on the file tail (where the #@dokos block lives) are
		the usual source: ft-pr-5236 kept the "ours" side of a hunk and dragged in
		v16_0.enable_multi_currency_expense_claim_for_existing_users, a patch that only exists
		on the unmerged ft-pr-5219 branch."""
		for entry in self._entries():
			if not entry or entry.startswith("[") or entry.startswith("execute:"):
				continue

			self.assertIsNotNone(
				importlib.util.find_spec(entry),
				f"patches.txt registers {entry}, but that module does not exist.",
			)

	def test_no_patch_entry_registered_twice(self):
		"""@dokos: frappe reads patches.txt with configparser, which rejects a duplicate entry
		in a section and aborts the install. Backports resolved to the develop side of the
		file tail (MR !3260) re-add develop patches that the stable branch already lists."""
		patches = [
			entry
			for entry in self._entries()
			if entry and not entry.startswith("[") and not entry.startswith("execute:")
		]
		duplicates = sorted({entry for entry in patches if patches.count(entry) > 1})

		self.assertFalse(duplicates, f"patches.txt registers these patches twice: {duplicates}")

	def test_dokos_block_present(self):
		patches_txt = os.path.join(os.path.dirname(hrms.__file__), "patches.txt")
		content = open(patches_txt).read()

		matches = re.findall(r"^#@dokos$", content, flags=re.MULTILINE)
		self.assertEqual(len(matches), 2, "the #@dokos ... #@dokos block markers must appear exactly twice")

		block = content.split("#@dokos")[1]
		for patch_module in self.DOKOS_PATCHES:
			if patch_module == self.REPAIR_PATCH:
				continue  # registered in [post_model_sync], not the trailing #@dokos block
			self.assertIn(patch_module, block, f"{patch_module} missing from the #@dokos block")


class _SQLCaptureMixin:
	"""Run a callable with frappe.db.sql stubbed out, returning every query it issued.

	The query builder hands its rendered SQL to frappe.db.sql, so this works for both the
	raw-SQL and the frappe.qb rendering of a call site — a guard written this way survives
	the *next* query-builder refactor instead of going blind.
	"""

	@staticmethod
	def _capture(fn, responder=None):
		"""Return [(query, bound values), ...]. String literals are parameterized by the query
		builder, so a guard on a *value* must look at the bindings, not the SQL text."""
		calls = []

		def fake_sql(query, values=None, *args, **kwargs):
			calls.append((query, values))
			return responder(query) if responder else []

		with patch.object(frappe.db, "sql", side_effect=fake_sql):
			fn()

		return calls

	@staticmethod
	def _squash(query: str) -> str:
		return re.sub(r"[\s`\"]+", "", query).lower()

	@staticmethod
	def _bound(values) -> list:
		if isinstance(values, dict):
			return list(values.values())
		return list(values or [])


class TestDocstatusFiltersDokos(FrappeTestCase, _SQLCaptureMixin):
	"""@dokos: two queries carry a `docstatus = 1` filter upstream does not have, so cancelled
	and draft records stop leaking into user-facing figures:
	  1. employee_master.get_timeline_data — the Employee attendance heatmap (commit 127f7dc70);
	  2. vehicle_expenses.get_service_expense — the Vehicle Expenses report (commit 493ad0132).
	Neither carries a `@dokos` marker, so a query rewrite mirroring upstream (the frappe.db.sql
	-> frappe.qb conversion of ft-pr-5045) drops them with nothing to grep for. Only the
	behaviour discriminates it."""

	def test_attendance_heatmap_counts_submitted_attendance_only(self):
		def call():
			with (
				patch.object(employee_master.frappe, "has_permission", return_value=True),
				patch(
					"frappe.desk.notifications.get_open_count",
					return_value={"count": []},
				),
			):
				employee_master.get_timeline_data("Employee", "EMP-TEST")

		heatmap = [q for q, _v in self._capture(call) if "tabAttendance" in q]
		self.assertTrue(heatmap, "get_timeline_data did not issue its attendance query")
		self.assertIn(
			"docstatus=1",
			self._squash(heatmap[0]),
			"the @dokos docstatus filter is gone — cancelled attendance is back in the heatmap",
		)

	def test_service_expense_sums_submitted_vehicle_logs_only(self):
		calls = self._capture(lambda: vehicle_expenses.get_service_expense("VLOG-TEST"))

		self.assertTrue(calls, "get_service_expense did not issue a query")
		self.assertIn(
			"docstatus=1",
			self._squash(calls[0][0]),
			"the @dokos docstatus filter is gone — draft/cancelled logs are summed again",
		)


class TestDepartmentApproverDokos(FrappeTestCase, _SQLCaptureMixin):
	"""@dokos: get_approvers() only offers *enabled* users as approvers (`User.enabled = 1`,
	commit 1de827c32); upstream happily proposes disabled ones. The department query returns
	`as_list` rows, so the approver lookup must compare `parent == d[0]` — comparing against
	the row `d` itself renders a list into the SQL and blows up. Both details are untagged and
	sit in exactly the block query-builder ports rewrite."""

	DEPARTMENT = "_Test Guard Department"

	def _capture_approver_query(self):
		def responder(query):
			# feed the department lookup one row so the approver block below actually runs
			if "tabDepartment" in query and "tabDepartment Approver" not in query:
				return [[self.DEPARTMENT]]
			return []

		def call():
			with (
				patch.object(
					department_approver.frappe,
					"get_value",
					return_value=frappe._dict(
						employee_name="Test",
						department=self.DEPARTMENT,
						leave_approver=None,
						expense_approver=None,
						shift_request_approver=None,
					),
				),
				patch.object(
					department_approver.frappe.db, "get_value", return_value=frappe._dict(lft=1, rgt=2)
				),
			):
				# no approver is found, so the function ends by throwing — that is expected here
				with self.assertRaises(frappe.ValidationError):
					department_approver.get_approvers(
						"User", "", "name", 0, 20, {"employee": "EMP-TEST", "doctype": "Leave Application"}
					)

		approver = [c for c in self._capture(call, responder=responder) if "tabDepartment Approver" in c[0]]
		self.assertTrue(approver, "get_approvers did not issue its Department Approver query")
		return approver[0]

	def test_only_enabled_users_are_offered_as_approvers(self):
		query, _values = self._capture_approver_query()
		self.assertIn(
			"enabled=1",
			self._squash(query),
			"the @dokos `User.enabled = 1` filter is gone — disabled users are proposed again",
		)

	def test_department_rows_are_matched_by_their_first_column(self):
		# `for d in department_list` iterates as_list rows: the filter must use d[0], not d.
		# The department name reaches the driver as a bound parameter either way, but comparing
		# against the row itself renders an array literal — `parent`=[%(param1)s] — which is
		# not valid SQL, so the rendering is what discriminates the bug.
		query, values = self._capture_approver_query()
		squashed = self._squash(query)

		self.assertIn(
			self.DEPARTMENT,
			self._bound(values),
			f"the department never reached the query (bound values: {self._bound(values)!r})",
		)
		self.assertRegex(
			squashed,
			r"\.parent=%\(",
			"the department row was not unwrapped with d[0] — a list was rendered into the SQL",
		)


class TestNoConflictMarkersDokos(FrappeTestCase):
	"""@dokos: forktool ports upstream commits by cherry-picking them, and a conflicted pick is
	committed with its `# Conflicts:` block intact. Leaving the `<<<<<<< HEAD` / `>>>>>>>`
	markers in a source file makes the whole module unimportable — on ft-pr-5045 that happened
	to payroll_entry.py, taking every Payroll Entry code path with it. Nothing in the normal
	test suite necessarily imports the affected module, so guard the tree itself."""

	SCANNED_SUFFIXES = (".py", ".js", ".ts", ".vue", ".json", ".html", ".css", ".md", ".txt")
	SKIPPED_DIRS: ClassVar[set] = {".git", "node_modules", "__pycache__", "dist", ".venv", "locale"}

	def test_no_unresolved_conflict_markers_in_the_app(self):
		app_root = os.path.dirname(os.path.dirname(os.path.abspath(hrms.__file__)))
		offenders = []

		for dirpath, dirnames, filenames in os.walk(app_root):
			dirnames[:] = [d for d in dirnames if d not in self.SKIPPED_DIRS]
			for filename in filenames:
				if not filename.endswith(self.SCANNED_SUFFIXES):
					continue
				path = os.path.join(dirpath, filename)
				try:
					with open(path, encoding="utf-8") as f:
						for lineno, line in enumerate(f, start=1):
							if line.startswith("<<<<<<< ") or line.startswith(">>>>>>> "):
								offenders.append(f"{os.path.relpath(path, app_root)}:{lineno}")
				except (OSError, UnicodeDecodeError):
					continue

		self.assertEqual(
			offenders, [], "unresolved merge-conflict markers committed at: " + ", ".join(offenders)
		)


class TestDocTypeFieldOrderIntegrityDokos(FrappeTestCase):
	"""@dokos: a DocType JSON's `field_order` is a flat list that git merges line-by-line with
	no idea it is a *set*. When the fork moved a field and the upstream port moved the same
	field somewhere else, a clean (unconflicted!) 3-way merge keeps *both* lines — MR !2744
	did exactly that to Leave Control Panel, whose fork-added `company` field ended up listed
	once after `dates_based_on` (fork position) and once after `leave_period` (upstream's
	form cleanup).

	This is silent: nothing warns, and `frappe.model.meta.Meta.sort_fields` does not dedupe.
	It only takes its `len(field_order) == len(self.fields)` fast path when the counts match,
	which a duplicate breaks; it then falls through to `_update_fields_based_on_order()`, which
	walks `field_order` and appends `self._fields[fieldname]` per entry — so the duplicated
	DocField is appended twice and the field renders twice on the form. Leave Control Panel is
	the fork's bulk leave-assignment entry point (leave_policy.js routes "Bulk Assignment"
	there), so the double-render lands on a fork path.

	Only *duplicates* are asserted: a `field_order` entry with no matching field definition is
	dropped by sort_fields' `if fieldname in self._fields` filter and cannot double-render.

	Guard the whole tree: this is a merge artifact, not a Leave Control Panel bug."""

	def test_no_doctype_json_has_a_duplicated_field(self):
		import json

		app_root = os.path.dirname(os.path.dirname(os.path.abspath(hrms.__file__)))
		offenders = []

		for dirpath, dirnames, filenames in os.walk(app_root):
			dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules", "__pycache__"}]
			if os.sep + "doctype" + os.sep not in dirpath + os.sep:
				continue
			for filename in filenames:
				if not filename.endswith(".json"):
					continue
				path = os.path.join(dirpath, filename)
				try:
					with open(path, encoding="utf-8") as f:
						data = json.load(f)
				except (OSError, ValueError):
					continue
				if not isinstance(data, dict) or data.get("doctype") != "DocType":
					continue

				relpath = os.path.relpath(path, app_root)
				field_order = data.get("field_order") or []
				fieldnames = [f.get("fieldname") for f in data.get("fields") or []]

				for label, names in (("field_order", field_order), ("fields", fieldnames)):
					seen = set()
					for name in names:
						if name in seen:
							offenders.append(f"{relpath}: {label} lists {name!r} twice")
						seen.add(name)

		self.assertEqual(
			offenders,
			[],
			"DocType JSON field list corrupted by a line-wise merge (the field renders twice): "
			+ "; ".join(offenders),
		)


class TestDocEventsHooksDokos(FrappeTestCase):
	"""@dokos: two fork-only doc_events wirings that upstream ports rewriting the
	doc_events dict (e.g. the telemetry port of PR #4928 / #4941) tend to clobber,
	because upstream's dict has neither entry:
	  1. Task.after_delete -> update_task, so deleting an onboarding/separation task
	     refreshes the employee boarding status (commit 88151bc4d).
	  2. File.on_trash -> expense.on_file_deletion, so deleting the receipt File of a
	     (dokos-only) Expense clears its receipt/amount/expense_type (commit 162931b37).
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


class TestExpenseClaimTaxTemplateDokos(FrappeTestCase):
	"""@dokos: Expense Claims carry a fork-only per-expense-type tax_template (not present
	upstream). set_expense_account() populates it via the module-level get_tax_template()
	helper, and the Desk form pulls the resulting tax accounts through the whitelisted
	get_expense_claim_tax_account() API (expense_claim.js's "Grand total with tax included"
	frappe.call). A port that mirrors upstream's expense_claim.py can delete both wholesale
	while their call sites survive (MR !2636 backporting commit 41357569a3 to v5-dev):
	set_expense_account() still calls get_tax_template() (NameError on every Expense Claim
	validate) and expense_claim.js still calls get_expense_claim_tax_account over frappe.call
	(dangling method, silent failure on the Desk form whenever the company changes)."""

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


class TestPwaTranslationBindingDokos(FrappeTestCase):
	"""@dokos: the PWA translation helper is a fork/upstream divergence hotspot.

	Two failure shapes, both introduced by porting frappe/hrms PR #5224 (MR !2726):

	1. The fork already exported the bare ``__`` from ``translationsPlugin.js`` — at the end
	   of the module — so that plain ``.js`` helpers (``utils/*``) can translate outside a Vue
	   setup scope. Upstream later added the same export right after
	   ``makeTranslationFunction()``. Replaying that hunk leaves two ``export const __``
	   declarations, and rollup fails the *entire* ``bench build --app hrms``.

	2. ``__`` is installed on ``app.config.globalProperties``, which resolves it in
	   **templates only**. Wrapping a string that lives in a ``<script setup>`` block (or in a
	   plain ``.js`` module) without also binding ``__`` there — ``inject("$translate")`` for
	   components, ``import { __ } from "@/plugins/translationsPlugin"`` for modules — builds
	   cleanly and raises ``ReferenceError: __ is not defined`` when the path runs.

	Neither is reachable from a Python code path, so scan the sources.
	"""

	SKIPPED_DIRS: ClassVar[set] = {"node_modules", "dist", "__pycache__"}
	SCRIPT_BLOCK = re.compile(r"<script\b[^>]*>(.*?)</script>", re.DOTALL)
	# `__(` not preceded by an identifier char, `.` or `$` (skips foo.__(), frappe.__() ...)
	TRANSLATE_CALL = re.compile(r"(?<![\w.$])__\s*\(")
	LINE_COMMENT = re.compile(r"//.*")
	BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
	BINDING = re.compile(
		r"""inject\(\s*["']\$translate["']\s*\)"""  # component convention
		r"""|from\s+["'][^"']*translationsPlugin["']"""  # plain-module convention
		r"""|\b(?:const|let|var|function)\s+__\b"""  # locally defined
	)

	@property
	def frontend_src(self) -> str:
		app_root = os.path.dirname(os.path.dirname(os.path.abspath(hrms.__file__)))
		return os.path.join(app_root, "frontend", "src")

	def _iter_sources(self):
		for dirpath, dirnames, filenames in os.walk(self.frontend_src):
			dirnames[:] = [d for d in dirnames if d not in self.SKIPPED_DIRS]
			for filename in sorted(filenames):
				if not filename.endswith((".vue", ".js", ".ts")):
					continue
				path = os.path.join(dirpath, filename)
				try:
					with open(path, encoding="utf-8") as f:
						yield os.path.relpath(path, self.frontend_src), f.read()
				except (OSError, UnicodeDecodeError):
					continue

	def test_translations_plugin_exports_dunder_once(self):
		path = os.path.join(self.frontend_src, "plugins", "translationsPlugin.js")
		with open(path, encoding="utf-8") as f:
			source = f.read()

		exports = re.findall(r"^export\s+const\s+__\b", source, re.MULTILINE)
		self.assertEqual(
			len(exports),
			1,
			"translationsPlugin.js must declare `export const __` exactly once — "
			f"found {len(exports)}; duplicate declarations break `bench build --app hrms`",
		)

	def test_dunder_is_bound_wherever_it_is_called_from_script_scope(self):
		offenders = []

		for relpath, source in self._iter_sources():
			if relpath.endswith(".vue"):
				blocks = self.SCRIPT_BLOCK.findall(source)
			else:
				blocks = [source]

			for block in blocks:
				code = self.LINE_COMMENT.sub("", self.BLOCK_COMMENT.sub("", block))
				if not self.TRANSLATE_CALL.search(code):
					continue
				if not self.BINDING.search(block):
					offenders.append(relpath)
					break

		self.assertEqual(
			offenders,
			[],
			"`__()` called from script scope without binding it there "
			'(inject("$translate") or import { __ } from "@/plugins/translationsPlugin"): '
			+ ", ".join(offenders),
		)


class TestExpenseClaimPwaStatusFilterDokos(FrappeTestCase):
	"""@dokos: the PWA expense-claim list filter hard-codes the status options, so it drifts
	from the DocType silently. The fork's "Partially Paid" status (7a56d6597) was dropped from
	the filter by an upstream v16 release merge that predates it (MR !2793)."""

	def test_status_filter_offers_every_doctype_status(self):
		app_root = os.path.dirname(os.path.dirname(os.path.abspath(hrms.__file__)))
		path = os.path.join(app_root, "frontend", "src", "views", "expense_claim", "List.vue")
		with open(path, encoding="utf-8") as f:
			source = f.read()

		match = re.search(r'fieldname:\s*"status".*?options:\s*\[(.*?)\]', source, re.DOTALL)
		self.assertIsNotNone(match, "status filter not found in expense_claim/List.vue")
		offered = re.findall(r'"([^"]+)"', match.group(1))

		expected = frappe.get_meta("Expense Claim").get_field("status").options.split("\n")
		self.assertEqual(sorted(offered), sorted(o for o in expected if o))


class TestSalarySlipPrintFormatLoanRepaymentDokos(FrappeTestCase):
	"""@dokos: the standard Salary Slip print formats show the loan repayment total
	(b7bcf900e). An upstream release merge that predates that fix takes the older
	format_data wholesale and drops the row without any marker to grep for (MR !2793)."""

	FORMATS: ClassVar[tuple] = ("salary_slip_classic", "salary_slip_compact", "salary_slip_detailed")

	def test_print_formats_render_total_loan_repayment(self):
		import json

		base = os.path.join(os.path.dirname(os.path.abspath(hrms.__file__)), "payroll", "print_format")
		missing = []
		for name in self.FORMATS:
			with open(os.path.join(base, name, f"{name}.json"), encoding="utf-8") as f:
				if "doc.total_loan_repayment" not in json.load(f)["format_data"]:
					missing.append(name)

		self.assertEqual(missing, [], "print formats lost the Total Loan Repayment row")


class TestSalarySlipCacheKeyReExportDokos(FrappeTestCase):
	"""@dokos: test_salary_slip imports SALARY_COMPONENT_VALUES from salary_slip, not from
	payroll.utils. Upstream's release merge drops the (locally unused) re-export, and the
	ImportError then takes down every test module that reaches test_salary_slip (MR !2793)."""

	def test_salary_slip_re_exports_component_values_cache_key(self):
		from hrms.payroll.doctype.salary_slip import salary_slip
		from hrms.payroll.utils import SALARY_COMPONENT_VALUES

		self.assertEqual(getattr(salary_slip, "SALARY_COMPONENT_VALUES", None), SALARY_COMPONENT_VALUES)


class TestPayrollUtilsQueryBuilderImportsDokos(FrappeTestCase):
	"""@dokos: an upstream release-merge replay removed the `DocType` / `Extract` imports from
	payroll/utils.py, but the functions that use them stayed. The module still imports, so only
	running the filters shows the NameError (MR !2908)."""

	def test_salary_slip_filters_build_month_and_year_clauses(self):
		from hrms.payroll.utils import get_conditions

		clauses = get_conditions(frappe._dict(company="_Test Company", month="3", year="2026"))
		self.assertEqual(len(clauses), 3)

	def test_get_years_runs(self):
		from hrms.payroll.utils import get_years

		self.assertTrue(get_years())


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


class TestCompanyHolidayListAssignmentHookDokos(FrappeTestCase):
	"""@dokos: Holiday List Assignment is a fork-only doctype, and
	`Company.on_update -> hrms.overrides.company.sync_default_holiday_list_assignment` is what
	turns a Company's `default_holiday_list` into an actual (submitted) assignment covering the
	holiday list's date range.

	Upstream's `Company.on_update` list has only make_company_fixtures / set_default_hr_accounts.
	A port that *appends* to upstream's list and then reconciles against the fork's file ends up
	replacing the fork entry instead of adding to it — MR !2744 (backport of frappe/hrms#5219)
	swapped sync_default_holiday_list_assignment for the new
	set_expense_claim_type_accounts. Hooks are string-wired, so the drop is silent: the function
	stays defined, nothing raises, companies simply stop getting their holiday assignment."""

	@staticmethod
	def _handlers(doc_events, doctype, event):
		handlers = doc_events.get(doctype, {}).get(event, [])
		return [handlers] if isinstance(handlers, str) else list(handlers)

	def test_company_on_update_syncs_default_holiday_list_assignment(self):
		from hrms import hooks

		self.assertIn(
			"hrms.overrides.company.sync_default_holiday_list_assignment",
			self._handlers(hooks.doc_events, "Company", "on_update"),
			"Company.on_update no longer syncs the default Holiday List Assignment — "
			"the dokos hook was replaced instead of appended to.",
		)

	def test_handler_is_still_defined(self):
		from hrms.overrides import company

		self.assertTrue(
			callable(getattr(company, "sync_default_holiday_list_assignment", None)),
			"sync_default_holiday_list_assignment was dropped from hrms/overrides/company.py",
		)


class TestGeneratedDocTypeAnnotationsDokos(FrappeTestCase):
	"""@dokos: unlike upstream hrms (which ships the `begin: auto-generated types` block in a
	handful of controllers only), the fork generates DF annotations for essentially every
	controller — they are what makes `frappe.types.DF` typing usable across the app.

	Those blocks sit at the very top of the class body, exactly where a backport's conflict
	hunks land, so "resolve the conflict by taking upstream's class body" silently deletes
	them: MR !2744 dropped the blocks of HR Settings and Leave Adjustment that way. Nothing
	breaks at runtime, which is why it survives review — the annotations just stop existing.

	Guard the fork-wide invariant (annotated controllers stay annotated) rather than a
	hand-maintained list, so the next port that eats a different block is caught too."""

	MARKER = "# begin: auto-generated types"

	# Controllers whose DocType JSON this port touched — the ones a conflict hunk can reach.
	CONTROLLERS: ClassVar = (
		"hr/doctype/hr_settings/hr_settings.py",
		"hr/doctype/leave_adjustment/leave_adjustment.py",
		"hr/doctype/expense_claim/expense_claim.py",
	)

	# Upstream hrms ships ~7 annotated controllers; the fork ships ~170. Anything close to
	# the upstream count means a port replayed upstream's tree over the fork's.
	MIN_ANNOTATED_CONTROLLERS = 150

	@staticmethod
	def _app_path(*parts):
		return os.path.join(os.path.dirname(hrms.__file__), *parts)

	def test_annotated_controllers_keep_their_block(self):
		missing = [
			path
			for path in self.CONTROLLERS
			if self.MARKER not in open(self._app_path(*path.split("/")), encoding="utf-8").read()
		]

		self.assertEqual(
			missing,
			[],
			"auto-generated DF types block dropped from: " + ", ".join(missing),
		)

	def test_fork_wide_annotation_coverage(self):
		count = 0
		for root, _dirs, files in os.walk(os.path.dirname(hrms.__file__)):
			for name in files:
				if not name.endswith(".py"):
					continue
				with open(os.path.join(root, name), encoding="utf-8") as f:
					if self.MARKER in f.read():
						count += 1

		self.assertGreaterEqual(
			count,
			self.MIN_ANNOTATED_CONTROLLERS,
			f"only {count} controllers carry the auto-generated DF types block — the fork ships "
			"them nearly everywhere, so a large drop means upstream's tree was replayed over it.",
		)


class TestDocTypeJsonModifiedNotRolledBackDokos(FrappeTestCase):
	"""@dokos: a DocType JSON's `modified` stamp is the fallback the framework falls back on
	when it has no stored content hash for the file (`frappe.modules.import_file`). The fork's
	JSONs carry stamps *newer* than upstream's, so a port that takes upstream's file wholesale
	rolls the stamp backwards and the changes it just brought in can be skipped at migrate time
	on exactly the sites that lack the hash. MR !2744 did this to Leave Encashment and Leave
	Control Panel (2026-08-06 -> 2026-07-16).

	Guard the invariant against the branch point rather than against hard-coded dates."""

	@staticmethod
	def _git(*args):
		import subprocess

		repo = os.path.dirname(os.path.dirname(hrms.__file__))
		return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)

	@staticmethod
	def _modified(raw):
		import json

		try:
			data = json.loads(raw)
		except ValueError:
			return None
		return data.get("modified") if isinstance(data, dict) else None

	@classmethod
	def _stamp_at(cls, ref, path):
		blob = cls._git("show", f"{ref}:{path}")
		return None if blob.returncode else cls._modified(blob.stdout)

	@classmethod
	def _stamp_on_disk(cls, path):
		"""Read the working tree, not HEAD, so the guard is red *before* the fix is committed."""
		full = os.path.join(os.path.dirname(os.path.dirname(hrms.__file__)), path)
		if not os.path.exists(full):
			return None
		with open(full, encoding="utf-8") as f:
			return cls._modified(f.read())

	def test_no_doctype_json_modified_stamp_went_backwards(self):
		base = self._git("merge-base", "HEAD", "upstream/v5-dev")
		if base.returncode:
			base = self._git("merge-base", "HEAD", "origin/v5-dev")
		if base.returncode:
			self.skipTest("no v5-dev remote-tracking branch to compare against")
		base = base.stdout.strip()

		changed = self._git("diff", "--name-only", base)
		if changed.returncode:
			self.skipTest("not a git checkout")

		regressed = []
		for path in changed.stdout.splitlines():
			# print formats are synced through the same import_file stamp fallback (MR !2793)
			# notifications too: MR !3179 rolled Training Feedback back from 2026-11-04 to 2026-10-31
			synced_dirs = ("/doctype/", "/print_format/", "/notification/")
			if not path.endswith(".json") or not any(d in path for d in synced_dirs):
				continue
			before = self._stamp_at(base, path)
			after = self._stamp_on_disk(path)
			if before and after and after < before:
				regressed.append(f"{path}: {before} -> {after}")

		self.assertEqual(
			regressed,
			[],
			"DocType JSON `modified` stamp rolled backwards (upstream file taken wholesale): "
			+ "; ".join(regressed),
		)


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


class TestHolidayListForkHelpersDokos(FrappeTestCase):
	"""@dokos: hrms/utils/holiday_list.py keeps two fork-only helpers,
	get_holiday_lists_for_employee() and get_assigned_holiday_lists(), which answer a
	different question from the range resolver: the *union* of every Holiday List assigned
	to the employee (or their company), not the one in effect on a given date. The France
	leave rules (regional/france/hr/utils.get_holidays_for_leave_type) count jours
	ouvrables/ouvrés across all of them.

	Upstream PR #5275 / #5284 rewrote the module around
	get_holiday_list_ranges_for_employee() and deleted both helpers while leaving a
	*module-level* `from hrms.utils.holiday_list import get_holiday_lists_for_employee`
	in hrms/hr/utils.py — every import of hrms.hr.utils, i.e. essentially the whole app,
	raised ImportError."""

	def test_fork_helpers_are_still_defined(self):
		from hrms.utils import holiday_list

		for name in ("get_holiday_lists_for_employee", "get_assigned_holiday_lists"):
			self.assertTrue(
				callable(getattr(holiday_list, name, None)),
				f"hrms.utils.holiday_list.{name}() was dropped — the France leave-day count needs it",
			)

	def test_every_holiday_list_import_resolves(self):
		"""A dangling ``from hrms.utils.holiday_list import X`` at module scope takes the whole
		app down at import time, not at call time."""
		import ast

		from hrms.utils import holiday_list

		app_root = os.path.dirname(os.path.dirname(os.path.abspath(hrms.__file__)))
		missing = []
		for dirpath, dirnames, filenames in os.walk(os.path.join(app_root, "hrms")):
			dirnames[:] = [d for d in dirnames if d not in {"__pycache__", "node_modules"}]
			for filename in filenames:
				if not filename.endswith(".py"):
					continue
				path = os.path.join(dirpath, filename)
				with open(path, encoding="utf-8") as f:
					tree = ast.parse(f.read(), filename=path)
				for node in ast.walk(tree):
					if not isinstance(node, ast.ImportFrom) or node.module != "hrms.utils.holiday_list":
						continue
					for alias in node.names:
						if not hasattr(holiday_list, alias.name):
							missing.append(
								f"{os.path.relpath(path, app_root)}:{node.lineno} imports {alias.name}"
							)

		self.assertEqual(missing, [], "dangling hrms.utils.holiday_list imports: " + ", ".join(missing))


class TestLeaveLedgerRegionalHookDokos(FrappeTestCase):
	"""@dokos: LeaveApplication.create_leave_ledger_entry() must route the plain (no
	CF-expiry split, no cross-allocation split) case through the module-level
	create_leave_application_ledger_entry(), which is decorated @erpnext.allow_regional and
	remapped by hooks.py to hrms.regional.france.hr.utils.create_leave_application_ledger_entry
	— the France FIFO rule consuming carry-forward (N-1) leaves before current-period (N) ones.

	Upstream PR #5275 / #5284 replaced the call with an inlined `args = dict(...)` that is
	never passed to create_leave_ledger_entry(): the regional override went dead *and* no
	ledger entry was written at all. ruff F841 (`args` assigned but never used) was the tell."""

	def test_plain_case_delegates_to_the_regional_module_function(self):
		doc = frappe.new_doc("Leave Application")
		doc.employee = "EMP-TEST"
		doc.leave_type = "_Test Leave Type"
		doc.status = "Approved"
		doc.from_date = "2026-01-05"
		doc.to_date = "2026-01-06"
		doc.total_leave_days = 2

		calls = []
		with (
			patch.object(leave_application.frappe.db, "get_value", return_value=0),  # Leave Type.is_lwp -> 0
			patch.object(
				leave_application.LeaveApplication,
				"get_allocation_based_on_application_dates",
				return_value=(None, None),
			),
			patch.object(
				leave_application.LeaveApplication, "is_separate_ledger_entry_required", return_value=False
			),
			patch.object(leave_application, "get_allocation_expiry_for_cf_leaves", return_value=None),
			patch.object(
				leave_application,
				"create_leave_application_ledger_entry",
				side_effect=lambda *args, **kwargs: calls.append((args, kwargs)),
			),
		):
			doc.create_leave_ledger_entry(submit=True)

		self.assertEqual(
			len(calls),
			1,
			"create_leave_ledger_entry() no longer calls create_leave_application_ledger_entry(): "
			"the France FIFO override is dead code and no ledger entry is written",
		)
		args, _kwargs = calls[0]
		self.assertIs(args[0], doc)
		self.assertEqual(args[1], doc.total_leave_days)
		self.assertEqual(getdate(args[2]), getdate(doc.from_date))
		self.assertEqual(getdate(args[3]), getdate(doc.to_date))
		self.assertIs(args[5], True)  # submit

	def test_module_function_is_regional_dispatchable(self):
		from hrms import hooks

		self.assertEqual(
			hooks.regional_overrides["France"][
				"hrms.hr.doctype.leave_application.leave_application.create_leave_application_ledger_entry"
			],
			"hrms.regional.france.hr.utils.create_leave_application_ledger_entry",
		)

	def test_holiday_list_is_resolved_as_of_the_leave_start_date(self):
		"""The port's own fix — the ledger entry must carry the holiday list in effect on
		from_date, not the one in effect today (PR #5284)."""
		captured = {}
		with (
			patch.object(
				leave_application,
				"get_holiday_list_for_employee",
				side_effect=lambda employee, **kwargs: captured.update(kwargs) or "HL-GUARD",
			),
			patch.object(leave_application, "create_leave_ledger_entry") as mock_create,
		):
			leave_application.create_leave_application_ledger_entry(
				frappe._dict(employee="EMP-TEST"), 2, "2026-01-05", "2026-01-06", 0, True
			)

		self.assertEqual(getdate(captured.get("as_on")), getdate("2026-01-05"))
		self.assertEqual(mock_create.call_args[0][1]["holiday_list"], "HL-GUARD")


class TestAssignHolidayListTestHelperDokos(FrappeTestCase):
	"""@dokos: the assign_holiday_list() test context manager must swap the holiday list of the
	company assignment that is actually in effect. The fork resolves holiday lists through
	Holiday List Assignment (latest from_date wins), and a company carries several of them;
	upstream's helper picked an arbitrary one (`limit(1)` without ordering), leaving the
	requested list without effect — test_ledger_entry_creation_on_intermediate_allocation_expiry
	then failed on weekends with "Half Day Date cannot be a holiday" (MR !2821)."""

	def test_assignment_in_effect_is_the_one_overridden(self):
		from frappe.utils import add_days, get_year_ending

		from hrms.hr.doctype.holiday_list_assignment.test_holiday_list_assignment import (
			assign_holiday_list,
			create_holiday_list_assignment,
		)
		from hrms.payroll.doctype.salary_slip.test_salary_slip import make_holiday_list

		company = "_Test Company"
		today = getdate()
		# a stale and a current assignment, whatever the site already carries. The stale list is
		# named to be scanned first, which is what the unordered lookup used to pick
		stale_list = make_holiday_list(
			"_Test Guard HL A Stale", from_date="2000-01-01", to_date="2000-12-31", add_weekly_offs=False
		)
		create_holiday_list_assignment("Company", company, stale_list, from_date="2000-01-01")
		current_list = make_holiday_list(
			"_Test Guard HL B Current",
			from_date=add_days(today, -1),
			to_date=get_year_ending(today),
			add_weekly_offs=False,
		)
		current = create_holiday_list_assignment(
			"Company", company, current_list, from_date=add_days(today, -1)
		)
		target_list = make_holiday_list(
			"_Test Guard HL C Target", from_date=today, to_date=get_year_ending(today), add_weekly_offs=False
		)

		with assign_holiday_list(target_list, company):
			overridden = frappe.db.get_value("Holiday List Assignment", current.name, "holiday_list")

		self.assertEqual(
			overridden,
			target_list,
			"assign_holiday_list() overrode a stale Holiday List Assignment instead of the one in effect",
		)
		self.assertEqual(
			frappe.db.get_value("Holiday List Assignment", current.name, "holiday_list"), current_list
		)


class TestLeavesForPeriodFifoSplitDokos(FrappeTestCase):
	"""@dokos: the France FIFO override of create_leave_application_ledger_entry() splits one
	Leave Application into a carry-forward entry and a current-period entry, both spanning the
	application's full from/to range. get_leaves_for_period must count an entry lying wholly
	inside the period by its recorded `leaves`: recomputing the days from the dates counts the
	whole leave once per entry, so a 5-day leave split 2 CF + 3 new is reported as 10 days."""

	def test_fifo_split_entries_are_counted_once(self):
		entries = [
			frappe._dict(
				transaction_type="Leave Application",
				transaction_name="HR-LAP-GUARD",
				from_date=getdate("2026-01-05"),
				to_date=getdate("2026-01-09"),
				leaves=leaves,
				holiday_list="",
				is_carry_forward=is_cf,
			)
			for leaves, is_cf in ((-2, 1), (-3, 0))
		]

		with (
			patch.object(leave_application, "get_leave_entries", return_value=entries),
			patch.object(leave_application, "get_number_of_leave_days", return_value=5),
		):
			leaves_taken = leave_application.get_leaves_for_period(
				"EMP-TEST", "_Test Leave Type", "2026-01-01", "2026-01-31"
			)

		self.assertEqual(leaves_taken, -5)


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


class TestWorkspaceNavigationJsonDokos(FrappeTestCase):
	"""@dokos: the fork's desk navigation does not have upstream's shape. Workspace pages still
	render their cards from `links` (upstream moved to `sidebar_items`, which the fork's
	Workspace doctype lacks, and ships `"links": []`), and sidebars are Workspace Sidebar
	documents in the app-level hrms/workspace_sidebar/ folder, plus one `Sidebar` document per
	old fixture, inside the fork modules (HR, Payroll), for Dodock v5-dev. Upstream ships `Sidebar`
	documents for modules hrms does not have.

	Neither carries an `@dokos` marker — JSON cannot — so a port resolves both towards upstream
	without a warning: ft-pr-5349 / MR !2876 emptied the Payroll workspace's `links` and added
	seven `<module>/sidebar/` files that nothing imports."""

	APP_ROOT = os.path.dirname(os.path.abspath(hrms.__file__))

	def test_every_workspace_card_has_its_links_section(self):
		import glob
		import json

		orphans = []
		for path in sorted(glob.glob(os.path.join(self.APP_ROOT, "*", "workspace", "*", "*.json"))):
			with open(path, encoding="utf-8") as f:
				workspace = json.load(f)

			cards = {
				block["data"]["card_name"]
				for block in json.loads(workspace.get("content") or "[]")
				if block.get("type") == "card"
			}
			sections = {
				link.get("label") for link in workspace.get("links", []) if link.get("type") == "Card Break"
			}
			for card in sorted(cards - sections):
				orphans.append(f"{os.path.relpath(path, self.APP_ROOT)}: {card}")

		self.assertEqual(
			orphans, [], "workspace cards without a Card Break section in `links`: " + ", ".join(orphans)
		)

	def test_payroll_workspace_keeps_fork_layout(self):
		import json

		with open(
			os.path.join(self.APP_ROOT, "payroll", "workspace", "payroll", "payroll.json"), encoding="utf-8"
		) as f:
			workspace = json.load(f)
		content = json.loads(workspace.get("content") or "[]")

		custom_blocks = [
			b["data"].get("custom_block_name") for b in content if b.get("type") == "custom_block"
		]
		self.assertIn("France Payroll Notice", custom_blocks)
		self.assertTrue([b for b in content if b.get("type") == "card"], "Payroll workspace lost its cards")
		self.assertTrue(
			[link for link in workspace.get("links", []) if link.get("type") == "Link"],
			"Payroll workspace lost its links",
		)

	FORK_SIDEBARS: ClassVar[dict[str, str]] = {
		"hr/sidebar/expenses/expenses.json": "Expenses",
		"hr/sidebar/hr_setup/hr_setup.json": "HR Setup",
		"hr/sidebar/leaves/leaves.json": "Leaves",
		"hr/sidebar/performance/performance.json": "Performance",
		"hr/sidebar/recruitment/recruitment.json": "Recruitment",
		"hr/sidebar/shift_&_attendance/shift_&_attendance.json": "Shift & Attendance",
		"hr/sidebar/tenure/tenure.json": "Tenure",
		"payroll/sidebar/payroll/payroll.json": "Payroll",
		"payroll/sidebar/tax_&_benefits/tax_&_benefits.json": "Tax & Benefits",
	}

	def test_no_upstream_module_level_sidebar_documents(self):
		import glob

		found = {
			os.path.relpath(path, self.APP_ROOT)
			for path in glob.glob(os.path.join(self.APP_ROOT, "*", "sidebar", "*", "*.json"))
		}
		self.assertEqual(
			sorted(found - set(self.FORK_SIDEBARS)),
			[],
			"hrms ships its `Sidebar` documents in the HR / Payroll modules; these come from upstream",
		)
		self.assertEqual(
			sorted(set(self.FORK_SIDEBARS) - found), [], "an HR area lost its `Sidebar` document"
		)

	def test_sidebars_keep_old_fixture_links(self):
		for path, name in self.FORK_SIDEBARS.items():
			with open(os.path.join(self.APP_ROOT, path), encoding="utf-8") as f:
				sidebar = json.load(f)
			with open(
				os.path.join(self.APP_ROOT, "workspace_sidebar", os.path.basename(path)), encoding="utf-8"
			) as f:
				fixture = json.load(f)

			self.assertEqual(sidebar["name"], name)
			self.assertEqual(sidebar["module"], fixture["module"])
			targets = {(i.get("link_type"), i.get("link_to"), i.get("label")) for i in sidebar["items"]}
			missing = [
				(i.get("link_type"), i.get("link_to"), i.get("label"))
				for i in fixture["items"]
				if (i.get("link_type"), i.get("link_to"), i.get("label")) not in targets
			]
			self.assertEqual(missing, [], f"{name} sidebar lost links of its old fixture")

	def test_dock_lists_every_sidebar(self):
		with open(os.path.join(self.APP_ROOT, "dock", "hrms", "hrms.json"), encoding="utf-8") as f:
			dock = json.load(f)
		linked = {row["link_to"] for row in dock["items"] if row.get("link_type") == "Sidebar"}
		self.assertEqual(linked, set(self.FORK_SIDEBARS.values()))

	def test_hr_module_is_navigable(self):
		from hrms import hooks

		code_only = set(getattr(hooks, "code_only_modules", None) or ())
		self.assertFalse(
			code_only & {"HR", "Payroll"},
			"`code_only_modules` hides a fork module, and every HR sidebar with it, from the desk",
		)

	def test_modules_stay_hr_and_payroll(self):
		import glob

		with open(os.path.join(self.APP_ROOT, "modules.txt"), encoding="utf-8") as f:
			modules = [line.strip() for line in f if line.strip()]
		self.assertEqual(modules, ["HR", "Payroll"])

		misplaced = sorted(
			os.path.relpath(path, self.APP_ROOT)
			for path in glob.glob(os.path.join(self.APP_ROOT, "*", "workspace", "*", "*.json"))
			if os.path.relpath(path, self.APP_ROOT).split(os.sep)[0] not in ("hr", "payroll")
		)
		self.assertEqual(misplaced, [], "workspaces outside the HR / Payroll module folders")


class TestDocTypeJsonCoversControllerFieldsDokos(FrappeTestCase):
	"""@dokos: a DocType JSON must define every field its controller's auto-generated type block
	declares. Ports resolve DocType JSON conflicts towards upstream and silently drop fork-only
	fields that the controller still reads (MR !2877: Leave Type lost `is_compensatory` and the
	period_* fields -> AttributeError in LeaveType.validate)."""

	ANNOTATION = re.compile(r"^\t\t(\w+): DF\.", re.M)
	TYPE_BLOCK = re.compile(r"# begin: auto-generated types(.*?)# end: auto-generated types", re.S)

	def test_every_annotated_field_is_in_the_doctype_json(self):
		import glob
		import json

		app_path = frappe.get_app_path("hrms")
		missing = []
		for json_path in sorted(glob.glob(os.path.join(app_path, "*", "doctype", "*", "*.json"))):
			py_path = json_path[: -len(".json")] + ".py"
			if not os.path.exists(py_path):
				continue
			with open(py_path, encoding="utf-8") as f:
				block = self.TYPE_BLOCK.search(f.read())
			if not block:
				continue
			with open(json_path, encoding="utf-8") as f:
				doctype = json.load(f)
			if doctype.get("doctype") != "DocType":
				continue

			fields = {df["fieldname"] for df in doctype.get("fields", [])}
			for fieldname in sorted(set(self.ANNOTATION.findall(block.group(1))) - fields):
				if fieldname not in ("amended_from", "name", "parent", "parentfield", "parenttype"):
					missing.append(f"{doctype['name']}.{fieldname}")

		self.assertEqual(
			missing, [], "controller fields missing from the DocType JSON: " + ", ".join(missing)
		)

	def test_leave_type_keeps_the_france_period_fields(self):
		"""LeaveType.validate_periods() (@dokos) reads these; they are not in the type block."""
		fields = {df.fieldname for df in frappe.get_meta("Leave Type").fields}
		for fieldname in ("period_start_day", "period_start_month", "period_end_day", "period_end_month"):
			self.assertIn(fieldname, fields)


class TestLeaveAllocationOverAllocationDokos(FrappeTestCase):
	"""@dokos: a Leave Type with "Allow Over Allocation" bypasses the max_leaves_allowed cap in
	LeaveAllocation.validate_leave_allocation_days. Upstream PR #5435 rewrote the function and the
	-Xtheirs port dropped the bypass, so over-allocated types raised OverAllocationError again."""

	def _validate(self, allow_over_allocation):
		from hrms.hr.doctype.leave_allocation import leave_allocation

		leave_type_values = {"max_leaves_allowed": 12, "allow_over_allocation": allow_over_allocation}

		def get_value(doctype, name, fieldname, *args, **kwargs):
			return leave_type_values.get(fieldname) if doctype == "Leave Type" else "_Test Company"

		doc = frappe._dict(
			name="HR-LAL-GUARD",
			employee="EMP-GUARD",
			leave_type="_Test Over Allocation",
			from_date="2030-01-01",
			to_date="2030-12-31",
			new_leaves_allocated=12,
		)
		with (
			patch.object(frappe, "get_cached_value", side_effect=get_value),
			patch.object(frappe.db, "get_value", side_effect=get_value),
			patch.object(leave_allocation, "get_leave_period", return_value=[]),
			patch.object(leave_allocation, "get_leave_allocation_for_period", return_value=12),
		):
			leave_allocation.LeaveAllocation.validate_leave_allocation_days(doc)

	def test_over_allocation_bypasses_the_max_leaves_cap(self):
		self._validate(allow_over_allocation=1)

	def test_cap_still_applies_without_over_allocation(self):
		from hrms.hr.doctype.leave_allocation.leave_allocation import OverAllocationError

		self.assertRaises(OverAllocationError, self._validate, allow_over_allocation=0)


class TestExpenseClaimEmployeeScopeFlagDokos(FrappeTestCase):
	"""@dokos: `ignore_employee_scope` lifts the employee-scope check for the Manager decision
	workflow, on an existing claim only. Dropped by the -Xtheirs port of upstream 7d4abdba9a."""

	def _validate(self, ignore_employee_scope, is_new):
		from hrms.hr.doctype.expense_claim.expense_claim import ExpenseClaim

		doc = frappe._dict(
			employee="EMP-GUARD",
			company="_Test Company",
			flags=frappe._dict(ignore_employee_scope=ignore_employee_scope),
			is_new=lambda: is_new,
			can_claim_for_others=lambda: False,
		)
		with patch.object(frappe.db, "get_value", return_value=("_Test Company", "someone-else@example.com")):
			ExpenseClaim.validate_employee_scope(doc)

	def test_flag_lifts_the_scope_check_on_an_existing_claim(self):
		self._validate(ignore_employee_scope=True, is_new=False)

	def test_flag_is_inert_on_a_new_claim(self):
		self.assertRaises(frappe.PermissionError, self._validate, ignore_employee_scope=True, is_new=True)

	def test_scope_check_applies_without_the_flag(self):
		self.assertRaises(frappe.PermissionError, self._validate, ignore_employee_scope=False, is_new=False)


class TestGetHolidaysForEmployeeSelfServiceDokos(FrappeTestCase):
	"""@dokos: an employee must be able to load their own holidays without Holiday List read
	(the self-service path of the employee portal), but a colleague's holidays still go through
	the Holiday List read check. Upstream PR #5452 removed the check for everyone; the fork
	gate is restored in hrms.api.get_holidays_for_employee."""

	def _holiday_list_checks(self, session_employee, employee):
		with (
			patch.object(frappe, "has_permission", return_value=True) as has_permission,
			patch.object(hrms_api, "get_holiday_list_for_employee", return_value="HL-1"),
			patch.object(hrms_api, "_session_employee", return_value=session_employee),
			patch.object(frappe, "qb", MagicMock()) as qb,
		):
			qb.from_.return_value.select.return_value.where.return_value.orderby.return_value.run.return_value = []
			hrms_api.get_holidays_for_employee(employee)
		return [c for c in has_permission.call_args_list if c.args and c.args[0] == "Holiday List"]

	def test_self_service_does_not_require_holiday_list_read(self):
		self.assertEqual(self._holiday_list_checks(session_employee="EMP-1", employee="EMP-1"), [])

	def test_colleague_requires_holiday_list_read(self):
		checks = self._holiday_list_checks(session_employee="EMP-2", employee="EMP-1")
		self.assertEqual(
			len(checks),
			1,
			"get_holidays_for_employee() no longer checks Holiday List read for a colleague's holidays",
		)
		self.assertEqual(checks[0].args, ("Holiday List", "read", "HL-1"))
		self.assertEqual(checks[0].kwargs, {"throw": True})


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


class TestTrainingFeedbackNotificationDokos(FrappeTestCase):
	"""@dokos: the "Training Feedback" notification asks the trained employees for feedback.
	Its message renders from the notification context (`doc` = Training Result), so it must
	link the event through `doc.training_event`. Upstream's message reads `message`,
	`event_link`, `location`, ... which are never in that context. MR !3179 (-Xtheirs on a
	release merge) put the upstream message back into the JSON (3902ab1bd)."""

	NOTIFICATION_DIR = os.path.join(os.path.dirname(hrms.__file__), "hr", "notification", "training_feedback")

	def _read(self, filename):
		with open(os.path.join(self.NOTIFICATION_DIR, filename), encoding="utf-8") as f:
			return f.read()

	def test_json_message_links_the_training_event_from_doc(self):
		import json

		message = json.loads(self._read("training_feedback.json"))["message"]
		self.assertIn("doc.training_event", message)
		self.assertNotIn("{{ event_link }}", message, "upstream Training Feedback message is back")

	def test_html_template_links_the_training_event_from_doc(self):
		template = self._read("training_feedback.html")
		self.assertIn("doc.training_event", template)
		self.assertNotIn("{{ event_link }}", template, "upstream Training Feedback template is back")

	def test_sent_to_the_trained_employees(self):
		import json

		recipients = json.loads(self._read("training_feedback.json"))["recipients"]
		self.assertIn("employee_emails", [r.get("receiver_by_document_field") for r in recipients])


class TestStandardNotificationsHaveABodyDokos(FrappeTestCase):
	"""@dokos: a standard Notification renders from `<name>.html` next to its JSON when the
	JSON `message` is empty. A port that copies only the JSON (MR !3189, backport of a fix to
	a develop-only notification) ships a notification that sends empty emails."""

	def test_every_standard_notification_has_a_body(self):
		import json

		app_root = os.path.dirname(hrms.__file__)
		missing = []
		for root, _dirs, files in os.walk(app_root):
			if os.path.basename(os.path.dirname(root)) != "notification":
				continue
			name = os.path.basename(root)
			if f"{name}.json" not in files:
				continue
			with open(os.path.join(root, f"{name}.json"), encoding="utf-8") as f:
				doc = json.load(f)
			if not doc.get("is_standard") or (doc.get("message") or "").strip():
				continue
			template = os.path.join(root, f"{name}.html")
			has_template = os.path.exists(template) and open(template, encoding="utf-8").read().strip()
			if not has_template:
				missing.append(os.path.relpath(root, app_root))

		self.assertEqual(missing, [], "standard Notification(s) without a message or .html template")


class TestFrenchCatalogDokos(unittest.TestCase):
	"""@dokos: keep the French catalog valid and preserve PayFit wording."""

	def test_catalog_compiles_and_keeps_payfit_translation(self):
		import shutil
		import subprocess
		from pathlib import Path

		from babel.messages.pofile import read_po

		path = Path(__file__).resolve().parents[1] / "locale" / "fr.po"
		with path.open(encoding="utf-8") as catalog_file:
			catalog = read_po(catalog_file)
		# Strings already in the frappe/erpnext catalogs are left out of the hrms POT
		# (`ignore_translatable_strings_from`), so only check strings owned by hrms.
		for msgid in ("Fetch Employees from PayFit", "Load Accounts from PayFit", "Shifts"):
			self.assertTrue(catalog.get(msgid) and catalog.get(msgid).string, msgid)
		self.assertEqual(catalog.get("Connected to PayFit").string, "Connecté à PayFit")
		self.assertEqual(catalog.get("Absence type {0}").string, "Type d'absence {0}")
		if shutil.which("msgfmt"):
			result = subprocess.run(
				["msgfmt", "--check", "-o", "/dev/null", str(path)], capture_output=True, text=True
			)
			self.assertEqual(result.returncode, 0, result.stderr)


class TestRecordPageExpenseSectionsDokos(unittest.TestCase):
	"""@dokos: expense approval status stays locked in the accounting details."""

	def test_expense_claim_locks_approval_status(self):
		from pathlib import Path

		frontend = Path(__file__).resolve().parents[2] / "dokosrh/src"
		page = (frontend / "pages/RecordPage.vue").read_text(encoding="utf-8")
		details = (frontend / "components/expense/ExpenseClaimAccountingDetails.vue").read_text(
			encoding="utf-8"
		)
		self.assertIn("<ExpenseClaimAccountingDetails", page)
		self.assertIn("<RecordSections", details)
		self.assertIn(":locked-fields=\"['approval_status']\"", details)
