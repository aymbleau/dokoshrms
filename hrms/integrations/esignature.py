# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Bridge between HR documents and the `esignature` app.

The esignature app is deliberately generic: an envelope points at any document
through ``reference_doctype``/``reference_docname``. This module supplies the HR
half of that link — which HR documents can be sent, and who should sign them —
so an offer or a contract can be sent for signature without leaving the HR flow.

Every entry point is guarded: the whole feature no-ops when the app is absent
rather than raising, so hrms stays installable on its own.
"""

import frappe
from frappe import _

# HR documents that can be sent for signature, mapped to the field holding the
# signer's email address. Explicit rather than a wildcard: sending an arbitrary
# doctype for signature is not something an HR screen should be able to ask for.
SIGNABLE_DOCTYPES = {
	"Job Offer": "applicant_email",
	"Employment Contract": None,
	"Appointment Letter": None,
}

# ESignature Settings offers "DocuSign" / "Adobe"; ESignature Envelope offers
# "DocuSign" / "Adobe Sign". The values do not line up, so they are mapped rather
# than copied.
PROVIDER_BY_SETTING = {
	"DocuSign": "DocuSign",
	"Adobe": "Adobe Sign",
}


def is_available() -> bool:
	"""Whether the esignature app is installed and its doctypes are synced."""
	return frappe.db.exists("DocType", "ESignature Envelope") is not None


@frappe.whitelist()
def send_for_signature(doctype: str, name: str, signers: list | str | None = None) -> str:
	"""Create a draft signature envelope for an HR document.

	Returns the envelope name. The envelope is left in Draft: it is sent from the
	esignature app itself, which owns the provider credentials and the sending flow.
	"""
	if not is_available():
		frappe.throw(
			_("The electronic signature app is not installed on this site."),
			title=_("Not Available"),
		)

	if doctype not in SIGNABLE_DOCTYPES:
		frappe.throw(
			_("{0} cannot be sent for signature.").format(doctype),
			frappe.PermissionError,
			title=_("Not Signable"),
		)

	# The caller must be allowed to read the source document, and to create the
	# envelope that will carry it.
	if not frappe.has_permission(doctype, ptype="read", doc=name):
		raise frappe.PermissionError
	if not frappe.has_permission("ESignature Envelope", ptype="create"):
		raise frappe.PermissionError

	doc = frappe.get_doc(doctype, name)

	existing = frappe.db.exists(
		"ESignature Envelope",
		{
			"reference_doctype": doctype,
			"reference_docname": name,
			"status": ("not in", ["Cancelled", "Error"]),
		},
	)
	if existing:
		# Sending the same document twice would put two competing envelopes in front
		# of the signer, so the live one is returned instead.
		return existing

	files = _attached_files(doctype, name)
	if not files:
		frappe.throw(
			_("Attach the document to be signed to {0} first.").format(frappe.bold(name)),
			title=_("Nothing to Sign"),
		)

	recipients = _resolve_signers(doc, signers)
	if not recipients:
		frappe.throw(
			_("No signer email could be determined for {0}.").format(frappe.bold(name)),
			title=_("No Signer"),
		)

	envelope = frappe.get_doc(
		{
			"doctype": "ESignature Envelope",
			"user": frappe.session.user,
			"status": "Draft",
			"envelope_title": _("{0} — {1}").format(_(doctype), name),
			"reference_doctype": doctype,
			"reference_docname": name,
			"signing_order": 1,
			"provider": _default_provider(),
			"files": [{"file": file_name} for file_name in files],
			"users": [
				{
					"order": index + 1,
					"email": signer["email"],
					"full_name": signer.get("full_name"),
					"role": "Signer",
					"status": "Pending",
				}
				for index, signer in enumerate(recipients)
			],
		}
	)
	envelope.insert()

	return envelope.name


@frappe.whitelist()
def get_envelope(doctype: str, name: str) -> dict | None:
	"""The live signature envelope for an HR document, if there is one."""
	if not is_available() or doctype not in SIGNABLE_DOCTYPES:
		return None

	if not frappe.has_permission(doctype, ptype="read", doc=name):
		raise frappe.PermissionError

	envelope = frappe.db.get_value(
		"ESignature Envelope",
		{"reference_doctype": doctype, "reference_docname": name},
		["name", "status", "provider", "provider_status"],
		as_dict=True,
		order_by="creation desc",
	)
	return envelope


def _attached_files(doctype: str, name: str) -> list[str]:
	"""File records attached to the source document, newest first."""
	return frappe.get_all(
		"File",
		filters={"attached_to_doctype": doctype, "attached_to_name": name},
		pluck="name",
		order_by="creation desc",
	)


def _default_provider() -> str:
	"""Provider configured in ESignature Settings, translated to the envelope's vocabulary.

	The two doctypes spell Adobe differently — settings offer "Adobe", the envelope
	expects "Adobe Sign" — so the value cannot simply be copied across.
	"""
	provider = frappe.db.get_single_value("ESignature Settings", "provider")
	return PROVIDER_BY_SETTING.get(provider, "DocuSign")


def _resolve_signers(doc, signers: list | str | None) -> list[dict]:
	"""Who should sign, from an explicit list or from the document itself."""
	if signers:
		if isinstance(signers, str):
			signers = frappe.parse_json(signers)
		return [
			{"email": entry["email"], "full_name": entry.get("full_name")}
			for entry in signers
			if entry.get("email")
		]

	email_field = SIGNABLE_DOCTYPES.get(doc.doctype)
	if email_field and doc.get(email_field):
		return [{"email": doc.get(email_field), "full_name": doc.get("applicant_name")}]

	# Everything else is signed by the employee the document is about.
	employee = doc.get("employee")
	if not employee:
		return []

	contact = frappe.db.get_value(
		"Employee",
		employee,
		["employee_name", "company_email", "personal_email", "prefered_email"],
		as_dict=True,
	)
	if not contact:
		return []

	email = contact.prefered_email or contact.company_email or contact.personal_email
	return [{"email": email, "full_name": contact.employee_name}] if email else []
