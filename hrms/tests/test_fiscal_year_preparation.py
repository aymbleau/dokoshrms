from datetime import datetime
from unittest import TestCase
from unittest.mock import Mock, mock_open, patch

from hrms.tests import test_utils


class TestFiscalYearPreparation(TestCase):
	def test_scopes_fixtures_to_test_company_and_is_idempotent(self):
		fake_frappe = Mock()
		existing = {"_Test Fiscal Year 2023"}
		created = []

		def exists(doctype, name):
			return doctype == "Company" or name in existing

		def get_doc(values):
			doc = Mock()

			def insert(**kwargs):
				created.append(values)
				existing.add(values["year"])

			doc.insert.side_effect = insert
			return doc

		fake_frappe.db.exists.side_effect = exists
		fake_frappe.get_doc.side_effect = get_doc
		fixtures = '[{"year":"_Test Fiscal Year 2023","year_start_date":"2023-01-01","year_end_date":"2023-12-31"},{"year":"_Test Fiscal Year 2024","year_start_date":"2024-01-01","year_end_date":"2024-12-31"}]'
		with (
			patch.object(test_utils, "frappe", fake_frappe),
			patch.object(test_utils, "now_datetime", return_value=datetime(2026, 1, 1)),
			patch("builtins.open", mock_open(read_data=fixtures)),
		):
			test_utils.prepare_test_fiscal_years()
			test_utils.prepare_test_fiscal_years()

		self.assertEqual([row["year"] for row in created], ["_Test Fiscal Year 2024", "_Test Fiscal Year 2026"])
		for row in created:
			self.assertEqual(row["companies"], [{"company": "_Test Company"}])
