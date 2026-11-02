from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import frappe

from hrms.api import dokosrh, recruitment


class TestRecruitmentRoutes(TestCase):
	def test_pipeline_route_preserves_contract_and_delegates(self):
		old, new = dokosrh.get_recruitment_pipeline, recruitment.get_recruitment_pipeline
		self.assertEqual(signature(old), signature(new))
		self.assertIn(old, frappe.whitelisted)
		self.assertIn(new, frappe.whitelisted)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
		with patch.object(recruitment, "get_recruitment_pipeline", return_value={"pipeline": []}) as endpoint:
			self.assertEqual(old(), {"pipeline": []})
			endpoint.assert_called_once_with()

	def test_pipeline_groups_candidates_and_interviews(self):
		applicants = [
			frappe._dict(name="A", status="Shortlisted", job_title=None),
			frappe._dict(name="B", status="Accepted", job_title=None),
			frappe._dict(name="C", status="Rejected", job_title=None),
		]
		interviews = [frappe._dict(job_applicant="A", status="Pending")]
		def get_all(doctype, **kwargs):
			return {"Job Applicant": applicants, "Interview": interviews}.get(doctype, [])
		with patch.object(recruitment, "_assert_hr_area") as guard, patch.object(recruitment.frappe, "get_all", side_effect=get_all):
			result = recruitment.get_recruitment_pipeline()
		guard.assert_called_once_with()
		self.assertEqual([group["status"] for group in result["pipeline"]], ["interviews_in_progress", "offer_accepted", "rejected"])
		self.assertEqual(result["pipeline"][0]["applicants"][0]["interviews"], interviews)
