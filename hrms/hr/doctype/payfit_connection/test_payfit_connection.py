# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe

from hrms.regional.france.tests.test_payfit_accounting import make_connection
from hrms.tests.utils import HRMSTestSuite


class TestPayfitConnection(HRMSTestSuite):
	def test_api_key_only_goes_to_payfit(self):
		for url in ("http://partner-api.payfit.com", "https://payfit.com.evil.test", "https://10.0.0.1"):
			with self.assertRaises(frappe.ValidationError):
				make_connection(base_url=url)
		self.assertTrue(make_connection(base_url="https://partner-api.payfit.com").name)

	def test_rows_must_be_unique(self):
		with self.assertRaises(frappe.ValidationError):
			make_connection(
				absence_types=[{"payfit_type": "fr_rtt", "ignore": 1}, {"payfit_type": "fr_rtt", "ignore": 1}]
			)
