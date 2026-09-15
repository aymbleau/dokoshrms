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

Leave Application
- get_number_of_leave_days routes through the regional hook (FR jours ouvrables/ouvrés
  bookend counting) instead of a naive date_diff  -> HERE (TestLeaveDaysRegionalHookDokos)
- LeaveApplication.validate_leave_overlap delegates to the module-level
  @erpnext.allow_regional validate_leave_overlap(), so the France override (bookend
  expected-working-day overlap detection) is consulted  -> HERE (TestLeaveOverlapRegionalHookDokos)
- get_leave_details falls back to Employment Contract leave types when no allocation exists
  (HR Settings.allocate_leaves_from_contracts); needs the IfNull import that upstream's
  query_builder.functions import line does not carry  -> HERE (TestLeaveDetailsContractAllocationDokos)

Employee dashboard (overrides/dashboard_overrides.py)
- the Contract connection card resolves through the dynamic party_type/party_name pair
  ("Contract" -> "party_name" in non_standard_fieldnames + the "party_name" dynamic_link),
  because Contract has no `employee` field  -> HERE (TestEmployeeDashboardContractLinkDokos)

Package metadata
- hrms.__version__ stays on the fork's 3.x line; upstream release-bump commits carry a 16.x
  version that must not be replayed onto the fork  -> HERE (TestForkVersionLineDokos)

patches.txt
- The trailing `#@dokos` block registers fork-only migrations (hide payroll for France,
  expense-structure migration, employee self-service removal, redundant desktop-icon
  cleanup, ...). A port that appends a new upstream patch by rewriting the file tail can
  drop the whole block (MR !2633 did exactly this), so a fresh dokos install would never
  run them  -> HERE (TestPatchesTxtDokosBlock)

Expense Claim
- ExpenseClaim.set_expense_account() populates the fork-only per-expense-type tax_template
  via the module-level get_tax_template() helper, and expense_claim.js's "Grand total with
  tax included" call pulls the tax accounts through the whitelisted
  get_expense_claim_tax_account() API. Both are dropped wholesale by a port that mirrors
  upstream's expense_claim.py while their call sites survive (MR !2636 backporting commit
  41357569a3 to v5-dev), producing a NameError on every Expense Claim validate and a
  dangling frappe.call target  -> HERE (TestExpenseClaimTaxTemplateDokos)

Leave Ledger Entry
- process_expired_allocation expiry query: (1) `to_date <= cutoff` boundary, (2) excludes plain
  allocation entries for carry-forward leave types, (3) cutoff honours
  frappe.flags.current_date  -> HERE (TestProcessExpiredAllocationDokos)

docstatus / enabled filters upstream does not have (untagged — no @dokos marker survives a
query rewrite, so only a behavioural guard catches them)
- employee_master.get_timeline_data filters the attendance heatmap on `docstatus = 1`
  (commit 127f7dc70)  -> HERE (TestDocstatusFiltersDokos)
- vehicle_expenses.get_service_expense filters on `Vehicle Log.docstatus = 1`
  (commit 493ad0132)  -> HERE (TestDocstatusFiltersDokos)
- department_approver.get_approvers only lists enabled users (`User.enabled = 1`,
  commit 1de827c32) and matches the department rows it gets back from an `as_list` query
  by `parent == d[0]`, not `d`  -> HERE (TestDepartmentApproverDokos)

Port hygiene
- forktool cherry-picks upstream commits with a `# Conflicts:` block; an unresolved conflict
  committed into a source file makes the whole module unimportable (it hit
  payroll_entry.get_payroll_entries_for_jv on ft-pr-5045)  -> HERE (TestNoConflictMarkersDokos)

Job Applicant
- the web-form default source is looked up *translated* (`_("Website Listing")`) and only
  applied when the Job Applicant Source record exists, because dokos installs those fixtures
  translated (hrms/setup.py)  -> HERE (TestJobApplicantWebFormSourceDokos)

hooks.py doc_events
- Task.after_delete -> employee_boarding_controller.update_task (boarding status refresh
  on task deletion) and File.on_trash -> expense.on_file_deletion (Expense receipt cleanup,
  dokos-only Expense doctype). Both clobbered by the telemetry port (PR #4928 / #4941)
  rewriting the doc_events dict  -> HERE (TestDocEventsHooksDokos)

Payment Entry override (employee_payment_entry.py)
- get_payment_reference_details and get_reference_details_for_employee must skip
  frappe.has_permission when frappe.flags.ignore_permissions is set, exactly as the erpnext
  get_reference_details they sit alongside (70da7f2bd48). EmployeePaymentEntry replaces the
  Payment Entry class site-wide (not just for employee payments), so an unconditional check
  here breaks every payment booked server-side on the payer's behalf — e.g.
  PaymentRequest.create_payment_entry settling a portal gateway payment as the Customer user,
  who reaches their own Sales Order via has_website_permission, not the desk permission this
  checks  -> HERE (TestReferenceDetailsIgnorePermissionsDokos)
"""

import os
import re
from typing import ClassVar
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import getdate

import hrms
import hrms.hr.doctype.department_approver.department_approver as department_approver
import hrms.hr.doctype.job_applicant.job_applicant as job_applicant
import hrms.hr.doctype.leave_application.leave_application as leave_application
import hrms.hr.doctype.leave_ledger_entry.leave_ledger_entry as leave_ledger_entry
import hrms.hr.report.vehicle_expenses.vehicle_expenses as vehicle_expenses
import hrms.overrides.employee_master as employee_master


def _as_date(value):
	"""getdate() that returns None instead of raising on non-date query parameters."""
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

	def test_web_form_source_uses_the_translated_record_name(self):
		translated = "Annonce sur le site web"
		doc = self._apply_web_form_source({"Website Listing": translated}, exists=True)

		# The hardcoded upstream version assigns the untranslated "Website Listing", which is
		# not a Job Applicant Source on a translated site.
		self.assertEqual(doc.source, translated)

	def test_web_form_source_skipped_when_record_missing(self):
		doc = self._apply_web_form_source({"Website Listing": "Annonce sur le site web"}, exists=False)

		# Guarded lookup: never write a dangling link.
		self.assertFalse(doc.source)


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


class TestPatchesTxtDokosBlock(FrappeTestCase):
	"""@dokos: the trailing `#@dokos` block in patches.txt registers fork-only migrations
	(hide payroll for France, expense-structure migration, employee self-service removal,
	redundant desktop-icon cleanup, ...). A port that appends a new upstream patch by
	rewriting the file tail can drop the whole block (e.g. the job-applicant kanban
	indicator patch of MR !2633), so a fresh dokos install would never run them."""

	def test_dokos_block_present(self):
		patches_txt = os.path.join(os.path.dirname(hrms.__file__), "patches.txt")
		content = open(patches_txt).read()

		matches = re.findall(r"^#@dokos$", content, flags=re.MULTILINE)
		self.assertEqual(len(matches), 2, "the #@dokos ... #@dokos block markers must appear exactly twice")

		block = content.split("#@dokos")[1]
		for patch_module in (
			"hrms.patches.v1_0.hide_payroll_module_for_france",
			"hrms.patches.v2_0.migrate_expense_structure",
			"hrms.patches.v2_0.set_cancelled_expenses_status",
			"hrms.patches.v2_0.migrate_leave_application_bookend_to_real_dates",
			"hrms.patches.v15_0.remove_employee_self_service",
			"hrms.patches.v16_0.cleanup_redundant_hr_desktop_icons",
		):
			self.assertIn(patch_module, block, f"{patch_module} missing from the #@dokos block")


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
