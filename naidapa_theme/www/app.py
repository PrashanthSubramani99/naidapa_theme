import os
import json
import re

import frappe
import frappe.sessions
from frappe import _
from frappe.utils.jinja_globals import is_rtl
from naidapa_theme.branding import get_app_name, get_favicon, get_logo
from naidapa_theme.events.sidebar import get_desktop_pages

SCRIPT_TAG_PATTERN = re.compile(r"\<script[^<]*\</script\>")
CLOSING_SCRIPT_TAG_PATTERN = re.compile(r"</script\>")

# Footer text used when Website Settings -> Copyright is left empty.
DEFAULT_FOOTER_COPYRIGHT = "Infinity Information Technology Solutions"


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.throw(_("Log in to access this page."), frappe.PermissionError)
    elif frappe.db.get_value("User", frappe.session.user, "user_type", order_by=None) == "Website User":
        frappe.throw(_("You are not permitted to access this page."), frappe.PermissionError)

    hooks = frappe.get_hooks()
    try:
        boot = frappe.sessions.get()
    except Exception as e:
        raise frappe.SessionBootFailed from e

    # this needs commit
    csrf_token = frappe.sessions.get_csrf_token()

    frappe.db.commit()

    boot_json = frappe.as_json(boot, indent=None, separators=(",", ":"))

    # remove script tags from boot
    boot_json = SCRIPT_TAG_PATTERN.sub("", boot_json)
    boot_json = CLOSING_SCRIPT_TAG_PATTERN.sub("", boot_json)

    # The sidebar is expensive: get_desktop_pages() runs
    # get_workspace_sidebar_items(), then per parent workspace a
    # `custom_animated_icon` lookup and a full get_desktop_page() card build,
    # plus a lookup per child -- an N+1 over the site's workspaces.
    #
    # It used to be called THREE times in the context.update() below: once for
    # `menu_data`, once for the isinstance() check and once for the .get(). The
    # desk shell therefore paid that cost three times on every full page load,
    # for three identical results. Resolve it once; the two context keys are
    # two views of the same object.
    menu_data = get_desktop_pages()

    include_js = hooks.get("app_include_js", []) + frappe.conf.get("app_include_js", [])
    include_css = hooks.get("app_include_css", []) + frappe.conf.get("app_include_css", [])
    include_icons = hooks.get("app_include_icons", [])
    frappe.local.preload_assets["icons"].extend(include_icons)

    context.update(
        {
            "no_cache": 1,
            "build_version": frappe.utils.get_build_version(),
            "include_js": include_js,
            "include_css": include_css,
            "include_icons": include_icons,
            "layout_direction": "rtl" if is_rtl() else "ltr",
            "lang": frappe.local.lang,
            "sounds": hooks.get("sounds", []),
            "boot": boot if context.get("for_mobile") else json.loads(boot_json),
            "desk_theme": boot.get("desk_theme") or "Light",
            "csrf_token": csrf_token,
            "google_analytics_id": frappe.conf.get("google_analytics_id"),
            "google_analytics_anonymize_ip": frappe.conf.get("google_analytics_anonymize_ip"),
            "app_name": get_app_name(),
            "menu_data": menu_data,
            "pages": menu_data.get("pages", []) if isinstance(menu_data, dict) else menu_data,
        }
    )

    # The Navbar Settings logo is the master switch for both the app logo and the
    # favicon; see naidapa_theme/branding.py. The old fallback here was
    # "/files/dr-codex-logo.png", which does not exist on this site.
    context["app_logo"] = get_logo()
    context["favicon"] = get_favicon()

    try:
        context["theme_settings"] = frappe.get_cached_doc("Theme Settings")
    except Exception:
        context["theme_settings"] = frappe._dict()

    # Fixed footer (templates/includes/ocean/main.html): a single centred line.
    # The text comes from Frappe's own footer setting -- Website Settings ->
    # Copyright -- so it stays editable in the UI rather than being hardcoded
    # here. The year is resolved per request, so the notice rolls over on its own
    # every January with no code change. When Website Settings -> Copyright is
    # empty the footer falls back to the publisher's name, so a fresh site never
    # shows a bare "(c) 2026".
    context["footer_copyright"] = (
        frappe.get_website_settings("copyright") or ""
    ).strip() or DEFAULT_FOOTER_COPYRIGHT
    context["current_year"] = frappe.utils.now_datetime().year

    return context
