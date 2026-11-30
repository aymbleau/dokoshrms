# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""@dokos: HTTP client for the PayFit partner API.

The API authenticates with a company API key sent as a Bearer token. List endpoints
are paginated with ``nextPageToken`` / ``maxResults`` (max 50) and the key is rate
limited (HTTP 429), so :meth:`PayfitClient.request` waits and retries.

Absences can be created and cancelled (scope ``time:write``) but not updated: a change
is a cancellation followed by a new absence.
"""

import time
from collections.abc import Iterator
from typing import TYPE_CHECKING

import requests

import frappe
from frappe import _

if TYPE_CHECKING:
	from hrms.hr.doctype.payfit_connection.payfit_connection import PayfitConnection

REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
PAGE_SIZE = 50


class PayfitClient:
	def __init__(self, connection: "PayfitConnection"):
		self.connection = connection
		self.base_url = (connection.base_url or "").rstrip("/")

	@property
	def api_key(self) -> str:
		api_key = self.connection.get_password("api_key", raise_exception=False)
		if not api_key:
			frappe.throw(_("Please set the PayFit API key first."))
		return api_key

	@property
	def company_path(self) -> str:
		if not self.connection.company_id:
			frappe.throw(_("Test the PayFit connection first to retrieve the PayFit company."))
		return f"{self.base_url}/companies/{self.connection.company_id}"

	def request(
		self, method: str, url: str, accept_status: tuple[int, ...] = (), **kwargs
	) -> requests.Response:
		"""Send a request, retrying on rate limits; throw a readable error otherwise.

		A status listed in ``accept_status`` is returned to the caller instead.
		"""
		headers = {
			"Authorization": f"Bearer {self.api_key}",
			"Content-Type": "application/json",
			"Accept": "application/json",
		}
		for attempt in range(MAX_RETRIES + 1):
			try:
				response = requests.request(method, url, headers=headers, timeout=REQUEST_TIMEOUT, **kwargs)
			except requests.RequestException:
				frappe.log_error(title="PayFit API")
				frappe.throw(_("Could not reach the PayFit API. Please check your network and settings."))

			if response.status_code == 429 and attempt < MAX_RETRIES:
				time.sleep(_retry_delay(response, attempt))
				continue
			break

		if not response.ok and response.status_code not in accept_status:
			frappe.log_error(
				title="PayFit API", message=f"{method} {url} -> {response.status_code}\n{response.text}"
			)
			frappe.throw(
				_("PayFit API returned an error ({0}): {1}").format(
					response.status_code, frappe.utils.escape_html(response.text[:500])
				)
			)
		return response

	def get(self, path: str, params: dict | None = None):
		return self.request("GET", f"{self.company_path}/{path}", params=params).json()

	def paginate(self, path: str, key: str, params: dict | None = None) -> Iterator[dict]:
		"""Yield every item of a paginated list endpoint."""
		params = {**(params or {}), "maxResults": PAGE_SIZE}
		while True:
			payload = self.get(path, params)
			if isinstance(payload, list):
				yield from payload
				return

			yield from payload.get(key) or []
			meta = payload.get("meta") or {}
			token = meta.get("nextPageToken") or payload.get("nextPageToken")
			if not token:
				return
			params["nextPageToken"] = token

	def introspect(self) -> dict:
		# PayFit expects the key both as the Bearer header and in the body.
		return self.request("POST", self.connection.introspect_url, json={"token": self.api_key}).json()

	def accounting(self, year: int, month: int) -> list[dict]:
		entries = self.get("accounting-v2", {"date": f"{year:04d}{month:02d}"})
		if not isinstance(entries, list):
			frappe.throw(_("Unexpected PayFit response: expected a list of accounting entries."))
		return entries

	def list_absences(self, contract_id: str | None = None) -> list[dict]:
		params = {"contractId": contract_id} if contract_id else None
		return [flatten_absence(absence) for absence in self.paginate("absences", "absences", params)]

	def create_absence(self, contract_id: str, absence_type: str, start: dict, end: dict) -> dict:
		"""Create an approved absence. ``start`` and ``end`` are ``{"date", "moment"}``."""
		payload = {"contractId": contract_id, "type": absence_type, "startDate": start, "endDate": end}
		return self.request("POST", f"{self.company_path}/absences", json=payload).json() or {}

	def cancel_absence(self, absence_id: str, comment: str | None = None) -> bool:
		"""Cancel an absence. Return ``False`` when PayFit no longer knows it."""
		response = self.request(
			"DELETE",
			f"{self.company_path}/absences/{absence_id}",
			accept_status=(404,),
			json={"comment": comment} if comment else None,
		)
		return response.status_code != 404

	def list_contracts(self) -> list[dict]:
		return list(self.paginate("contracts", "contracts"))

	def list_collaborators(self) -> list[dict]:
		return list(self.paginate("collaborators", "collaborators"))


def flatten_absence(absence: dict) -> dict:
	"""Split the ``{"date", "moment"}`` ends of a listed absence into plain fields.

	The rest of the integration reads ``startDate`` / ``startMoment`` and ``endDate`` /
	``endMoment``.
	"""
	flat = dict(absence)
	for end in ("start", "end"):
		value = absence.get(f"{end}Date")
		if isinstance(value, dict):
			flat[f"{end}Date"] = value.get("date")
			flat[f"{end}Moment"] = value.get("moment")
	return flat


def _retry_delay(response: requests.Response, attempt: int) -> float:
	retry_after = response.headers.get("Retry-After")
	try:
		return min(float(retry_after), 10.0)
	except (TypeError, ValueError):
		return float(2**attempt)
