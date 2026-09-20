"""Delete the orphaned ``Fonts Setting`` DocType and its table.

``Fonts Setting`` was the child table behind Theme Settings' "Fonts" section. It
declared no fields (only a section break), nothing in the app ever read it, and
the section has been removed from Theme Settings. Removing the DocType's code is
not enough on its own: ``bench migrate`` never deletes a DocType, so without this
patch every site would keep a DocType record and a ``tabFonts Setting`` table
whose module code no longer exists.

Two steps, and the second is separate on purpose. ``frappe.delete_doc`` removes
the DocType *record* but does NOT drop a standard DocType's table, so the table
has to be dropped explicitly -- and it has to be handled even when the record is
already gone, which is where a site ends up if this patch is interrupted after
the first step.

Runs in ``[post_model_sync]``, after Theme Settings has been re-synced without
the field that pointed here. Guarded so it can never destroy data or break a live
reference. It leaves everything in place, and says so, if:

* the table holds any rows, or
* any DocField or Custom Field still uses it as a Table/Link target.

Safe to re-run: with the record and table already gone it does nothing.
"""

import frappe

DOCTYPE = "Fonts Setting"
TABLE = f"tab{DOCTYPE}"


def execute():
	if not frappe.db.exists("DocType", DOCTYPE) and not frappe.db.table_exists(DOCTYPE):
		return

	# Raw count: the DocType record may already be gone, so no meta to lean on.
	rows = frappe.db.sql(f"select count(*) from `{TABLE}`")[0][0] if frappe.db.table_exists(DOCTYPE) else 0
	if rows:
		print(f"naidapa_theme: {DOCTYPE} holds {rows} row(s); leaving it in place")
		return

	users = frappe.db.sql(
		"""
		select parent as doctype, fieldname from `tabDocField` where options = %(dt)s
		union
		select dt as doctype, fieldname from `tabCustom Field` where options = %(dt)s
		""",
		{"dt": DOCTYPE},
	)
	if users:
		print(f"naidapa_theme: {DOCTYPE} is still referenced by {users}; leaving it in place")
		return

	if frappe.db.exists("DocType", DOCTYPE):
		frappe.delete_doc("DocType", DOCTYPE, force=True, ignore_permissions=True)
		print(f"naidapa_theme: deleted DocType record {DOCTYPE}")

	if frappe.db.table_exists(DOCTYPE):
		# DDL commits implicitly; safe here because the table is verified empty above.
		frappe.db.sql_ddl(f"drop table if exists `{TABLE}`")
		print(f"naidapa_theme: dropped table {TABLE}")
