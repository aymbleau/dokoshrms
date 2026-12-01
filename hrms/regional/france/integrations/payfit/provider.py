# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""@dokos: PayFit on the HR Integrations page.

Only reads what the other modules already record, and hands the page their entry
points from :mod:`.api`, which keep their own permission checks.
"""

import frappe
from frappe import _
from frappe.utils import add_days, add_months, format_date, get_first_day, getdate, today

from hrms.hr.integrations.provider import (
	HRIntegrationProvider,
	action,
	attention,
	exchange,
	period,
	period_action,
	schedule,
	setup_row,
)
from hrms.regional.france.integrations.payfit import absences, api, connection

SYNC = "Payfit Absence Sync"
RUN = "Payfit Accounting Run"


class PayfitProvider(HRIntegrationProvider):
	name = "payfit"
	label = connection.PROVIDER
	connection_doctype = "Payfit Connection"
	settings_tabs = ("general_tab", "connection_tab", "accounting_tab", "leaves_tab")

	def get_actions(self) -> dict:
		return {
			"test_connection": api.test_connection,
			"load_accounts": api.load_accounts,
			"fetch_employees": api.fetch_employees,
			"fetch_absence_types": api.fetch_absence_types,
			"sync_leaves": api.sync_leaves,
			"retry_push": api.retry_leave_push,
			"month_runs": api.get_runs,
			"create_accounting_run": api.create_accounting_run,
		}

	@property
	def settings(self):
		if not hasattr(self, "_settings"):
			self._settings = frappe.get_doc(self.connection_doctype, self.connection_name())
		return self._settings

	# ---------------------------------------------------------------------------
	# header
	# ---------------------------------------------------------------------------

	def get_status(self) -> dict:
		if not self.connection_name():
			return {"state": "not_configured"}
		settings = self.settings
		if not settings.enabled:
			state = "disabled"
		elif settings.last_health_status == "Error":
			state = "error"
		elif settings.company_id:
			state = "connected"
		else:
			state = "not_configured"
		details = []
		if settings.company_id:
			details.append(_("PayFit company {0}").format(settings.company_id))
		if settings.enable_leave_push:
			details.append(
				_("Leaves both ways") if settings.has_write_scope else _("Leaves both ways (no write access)")
			)
		elif settings.enable_leave_sync:
			details.append(_("Leaves from PayFit"))
		return {
			"state": state,
			"details": details,
			"health": settings.last_health_check and {"at": settings.last_health_check},
		}

	def overview(self) -> dict:
		# a connection saved without a successful test still shows its page
		data = super().overview()
		if self.connection_name() and data.get("status", {}).get("state") == "not_configured":
			data |= {
				"status": data["status"] | {"state": "error", "details": [_("Test the connection")]},
				"exchanges": [],
				"attention": [
					attention(
						"connect",
						_("Enter the API key in the settings, then test the connection."),
						action("test_connection", _("Test connection")),
					)
				],
				"setup": self.get_setup(),
				"more_actions": self.get_more_actions(),
			}
		return data

	# ---------------------------------------------------------------------------
	# exchanges
	# ---------------------------------------------------------------------------

	def get_exchanges(self) -> list[dict]:
		return [self.import_card(), self.push_card(), self.payroll_card()]

	def import_card(self) -> dict:
		enabled = self.settings.enable_leave_sync
		return exchange(
			"leaves_import",
			"Leaves Import",
			_("Leaves from PayFit"),
			schedule(self.settings.enabled and enabled, _("Nightly"), _("Off")),
			self.last_run("Leaves Import"),
			metric=(self.count_syncs("PayFit", "Synced"), _("leaves imported")),
			details=[
				(_("Skipped"), self.count_syncs("PayFit", "Skipped")),
				(_("Failed"), self.count_syncs("PayFit", "Failed")),
			],
			actions=[
				period_action(
					"sync_leaves",
					_("Sync now"),
					periods=self.get_sync_periods(),
					effects=[
						_("Creates and submits the leaves approved in PayFit."),
						_("Cancels and amends the leaves that changed in PayFit."),
						_("Cancels in Dokos the leaves deleted in PayFit."),
					],
					primary=True,
					disabled=not enabled,
				),
				action("imported_leaves", _("Tracked absences"), route=self.sync_list(origin="PayFit")),
			],
		)

	def get_sync_periods(self) -> list[dict]:
		"""The default window of the synchronisation first, as the dialog opens on it."""
		start, to_date = self.settings.leave_sync_from_date, add_days(today(), absences.LOOKAHEAD_DAYS)
		rolling = getdate(add_days(today(), -absences.LOOKBACK_DAYS))
		if not start or getdate(start) >= rolling:
			from_date = getdate(start) if start else rolling
			return [period("rolling", _("Default period"), from_date, to_date)]

		periods = [
			period("rolling", _("Last 90 days and coming year"), rolling, to_date),
			period("start", _("Since {0}").format(format_date(start)), start, to_date),
		]
		return periods if self.settings.last_leave_sync else periods[::-1]

	def push_card(self) -> dict:
		enabled = self.settings.enable_leave_sync and self.settings.enable_leave_push
		waiting = self.count_syncs("Dokos", "Queued") + self.count_syncs("Dokos", "Failed")
		return exchange(
			"leaves_push",
			"Leaves Push",
			_("Leaves to PayFit"),
			schedule(self.settings.enabled and enabled, _("On approval"), _("Off")),
			self.last_run("Leaves Push"),
			metric=(self.count_syncs("Dokos", "Synced"), _("leaves sent")),
			details=[
				(_("Leave types"), ", ".join(self.pushed_leave_types()) or None),
				(_("Waiting"), waiting),
			],
			actions=[
				action("retry_push", _("Retry failed"), disabled=not (enabled and waiting)),
				action("pushed_leaves", _("Tracked leaves"), route=self.sync_list(origin="Dokos")),
			],
		)

	def payroll_card(self) -> dict:
		this_year = getdate(today()).replace(month=1, day=1)
		booked = frappe.db.count(
			RUN, {"company": self.company, "status": "Submitted", "period_start": (">=", this_year)}
		)
		return exchange(
			"payroll",
			"Payroll",
			_("Payroll accounting"),
			schedule(False, off=_("Monthly")),
			self.last_run("Payroll"),
			metric=(booked, _("months booked this year")),
			details=[(_("Drafts"), frappe.db.count(RUN, {"company": self.company, "status": "Draft"}))],
			actions=[
				action("create_accounting_run", _("Generate entry"), args="month", primary=True),
				action("runs", _("Accounting runs"), route=["List", RUN, {"company": self.company}]),
			],
		)

	# ---------------------------------------------------------------------------
	# needs attention
	# ---------------------------------------------------------------------------

	def get_attention(self) -> list[dict]:
		settings, items = self.settings, []
		if settings.last_health_status == "Error":
			items.append(
				attention(
					"health",
					_("The last connection check failed: {0}").format(settings.last_health_message),
					action("test_connection", _("Test again")),
				)
			)
		if settings.enable_leave_push and not settings.has_write_scope:
			items.append(
				attention(
					"write_scope",
					_(
						"The API key cannot create absences in PayFit. Ask PayFit for the {0} scope, then test the connection again."
					).format(connection.WRITE_SCOPE),
					action("test_connection", _("Test again")),
				)
			)
		if failed := self.count_syncs("Dokos", "Failed"):
			items.append(
				attention(
					"push_failed",
					_("{0} leaves could not be sent to PayFit.").format(failed),
					action("retry_push", _("Retry")),
				)
			)
		if failed := self.count_syncs("PayFit", "Failed"):
			items.append(
				attention(
					"import_failed",
					_("{0} PayFit absences could not become leave applications.").format(failed),
					action(
						"failed_imports", _("Review"), route=self.sync_list(origin="PayFit", status="Failed")
					),
				)
			)
		if settings.enable_leave_sync and (
			unmapped := sum(1 for row in settings.absence_types if not row.leave_type and not row.ignore)
		):
			items.append(
				attention(
					"absence_types",
					_("{0} PayFit absence types are not mapped to a leave type.").format(unmapped),
					self.form_action(_("Map them")),
				)
			)
		if unlinked := sum(1 for row in settings.employee_mappings if not row.employee):
			items.append(
				attention(
					"contracts",
					_("{0} PayFit contracts are not linked to an employee.").format(unlinked),
					self.form_action(_("Link them")),
				)
			)
		if unmapped := sum(1 for row in settings.account_mappings if not row.account):
			items.append(
				attention(
					"accounts",
					_("{0} PayFit accounts are not mapped to an account.").format(unmapped),
					self.form_action(_("Map them")),
				)
			)
		if month := self.get_missing_month():
			items.append(
				attention(
					"missing_month",
					_("The payroll of {0} has no entry yet.").format(format_date(month, "MMMM yyyy")),
					action("create_accounting_run", _("Generate entry"), args="month"),
				)
			)
		if drafts := frappe.db.count(RUN, {"company": self.company, "status": "Draft"}):
			items.append(
				attention(
					"draft_runs",
					_("{0} payroll journal entries are still drafts.").format(drafts),
					action(
						"draft_runs",
						_("Review"),
						route=["List", RUN, {"company": self.company, "status": "Draft"}],
					),
				)
			)
		return items

	# ---------------------------------------------------------------------------
	# setup
	# ---------------------------------------------------------------------------

	def get_setup(self) -> list[dict]:
		rows = []
		# setup step -> the action that does it
		actions = {
			"connection": action("test_connection", _("Test")),
			"accounting": action("load_accounts", _("Load accounts")),
			"employees": action("fetch_employees", _("Fetch employees")),
			"leaves": action("fetch_absence_types", _("Fetch types")),
		}
		for step in connection.get_setup_status(self.settings):
			rows.append(
				setup_row(
					step["key"],
					step["label"],
					step["detail"],
					actions[step["key"]],
					status=step["status"],
				)
			)
		return rows

	def get_more_actions(self) -> list[dict]:
		return [
			action("all_absences", _("Tracked absences and leaves"), route=self.sync_list()),
			action("runs", _("Accounting runs"), route=["List", RUN, {"company": self.company}]),
		]

	def describe_result(self, action: str, result) -> dict:
		result = result or {}
		if action == "test_connection":
			return {"message": result["message"], "indicator": "green" if result["status"] == "OK" else "red"}
		if action == "load_accounts":
			message = _("{0} accounts added, {1} still to map").format(result["added"], result["unmapped"])
		elif action == "fetch_employees":
			message = _("{0} of {1} contracts linked to an employee").format(
				result["matched"], result["total"]
			)
		elif action == "fetch_absence_types":
			message = _("{0} absence types added, {1} still to map").format(
				result["added"], result["unmapped"]
			)
		elif action == "sync_leaves":
			return queued(_("The synchronisation has started. The page updates when it ends."))
		elif action == "retry_push":
			return queued(_("The leaves are being sent again. The page updates when it ends."))
		elif action == "month_runs":
			return {}
		elif action == "create_accounting_run":
			message = _("Draft payroll entry created")
		else:
			return super().describe_result(action, result)
		return {"message": message, "indicator": "green"}

	# ---------------------------------------------------------------------------
	# helpers
	# ---------------------------------------------------------------------------

	def count_syncs(self, origin: str, status: str) -> int:
		return frappe.db.count(SYNC, {"company": self.company, "origin": origin, "status": status})

	def get_missing_month(self):
		"""The last month, when the company books its payroll here and that month has no entry."""
		month = getdate(get_first_day(add_months(today(), -1)))
		runs = {"company": self.company, "status": ("!=", "Cancelled")}
		if frappe.db.exists(RUN, runs | {"period_start": month}):
			return None
		return month if frappe.db.exists(RUN, runs | {"period_start": ("<", month)}) else None

	def pushed_leave_types(self) -> list[str]:
		return [
			row.leave_type for row in self.settings.absence_types if row.push_to_payfit and row.leave_type
		]

	def sync_list(self, **filters) -> list:
		return ["List", SYNC, {"company": self.company, **filters}]

	def form_action(self, label: str) -> dict:
		return action("open_form", label, route=["Form", self.connection_doctype, self.connection_name()])


def queued(message: str) -> dict:
	return {"message": message, "indicator": "blue"}
