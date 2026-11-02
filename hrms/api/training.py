# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Employee training journey, catalogue and requests."""

import frappe
from frappe.utils import add_days, cint, flt, getdate, now_datetime

from hrms.api.security_utils import _assert_hr_area, _require_employee
from hrms.integrations import lms


@frappe.whitelist()
def get_my_training() -> dict:
	"""Return the current employee's training journey."""

	employee = _require_employee()

	events = frappe.db.sql(
		"""
        SELECT
            te.name,
            te.event_name,
            te.training_program,
            te.event_status,
            te.has_certificate,
            te.type,
            te.level,
            te.location,
            te.delivery_mode,
            te.start_time,
            te.end_time,
            te.docstatus,

            tee.status AS participant_status,
            tee.attendance,
            tee.is_mandatory

        FROM `tabTraining Event` te

        INNER JOIN `tabTraining Event Employee` tee
            ON tee.parent = te.name

        WHERE tee.employee = %(employee)s

        ORDER BY te.start_time DESC
        """,
		{
			"employee": employee,
		},
		as_dict=True,
	)

	now = now_datetime()
	current_year = now.year

	upcoming = []
	ongoing = []
	completed = []

	for event in events:
		start_time = event.start_time
		end_time = event.end_time

		# Session à venir
		if event.event_status == "Scheduled" and start_time and start_time > now:
			upcoming.append(event)

		# Session actuellement en cours
		elif event.event_status == "Scheduled" and start_time and end_time and start_time <= now <= end_time:
			ongoing.append(event)

		# Session officiellement terminée
		elif event.event_status == "Completed":
			completed.append(event)

		# Session planifiée dont la date est déjà passée mais jamais clôturée manuellement
		elif (
			event.event_status == "Scheduled"
			and start_time
			and start_time < now
			and (not end_time or end_time < now)
		):
			completed.append(event)

	this_year_events = [
		event for event in events if event.start_time and getdate(event.start_time).year == current_year
	]

	# Only SUBMITTED sessions are legally evaluatable: Training Feedback.validate()
	# rejects feedback on anything else ("Training Event must be submitted"), so a
	# draft event marked Completed must not surface as an action the employee can
	# take — otherwise To-evaluate offers a form that can never save.
	to_evaluate = [
		event
		for event in completed
		if event.participant_status != "Feedback Submitted" and event.docstatus == 1
	]

	# Nombre de formations disponibles dans le catalogue
	catalog = frappe.db.count(
		"Training Program",
		{"status": "Scheduled"},
	)

	employee_doc = frappe.db.get_value("Employee", employee, ["name", "employee_name"], as_dict=True)

	return {
		"employee": employee_doc,
		"upcoming": upcoming,
		"ongoing": ongoing,
		"completed": completed,
		"lms_available": lms.is_available(),
		"stats": {
			"this_year": len(this_year_events),
			"upcoming": len(upcoming),
			"to_evaluate": len(to_evaluate),
			"catalog": catalog,
		},
	}


@frappe.whitelist()
def get_training_catalogue(search: str | None = None) -> dict:
	"""Return active training programs with their next scheduled session."""

	filters = {
		"status": "Scheduled",
	}

	programs = frappe.get_all(
		"Training Program",
		filters=filters,
		fields=[
			"name",
			"training_program",
			"status",
			"company",
			"trainer_name",
			"trainer_email",
			"supplier",
			"description",
		],
		order_by="training_program asc",
	)

	if search:
		search = search.strip().lower()

		programs = [
			program
			for program in programs
			if search in (program.training_program or "").lower()
			or search in (program.description or "").lower()
			or search in (program.trainer_name or "").lower()
		]

	now = now_datetime()

	for program in programs:
		next_event = frappe.db.sql(
			"""
            SELECT
                name,
                event_name,
                event_status,
                type,
                level,
                location,
                delivery_mode,
                start_time,
                end_time,
                has_certificate
            FROM `tabTraining Event`
            WHERE
                training_program = %(training_program)s
                AND event_status = 'Scheduled'
                AND start_time >= %(now)s
            ORDER BY start_time ASC
            LIMIT 1
            """,
			{
				"training_program": program.name,
				"now": now,
			},
			as_dict=True,
		)

		program["next_event"] = next_event[0] if next_event else None

	return {
		"programs": programs,
	}


@frappe.whitelist()
def get_training_program_detail(training_program: str) -> dict:
	"""Return the employee-facing details of a training programme."""
	program = frappe.db.get_value(
		"Training Program",
		training_program,
		[
			"name",
			"training_program",
			"status",
			"company",
			"trainer_name",
			"trainer_email",
			"supplier",
			"description",
		],
		as_dict=True,
	)

	if not program:
		frappe.throw(frappe._("Training Program {0} not found.").format(training_program))

	events = frappe.db.sql(
		"""
                SELECT
                        name,
                        event_name,
                        event_status,
                        type,
                        level,
                        location,
                        delivery_mode,
                        start_time,
                        end_time,
                        has_certificate
                FROM `tabTraining Event`
                WHERE training_program = %(training_program)s
                  AND event_status = 'Scheduled'
                  AND start_time >= %(now)s
                ORDER BY start_time ASC
                """,
		{
			"training_program": training_program,
			"now": now_datetime(),
		},
		as_dict=True,
	)

	return {
		"program": program,
		"upcoming_events": events,
	}


@frappe.whitelist()
def request_training(training_program: str) -> str:
	"""Create a training request for the current employee."""
	employee = _require_employee()

	if not frappe.db.exists("Training Program", training_program):
		frappe.throw(frappe._("Training Program {0} not found.").format(training_program))

	company = frappe.db.get_value("Employee", employee, "company")

	# Avoid duplicate active requests for the same programme.
	existing = frappe.db.exists(
		"Training Request",
		{
			"employee": employee,
			"training_program": training_program,
			"status": ("in", ["Open", "Approved", "Planned"]),
		},
	)

	if existing:
		return existing

	request = frappe.get_doc(
		{
			"doctype": "Training Request",
			"employee": employee,
			"company": company,
			"source": "Employee",
			"training_program": training_program,
			"status": "Open",
			"priority": "Medium",
		}
	)

	request.insert()

	return request.name


@frappe.whitelist()
def get_training_summary() -> dict:
	"""Summary figures for the Training area header."""

	_assert_hr_area()

	now = now_datetime()

	# ---------------------------------------------------------
	# Training requests
	# ---------------------------------------------------------

	open_requests = frappe.db.count(
		"Training Request",
		{"status": "Open"},
	)

	approved_requests = frappe.db.count(
		"Training Request",
		{"status": "Approved"},
	)

	# ---------------------------------------------------------
	# Training events this year
	# ---------------------------------------------------------

	current_year = now.year

	training_events_this_year = frappe.db.count(
		"Training Event",
		{
			"start_time": [
				"between",
				[
					f"{current_year}-01-01 00:00:00",
					f"{current_year}-12-31 23:59:59",
				],
			],
		},
	)

	# ---------------------------------------------------------
	# Upcoming training events
	# ---------------------------------------------------------

	upcoming_events = frappe.get_all(
		"Training Event",
		filters={
			"event_status": "Scheduled",
			"start_time": (">=", now),
		},
		fields=["name"],
	)

	upcoming_event_names = [event.name for event in upcoming_events]

	# ---------------------------------------------------------
	# Participants on upcoming events
	# ---------------------------------------------------------

	upcoming_participants = 0
	mandatory_participants = 0

	if upcoming_event_names:
		participants = frappe.get_all(
			"Training Event Employee",
			filters={
				"parent": ["in", upcoming_event_names],
				"parenttype": "Training Event",
			},
			fields=["is_mandatory"],
		)

		upcoming_participants = len(participants)

		mandatory_participants = sum(1 for participant in participants if participant.is_mandatory)

	# ---------------------------------------------------------
	# Result
	# ---------------------------------------------------------

	return {
		"open_requests": open_requests,
		"approved_requests": approved_requests,
		"upcoming_events": len(upcoming_events),
		"training_events_this_year": training_events_this_year,
		"upcoming_participants": upcoming_participants,
		"mandatory_participants": mandatory_participants,
	}


@frappe.whitelist()
def get_training_dashboard() -> dict:
	"""Dashboard data for the Training area."""

	_assert_hr_area()

	now = now_datetime()

	# =========================================================
	# PROCHAINES SESSIONS
	# =========================================================

	events = frappe.get_all(
		"Training Event",
		filters={
			"start_time": (">=", now),
			"event_status": "Scheduled",
		},
		fields=[
			"name",
			"event_name",
			"training_program",
			"event_status",
			"type",
			"level",
			"location",
			"delivery_mode",
			"start_time",
			"end_time",
			"cost",
			"has_certificate",
		],
		order_by="start_time asc",
		limit_page_length=6,
	)

	upcoming_events = []

	for event in events:
		participants = frappe.get_all(
			"Training Event Employee",
			filters={
				"parent": event.name,
				"parenttype": "Training Event",
			},
			fields=[
				"employee",
				"employee_name",
				"status",
				"attendance",
				"is_mandatory",
			],
			order_by="idx asc",
		)

		participant_count = len(participants)

		mandatory_participants = [
			participant for participant in participants if cint(participant.is_mandatory)
		]

		upcoming_events.append(
			{
				**event,
				"participants": participants,
				"participant_count": participant_count,
				"mandatory_count": len(mandatory_participants),
			}
		)

	# =========================================================
	# DEMANDES À TRAITER
	# =========================================================

	requests = frappe.get_all(
		"Training Request",
		filters={
			"status": ["in", ["Open", "Approved"]],
		},
		fields=[
			"name",
			"employee",
			"employee_name",
			"department",
			"request_date",
			"source",
			"training_program",
			"priority",
			"estimated_cost",
			"status",
			"training_need",
			"justification",
		],
		order_by="request_date desc, creation desc",
		limit_page_length=8,
	)

	pending_requests = []

	for request in requests:
		pending_requests.append(
			{
				**request,
				"action_required": request.status == "Open",
			}
		)

	# =========================================================
	# STATISTIQUES
	# =========================================================

	upcoming_count = frappe.db.count(
		"Training Event",
		{
			"start_time": (">=", now),
			"event_status": "Scheduled",
		},
	)

	open_requests = frappe.db.count(
		"Training Request",
		{
			"status": "Open",
		},
	)

	approved_requests = frappe.db.count(
		"Training Request",
		{
			"status": "Approved",
		},
	)

	completed_requests = frappe.db.count(
		"Training Request",
		{
			"status": "Completed",
		},
	)

	# =========================================================
	# FORMATIONS CETTE ANNÉE
	# =========================================================

	training_events_this_year = frappe.db.count(
		"Training Event",
		{
			"start_time": [
				"between",
				[
					f"{now.year}-01-01 00:00:00",
					f"{now.year}-12-31 23:59:59",
				],
			],
		},
	)

	# =========================================================
	# BUDGET
	# =========================================================

	budget_row = frappe.db.get_all(
		"Training Plan",
		filters={
			"status": ["!=", "Cancelled"],
		},
		fields=[
			"total_budget",
			"committed_amount",
			"spent_amount",
			"remaining_budget",
		],
	)

	total_budget = sum(flt(row.total_budget) for row in budget_row)

	committed_amount = sum(flt(row.committed_amount) for row in budget_row)

	spent_amount = sum(flt(row.spent_amount) for row in budget_row)

	remaining_budget = sum(flt(row.remaining_budget) for row in budget_row)

	# =========================================================
	# PARTICIPANTS DES PROCHAINES SESSIONS
	# =========================================================

	upcoming_participant_count = sum(event["participant_count"] for event in upcoming_events)

	mandatory_participant_count = sum(event["mandatory_count"] for event in upcoming_events)

	# =========================================================
	# ALERTES — À SURVEILLER
	# =========================================================

	alerts = []

	# ---------------------------------------------------------
	# 1. DEMANDES OUVERTES DEPUIS 5 JOURS OU PLUS
	# ---------------------------------------------------------

	old_request_cutoff = add_days(now, -5)

	old_requests = frappe.get_all(
		"Training Request",
		filters={
			"status": "Open",
			"request_date": ("<=", old_request_cutoff.date()),
		},
		fields=[
			"name",
			"employee_name",
			"training_program",
			"request_date",
			"priority",
		],
		order_by="request_date asc",
		limit_page_length=20,
	)

	if old_requests:
		alerts.append(
			{
				"type": "warning",
				"icon": "clock",
				"title": f"{len(old_requests)} demande(s) en attente",
				"description": "Certaines demandes attendent depuis plus de 5 jours.",
				"count": len(old_requests),
				"route": "/training/requests",
			}
		)

	# ---------------------------------------------------------
	# 2. SESSIONS SANS PARTICIPANTS
	# ---------------------------------------------------------

	empty_events = [event for event in upcoming_events if event["participant_count"] == 0]

	if empty_events:
		first_empty_event = empty_events[0]

		alerts.append(
			{
				"type": "danger",
				"icon": "user-x",
				"title": first_empty_event["event_name"],
				"description": "Aucun participant n'est actuellement inscrit.",
				"count": len(empty_events),
				"event": first_empty_event["name"],
				"route": "/training/events",
			}
		)

	# ---------------------------------------------------------
	# 3. FORMATIONS AVEC PARTICIPANTS OBLIGATOIRES
	# ---------------------------------------------------------

	mandatory_events = [event for event in upcoming_events if event["mandatory_count"] > 0]

	if mandatory_events:
		first_mandatory_event = mandatory_events[0]

		alerts.append(
			{
				"type": "info",
				"icon": "shield",
				"title": first_mandatory_event["event_name"],
				"description": (
					f"{first_mandatory_event['mandatory_count']} " "participant(s) obligatoire(s)."
				),
				"count": first_mandatory_event["mandatory_count"],
				"event": first_mandatory_event["name"],
				"route": "/training/events",
			}
		)

	# =========================================================
	# RETOUR
	# =========================================================

	return {
		"upcoming_events": upcoming_events,
		"pending_requests": pending_requests,
		"alerts": alerts,
		"lms_available": lms.is_available(),
		"stats": {
			"upcoming_events": upcoming_count,
			"open_requests": open_requests,
			"approved_requests": approved_requests,
			"completed_requests": completed_requests,
			"training_events_this_year": training_events_this_year,
			"upcoming_participants": upcoming_participant_count,
			"mandatory_participants": mandatory_participant_count,
		},
		"budget": {
			"total_budget": total_budget,
			"committed_amount": committed_amount,
			"spent_amount": spent_amount,
			"remaining_budget": remaining_budget,
		},
	}
