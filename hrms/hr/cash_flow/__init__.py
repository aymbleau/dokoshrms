# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Cash flow forecast sources contributed by the HR app.

Registered on ERPNext's ``cash_flow_forecast_providers`` hook, so the forecast
engine picks them up without erpnext knowing this app exists.
"""


def get_providers():
	return {"Outflow": ["hrms.hr.cash_flow.employee_advances.EmployeeAdvances"]}
