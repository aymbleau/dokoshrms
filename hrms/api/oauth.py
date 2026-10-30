"""Compatibility endpoint for OAuth configuration."""

import frappe

from hrms.api.auth import oauth_providers as _oauth_providers


@frappe.whitelist(allow_guest=True)
def oauth_providers():
	return _oauth_providers()
