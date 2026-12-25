import unittest

from naidapa_theme.menu_icons import chosen_icon, group_icon, line_icon, workspace_icon


class TestMenuIcons(unittest.TestCase):
	def test_home_and_dashboard_differ(self):
		self.assertNotEqual(line_icon("Home", "Home", "Workspace"), line_icon("Dashboard", "Home", "Workspace"))

	def test_label_wins_then_target_then_words_then_type(self):
		self.assertEqual(line_icon("Stock Receipts", "Stock Entry", "DocType"), "tabler:package-import")
		self.assertEqual(line_icon("Team Requests", "Leave Application", "DocType"), "tabler:calendar-event")
		self.assertEqual(line_icon("Sales Invoice Summary", "Something", "Report"), "tabler:file-invoice")
		self.assertEqual(line_icon("Xyz", "Xyz", "Report"), "tabler:report")
		self.assertEqual(line_icon(None, None), "tabler:layout-grid")

	def test_words_match_only_at_the_start(self):
		self.assertEqual(line_icon("Wholesale", "Wholesale", "DocType"), "tabler:list-details")

	def test_chosen_icon_wins_in_either_spelling(self):
		self.assertEqual(chosen_icon("star"), "line-md:star")
		self.assertEqual(chosen_icon("lucide:star"), "lucide:star")
		self.assertIsNone(chosen_icon("shopping-cart"))
		self.assertIsNone(chosen_icon(" "))

	def test_icon_filled_in_at_install_is_not_a_choice(self):
		self.assertIsNone(workspace_icon("Buying", "check-list-3"))
		self.assertEqual(workspace_icon("Buying", "heart"), "line-md:heart")

	def test_apply_for_leave_differs_from_its_group(self):
		self.assertEqual(line_icon("Apply for Leave", "Leave Application", "DocType"), "tabler:file-pencil")

	def test_unknown_group_uses_the_words(self):
		self.assertEqual(group_icon("Leave"), "tabler:calendar-event")
		self.assertEqual(group_icon("Customer Care"), "tabler:address-book")
