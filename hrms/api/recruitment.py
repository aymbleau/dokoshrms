# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Recruitment endpoints for Dokos RH."""

import frappe
from frappe.utils import add_days, getdate, today

from hrms.api.security_utils import _assert_hr_area


@frappe.whitelist()
def get_recruitment_pipeline():
	_assert_hr_area()
	applicants = frappe.get_all(
		"Job Applicant",
		fields=[
			"name",
			"applicant_name",
			"job_title",
			"status",
			"email_id",
			"applicant_rating",
			"creation",
			"designation",
		],
		order_by="creation desc",
	)

	if not applicants:
		return {"pipeline": []}

	applicant_names = [applicant.name for applicant in applicants]

	# ------------------------------------------------------------------
	# Job Openings
	# ------------------------------------------------------------------

	job_opening_names = list({applicant.job_title for applicant in applicants if applicant.job_title})

	job_openings = {}

	if job_opening_names:
		openings = frappe.get_all(
			"Job Opening",
			filters={"name": ["in", job_opening_names]},
			fields=[
				"name",
				"job_title",
				"designation",
				"department",
				"location",
			],
		)

		job_openings = {opening.name: opening for opening in openings}

	# ------------------------------------------------------------------
	# Interviews
	# ------------------------------------------------------------------

	interview_rows = frappe.get_all(
		"Interview",
		filters={
			"job_applicant": ["in", applicant_names],
		},
		fields=[
			"name",
			"job_applicant",
			"interview_type",
			"status",
			"scheduled_on",
			"from_time",
			"to_time",
			"designation",
		],
		order_by="scheduled_on asc, from_time asc",
	)

	interviews_by_applicant = {}

	for interview in interview_rows:
		interviews_by_applicant.setdefault(
			interview.job_applicant,
			[],
		).append(interview)

	# ------------------------------------------------------------------
	# Job Offers
	# ------------------------------------------------------------------

	offer_rows = frappe.get_all(
		"Job Offer",
		filters={
			"job_applicant": ["in", applicant_names],
		},
		fields=[
			"name",
			"job_applicant",
			"status",
			"offer_date",
		],
		order_by="offer_date desc",
	)

	offers_by_applicant = {}

	for offer in offer_rows:
		# Keep the most recent offer only.
		if offer.job_applicant not in offers_by_applicant:
			offers_by_applicant[offer.job_applicant] = offer

	# ------------------------------------------------------------------
	# Employees
	# ------------------------------------------------------------------

	employee_rows = frappe.get_all(
		"Employee",
		filters={
			"job_applicant": ["in", applicant_names],
		},
		fields=[
			"name",
			"employee_name",
			"job_applicant",
		],
	)

	employees_by_applicant = {employee.job_applicant: employee for employee in employee_rows}

	# ------------------------------------------------------------------
	# Employee Onboarding
	# ------------------------------------------------------------------

	onboarding_rows = frappe.get_all(
		"Employee Onboarding",
		filters={
			"job_applicant": ["in", applicant_names],
			"docstatus": ["!=", 2],
		},
		fields=[
			"name",
			"job_applicant",
			"employee",
			"employee_name",
			"boarding_status",
			"date_of_joining",
			"boarding_begins_on",
		],
	)

	onboarding_by_applicant = {onboarding.job_applicant: onboarding for onboarding in onboarding_rows}

	# ------------------------------------------------------------------
	# Compute recruitment stage
	# ------------------------------------------------------------------

	def compute_stage(applicant):
		status = applicant.status
		applicant_interviews = interviews_by_applicant.get(
			applicant.name,
			[],
		)

		offer = offers_by_applicant.get(applicant.name)
		onboarding = onboarding_by_applicant.get(applicant.name)
		_employee = employees_by_applicant.get(applicant.name)

		# --------------------------------------------------------------
		# Terminal / transversal statuses
		# --------------------------------------------------------------

		if status == "Rejected":
			return "rejected", False

		if status == "Hold":
			return "hold", False

		# --------------------------------------------------------------
		# Initial qualification
		# --------------------------------------------------------------

		if status in ("Open", "Replied"):
			return "to_qualify", False

		# --------------------------------------------------------------
		# Accepted
		# --------------------------------------------------------------

		if status == "Accepted":
			if onboarding:
				return "onboarding", False

			return "offer_accepted", False

		# --------------------------------------------------------------
		# Shortlisted
		# --------------------------------------------------------------

		if status == "Shortlisted":
			# Cancelled interviews do not participate in the calculation.
			active_interviews = [
				interview for interview in applicant_interviews if interview.status != "Cancelled"
			]

			has_rejected_interview = any(interview.status == "Rejected" for interview in active_interviews)

			# No active interview means that an interview must be scheduled.
			if not active_interviews:
				return "interview_to_schedule", has_rejected_interview

			# Any Pending / Under Review means that the interview process
			# is still active.
			has_pending_interview = any(
				interview.status in ("Pending", "Under Review") for interview in active_interviews
			)

			if has_pending_interview:
				return "interviews_in_progress", has_rejected_interview

			# At this point there are no Pending / Under Review interviews.
			#
			# If all active interviews are Cleared, the candidate is ready
			# for an offer.
			all_cleared = all(interview.status == "Cleared" for interview in active_interviews)

			if all_cleared:
				if offer:
					return "offer_sent", has_rejected_interview

				return "ready_for_offer", has_rejected_interview

			# Defensive fallback.
			#
			# This protects the pipeline if HRMS introduces another
			# Interview status later that we do not know about yet.
			return "interviews_in_progress", has_rejected_interview

		# --------------------------------------------------------------
		# Unknown status
		# --------------------------------------------------------------

		return "to_qualify", False

	# ------------------------------------------------------------------
	# Build pipeline
	# ------------------------------------------------------------------

	pipeline = {}

	for applicant in applicants:
		job_opening = job_openings.get(applicant.job_title)
		offer = offers_by_applicant.get(applicant.name)
		employee = employees_by_applicant.get(applicant.name)
		onboarding = onboarding_by_applicant.get(applicant.name)

		stage, has_rejected_interview = compute_stage(applicant)

		applicant["job_opening"] = job_opening
		applicant["offer"] = offer
		applicant["employee"] = employee
		applicant["onboarding"] = onboarding

		applicant["interviews"] = interviews_by_applicant.get(
			applicant.name,
			[],
		)

		applicant["has_rejected_interview"] = has_rejected_interview
		applicant["recruitment_stage"] = stage

		pipeline.setdefault(stage, []).append(applicant)

	# ------------------------------------------------------------------
	# Fixed Kanban order
	# ------------------------------------------------------------------

	stage_order = [
		"to_qualify",
		"interview_to_schedule",
		"interviews_in_progress",
		"ready_for_offer",
		"offer_sent",
		"offer_accepted",
		"onboarding",
		"hold",
		"rejected",
	]

	return {
		"pipeline": [
			{
				"status": stage,
				"applicants": pipeline.get(stage, []),
			}
			for stage in stage_order
			if pipeline.get(stage)
		]
	}



@frappe.whitelist()
def get_applicant_onboarding(name: str) -> dict:
	"""Return a readable onboarding and the statuses of its visible tasks."""
	_assert_hr_area()
	doc = frappe.get_doc("Employee Onboarding", name)
	doc.check_permission("read")
	activities = doc.get("activities") or []
	task_names = [row.task for row in activities if row.task]
	statuses = {}
	if task_names:
		statuses = {
			row.name: row.status
			for row in frappe.get_list("Task", filters={"name": ["in", task_names]}, fields=["name", "status"])
		}
	return {
		"name": doc.name,
		"employee_name": doc.employee_name,
		"boarding_status": doc.boarding_status,
		"date_of_joining": doc.date_of_joining,
		"activities": [
			{"name": row.activity_name, "task": row.task, "status": statuses.get(row.task)}
			for row in activities
		],
	}


@frappe.whitelist()
def get_job_openings(
	filters: dict | None = None,
	fields: list[str] | None = None,
	limit_start: int = 0,
	limit_page_length: int = 20,
) -> list[dict]:
	_assert_hr_area()
	if not filters:
		filters = {}

	if not fields:
		fields = [
			"name",
			"job_title",
			"designation",
			"department",
			"location",
			"status",
			"posted_on",
			"employment_type",
			"company",
		]

	job_openings = frappe.get_all(
		"Job Opening",
		filters=filters,
		fields=fields,
		limit_start=limit_start,
		limit_page_length=limit_page_length,
		order_by="posted_on desc",
	)

	if not job_openings:
		return []

	# Le Job Applicant est lié au Job Opening via son champ `job_title`.
	# Ici, `job_title` contient donc le nom de l'offre (name),
	# pas le titre affiché de l'offre.
	job_opening_names = list({opening.get("name") for opening in job_openings if opening.get("name")})

	applicant_counts = {}

	if job_opening_names:
		rows = frappe.db.sql(
			"""
            SELECT
                job_title,
                COUNT(*) AS applicants_count
            FROM `tabJob Applicant`
            WHERE job_title IN %(job_openings)s
            GROUP BY job_title
            """,
			{
				"job_openings": tuple(job_opening_names),
			},
			as_dict=True,
		)

		applicant_counts = {row["job_title"]: row["applicants_count"] for row in rows}

	for opening in job_openings:
		opening["applicants_count"] = applicant_counts.get(
			opening.get("name"),
			0,
		)

	return job_openings


@frappe.whitelist()
@frappe.read_only()
def get_recruitment_summary() -> dict:
	"""Number-card figures for the Recruitment area header.

	Returns recruitment KPIs used by the SPA SummaryWidget cards.
	"""
	_assert_hr_area()

	month_start = getdate(today()).replace(day=1)
	next_week = add_days(today(), 7)

	open_openings = frappe.db.count("Job Opening", {"status": "Open"})

	applicants_this_month = frappe.db.count("Job Applicant", {"creation": [">=", month_start]})

	interviews_next_7_days = frappe.db.sql(
		"""
    SELECT COUNT(DISTINCT job_applicant)
    FROM `tabInterview`
    WHERE scheduled_on BETWEEN %s AND %s
    """,
		(today(), next_week),
	)[0][0]

	offers_awaiting_response = frappe.db.count("Job Offer", {"status": "Awaiting Response"})

	return {
		"open_openings": open_openings,
		"applicants_this_month": applicants_this_month,
		"interviews_next_7_days": interviews_next_7_days,
		"offers_awaiting_response": offers_awaiting_response,
	}
