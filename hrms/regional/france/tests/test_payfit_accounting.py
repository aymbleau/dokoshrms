# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

from unittest.mock import MagicMock, patch

import frappe
from frappe.utils import add_months, get_first_day, getdate, today

from hrms.regional.france.integrations.payfit import accounting
from hrms.regional.france.integrations.payfit.client import PayfitClient
from hrms.regional.france.integrations.payfit.employees import normalize_name
from hrms.tests.utils import HRMSTestSuite

REQUEST = "hrms.regional.france.integrations.payfit.client.requests.request"
COMPANY = "_Test Company"


def mock_response(json_data, ok: bool = True, status_code: int = 200, headers: dict | None = None):
	response = MagicMock()
	response.ok = ok
	response.status_code = status_code
	response.json.return_value = json_data
	response.text = str(json_data)
	response.headers = headers or {}
	return response


def make_connection(**values):
	if frappe.db.exists("Payfit Connection", COMPANY):
		frappe.delete_doc("Payfit Connection", COMPANY, force=True)
	connection = frappe.new_doc("Payfit Connection")
	connection.update(
		{
			"company": COMPANY,
			"api_key": "test-key",
			"company_id": "comp_123",
			"last_health_status": "OK",
			"cost_center": frappe.get_value("Cost Center", {"company": COMPANY, "is_group": 0}, "name"),
		}
	)
	connection.update(values)
	connection.insert()
	return connection


def ensure_account(account_number: str, account_type: str = "", root_type: str | None = None) -> str:
	if existing := frappe.get_value(
		"Account", {"company": COMPANY, "account_number": account_number}, "name"
	):
		return existing
	root_type = root_type or ("Liability" if account_type in ("Payable", "Receivable") else "Expense")
	account = frappe.new_doc("Account")
	account.update(
		{
			"account_name": f"PayFit Test {account_number}",
			"account_number": account_number,
			"company": COMPANY,
			"parent_account": frappe.get_value(
				"Account", {"company": COMPANY, "is_group": 1, "root_type": root_type}, "name"
			),
			"root_type": root_type,
			"account_type": account_type,
		}
	)
	account.insert()
	return account.name


def ensure_employee(employee_name: str, email: str | None = None) -> str:
	if existing := frappe.get_value("Employee", {"company": COMPANY, "employee_name": employee_name}, "name"):
		return existing
	employee = frappe.new_doc("Employee")
	employee.update(
		{
			"first_name": employee_name,
			"company": COMPANY,
			"gender": frappe.get_value("Gender", {}, "name") or "Other",
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2020-01-01",
			"status": "Active",
			"company_email": email,
		}
	)
	employee.insert()
	return employee.name


class TestPayfitAccounting(HRMSTestSuite):
	def setUp(self):
		super().setUp()
		self.period = getdate(add_months(get_first_day(today()), -1))
		frappe.db.delete("Payfit Accounting Run", {"company": COMPANY})

	def create_run(self, connection, entries):
		with patch(REQUEST, return_value=mock_response(entries)):
			name = accounting.create_accounting_run(connection, self.period.year, self.period.month)
		return frappe.get_doc("Payfit Accounting Run", name)

	# --- helpers -------------------------------------------------------------------

	def test_normalize_account_number(self):
		self.assertEqual(accounting.normalize_account_number("6411000"), "6411")
		self.assertEqual(accounting.normalize_account_number("64110000000000000000"), "6411")
		self.assertEqual(accounting.normalize_account_number("0000"), "0")

	def test_normalize_name(self):
		self.assertEqual(normalize_name("CharlesHenri Decultot"), normalize_name("Charles-Henri Decultot"))
		self.assertEqual(normalize_name("Loïc Oberle"), "loicoberle")

	def test_future_month_refused(self):
		connection = make_connection()
		next_month = add_months(get_first_day(today()), 1)
		with self.assertRaises(frappe.ValidationError):
			accounting.create_accounting_run(connection, next_month.year, next_month.month)

	# --- client --------------------------------------------------------------------

	def test_accounting_request(self):
		connection = make_connection()
		with patch(REQUEST, return_value=mock_response([])) as request:
			PayfitClient(connection).accounting(2024, 1)
		args, kwargs = request.call_args
		self.assertEqual(args[0], "GET")
		self.assertTrue(args[1].endswith("/companies/comp_123/accounting-v2"))
		self.assertEqual(kwargs["params"], {"date": "202401"})
		self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-key")

	def test_pagination(self):
		connection = make_connection()
		pages = [
			mock_response({"contracts": [{"id": "a"}], "meta": {"nextPageToken": "next"}}),
			mock_response({"contracts": [{"id": "b"}], "meta": {}}),
		]
		with patch(REQUEST, side_effect=pages) as request:
			contracts = PayfitClient(connection).list_contracts()
		self.assertEqual([c["id"] for c in contracts], ["a", "b"])
		self.assertEqual(request.call_args.kwargs["params"]["nextPageToken"], "next")

	@patch("hrms.regional.france.integrations.payfit.client.time.sleep")
	def test_rate_limit_retry(self, sleep):
		connection = make_connection()
		responses = [
			mock_response({}, ok=False, status_code=429, headers={"Retry-After": "1"}),
			mock_response([]),
		]
		with patch(REQUEST, side_effect=responses):
			self.assertEqual(PayfitClient(connection).accounting(2024, 1), [])
		sleep.assert_called_once_with(1.0)

	# --- account resolution ----------------------------------------------------------

	def test_resolve_accounts_requires_mapping(self):
		ensure_account("99990000000000000000", "Expense Account")
		connection = make_connection()
		with self.assertRaises(frappe.ValidationError):
			accounting.resolve_accounts(connection, [{"accountId": "9999000"}])

	def test_resolve_accounts_uses_mapping(self):
		account = ensure_account("64580000000000000000", "Expense Account")
		connection = make_connection(account_mappings=[{"payfit_account": "6458200", "account": account}])
		mapping = accounting.resolve_accounts(connection, [{"accountId": "6458200"}])
		self.assertEqual(mapping["6458200"], {"name": account, "account_type": "Expense Account"})

	# --- runs ------------------------------------------------------------------------

	def test_run_aggregates_non_party_lines(self):
		account = ensure_account("99991000000000000000", "Expense Account")
		connection = make_connection(account_mappings=[{"payfit_account": "9999100", "account": account}])
		run = self.create_run(
			connection,
			[
				{"accountId": "9999100", "employeeFullName": "Alice", "debit": 4500},
				{"accountId": "9999100", "employeeFullName": "Bob", "debit": 1500},
			],
		)
		journal_entry = frappe.get_doc("Journal Entry", run.journal_entry)

		self.assertEqual(journal_entry.docstatus, 0)
		self.assertEqual(len(journal_entry.accounts), 1)
		self.assertEqual(journal_entry.accounts[0].debit_in_account_currency, 6000)
		self.assertEqual(journal_entry.posting_date, getdate(frappe.utils.get_last_day(self.period)))
		self.assertEqual(run.status, "Draft")
		self.assertEqual(run.payfit_entry_count, 2)
		self.assertEqual(run.employee_count, 2)
		self.assertEqual(run.total_debit, 6000)
		self.assertEqual(run.name, f"PAYFIT-_TC-{self.period.strftime('%Y-%m')}")

	def test_run_splits_party_lines_per_employee(self):
		payable = ensure_account("42117000000000000000", "Payable")
		alice = ensure_employee("PayFit Alice")
		bob = ensure_employee("PayFit Bob")
		connection = make_connection(account_mappings=[{"payfit_account": "4211700", "account": payable}])
		run = self.create_run(
			connection,
			[
				{"accountId": "4211700", "employeeFullName": "PayFit Alice", "credit": 2500},
				{"accountId": "4211700", "employeeFullName": "PayFit Bob", "credit": 1800},
			],
		)
		rows = frappe.get_doc("Journal Entry", run.journal_entry).accounts
		self.assertEqual(
			{row.party: row.credit_in_account_currency for row in rows}, {alice: 2500, bob: 1800}
		)
		self.assertTrue(all(row.party_type == "Employee" for row in rows))

	def test_run_uses_contract_link(self):
		payable = ensure_account("42113000000000000000", "Payable")
		employee = ensure_employee("Override Target")
		connection = make_connection(
			account_mappings=[{"payfit_account": "4211300", "account": payable}],
			employee_mappings=[{"payfit_contract_id": "ctr_override", "employee": employee}],
		)
		run = self.create_run(
			connection,
			[
				{
					"accountId": "4211300",
					"contractId": "ctr_override",
					"employeeFullName": "Totally Different Name",
					"credit": 1700,
				}
			],
		)
		self.assertEqual(frappe.get_doc("Journal Entry", run.journal_entry).accounts[0].party, employee)

	def test_run_ambiguous_name_unresolved(self):
		# The pair differs only by punctuation so the case/accent-insensitive collation
		# still stores two rows.
		payable = ensure_account("42112000000000000000", "Payable")
		ensure_employee("Jean Dupont")
		ensure_employee("Jean-Dupont")
		connection = make_connection(account_mappings=[{"payfit_account": "4211200", "account": payable}])
		with self.assertRaisesRegex(frappe.ValidationError, "Jean Dupont"):
			self.create_run(
				connection, [{"accountId": "4211200", "employeeFullName": "Jean Dupont", "credit": 300}]
			)

	def test_run_reports_all_unresolved_employees(self):
		payable = ensure_account("42114000000000000000", "Payable")
		connection = make_connection(account_mappings=[{"payfit_account": "4211400", "account": payable}])
		with self.assertRaises(frappe.ValidationError) as cm:
			self.create_run(
				connection,
				[
					{"accountId": "4211400", "employeeFullName": "Marie Curie", "credit": 100},
					{
						"accountId": "4211400",
						"contractId": "ctr_unknown",
						"employeeFullName": "Paul Martin",
						"credit": 200,
					},
				],
			)
		message = str(cm.exception)
		for expected in ("Marie Curie", "Paul Martin", "ctr_unknown"):
			self.assertIn(expected, message)
		self.assertFalse(frappe.db.exists("Payfit Accounting Run", {"company": COMPANY}))

	def test_run_skips_zero_net_lines(self):
		zero_net = ensure_account("99992000000000000000", "Expense Account")
		real = ensure_account("99993000000000000000", "Expense Account")
		connection = make_connection(
			account_mappings=[
				{"payfit_account": "9999200", "account": zero_net},
				{"payfit_account": "9999300", "account": real},
			]
		)
		run = self.create_run(
			connection,
			[
				{"accountId": "9999200", "debit": 1000},
				{"accountId": "9999200", "credit": 1000},
				{"accountId": "9999300", "debit": 750},
			],
		)
		self.assertEqual(
			[row.account for row in frappe.get_doc("Journal Entry", run.journal_entry).accounts], [real]
		)

	def test_run_all_zero_net_refused(self):
		zero_net = ensure_account("99994000000000000000", "Expense Account")
		connection = make_connection(account_mappings=[{"payfit_account": "9999400", "account": zero_net}])
		with self.assertRaises(frappe.ValidationError):
			self.create_run(
				connection, [{"accountId": "9999400", "debit": 500}, {"accountId": "9999400", "credit": 500}]
			)

	def test_run_no_entries_refused(self):
		with self.assertRaises(frappe.ValidationError):
			self.create_run(make_connection(), [])

	def test_month_cannot_be_generated_twice(self):
		account = ensure_account("99991000000000000000", "Expense Account")
		connection = make_connection(account_mappings=[{"payfit_account": "9999100", "account": account}])
		entries = [{"accountId": "9999100", "debit": 100}]
		self.create_run(connection, entries)
		with self.assertRaisesRegex(frappe.ValidationError, "already been generated"):
			self.create_run(connection, entries)

	def test_deleting_the_draft_releases_the_month(self):
		account = ensure_account("99991000000000000000", "Expense Account")
		connection = make_connection(account_mappings=[{"payfit_account": "9999100", "account": account}])
		entries = [{"accountId": "9999100", "debit": 100}]
		run = self.create_run(connection, entries)

		frappe.delete_doc("Journal Entry", run.journal_entry)
		run.reload()
		self.assertEqual(run.status, "Cancelled")
		self.assertFalse(run.journal_entry)

		regenerated = self.create_run(connection, entries)
		self.assertEqual(regenerated.name, run.name)
		self.assertEqual(regenerated.status, "Draft")
		self.assertTrue(regenerated.journal_entry)

	def test_payroll_summary_follows_the_journal_entry(self):
		expense = ensure_account("64110000000000000000", "Expense Account")
		payable = ensure_account("42110000000000000000", "Payable")
		urssaf = ensure_account("43100000000000000000", "", root_type="Liability")
		employee = ensure_employee("PayFit Summary")
		connection = make_connection(
			account_mappings=[
				{"payfit_account": "6411000", "account": expense},
				{"payfit_account": "4211000", "account": payable},
				{"payfit_account": "4310000", "account": urssaf},
			]
		)
		run = self.create_run(
			connection,
			[
				{"accountId": "6411000", "debit": 3000},
				{"accountId": "4211000", "employeeFullName": "PayFit Summary", "credit": 2000},
				{"accountId": "4310000", "credit": 1000},
			],
		)
		self.assertTrue(run.payroll_summary)
		summary = frappe.get_doc("Payroll Summary", run.payroll_summary)
		self.assertEqual(summary.docstatus, 0)
		self.assertEqual(summary.payroll_provider, "PayFit")
		self.assertEqual(getdate(summary.period_start), self.period)
		self.assertEqual(
			{(line.liability_account, line.party) for line in summary.lines},
			{(payable, employee), (urssaf, None)},
		)

		journal_entry = frappe.get_doc("Journal Entry", run.journal_entry)
		journal_entry.submit()
		self.assertEqual(frappe.db.get_value("Payfit Accounting Run", run.name, "status"), "Submitted")
		self.assertEqual(frappe.db.get_value("Payroll Summary", summary.name, "docstatus"), 1)

		journal_entry.cancel()
		self.assertEqual(frappe.db.get_value("Payfit Accounting Run", run.name, "status"), "Cancelled")
		self.assertEqual(frappe.db.get_value("Payroll Summary", summary.name, "docstatus"), 2)

	def test_load_accounts_prefills_matching_numbers(self):
		account = ensure_account("64580000000000000000", "Expense Account")
		connection = make_connection()
		entries = [
			{"accountId": "6458000", "accountLabel": "Cotisations"},
			{"accountId": "6458000"},
			{"accountId": "1234567"},
		]
		with patch(REQUEST, return_value=mock_response(entries)):
			result = accounting.load_accounts(connection)
		self.assertEqual(result, {"added": 2, "total": 2, "unmapped": 1})
		rows = {row.payfit_account: row for row in connection.account_mappings}
		self.assertEqual(rows["6458000"].account, account)
		self.assertEqual(rows["6458000"].payfit_label, "Cotisations")
		self.assertFalse(rows["1234567"].account)
