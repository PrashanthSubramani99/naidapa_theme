"""Logo, favicon and app name for the desk, login and portal pages.

Website Settings is the single source of truth, as it is in stock ERPNext.
``Website Settings -> App Logo / Favicon / App Name`` is the one place to set
them, and this module reads them the way Frappe does instead of keeping a
resolution order of its own.

That is a change from the earlier design, which is why it is worth spelling out.
Frappe resolves the logo ``Website Settings -> Navbar Settings -> app_logo_url
hook``. The theme used to resolve ``Navbar Settings -> Theme Settings ->
Website Settings`` -- the same sources in a different order, plus a private copy
of its own (``Theme Settings.sidebar_logo`` / ``favicon_image``). Two chains that
disagree meant a value set on one screen could silently lose to another, so a
``sync_branding`` hook existed only to mirror values between them. With one
chain there is nothing to reconcile and that hook is gone. The favicon in
particular used to fall back to the *logo*, so setting a favicon could appear to
do nothing; it now comes from the favicon field.

Navbar Settings is untouched: it remains Frappe's own fallback for the logo.

See myWorks/docs/theme-audit/2026-09-20-branding-settings-consolidation-plan.md
"""

import frappe
from frappe import _
from frappe.core.doctype.navbar_settings.navbar_settings import get_app_logo

DEFAULT_FAVICON = "/assets/frappe/images/frappe-favicon.svg"

# Website Settings fields that a Guest has to be able to load, because the login
# page renders them for visitors who are not logged in.
GUEST_VISIBLE_FIELDS = ("app_logo", "favicon")


def get_logo():
	"""Logo for the desk sidebar and the login card.

	Frappe's own resolver, unmodified: Website Settings, then Navbar Settings, then
	the ``app_logo_url`` hook.
	"""
	return get_app_logo()


def get_favicon():
	"""Favicon for every page: desk, login, portal and website."""
	favicon = frappe.get_website_settings("favicon")
	# Frappe's own get_website_context() skips this placeholder the same way.
	if favicon and favicon != "attach_files:":
		return favicon
	return DEFAULT_FAVICON


def get_app_name():
	"""The name shown in the browser tab, the desk shell and the login card.

	Never falls back to "Frappe" -- that is the framework's name, not a
	tenant's identity, and showing it (or any vendor name) is exactly the
	kind of leak the theme must not ship.

	Order: the tenant's own explicit setting, then their own Company name
	(already configured via the ERPNext setup wizard on every real site, so
	this is free and genuinely theirs), then a neutral generic label.

	This lives here, beside the logo and favicon resolvers, because it is the
	same question -- "what is this tenant called?" -- and it has to answer
	identically everywhere. It used to exist only in ``www/app.py``, so the
	desk showed the tenant's name while ``www/login.py`` still fell through to
	the literal string "Frappe" on the one page an unauthenticated visitor
	sees. See section 3.9 of
	myWorks/docs/theme-audit/2026-09-20-naidapa-theme-safety-audit.md.
	"""
	explicit = frappe.get_website_settings("app_name") or frappe.get_system_settings("app_name")
	if explicit and explicit != "Frappe":
		return explicit

	default_company = frappe.defaults.get_global_default("company")
	if default_company:
		company_name = frappe.db.get_value("Company", default_company, "company_name")
		if company_name:
			return company_name

	return "ERP"


def publish_logo_url(url):
	"""Return a Guest-reachable URL for ``url``.

	A logo has to render on the login page, where the viewer is a Guest, but
	Frappe serves ``/private/files/...`` only to authenticated users holding
	permission on the backing File -- a Guest request gets 403, so a logo uploaded
	as a private attachment leaves the login page logo and the favicon broken.

	Uploads dropped onto an Attach field are private by default, so promote the
	File to public here. ``File.handle_is_private_changed`` moves it from
	``private/files`` to ``public/files`` and rewrites ``file_url`` to
	``/files/...``; the caller is responsible for writing the returned URL back
	over the stale ``/private/files/...`` value.
	"""
	if not url or not url.startswith("/private/files/"):
		return url

	name = frappe.db.get_value("File", {"file_url": url}, "name")
	if not name:
		return url

	file_doc = frappe.get_doc("File", name)
	if not file_doc.is_private:
		return file_doc.file_url

	file_doc.is_private = 0
	file_doc.save(ignore_permissions=True)
	return file_doc.file_url


def publish_branding_files(doc, method=None):
	"""``Website Settings`` validate hook: make the logo and favicon Guest-readable.

	Runs before the document is written, so the corrected ``/files/...`` URL is
	saved with the same save. That avoids a second write, and the cache and
	re-entrancy problems a write from an ``on_update`` hook would bring.

	This makes a private file public, using ``ignore_permissions``, so it says so:
	the person saving is told which file was published rather than finding out
	later that it is world-readable.
	"""
	published = []
	for fieldname in GUEST_VISIBLE_FIELDS:
		url = doc.get(fieldname)
		public_url = publish_logo_url(url)
		if public_url != url:
			doc.set(fieldname, public_url)
			published.append(doc.meta.get_label(fieldname))

	if published:
		frappe.msgprint(
			_(
				"{0} was uploaded as a private file. It has been made public so the login page can "
				"show it to people who are not logged in."
			).format(", ".join(published)),
			indicator="orange",
			alert=True,
		)
