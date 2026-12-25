import json
from urllib.parse import quote

import frappe
from frappe.desk.desktop import get_workspace_sidebar_items, get_desktop_page
from frappe.permissions import get_role_permissions

from naidapa_theme.branding import get_logo
from naidapa_theme.menu_icons import chosen_icon, group_icon, line_icon, workspace_icon

# Which DocType owns each target type, and how its desk route is spelled.
ROUTE_BUILDERS = {
    "DocType": lambda t: f"/app/{t.lower().replace(' ', '-')}",
    "Workspace": lambda t: f"/app/{t.lower().replace(' ', '-')}",
    "Report": lambda t: f"/app/query-report/{t}",
    "Dashboard": lambda t: f"/app/dashboard-view/{t}",
}

# DocType a target of this type must exist in.
TARGET_EXISTS_IN = {
    "DocType": "DocType",
    "Report": "Report",
    "Dashboard": "Dashboard",
    "Workspace": "Workspace",
}


# In a menu line's Route Query: the logged-in user's own Employee ID.
EMPLOYEE_TOKEN = "{employee}"


def page_icon(page, custom_icon):
    """Icon of a workspace in the standard menu, the one without a Menu Profile."""
    title = page.get("title") or page.get("name")
    return workspace_icon(title, custom_icon) or line_icon(title, page.get("name"), "Workspace")


def permission_doctype(target_type, target):
    """DocType whose ``read`` permission governs this menu item.

    For a ``DocType`` item the target *is* the DocType ("Customer"), so the
    permission to check is on "Customer" itself -- not on "DocType". For the
    others the governing permission is on Report / Dashboard / Workspace.
    Getting this wrong makes every DocType item vanish, since almost no
    business role holds read on the meta-DocType ``DocType``.
    """
    if target_type == "DocType":
        return target
    return target_type if target_type in TARGET_EXISTS_IN else None


def can_read_target(target_type, target):
    """Role-permission read check for a menu item's destination.

    Deliberately NOT ``frappe.has_permission()``. That falls back to
    share-based access (``frappe/permissions.py::false_if_not_shared``), and
    every user holds a DocShare on their own User document -- so
    ``has_permission("User", "read")`` is True for *everyone*, which would leak
    the whole Administration group into every user's sidebar.
    ``get_role_permissions`` reflects genuine role-based access only.

    A Report also has to be one the user may run: see ``runnable_reports``.
    """
    # A web address is no record: the line has it in ``external_url``, and ``target`` is empty.
    if target_type == "URL":
        return True

    if not target:
        return False

    if target_type == "Report":
        return target in runnable_reports([target])

    exists_in = TARGET_EXISTS_IN.get(target_type)
    if not exists_in or not frappe.db.exists(exists_in, target):
        return False

    perm_doctype = permission_doctype(target_type, target)
    if not perm_doctype or not frappe.db.exists("DocType", perm_doctype):
        return False

    return has_role_permission(perm_doctype, "read")


def has_role_permission(doctype, ptype):
    """Role-permission check without the document-share fallback, see ``can_read_target``."""
    return bool(get_role_permissions(frappe.get_meta(doctype), user=frappe.session.user).get(ptype))


def runnable_reports(names):
    """The reports among ``names`` that the current user may open and run.

    Same rules as ``frappe.desk.query_report.get_report_doc``, which refuses the
    report otherwise: the user holds one of the report's roles (a Custom Role
    for the report replaces them, no roles at all means everyone) and the
    "report" right on its reference DocType. A Custom Report is judged by the
    report it is based on. Read on Report is needed too, because the report page
    loads the Report document first.

    Takes all reports of a menu at once so that the number of queries does not
    grow with the number of lines: the sidebar loads on every page.
    """
    names = {name for name in names if name}
    if not names or not has_role_permission("Report", "read"):
        return set()

    reports = {}
    missing = names
    while missing:
        found = frappe.get_all(
            "Report",
            filters={"name": ["in", list(missing)]},
            fields=["name", "ref_doctype", "report_type", "reference_report", "disabled"],
        )
        reports.update({report.name: report for report in found})
        # Custom Reports lead to another report, which has to be loaded as well.
        missing = {
            report.reference_report
            for report in found
            if report.report_type == "Custom Report" and report.reference_report
        } - reports.keys()

    # What Frappe checks for each line: the report itself, or the one it is based on.
    checked = {}
    for name in names & reports.keys():
        report, seen = reports[name], set()
        while report and not report.disabled and report.report_type == "Custom Report":
            seen.add(report.name)
            report = None if report.reference_report in seen else reports.get(report.reference_report)
        if report and not report.disabled:
            checked[name] = report
    if not checked:
        return set()

    report_names = list({report.name for report in checked.values()})
    custom_roles = {}
    for row in frappe.get_all(
        "Custom Role",
        filters={"report": ["in", report_names]},
        fields=["name", "report"],
        order_by="modified desc",
    ):
        custom_roles.setdefault(row.report, row.name)

    roles_of = {}
    for row in frappe.get_all(
        "Has Role",
        filters={"parent": ["in", report_names + list(custom_roles.values())]},
        fields=["parent", "role"],
    ):
        roles_of.setdefault(row.parent, set()).add(row.role)

    ref_doctypes = {report.ref_doctype for report in checked.values() if report.ref_doctype}
    reportable = {
        doctype
        for doctype in frappe.get_all("DocType", filters={"name": ["in", list(ref_doctypes)]}, pluck="name")
        if has_role_permission(doctype, "report")
    }

    user_roles = set(frappe.get_roles())

    def may_run(report):
        allowed = roles_of.get(custom_roles.get(report.name)) or roles_of.get(report.name)
        return report.ref_doctype in reportable and (not allowed or bool(allowed & user_roles))

    return {name for name, report in checked.items() if may_run(report)}


def passes_role_gate(row):
    """Empty ``allowed_roles`` means "everyone who can open the target".

    ``allowed_roles`` is a comma-separated string rather than a Table of roles
    because Frappe does not persist a child table nested inside a child table:
    ``Workspace Order`` is itself a child of ``Menu Profile``, so a Table
    field there saves without error and silently stores nothing.
    """
    raw = (row.get("allowed_roles") or "").strip()
    if not raw:
        return True

    allowed = {role.strip() for role in raw.split(",") if role.strip()}
    return bool(allowed & set(frappe.get_roles()))


def literal_roles(user):
    """A user's actually-assigned roles, unlike ``frappe.get_roles()``.

    ``frappe.get_roles("Administrator")`` returns EVERY enabled role on the
    site (55 on this bench) because Administrator bypasses permission checks
    entirely -- it is not a real role assignment. Using that inflated list to
    pick a Menu Profile means Administrator always matches every role-scoped
    profile that exists and gets whichever has the highest ``priority``,
    regardless of which one actually makes sense for it. Has Role rows are
    the ground truth of what was actually assigned.
    """
    return set(frappe.get_all("Has Role", filters={"parent": user, "parenttype": "User"}, pluck="role"))


def is_privileged():
    """Administrator, or anyone trusted to maintain the menu itself."""
    return frappe.session.user == "Administrator" or "Workspace Manager" in frappe.get_roles()


def build_route(row):
    if row.target_type == "URL":
        route = (row.external_url or "").strip()
    elif row.target_type in ROUTE_BUILDERS:
        route = ROUTE_BUILDERS[row.target_type](row.target)
    else:
        return None

    if not route:
        return None

    query = (row.route_query or "").strip()
    if EMPLOYEE_TOKEN in query:
        # "My Leave", "Team Leave Approvals": lines about the person who is logged in.
        employee = frappe.db.get_value(
            "Employee", {"user_id": frappe.session.user, "status": "Active"}, "name"
        ) if frappe.db.exists("DocType", "Employee") else None
        if not employee:
            return None
        query = query.replace(EMPLOYEE_TOKEN, quote(employee))
    return f"{route}?{query}" if query else route


def build_custom_menu(workspace_orders):
    """Render a Menu Profile's Workspace Order rows into sidebar items.

    Visible to Administrator and Workspace Manager in full (they skip the row's
    own role gate / permission check); everyone else's rows must be enabled,
    pass their role gate, and point at something the user can actually read or,
    for a Report, run.

    Grouping always applies now: each ``workspace_orders`` list here comes from
    exactly one resolved Menu Profile (see get_active_menu_profile), so there is
    no longer a "curated subset vs. everything" distinction to flatten away for
    Administrator -- Administrator just sees whichever profile it resolved to,
    grouped the same way anyone else with that profile would see it.
    """
    privileged = is_privileged()
    menu_items = []
    groups_map = {}

    reports = set()
    if not privileged:
        reports = runnable_reports(
            row.target
            for row in workspace_orders
            if row.target_type == "Report" and row.get("enabled") and passes_role_gate(row)
        )

    # Sort by row idx to strictly preserve Theme Settings row order.
    for row in sorted(workspace_orders, key=lambda x: int(x.idx or 0)):
        if not row.get("enabled"):
            continue

        if not privileged:
            if not passes_role_gate(row):
                continue
            if row.target_type == "Report":
                if row.target not in reports:
                    continue
            elif not can_read_target(row.target_type, row.target):
                continue

        route = build_route(row)
        if not route:
            continue

        workspace = {}
        if row.target_type == "Workspace":
            workspace = frappe.db.get_value(
                "Workspace", row.target, ["title", "custom_animated_icon"], as_dict=True
            ) or {}
        title = row.workspace_label or workspace.get("title") or row.target
        icon = (
            chosen_icon(row.icon)
            or workspace_icon(workspace.get("title") or row.target, workspace.get("custom_animated_icon"))
            or line_icon(title, row.target, row.target_type)
        )

        item_data = {
            "name": row.target,
            "title": title,
            "route": route,
            "icon_name": icon,
        }

        group_name = (row.workspace_group or "").strip()

        if group_name:
            if group_name in groups_map:
                groups_map[group_name]["sub_items"].append(item_data)
            else:
                group_item = {
                    "is_group": True,
                    "group_name": group_name,
                    "group_slug": group_name.lower().replace(" ", "-"),
                    "group_icon": group_icon(group_name),
                    "sub_items": [item_data],
                }
                groups_map[group_name] = group_item
                menu_items.append(group_item)
        else:
            menu_items.append(
                {
                    "is_group": False,
                    "name": row.target,
                    "title": title,
                    "route": route,
                    "icon_name": icon,
                }
            )

    return menu_items


def get_active_menu_profile():
    """Resolve the Menu Profile for the current user, if any.

    Resolution order: an enabled profile targeting this exact User wins outright;
    otherwise the highest-priority enabled profile targeting one of the user's
    Roles; otherwise None, meaning "no personal/role menu -- use the plain
    default ERPNext sidebar" (deliberate: menu customization here is opt-in per
    user/role, not a global default everyone inherits).
    """
    user = frappe.session.user
    if user == "Guest":
        return None

    user_profile = frappe.db.get_value(
        "Menu Profile", {"applies_to": "User", "user": user, "enabled": 1}, "name"
    )
    if user_profile:
        return frappe.get_cached_doc("Menu Profile", user_profile)

    roles = literal_roles(user)
    if not roles:
        return None

    role_profiles = frappe.get_all(
        "Menu Profile",
        filters=[
            ["Menu Profile", "applies_to", "=", "Role"],
            ["Menu Profile", "enabled", "=", 1],
            ["Menu Profile Role", "role", "in", list(roles)],
        ],
        fields=["name"],
        order_by="priority desc",
        limit=1,
    )
    if role_profiles:
        return frappe.get_cached_doc("Menu Profile", role_profiles[0].name)

    return None


def first_page():
    """The Workspace behind the "Dashboard" line of the current user's menu, or None."""
    profile = get_active_menu_profile()
    for row in sorted(profile.workspace_order if profile else [], key=lambda x: int(x.idx or 0)):
        if (
            row.enabled
            and row.target_type == "Workspace"
            and (row.workspace_label or "").strip().lower() == "dashboard"
            # Only a line the sidebar shows this person: the same checks as build_custom_menu.
            and (is_privileged() or (passes_role_gate(row) and can_read_target("Workspace", row.target)))
            and frappe.db.exists("Workspace", row.target)
        ):
            return frappe.get_cached_doc("Workspace", row.target)
    return None


def open_first_page_after_login(login_manager=None):
    """on_session_creation: send every login to the menu's Dashboard.

    Frappe reads ``info.default_workspace`` right after this hook to say where the
    login page goes next. A link opened while logged out still wins there.
    """
    try:
        page = first_page() if getattr(login_manager, "info", None) else None
        if page:
            # A copy: the original is Frappe's cached User value.
            login_manager.info = frappe._dict(login_manager.info, default_workspace=page.name)
    except Exception:
        frappe.log_error(title="First page after login")  # never a reason not to get in


@frappe.whitelist()
def get_desktop_pages():
    profile = get_active_menu_profile()
    if profile and profile.get("workspace_order"):
        return {"custom_menu": True, "items_list": build_custom_menu(profile.workspace_order)}

    # Default Fallback: Standard Desktop Sidebar Pages
    pages_data = get_workspace_sidebar_items()
    pages = pages_data.get("pages", [])

    hidden_workspaces = []
    pages = [page for page in pages if page.get("title") not in hidden_workspaces]
    original_pages = pages

    parent_pages = [d for d in pages if not d.get("parent_page")]

    for row in parent_pages:
        custom_icon = frappe.db.get_value("Workspace", row.get("name"), "custom_animated_icon")
        row["custom_animated_icon"] = custom_icon
        row["icon_name"] = page_icon(row, custom_icon)

        row_json = json.dumps(row, default=str)
        try:
            desktop_page = get_desktop_page(row_json)
            row["cards"] = desktop_page.get("cards")
        except Exception:
            row["cards"] = []

        children = [d for d in original_pages if d.get("parent_page") == row.get("name")]
        for child in children:
            child_custom = frappe.db.get_value("Workspace", child.get("name"), "custom_animated_icon")
            child["custom_animated_icon"] = child_custom
            child["icon_name"] = page_icon(child, child_custom)

        row["child_workspace"] = children

    return {"custom_menu": False, "pages": parent_pages}


def boot_session(bootinfo):
    # frappe.boot.sidebar_logo is consumed by naidapa_theme.js:update_sidebar_logo(),
    # which rewrites the server-rendered sidebar <img> on every page load. It has to
    # come from the same resolver that ocean_sidebar.html uses, or the JS clobbers the
    # correct logo with the theme's own -- which is what made the Navbar Settings logo
    # look like it was being ignored in the desk while the login page obeyed it.
    try:
        bootinfo.theme_settings = frappe.get_cached_doc("Theme Settings").as_dict()
    except Exception:
        bootinfo.theme_settings = {}

    bootinfo.sidebar_logo = get_logo()

    # What "/app" and the logo open. Without it the browser reopens the workspace it saw last.
    try:
        page = first_page()
        if page:
            bootinfo.user["default_workspace"] = {
                "name": page.name,
                "title": page.title,
                "public": page.public,
            }
    except Exception:
        frappe.log_error(title="First page after login")
