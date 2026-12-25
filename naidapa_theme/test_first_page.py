import unittest
from types import SimpleNamespace
from unittest.mock import patch

import frappe

from naidapa_theme.events import sidebar


def line(label, target="Home", target_type="Workspace", enabled=1, idx=1):
	return frappe._dict(
		workspace_label=label, target=target, target_type=target_type, enabled=enabled, idx=idx
	)


class TestFirstPage(unittest.TestCase):
	def first(self, *rows, allowed=True, readable=True):
		with (
			patch.object(sidebar, "get_active_menu_profile", return_value=frappe._dict(workspace_order=rows)),
			patch.object(sidebar, "is_privileged", return_value=False),
			patch.object(sidebar, "passes_role_gate", return_value=allowed),
			patch.object(sidebar, "can_read_target", return_value=readable),
		):
			page = sidebar.first_page()
		return page and page.name

	def test_the_dashboard_line_wins_wherever_it_stands(self):
		self.assertEqual(self.first(line("Customers", "Customer", "DocType"), line("Dashboard", idx=2)), "Home")

	def test_no_usable_dashboard_line(self):
		self.assertIsNone(self.first(line("Home")))
		self.assertIsNone(self.first(line("Dashboard", enabled=0)))
		self.assertIsNone(self.first(line("Dashboard", "No such page")))
		self.assertIsNone(self.first(line("Dashboard"), allowed=False))
		self.assertIsNone(self.first(line("Dashboard"), readable=False))

	def test_no_menu(self):
		with patch.object(sidebar, "get_active_menu_profile", return_value=None):
			self.assertIsNone(sidebar.first_page())

	def test_login_goes_to_the_dashboard_and_leaves_the_cached_user_alone(self):
		info = frappe._dict(default_workspace="Selling", user_type="System User")
		manager = SimpleNamespace(info=info)
		with patch.object(sidebar, "first_page", return_value=frappe._dict(name="Home")):
			sidebar.open_first_page_after_login(manager)
		self.assertEqual((manager.info.default_workspace, manager.info.user_type), ("Home", "System User"))
		self.assertEqual(info.default_workspace, "Selling")

	def test_an_error_never_stops_a_login(self):
		manager = SimpleNamespace(info=frappe._dict(default_workspace=None))
		with (
			patch.object(sidebar, "first_page", side_effect=ValueError),
			patch.object(frappe, "log_error"),
		):
			sidebar.open_first_page_after_login(manager)
		self.assertIsNone(manager.info.default_workspace)
