import copy
from unittest.mock import patch

import frappe
from frappe.desk.query_report import get_report_doc
from frappe.tests.utils import FrappeTestCase

from naidapa_theme.events.sidebar import build_custom_menu, can_read_target, runnable_reports

USER = "sidebar-report-test@example.com"
ROLE = "Sidebar Test Role"
OTHER_ROLE = "Sidebar Test Other Role"
REF_DOCTYPE = "ToDo"


class TestSidebarReports(FrappeTestCase):
	"""A Report line shows only to people who may run the report.

	Rows go in with ``db_insert`` and are rolled back after each test. The user,
	the roles and the rights on the reference DocType are patched, never saved.
	"""

	def setUp(self):
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.set_user, frappe.session.user)
		self.user_roles = ["All", "Desk User", ROLE]
		self.rights = [{"role": ROLE, "read": 1, "report": 1}]

		real_get_meta = frappe.get_meta

		def get_meta(doctype, *args, **kwargs):
			meta = real_get_meta(doctype, *args, **kwargs)
			if doctype != REF_DOCTYPE:
				return meta
			meta = copy.copy(meta)
			meta.permissions = [frappe._dict(permlevel=0, **right) for right in self.rights]
			return meta

		for target, replacement in (
			("frappe.get_meta", get_meta),
			("frappe.get_roles", lambda *args, **kwargs: list(self.user_roles)),
		):
			patcher = patch(target, replacement)
			patcher.start()
			self.addCleanup(patcher.stop)

		frappe.set_user(USER)

	def add_roles(self, parenttype, parent, roles):
		for role in roles:
			frappe.get_doc(
				doctype="Has Role", parenttype=parenttype, parent=parent, parentfield="roles", role=role
			).db_insert()

	def add_report(self, name="Sidebar Test Report", roles=(ROLE,), **values):
		doc = {"report_type": "Report Builder", "ref_doctype": REF_DOCTYPE, "is_standard": "No", **values}
		frappe.get_doc(doctype="Report", name=name, report_name=name, **doc).db_insert()
		self.add_roles("Report", name, roles)
		return name

	def add_custom_role(self, report, roles):
		doc = frappe.get_doc(doctype="Custom Role", name=frappe.generate_hash(), report=report)
		doc.db_insert()
		self.add_roles("Custom Role", doc.name, roles)

	def menu(self, *reports):
		rows = [
			frappe._dict(idx=i, enabled=1, target_type="Report", target=name) for i, name in enumerate(reports)
		]
		return [item["name"] for item in build_custom_menu(rows)]

	def frappe_allows(self, report):
		try:
			get_report_doc(report)
		except (frappe.PermissionError, frappe.ValidationError):
			return False
		return True

	def assertLine(self, report, shown):
		frappe.local.role_permissions = {}
		self.assertEqual(self.frappe_allows(report), shown, "Frappe's own check")
		self.assertEqual(can_read_target("Report", report), shown)
		self.assertEqual(self.menu(report), [report] if shown else [])

	def test_allowed(self):
		self.assertLine(self.add_report(), True)

	def test_report_without_roles_is_for_everyone(self):
		self.assertLine(self.add_report(roles=()), True)

	def test_role_missing(self):
		self.assertLine(self.add_report(roles=(OTHER_ROLE,)), False)

	def test_no_report_right_on_reference_doctype(self):
		self.rights = [{"role": ROLE, "read": 1, "report": 0}]
		self.assertLine(self.add_report(), False)

	def test_only_if_creator_is_not_enough(self):
		self.rights = [{"role": ROLE, "read": 1, "report": 1, "if_owner": 1}]
		report = self.add_report()
		self.assertLine(report, False)
		self.rights.append({"role": "All", "read": 1, "report": 1})
		self.assertLine(report, True)

	def test_custom_role_replaces_report_roles(self):
		closed = self.add_report("Sidebar Test Closed", roles=(ROLE,))
		self.add_custom_role(closed, [OTHER_ROLE])
		self.assertLine(closed, False)

		opened = self.add_report("Sidebar Test Opened", roles=(OTHER_ROLE,))
		self.add_custom_role(opened, [ROLE])
		self.assertLine(opened, True)

	def test_empty_custom_role_changes_nothing(self):
		report = self.add_report(roles=(OTHER_ROLE,))
		self.add_custom_role(report, [])
		self.assertLine(report, False)

	def test_disabled(self):
		self.assertLine(self.add_report(disabled=1), False)

	def test_custom_report_follows_the_report_it_is_based_on(self):
		base = self.add_report("Sidebar Test Base", roles=(OTHER_ROLE,))
		custom = self.add_report(
			"Sidebar Test Custom", roles=(ROLE,), report_type="Custom Report", reference_report=base
		)
		self.assertLine(custom, False)
		self.user_roles.append(OTHER_ROLE)
		self.assertLine(custom, True)

	def test_custom_reports_in_a_circle_do_not_hang(self):
		for name, other in (("Sidebar Test A", "Sidebar Test B"), ("Sidebar Test B", "Sidebar Test A")):
			self.add_report(name, report_type="Custom Report", reference_report=other)
		self.assertEqual(self.menu("Sidebar Test A", "Sidebar Test B"), [])

	def test_missing_report_or_reference_doctype(self):
		orphan = self.add_report(ref_doctype="Sidebar Test No Such DocType")
		self.assertEqual(self.menu(orphan, "Sidebar Test No Such Report"), [])

	def test_page_needs_read_on_report(self):
		report = self.add_report()
		self.user_roles.remove("Desk User")
		frappe.local.role_permissions = {}
		self.assertEqual(self.menu(report), [])

	def test_workspace_manager_still_sees_every_line(self):
		report = self.add_report(roles=(OTHER_ROLE,))
		self.user_roles.append("Workspace Manager")
		self.assertEqual(self.menu(report), [report])

	def test_queries_do_not_grow_with_the_menu(self):
		names = [self.add_report(f"Sidebar Test {i}") for i in range(20)]
		runnable_reports(names[:1])  # fill the meta cache
		with self.assertQueryCount(4):
			self.assertEqual(self.menu(*names), names)
