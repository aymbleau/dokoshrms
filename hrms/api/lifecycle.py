# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import getdate, today

from hrms.api.security_utils import _assert_hr_area


@frappe.whitelist()
def get_lifecycle_summary() -> dict:
	"""Number-card figures for the Lifecycle (Tenure) area header."""
	_assert_hr_area()
	t = getdate(today())
	year_start = t.replace(month=1, day=1)
	month_start = t.replace(day=1)

	new_hires_this_year = frappe.db.count("Employee", {"date_of_joining": [">=", year_start]})
	separations_this_year = frappe.db.count("Employee Separation", {"creation": [">=", year_start]})
	grievances_open = frappe.db.count("Employee Grievance", {"status": "Open"})
	trainings_this_month = frappe.db.count("Training Event", {"creation": [">=", month_start]})

	return {
		"new_hires_this_year": new_hires_this_year,
		"separations_this_year": separations_this_year,
		"grievances_open": grievances_open,
		"trainings_this_month": trainings_this_month,
	}


@frappe.whitelist()
def get_onboarding_dashboard():
	_assert_hr_area()
	onboardings = frappe.get_all(
		"Employee Onboarding",
		fields=[
			"name",
			"employee_name",
			"designation",
			"department",
			"boarding_status",
			"date_of_joining",
		],
		order_by="date_of_joining desc",
	)

	# Fetch activities and tasks in batches; the old per-onboarding query counted
	# each existing Task once even when several activities referenced it.
	tasks_by_onboarding = {}
	statuses_by_task = {}
	if onboardings:
		activities = frappe.get_all(
			"Employee Boarding Activity",
			filters={"parent": ["in", [ob.name for ob in onboardings]], "task": ["is", "set"]},
			fields=["parent", "task"],
		)
		for activity in activities:
			tasks_by_onboarding.setdefault(activity.parent, set()).add(activity.task)
		task_names = {activity.task for activity in activities}
		if task_names:
			statuses_by_task = {
				task.name: task.status
				for task in frappe.get_all("Task", filters={"name": ["in", list(task_names)]}, fields=["name", "status"])
			}

	pipeline_counts = {}
	tasks_pending_total = 0
	for ob in onboardings:
		statuses = [statuses_by_task[name] for name in tasks_by_onboarding.get(ob.name, set()) if name in statuses_by_task]
		ob["total_tasks"] = len(statuses)
		ob["completed_tasks"] = sum(status == "Completed" for status in statuses)
		tasks_pending_total += ob["total_tasks"] - ob["completed_tasks"]
		pipeline_counts[ob.boarding_status] = pipeline_counts.get(ob.boarding_status, 0) + 1

	pending_statuses = {"Pending", "In Process"}

	return {
		"new_joiners": len(onboardings),
		"pending": len([o for o in onboardings if o.boarding_status in pending_statuses]),
		"tasks_pending": tasks_pending_total,
		"completed": len([o for o in onboardings if o.boarding_status == "Completed"]),
		"pipeline": [{"status": k, "count": v} for k, v in pipeline_counts.items()],
		"onboardings": onboardings,
	}
