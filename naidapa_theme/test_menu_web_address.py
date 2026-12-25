"""A Menu Profile with a web address line opens, saves and still shows the line."""

import frappe
from frappe.desk.form.load import getdoc
from frappe.tests.utils import FrappeTestCase

from naidapa_theme.events.sidebar import build_custom_menu

ADDRESS = "https://example.com/hub"


class TestMenuWebAddress(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		profile = frappe.get_doc({
			"doctype": "Menu Profile", "profile_name": "Web Address Test", "applies_to": "User", "user": "Guest",
			"enabled": 0, "workspace_order": [
				{"enabled": 1, "workspace_label": "Hub", "target_type": "URL", "target": ADDRESS, "external_url": ADDRESS},
				{"enabled": 1, "workspace_label": "Old", "target_type": "URL", "target": ADDRESS + "/old"},
				{"enabled": 1, "workspace_label": "Users", "target_type": "DocType", "target": "User"},
			]})
		profile.flags.ignore_links = True  # how a script writes such a line
		self.name = profile.insert().name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def open_form(self):
		frappe.local.response = frappe._dict(docs=[])
		getdoc("Menu Profile", self.name)
		return frappe.local.response.docs[0]

	def test_opens_and_saves(self):
		doc = self.open_form()
		self.assertEqual([(r.target or None, r.external_url or None) for r in doc.workspace_order],
						 [(None, ADDRESS), (None, ADDRESS + "/old"), ("User", None)])
		frappe.get_doc(doc.as_dict()).save()  # as the browser sends it, with the link check on
		self.assertEqual(len(self.open_form().workspace_order), 3)

	def test_line_stays_for_people_without_rights(self):
		rows = frappe.get_doc(self.open_form().as_dict()).save().workspace_order
		frappe.set_user("Guest")
		self.assertEqual([(i["title"], i["route"]) for i in build_custom_menu(rows)],
						 [("Hub", ADDRESS), ("Old", ADDRESS + "/old")])
