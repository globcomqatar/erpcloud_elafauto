// Copyright (c) 2026, Globcom Qatar and contributors
// For license information, please see license.txt

// Vehicle Items (Brand or Model set): Item Name is generated from the vehicle details and is
// read-only, and Model Year is mandatory. Spare parts (no Brand / Model) stay fully manual.
// The server (erpcloud_elafauto.item_validation) is the source of truth; this script only shows
// a live preview by calling the same builder.

const EA_PREVIEW_DELAY = 250;

function ea_is_vehicle_item(frm) {
	return Boolean(frm.doc.brand || frm.doc.vehicle_model);
}

function ea_sync_vehicle_state(frm) {
	const vehicle = ea_is_vehicle_item(frm);
	frm.set_df_property("item_name", "read_only", vehicle ? 1 : 0);
	frm.toggle_reqd("model_year", vehicle);
}

function ea_refresh_item_name(frm) {
	ea_sync_vehicle_state(frm);
	if (!ea_is_vehicle_item(frm)) {
		return;
	}
	clearTimeout(frm._ea_name_timer);
	frm._ea_name_timer = setTimeout(() => {
		const request_id = (frm._ea_name_request = (frm._ea_name_request || 0) + 1);
		frappe.call({
			method: "erpcloud_elafauto.item_validation.get_item_name_preview",
			args: {
				values: {
					brand: frm.doc.brand,
					vehicle_model: frm.doc.vehicle_model,
					vehicle_trim: frm.doc.vehicle_trim,
					exterior_color: frm.doc.exterior_color,
					interior_color: frm.doc.interior_color,
					other_options: (frm.doc.other_options || []).map((row) => row.other_option),
					model_year: frm.doc.model_year,
				},
			},
			callback(r) {
				// Ignore answers that arrive after a newer change.
				if (request_id !== frm._ea_name_request || !r.message) {
					return;
				}
				const preview = r.message;
				if (preview.item_name && preview.item_name !== frm.doc.item_name) {
					frm.set_value("item_name", preview.item_name);
				}
				if (preview.length > preview.max_length) {
					frappe.show_alert(
						{
							message: __(
								"Generated Item Name is {0} characters; the limit is {1}. Shorten the Other Options.",
								[preview.length, preview.max_length]
							),
							indicator: "orange",
						},
						10
					);
				}
			},
		});
	}, EA_PREVIEW_DELAY);
}

frappe.ui.form.on("Item", {
	setup(frm) {
		frm.set_query("vehicle_model", () => ({
			query: "erpcloud_elafauto.item_queries.vehicle_model_query",
			filters: { brand: frm.doc.brand || "" },
		}));
		frm.set_query("vehicle_trim", () => ({
			query: "erpcloud_elafauto.item_queries.vehicle_trim_query",
			filters: { model: frm.doc.vehicle_model || "" },
		}));
	},

	// Opening an existing item only syncs read-only / mandatory; it never rewrites the name.
	refresh(frm) {
		ea_sync_vehicle_state(frm);
	},

	brand(frm) {
		if (frm.doc.vehicle_model || frm.doc.vehicle_trim) {
			frm.set_value("vehicle_model", "");
			frm.set_value("vehicle_trim", "");
		}
		ea_refresh_item_name(frm);
	},

	vehicle_model(frm) {
		if (frm.doc.vehicle_trim) {
			frm.set_value("vehicle_trim", "");
		}
		ea_refresh_item_name(frm);
	},

	vehicle_trim: ea_refresh_item_name,
	exterior_color: ea_refresh_item_name,
	interior_color: ea_refresh_item_name,
	model_year: ea_refresh_item_name,
	other_options_remove: ea_refresh_item_name,

	validate(frm) {
		if (ea_is_vehicle_item(frm) && !frm.doc.model_year) {
			frappe.throw(__("Model Year is mandatory for vehicle items (when Brand or Model is set)."));
		}
	},
});

frappe.ui.form.on("Item Vehicle Option", {
	other_option(frm) {
		ea_refresh_item_name(frm);
	},
});
