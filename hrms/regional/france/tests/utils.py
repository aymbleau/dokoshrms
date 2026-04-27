from typing import TYPE_CHECKING

import frappe

from erpnext.setup.doctype.holiday_list.test_holiday_list import make_holiday_list

from hrms.regional.france.hr.bank_holidays import get_french_bank_holidays
from hrms.regional.france.setup import setup

if TYPE_CHECKING:
	from erpnext.setup.doctype.holiday_list.holiday_list import HolidayList


def setup_tests_for_france():
	frappe.flags.country = "France"
	frappe.flags.company = None

	setup()

	leave_types = [
		{
			"doctype": "Leave Type",
			"leave_type_name": "Congés Payés sur jours ouvrables",
			"name": "Congés Payés sur jours ouvrables",
			"allow_encashment": 0,
			"is_carry_forward": 1,
			"include_holiday": 0,
			"is_compensatory": 0,
			"max_leaves_allowed": 30,
			"allow_negative": 1,
			"is_earned_leave": 1,
			"earned_leave_frequency": "Congés payés sur jours ouvrables",
			"period_start_day": 1,
			"period_start_month": 6,
			"period_end_day": 31,
			"period_end_month": 5,
			"expire_carry_forwarded_leaves_after_days": 1,
		},
		{
			"doctype": "Leave Type",
			"leave_type_name": "Congés Payés sur jours ouvrés",
			"name": "Congés Payés sur jours ouvrés",
			"allow_encashment": 0,
			"is_carry_forward": 1,
			"include_holiday": 0,
			"is_compensatory": 0,
			"max_leaves_allowed": 25,
			"allow_negative": 1,
			"is_earned_leave": 1,
			"earned_leave_frequency": "Congés payés sur jours ouvrés",
			"period_start_day": 1,
			"period_start_month": 6,
			"period_end_day": 31,
			"period_end_month": 5,
			"expire_carry_forwarded_leaves_after_days": 1,
		},
		{
			"doctype": "Leave Type",
			"leave_type_name": "Mariage - Cadres",
			"name": "Mariage - Cadres",
			"max_leaves_allowed": 4,
			"calculate_in_business_days": 0,
		},
		{
			"doctype": "Leave Type",
			"leave_type_name": "Mariage - Non cadres",
			"name": "Mariage - Non cadres",
			"max_leaves_allowed": 4,
			"calculate_in_business_days": 1,
		},
	]
	for leave_type in leave_types:
		doc = frappe.get_doc(leave_type)
		doc.insert(ignore_permissions=True, ignore_if_duplicate=True)

	for year in [2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027]:
		bank_holidays = [
			{"holiday_date": value, "description": key}
			for key, value in get_french_bank_holidays(year).items()
		]
		holiday_list: HolidayList = make_holiday_list(
			f"_Test France Holiday List {year} - Jours ouvrés",
			f"{year}-01-01",
			f"{year}-12-31",
			bank_holidays,
		)
		holiday_list.weekly_off = "Saturday"
		holiday_list.get_weekly_off_dates()
		holiday_list.weekly_off = "Sunday"
		holiday_list.get_weekly_off_dates()
		holiday_list.save()

	for year in [2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027]:
		bank_holidays = [
			{"holiday_date": value, "description": key}
			for key, value in get_french_bank_holidays(year).items()
		]
		holiday_list: HolidayList = make_holiday_list(
			f"_Test France Holiday List {year} - Jours ouvrables",
			f"{year}-01-01",
			f"{year}-12-31",
			bank_holidays,
		)
		holiday_list.weekly_off = "Sunday"
		holiday_list.get_weekly_off_dates()
		holiday_list.save()

	for contract_type in ["Temps plein", "Temps partiel"]:
		frappe.get_doc(
			{
				"doctype": "Employment Contract Type",
				"employment_contract_type": contract_type,
			}
		).insert(ignore_if_duplicate=True)
