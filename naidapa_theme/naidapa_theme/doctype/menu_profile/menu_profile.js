// Copyright (c) 2026, Naidapa Technologies and contributors
// For license information, please see license.txt

// "Populate from workspaces": seeds the Menu table from the site's workspaces so
// a profile does not have to be typed row by row. Reorder, relabel, group or
// delete rows afterwards, then Save. An EMPTY table falls back to the default
// ERPNext sidebar, so the button is safe to experiment with.
(function () {
	const METHOD =
		"naidapa_theme.naidapa_theme.doctype.menu_profile.menu_profile.list_workspaces_for_menu";

	function populate(frm) {
		frappe
			.call({
				method: METHOD,
				freeze: true,
				freeze_message: __("Reading workspaces\u2026"),
			})
			.then((r) => {
				const rows = r.message || [];
				if (!rows.length) {
					frappe.show_alert({ message: __("No public workspaces found."), indicator: "orange" });
					return;
				}

				const apply = () => {
					// Clear then re-add, so the order always matches the source
					// (sequence_id) instead of appending onto a stale list.
					frm.clear_table("workspace_order");
					rows.forEach((row) => {
						const child = frm.add_child("workspace_order");
						child.target_type = row.target_type;
						child.target = row.target;
						child.workspace_label = row.workspace_label;
						child.workspace = row.workspace;
						child.enabled = row.enabled;
					});
					frm.refresh_field("workspace_order");
					frm.dirty();
					frappe.show_alert(
						{
							message: __("{0} workspace(s) added. Reorder, relabel or remove rows, then Save.", [rows.length]),
							indicator: "green",
						},
						8
					);
				};

				const existing = (frm.doc.workspace_order || []).length;
				if (!existing) {
					apply();
					return;
				}

				// Replacing a list destroys whatever curation is in it, so say so, with
				// the real numbers now that the workspace count is known.
				frappe.confirm(
					__(
						"Replace the current {0} menu row(s) with {1} workspace(s)? Your ordering, labels and groups will be lost.",
						[existing, rows.length]
					),
					apply
				);
			});
	}

	frappe.ui.form.on("Menu Profile", {
		refresh(frm) {
			frm.add_custom_button(__("Populate from workspaces"), () => populate(frm), __("Menu"));
		},
	});
})();
