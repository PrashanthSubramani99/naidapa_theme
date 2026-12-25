"""Which icon each sidebar line gets.

An icon somebody chose always wins: first the one on the menu line, then the one on the
workspace. Otherwise the line's own words decide, then the page it opens. Names are Tabler
icons (https://tabler.io/icons); a chosen icon may come from any Iconify set ("set:name").
"""

import re

from naidapa_theme.install import SUPERSEDED_ICONS, get_default_icon_for_title

# The group headings. On the collapsed rail a group is only its icon.
GROUPS = {
	"accounting": "calculator",
	"accounts": "calculator",
	"administration": "shield-lock",
	"attendance": "clipboard-check",
	"claims and reviews": "star",
	"finance": "calculator",
	"financial reports": "report-money",
	"hr": "users-group",
	"hr and payroll": "users-group",
	"inventory": "building-warehouse",
	"leave": "calendar-event",
	"masters": "database",
	"money in": "circle-arrow-down",
	"money out": "circle-arrow-up",
	"my space": "user-circle",
	"my team": "users-group",
	"pay and claims": "wallet",
	"payroll": "cash-banknote",
	"people": "users",
	"profile": "id-badge-2",
	"projects": "briefcase",
	"purchase": "shopping-cart",
	"purchases": "shopping-cart",
	"recruitment": "user-search",
	"reports": "report-analytics",
	"sales": "tag",
	"sales reports": "chart-line",
	"service": "tool",
	"stock": "building-warehouse",
}

# A line's label, or the page, list or report it opens. The label is looked up first.
LINES = {
	# Start
	"home": "home",
	"dashboard": "layout-dashboard",
	"dashboards": "layout-dashboard",
	"welcome workspace": "map-pin",
	# Modules
	"accounting": "calculator",
	"assets": "building",
	"build": "hammer",
	"buying": "shopping-cart",
	"crm": "heart-handshake",
	"erpnext integrations": "puzzle",
	"erpnext settings": "adjustments",
	"hr": "users-group",
	"integrations": "plug-connected",
	"manufacturing": "building-factory-2",
	"operations": "activity",
	"projects": "briefcase",
	"quality": "rosette-discount-check",
	"selling": "tag",
	"stock": "building-warehouse",
	"stock movement": "transfer",
	"support": "headset",
	"tools": "tool",
	"users": "users",
	"website": "world",
	# Accounts
	"account": "list-tree",
	"accounts payable": "circle-arrow-up",
	"accounts receivable": "circle-arrow-down",
	"balance sheet": "scale",
	"bank account": "building-bank",
	"bank reconciliation statement": "building-bank",
	"budget": "pig-money",
	"cash flow": "arrows-exchange",
	"customer ledger summary": "address-book",
	"e-invoice hub": "file-certificate",
	"financial": "report-money",
	"financial reports": "report-money",
	"general ledger": "book-2",
	"gross profit": "percentage",
	"journal entry": "notebook",
	"operational": "activity",
	"payables": "circle-arrow-up",
	"payment entry": "cash",
	"post dated cheque": "calendar-dollar",
	"profit and loss statement": "chart-line",
	"receipts": "cash-register",
	"receivables": "circle-arrow-down",
	"sales receipts": "cash-register",
	"supplier ledger summary": "book",
	"trial balance": "calculator",
	# Sales
	"customer": "address-book",
	"delivery note": "truck-delivery",
	"inactive customers": "user-off",
	"item-wise sales history": "history",
	"lead": "target-arrow",
	"lost quotations": "file-x",
	"opportunity": "bulb",
	"quotation": "file-text",
	"quotation by sales person": "file-text",
	"sales analytics": "chart-bar",
	"sales invoice": "file-invoice",
	"sales order": "clipboard-list",
	"sales order analysis": "clipboard-data",
	"sales register": "table",
	# Purchase and stock
	"item": "package",
	"material request": "file-plus",
	"purchase analytics": "chart-pie",
	"purchase invoice": "receipt-2",
	"purchase order": "shopping-bag",
	"purchase receipt": "package-import",
	"purchase register": "table-options",
	"request for quotation": "file-search",
	"serial no": "barcode",
	"stock balance": "packages",
	"stock entry": "transfer",
	"stock issues": "package-export",
	"stock ledger": "stack-2",
	"stock receipts": "package-import",
	"supplier": "building-store",
	# Service
	"amc expiry": "calendar-due",
	"inspection report": "zoom-check",
	"machine service history": "timeline-event",
	"project": "briefcase",
	"service job cards": "clipboard-text",
	"task": "checklist",
	"timesheet": "clock-edit",
	# People
	"apply for leave": "file-pencil",
	"appraisal": "star",
	"attendance": "clipboard-check",
	"attendance request": "edit",
	"compensatory leave request": "calendar-plus",
	"department": "sitemap",
	"employee": "id-badge-2",
	"employee advance": "coins",
	"employee analytics": "chart-pie",
	"employee birthday": "cake",
	"employee checkin": "fingerprint",
	"employee grievance": "message-report",
	"employee leave balance": "calendar-stats",
	"employee leave balance summary": "calendar-stats",
	"employee lifecycle": "refresh",
	"employee onboarding": "user-plus",
	"expense claim": "receipt",
	"expense claims": "receipt",
	"holiday list": "calendar-star",
	"interview": "messages",
	"job applicant": "user-search",
	"job opening": "speakerphone",
	"leave allocation": "calendar-plus",
	"leave application": "calendar-event",
	"leaves": "calendar-event",
	"monthly attendance sheet": "calendar-month",
	"payroll": "cash-banknote",
	"payroll entry": "player-play",
	"performance": "trophy",
	"personal details": "user-circle",
	"recruitment": "user-search",
	"recruitment analytics": "chart-dots",
	"salary payout": "wallet",
	"salary register": "table",
	"salary slip": "file-dollar",
	"salary structure": "list-details",
	"shift & attendance": "clock-check",
	"shift assignment": "calendar-time",
	"shift attendance": "clock-check",
	"shift request": "calendar-user",
	"tax & benefits": "receipt-tax",
	"travel request": "plane",
	"unpaid expense claim": "receipt-off",
	# System
	"activity log": "history",
	"company": "building",
	"menu profile": "layout-sidebar",
	"role": "key",
	"role profile": "user-shield",
	"system settings": "settings",
	"user": "users",
	"workflow": "git-branch",
}

# For anything else: the first of these that starts a word in the name.
WORDS = [
	("dashboard", "layout-dashboard"),
	("operation", "activity"),
	("invoic", "file-invoice"),
	("quot", "file-text"),
	("payroll", "cash-banknote"),
	("salar", "file-dollar"),
	("tax", "receipt-tax"),
	("payment", "cash"),
	("bank", "building-bank"),
	("ledger", "book-2"),
	("account", "calculator"),
	("financ", "report-money"),
	("budget", "pig-money"),
	("expens", "receipt"),
	("deliver", "truck-delivery"),
	("warehouse", "building-warehouse"),
	("stock", "building-warehouse"),
	("inventory", "building-warehouse"),
	("item", "package"),
	("product", "package"),
	("supplier", "building-store"),
	("purchas", "shopping-cart"),
	("buy", "shopping-cart"),
	("customer", "address-book"),
	("contact", "address-book"),
	("order", "clipboard-list"),
	("sale", "tag"),
	("sell", "tag"),
	("lead", "target-arrow"),
	("asset", "building"),
	("manufactur", "building-factory-2"),
	("production", "building-factory-2"),
	("quality", "rosette-discount-check"),
	("inspect", "zoom-check"),
	("maintenance", "tool"),
	("service", "tool"),
	("contract", "file-certificate"),
	("leave", "calendar-event"),
	("holiday", "calendar-star"),
	("attendance", "clipboard-check"),
	("shift", "calendar-time"),
	("recruit", "user-search"),
	("employee", "id-badge-2"),
	("team", "users-group"),
	("people", "users"),
	("user", "users"),
	("role", "key"),
	("project", "briefcase"),
	("task", "checklist"),
	("support", "headset"),
	("issue", "ticket"),
	("web", "world"),
	("portal", "world"),
	("setting", "settings"),
	("setup", "settings"),
	("integration", "plug-connected"),
	("tool", "tool"),
	("calendar", "calendar"),
	("report", "report"),
	("analy", "chart-bar"),
]

BY_TYPE = {"Report": "report", "Dashboard": "layout-dashboard", "DocType": "list-details", "URL": "external-link"}
DEFAULT = "layout-grid"


def chosen_icon(icon):
	"""An icon somebody picked, as "set:name", or None. The icon picker saves bare line-md names."""
	icon = str(icon or "").strip()
	if not icon or icon in SUPERSEDED_ICONS:
		return None
	return icon if ":" in icon else f"line-md:{icon}"


def workspace_icon(title, icon):
	"""The icon on a workspace, unless it is only the one this app filled in when it was installed."""
	return None if icon == get_default_icon_for_title(title) else chosen_icon(icon)


def _by_word(name):
	for start, icon in WORDS:
		if re.search(rf"\b{start}", name):
			return icon


def line_icon(title, target=None, target_type=None):
	names = [str(name).strip().lower() for name in (title, target) if name]
	found = (
		next((LINES[name] for name in names if name in LINES), None)
		or next(filter(None, map(_by_word, names)), None)
		or BY_TYPE.get(target_type, DEFAULT)
	)
	return f"tabler:{found}"


def group_icon(name):
	icon = GROUPS.get(str(name or "").strip().lower())
	return f"tabler:{icon}" if icon else line_icon(name)
