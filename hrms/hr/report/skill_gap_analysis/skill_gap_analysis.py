# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Compares the skills an employee has declared against the skills their job requires.

The comparison is only meaningful because both sides are expressed on the same
5-point rating scale: ``Job Profile Skill.required_proficiency`` and
``Employee Skill.proficiency`` are Frappe Rating fields, stored as a fraction of 5.
``Skill Proficiency Level`` gives each step of that scale a name.
"""

import frappe
from frappe import _

from hrms.hr.doctype.skill_proficiency_level.skill_proficiency_level import (
	get_level_names,
	rating_to_level,
)

Filters = frappe._dict


def execute(filters: Filters | None = None) -> tuple:
	filters = frappe._dict(filters or {})

	employees = get_employees(filters)
	if not employees:
		return get_columns(), [], None, None, get_report_summary([])

	requirements = get_requirements(employees, filters)
	declared = get_declared_skills(list(employees))

	data = build_rows(employees, requirements, declared, filters)
	chart = get_chart_data(data)
	summary = get_report_summary(data)

	return get_columns(), data, None, chart, summary


def get_columns() -> list[dict]:
	return [
		{
			"label": _("Employee"),
			"fieldname": "employee",
			"fieldtype": "Link",
			"options": "Employee",
			"width": 120,
		},
		{
			"label": _("Employee Name"),
			"fieldname": "employee_name",
			"fieldtype": "Data",
			"width": 180,
		},
		{
			"label": _("Department"),
			"fieldname": "department",
			"fieldtype": "Link",
			"options": "Department",
			"width": 150,
		},
		{
			"label": _("Job Profile"),
			"fieldname": "job_profile",
			"fieldtype": "Link",
			"options": "Job Profile",
			"width": 160,
		},
		{
			"label": _("Skill"),
			"fieldname": "skill",
			"fieldtype": "Link",
			"options": "Skill",
			"width": 160,
		},
		{
			"label": _("Category"),
			"fieldname": "skill_category",
			"fieldtype": "Link",
			"options": "Skill Category",
			"width": 130,
		},
		{
			"label": _("Essential"),
			"fieldname": "is_essential",
			"fieldtype": "Check",
			"width": 80,
		},
		{
			"label": _("Required"),
			"fieldname": "required_level_label",
			"fieldtype": "Data",
			"width": 150,
		},
		{
			"label": _("Current"),
			"fieldname": "current_level_label",
			"fieldtype": "Data",
			"width": 150,
		},
		{
			"label": _("Gap"),
			"fieldname": "gap",
			"fieldtype": "Int",
			"width": 70,
		},
	]


def get_employees(filters: Filters) -> dict[str, frappe._dict]:
	"""Active employees in scope, keyed by name."""
	conditions = {"status": "Active"}

	for key in ("company", "department", "designation", "employee"):
		if filters.get(key):
			conditions["name" if key == "employee" else key] = filters.get(key)

	if filters.get("job_profile"):
		conditions["job_profile"] = filters.get("job_profile")

	rows = frappe.get_all(
		"Employee",
		filters=conditions,
		fields=["name", "employee_name", "department", "designation", "job_profile"],
		order_by="employee_name asc",
	)
	return {row.name: row for row in rows}


def get_requirements(employees: dict[str, frappe._dict], filters: Filters) -> dict[str, list[frappe._dict]]:
	"""Required skills per employee, resolved through their job profile.

	Employees without an explicit ``job_profile`` fall back to an active profile
	matching their designation, so the report is useful before every record is tagged.
	"""
	designations = {emp.designation for emp in employees.values() if emp.designation}

	profile_by_designation = {}
	if designations:
		for row in frappe.get_all(
			"Job Profile",
			filters={"designation": ("in", list(designations)), "is_active": 1},
			fields=["name", "designation"],
		):
			# First profile wins; a designation is not expected to have several.
			profile_by_designation.setdefault(row.designation, row.name)

	profile_of_employee = {}
	for name, emp in employees.items():
		profile = emp.job_profile or profile_by_designation.get(emp.designation)
		if profile and (not filters.get("job_profile") or profile == filters.get("job_profile")):
			profile_of_employee[name] = profile

	profiles = set(profile_of_employee.values())
	if not profiles:
		return {}

	skill_rows = frappe.get_all(
		"Job Profile Skill",
		filters={"parenttype": "Job Profile", "parent": ("in", list(profiles))},
		fields=["parent", "skill", "required_proficiency", "is_essential"],
		order_by="idx asc",
	)
	skills_by_profile = {}
	for row in skill_rows:
		skills_by_profile.setdefault(row.parent, []).append(row)

	return {
		employee: [frappe._dict(row, job_profile=profile) for row in skills_by_profile.get(profile, [])]
		for employee, profile in profile_of_employee.items()
	}


def get_declared_skills(employees: list[str]) -> dict[tuple[str, str], float]:
	"""Declared proficiency keyed by ``(employee, skill)``.

	Employee Skill rows hang off Employee Skill Map, so the map is resolved first
	rather than assuming its name equals the employee id.
	"""
	maps = frappe.get_all(
		"Employee Skill Map",
		filters={"employee": ("in", employees)},
		fields=["name", "employee"],
	)
	if not maps:
		return {}

	employee_of_map = {row.name: row.employee for row in maps}

	rows = frappe.get_all(
		"Employee Skill",
		filters={"parenttype": "Employee Skill Map", "parent": ("in", list(employee_of_map))},
		fields=["parent", "skill", "proficiency"],
	)

	declared = {}
	for row in rows:
		employee = employee_of_map.get(row.parent)
		if not employee:
			continue
		key = (employee, row.skill)
		# Keep the strongest declaration if a skill somehow appears twice.
		declared[key] = max(declared.get(key, 0), row.proficiency or 0)

	return declared


def build_rows(
	employees: dict[str, frappe._dict],
	requirements: dict[str, list[frappe._dict]],
	declared: dict[tuple[str, str], float],
	filters: Filters,
) -> list[dict]:
	only_gaps = filters.get("only_gaps", 1)
	essential_only = filters.get("essential_only", 0)

	skill_categories = get_skill_categories(requirements)
	level_names = get_level_names()

	data = []
	for employee, required_skills in requirements.items():
		emp = employees[employee]
		for requirement in required_skills:
			if essential_only and not requirement.is_essential:
				continue

			required_level = rating_to_level(requirement.required_proficiency)
			current_level = rating_to_level(declared.get((employee, requirement.skill)))
			gap = required_level - current_level

			if only_gaps and gap <= 0:
				continue

			data.append(
				{
					"employee": employee,
					"employee_name": emp.employee_name,
					"department": emp.department,
					"job_profile": requirement.job_profile,
					"skill": requirement.skill,
					"skill_category": skill_categories.get(requirement.skill),
					"is_essential": requirement.is_essential,
					# Raw rating alongside the label: callers that act on a row (raising a
					# training need with a target level) need the value, not its rendering.
					"required_rating": requirement.required_proficiency,
					"required_level_label": label_for(required_level, level_names),
					"current_level_label": (
						label_for(current_level, level_names) if current_level else _("Not declared")
					),
					"gap": gap,
				}
			)

	data.sort(key=lambda row: (-row["gap"], row["employee_name"] or "", row["skill"]))
	return data


def label_for(level: int, level_names: dict[int, str]) -> str:
	if not level:
		return ""
	name = level_names.get(level)
	return f"{level} — {name}" if name else str(level)


def get_skill_categories(requirements: dict[str, list[frappe._dict]]) -> dict[str, str]:
	skills = {row.skill for rows in requirements.values() for row in rows}
	if not skills:
		return {}
	return {
		row.name: row.skill_category
		for row in frappe.get_all(
			"Skill", filters={"name": ("in", list(skills))}, fields=["name", "skill_category"]
		)
	}


def get_chart_data(data: list[dict]) -> dict | None:
	"""Which skills the organisation is short of, worst first."""
	if not data:
		return None

	totals = {}
	for row in data:
		totals[row["skill"]] = totals.get(row["skill"], 0) + row["gap"]

	top = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:10]

	return {
		"data": {
			"labels": [skill for skill, _total in top],
			"datasets": [{"name": _("Cumulated gap"), "values": [total for _skill, total in top]}],
		},
		"type": "bar",
		"fieldtype": "Int",
	}


def get_report_summary(data: list[dict]) -> list[dict]:
	employees_concerned = len({row["employee"] for row in data})
	essential_gaps = sum(1 for row in data if row["is_essential"])

	return [
		{
			"value": len(data),
			"label": _("Skill gaps"),
			"datatype": "Int",
		},
		{
			"value": employees_concerned,
			"label": _("Employees concerned"),
			"datatype": "Int",
		},
		{
			"value": essential_gaps,
			"label": _("On essential skills"),
			"datatype": "Int",
			"indicator": "Red" if essential_gaps else "Green",
		},
	]
