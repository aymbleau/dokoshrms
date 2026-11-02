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

	def test_onboarding_checks_read_access_and_returns_only_visible_task_statuses(self):
		from unittest.mock import Mock

		doc = Mock()
		doc.name = "ONBOARD-1"
		doc.employee_name = "Employee"
		doc.boarding_status = "In Process"
		doc.date_of_joining = "2026-01-01"
		doc.get.return_value = [frappe._dict(activity_name="First", task="TASK-1"), frappe._dict(activity_name="Second", task="TASK-2")]
		with (
			patch.object(recruitment, "_assert_hr_area") as guard,
			patch.object(recruitment.frappe, "get_doc", return_value=doc),
			patch.object(recruitment.frappe, "get_list", return_value=[frappe._dict(name="TASK-1", status="Completed")]),
		):
			result = recruitment.get_applicant_onboarding("ONBOARD-1")
		guard.assert_called_once_with()
		doc.check_permission.assert_called_once_with("read")
		self.assertEqual([row["status"] for row in result["activities"]], ["Completed", None])

	def test_onboarding_stops_before_loading_tasks_when_access_is_denied(self):
		from unittest.mock import Mock

		doc = Mock()
		doc.check_permission.side_effect = frappe.PermissionError
		with (
			patch.object(recruitment, "_assert_hr_area"),
			patch.object(recruitment.frappe, "get_doc", return_value=doc),
			patch.object(recruitment.frappe, "get_list") as get_list,
		):
			with self.assertRaises(frappe.PermissionError):
				recruitment.get_applicant_onboarding("ONBOARD-1")
			get_list.assert_not_called()

	def test_job_openings_checks_hr_access_before_querying(self):
		with (
			patch.object(recruitment, "_assert_hr_area", side_effect=frappe.PermissionError),
			patch.object(dokosrh.frappe, "get_all") as get_all,
		):
			with self.assertRaises(frappe.PermissionError):
				dokosrh.get_job_openings()
			get_all.assert_not_called()

	def test_job_openings_legacy_route_preserves_contract(self):
		old, new = dokosrh.get_job_openings, recruitment.get_job_openings
		self.assertEqual(signature(old), signature(new))
		self.assertIn(old, frappe.whitelisted)
		self.assertIn(new, frappe.whitelisted)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[old], frappe.allowed_http_methods_for_whitelisted_func[new])
		with patch.object(recruitment, "get_job_openings", return_value=[]) as endpoint:
			self.assertEqual(old({"status": "Open"}, None, 2, 10), [])
			endpoint.assert_called_once_with({"status": "Open"}, None, 2, 10)
