"""Compatibility routes for the Dokos RH frontend.

The implementations live in domain modules. Historical routes and imported
symbols remain available while external clients migrate.
"""

import frappe
from frappe.query_builder.functions import Count
from frappe.utils import add_days, add_months, cint, flt, getdate, now_datetime, today
from frappe.utils.file_manager import safe_b64decode, save_file
from frappe.utils.nestedset import get_descendants_of

from erpnext.setup.utils import get_exchange_rate

from hrms.api import approvals as approvals_api
from hrms.api import attendance as attendance_api
from hrms.api import employees as employees_api
from hrms.api import leave as leave_api
from hrms.api import (
	get_attendance_requests,
	get_expense_claims,
	get_shift_requests,
	get_shifts,
)
from hrms.api.employees import _DIRECTORY_FIELDS
