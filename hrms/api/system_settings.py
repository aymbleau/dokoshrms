"""Compatibility endpoint for login configuration."""

import frappe

from hrms.api.auth import get_user_pass_login_disabled as _get_user_pass_login_disabled


@frappe.whitelist(allow_guest=True)
def get_user_pass_login_disabled():
	return _get_user_pass_login_disabled()
