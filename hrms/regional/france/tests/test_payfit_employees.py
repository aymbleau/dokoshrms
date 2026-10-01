# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

from unittest.mock import patch

from hrms.regional.france.integrations.payfit.employees import fetch_employees
from hrms.regional.france.tests.test_payfit_accounting import (
	REQUEST,
	ensure_employee,
	make_connection,
	mock_response,
)
from hrms.tests.utils import HRMSTestSuite


def payfit_directory(collaborators, contracts):
	def respond(method, url, **kwargs):
		if url.endswith("/collaborators"):
			return mock_response({"collaborators": collaborators, "meta": {}})
		return mock_response({"contracts": contracts, "meta": {}})

	return respond


class TestPayfitEmployees(HRMSTestSuite):
	def test_matches_by_email_then_name_and_keeps_manual_links(self):
		by_email = ensure_employee("Someone Else", email="claire.payfit@example.com")
		by_name = ensure_employee("Hélène Payfit")
		manual = ensure_employee("Manual Payfit")
		ensure_employee("Twin Payfit")
		ensure_employee("Twin-Payfit")

		connection = make_connection(
			employee_mappings=[
				{"payfit_contract_id": "ctr_manual", "employee": manual, "match_method": "Manual"}
			]
		)
		collaborators = [
			{
				"id": "col_1",
				"firstName": "Claire",
				"lastName": "Martin",
				"email": "Claire.Payfit@example.com",
			},
			{"id": "col_2", "firstName": "Helene", "lastName": "Payfit"},
			{"id": "col_3", "firstName": "Somebody", "lastName": "Different"},
			{"id": "col_4", "firstName": "Twin", "lastName": "Payfit"},
		]
		contracts = [
			{"id": "ctr_email", "collaboratorId": "col_1"},
			{"id": "ctr_name", "collaboratorId": "col_2"},
			{"id": "ctr_manual", "collaboratorId": "col_3"},
			{"id": "ctr_twin", "collaboratorId": "col_4"},
		]
		with patch(REQUEST, side_effect=payfit_directory(collaborators, contracts)):
			result = fetch_employees(connection)

		rows = {row.payfit_contract_id: row for row in connection.employee_mappings}
		self.assertEqual((rows["ctr_email"].employee, rows["ctr_email"].match_method), (by_email, "Email"))
		self.assertEqual((rows["ctr_name"].employee, rows["ctr_name"].match_method), (by_name, "Name"))
		self.assertEqual((rows["ctr_manual"].employee, rows["ctr_manual"].match_method), (manual, "Manual"))
		self.assertEqual(rows["ctr_manual"].payfit_name, "Somebody Different")
		self.assertFalse(rows["ctr_twin"].employee)
		self.assertEqual(result, {"total": 4, "matched": 3})
