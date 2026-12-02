// Copyright (c) 2026, Globcom Qatar and contributors
// For license information, please see license.txt

// Vehicle Items (Brand or Model set).
//
// Item Name: a SUGGESTION is built from the vehicle details (same builder as the server, through
// get_item_name_preview). It never replaces a name that exists. On a NEW Item the suggestion is
// written into Item Name only when, at that moment, Item Name is
//   - empty, or
//   - still the last suggestion this script wrote ("auto text"), or
//   - equal to Item Code (ERPNext copies the code into an empty name; that is not a typed name).
// As soon as the user types their own Item Name, the suggestion stops following the vehicle details.
// Saved Items are never rewritten by this script. Item Name stays editable.
//
// Item Code: a SUGGESTION "{Model Code}-{Color Code}" (Model Code from the Trim, Color Code from the
// Exterior Color; Interior Color and Model Year are not part of it). Written into Item Code only on a
// NEW Item, and only while Item Code is empty or still the last suggestion this script wrote. A code the
// user typed is never replaced; the field stays editable. Saved Items never change. Not used when
// Item Naming By is "Naming Series".
//
// Stock defaults: when a Brand or Model is first chosen on a NEW Item, Maintain Stock and Has Serial
// No are ticked once. The user can untick them afterwards; they are not ticked again on this form.

const EA_PREVIEW_DELAY = 250;

function ea_is_vehicle_item(frm) {
	return Boolean(frm.doc.brand || frm.doc.vehicle_model);
}

function ea_name_may_be_replaced(frm) {
	const current = (frm.doc.item_name || "").trim();
	if (!current) {
		return true;
	}
	if (!frm.is_new()) {
		return false;
	}
	return current === frm._ea_auto_name || current === (frm.doc.item_code || "").trim();
}

function ea_apply_new_item_defaults(frm) {
	if (!frm.is_new() || frm._ea_defaults_applied || !ea_is_vehicle_item(frm)) {
		return;
	}
	frm._ea_defaults_applied = true;
	if (!frm.doc.is_stock_item) {
		frm.set_value("is_stock_item", 1);
	}
	if (!frm.doc.has_serial_no) {
		frm.set_value("has_serial_no", 1);
	}
}

function ea_code_may_be_replaced(frm) {
	if (!frm.is_new()) {
		return false;
	}
	const current = (frm.doc.item_code || "").trim();
	return !current || current === frm._ea_auto_code;
}

function ea_refresh_item_code(frm) {
	if (!frm.is_new() || !(ea_is_vehicle_item(frm) || frm.doc.vehicle_trim)) {
		return;
	}
	if (!ea_code_may_be_replaced(frm)) {
		return;
	}
	clearTimeout(frm._ea_code_timer);
	frm._ea_code_timer = setTimeout(() => {
		const request_id = (frm._ea_code_request = (frm._ea_code_request || 0) + 1);
		frappe.call({
			method: "erpcloud_elafauto.item_validation.get_item_code_preview",
			args: { vehicle_trim: frm.doc.vehicle_trim || "", exterior_color: frm.doc.exterior_color || "" },
			callback(r) {
				if (request_id !== frm._ea_code_request || !r.message || r.message.naming_by === "Naming Series") {
					return;
				}
				const preview = r.message;
				if (!preview.item_code) {
					// Codes are not both known (any more): drop our own earlier suggestion only
					if (frm._ea_auto_code && frm.doc.item_code === frm._ea_auto_code) {
						const old_code = frm._ea_auto_code;
						frm._ea_auto_code = null;
						frm.set_value("item_code", "");
						if (frm.doc.item_name === old_code) {
							frm.set_value("item_name", "");
						}
					}
					return;
				}
				if (preview.exists) {
					frappe.show_alert(
						{
							message: __("Item Code {0} already exists. Type a different Item Code.", [
								preview.item_code,
							]),
							indicator: "orange",
						},
						10
					);
				}
				if (preview.item_code !== frm.doc.item_code && ea_code_may_be_replaced(frm)) {
					frm._ea_auto_code = preview.item_code;
					frm.set_value("item_code", preview.item_code);
				}
			},
		});
	}, EA_PREVIEW_DELAY);
}

function ea_refresh_item_name(frm) {
	ea_refresh_item_code(frm);
	if (!ea_is_vehicle_item(frm)) {
		return;
	}
	ea_apply_new_item_defaults(frm);
	if (!ea_name_may_be_replaced(frm)) {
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
				// Ignore answers that arrive after a newer change, and re-check the rule now: the
				// user may have typed an Item Name while the request was running.
				if (request_id !== frm._ea_name_request || !r.message) {
					return;
				}
				const preview = r.message;
				if (preview.length > preview.max_length) {
					frappe.show_alert(
						{
							message: __(
								"Suggested Item Name is {0} characters; the limit is {1}. Type a shorter Item Name.",
								[preview.length, preview.max_length]
							),
							indicator: "orange",
						},
						10
					);
					return;
				}
				if (
					preview.item_name &&
					preview.item_name !== frm.doc.item_name &&
					ea_name_may_be_replaced(frm)
				) {
					frm._ea_auto_name = preview.item_name;
					frm.set_value("item_name", preview.item_name);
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

	onload(frm) {
		frm._ea_auto_name = null;
		frm._ea_auto_code = null;
		frm._ea_defaults_applied = false;
	},

	after_save(frm) {
		// Once saved, the name belongs to the user: it is never replaced by the suggestion.
		frm._ea_auto_name = null;
		frm._ea_auto_code = null;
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
});

frappe.ui.form.on("Item Vehicle Option", {
	other_option(frm) {
		ea_refresh_item_name(frm);
	},
});
