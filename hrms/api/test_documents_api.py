from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import documents, dokosrh


class TestDocumentRoutes(TestCase):
	def test_routes_preserve_signatures_and_http_methods(self):
		for name in (
			"get_my_documents",
			"get_hr_documents_overview",
			"get_hr_documents",
			"get_employee_document_type",
		):
			with self.subTest(name=name):
				old, new = getattr(dokosrh, name), getattr(documents, name)
				self.assertEqual(signature(old), signature(new))
				self.assertIn(old, frappe.whitelisted)
				self.assertIn(new, frappe.whitelisted)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])

	def test_legacy_routes_delegate_arguments_and_responses(self):
		for name, args in (
			("get_my_documents", ()),
			("get_hr_documents_overview", ()),
			("get_hr_documents", ()),
			("get_employee_document_type", ("Passport",)),
		):
			with self.subTest(name=name), patch.object(documents, name, return_value={"result": 1}) as endpoint:
				self.assertEqual(getattr(dokosrh, name)(*args), {"result": 1})
				endpoint.assert_called_once_with(*args)
