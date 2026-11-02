# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Employee training journey, catalogue and requests."""

import frappe
from frappe.utils import getdate, now_datetime

from hrms.api.security_utils import _require_employee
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


