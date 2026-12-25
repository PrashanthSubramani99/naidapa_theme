# Copyright (c) 2026, Naidapa Technologies and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class MenuProfile(Document):
	def onload(self):
		"""Frappe takes a filled ``target`` for a record of the type in ``target_type``. "URL" is no DocType, so
		one web address line stopped the whole form from opening ("DocType URL not found") and from being saved.
		The address belongs in ``external_url``. This changes the form only; the row follows on the next save.
		"""
		for row in self.workspace_order:
			if row.target_type == "URL" and row.target:
				row.external_url = row.external_url or row.target
				row.target = None

	def validate(self):
		if self.applies_to == "User" and not self.user:
			frappe.throw(_("User is required when Applies To is 'User'."))
		if self.applies_to == "Role" and not self.roles:
			frappe.throw(_("At least one Role is required when Applies To is 'Role'."))

		if self.enabled:
			self.check_no_duplicate_target()

	def check_no_duplicate_target(self):
		"""Only one enabled profile per exact User. For Role profiles, multiple
		are allowed (resolved by `priority`), but flag two enabled profiles that
		share a role AND a priority, since resolution order between them would
		be ambiguous.
		"""
		if self.applies_to == "User":
			clash = frappe.db.exists(
				"Menu Profile",
				{"applies_to": "User", "enabled": 1, "user": self.user, "name": ["!=", self.name]},
			)
			if clash:
				frappe.throw(
					_("User {0} already has an enabled Menu Profile ({1}).").format(self.user, clash)
				)
			return

		my_roles = {r.role for r in self.roles}
		if not my_roles:
			return

		clashing = frappe.get_all(
			"Menu Profile",
			filters=[
				["Menu Profile", "applies_to", "=", "Role"],
				["Menu Profile", "enabled", "=", 1],
				["Menu Profile", "priority", "=", self.priority],
				["Menu Profile", "name", "!=", self.name],
				["Menu Profile Role", "role", "in", list(my_roles)],
			],
			fields=["name"],
		)
		if clashing:
			frappe.throw(
				_(
					"{0} already covers one of these roles at the same priority ({1})."
					" Resolution order would be ambiguous — change the priority."
				).format(clashing[0].name, self.priority)
			)


@frappe.whitelist()
def list_workspaces_for_menu():
	"""Seed list for the "Populate from workspaces" button on the Menu Profile form.

	Each entry maps directly onto a ``Workspace Order`` row. The list matches what
	the default ERPNext sidebar shows, so a profile seeded from it starts out the
	same as the navigation it customises:

	* public workspaces only. A private workspace belongs to one user; a profile
	  applies to a role or a user, so seeding it in would leak the name of someone
	  else's private workspace and leave a link nobody else can open
	* not hidden, and not the "Welcome Workspace" -- the default sidebar skips both
	* in the workspace's own ``sequence_id`` order, not alphabetical

	Parent/child nesting is not carried over: the rows come back flat, and grouping
	is set afterwards through each row's Workspace Group.
	"""
	# The button lives on this form, so only someone who can edit profiles may call it.
	frappe.has_permission("Menu Profile", "write", throw=True)

	rows = frappe.get_list(
		"Workspace",
		fields=["name", "title"],
		filters={"public": 1, "is_hidden": 0, "name": ["!=", "Welcome Workspace"]},
		order_by="sequence_id asc, title asc",
		limit_page_length=0,
	)

	return [
		{
			"target_type": "Workspace",
			"target": row.name,
			"workspace_label": row.title or row.name,
			"workspace": row.name,  # legacy field, kept in sync for reversibility
			"enabled": 1,
		}
		for row in rows
	]
