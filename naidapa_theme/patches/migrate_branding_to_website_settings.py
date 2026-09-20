"""Move the logo and favicon from Theme Settings into Website Settings.

Website Settings is where stock ERPNext keeps ``app_logo`` and ``favicon``, and
Frappe's own ``get_app_logo()`` reads it first. Theme Settings used to carry
private copies (``sidebar_logo``, ``favicon_image``) and the theme resolved them
through a chain that disagreed with core's, so a value set in one screen could
silently lose to another. The duplicate fields are being removed; this patch
carries their values across first so nothing a site shows today changes.

Rules, each of which exists because breaking it loses or overwrites data:

* Copy only into an EMPTY Website Settings field. A value the tenant set there
  on purpose is never replaced.
* Run in ``[pre_model_sync]``. After the DocType is re-synced the old fields are
  gone from the meta and ``frappe.db.get_single_value`` raises for them, so a
  post-sync patch could not read the values it is meant to move.
* Read ``tabSingles`` directly for the same reason: the patch must stay safe to
  re-run after the fields have been removed, and it must never raise.
* ``Theme Settings.title`` is deliberately NOT migrated. Nothing ever read it,
  so it never had any effect; copying it into ``Website Settings.app_name``
  would change the browser-tab title and login card from the tenant's name to
  the vendor's, which is a new behaviour rather than a preserved one. It is
  reported instead, so the value is not lost.
"""

import frappe

# (Theme Settings field, Website Settings field)
COPY = (
	("sidebar_logo", "app_logo"),
	("favicon_image", "favicon"),
)


def _theme_value(field):
	"""Raw value from ``tabSingles`` -- works whether or not the field is in the meta."""
	rows = frappe.db.sql(
		"select value from `tabSingles` where doctype = %s and field = %s",
		("Theme Settings", field),
	)
	return (rows[0][0] or "").strip() if rows else ""


def execute():
	for theme_field, website_field in COPY:
		value = _theme_value(theme_field)
		if not value:
			continue

		current = frappe.db.get_single_value("Website Settings", website_field, cache=False)
		if current:
			print(f"naidapa_theme: Website Settings.{website_field} already set, keeping it")
			continue

		frappe.db.set_single_value("Website Settings", website_field, value)
		print(f"naidapa_theme: Theme Settings.{theme_field} -> Website Settings.{website_field}: {value}")

	title = _theme_value("title")
	if title:
		print(
			f"naidapa_theme: Theme Settings.title ({title!r}) was never used and is not migrated. "
			"Set Website Settings -> App Name if you want it."
		)
