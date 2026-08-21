import frappe
from frappe.boot import load_translations

no_cache = 1


def get_context(context):
	csrf_token = frappe.sessions.get_csrf_token()
	frappe.db.commit()  # nosemgrep
	context = frappe._dict()
	context.csrf_token = csrf_token
	context.boot = get_boot()
	context.site_name = frappe.local.site
	return context


# Guest access is required by the Vite dev server, which fetches the boot payload
# before a session cookie exists. developer_mode is never on in production, and the
# payload carries no user or site data beyond the route and translations.
@frappe.whitelist(  # nosemgrep: frappe-semgrep-rules.rules.security.guest-whitelisted-method
	methods=["POST"], allow_guest=True
)
def get_context_for_dev():
	if not frappe.conf.developer_mode:
		frappe.throw(frappe._("This method is only meant for developer mode"))
	return get_boot()


def get_boot():
	bootinfo = frappe._dict(
		{
			"site_name": frappe.local.site,
			"default_route": "/dokosrh",
		}
	)

	load_translations(bootinfo)
	# Cast away the werkzeug LocalProxy that load_translations sets on `lang`:
	# the frappeui boot injection serialises each key with Jinja's stdlib
	# `tojson`, which can't encode a LocalProxy.
	bootinfo.lang = str(frappe.lang)

	return bootinfo
