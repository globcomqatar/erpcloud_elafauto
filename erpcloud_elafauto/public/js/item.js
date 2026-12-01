// Copyright (c) 2026, Globcom Qatar and contributors
// For license information, please see license.txt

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

	brand(frm) {
		if (frm.doc.vehicle_model || frm.doc.vehicle_trim) {
			frm.set_value("vehicle_model", "");
			frm.set_value("vehicle_trim", "");
		}
	},

	vehicle_model(frm) {
		if (frm.doc.vehicle_trim) {
			frm.set_value("vehicle_trim", "");
		}
	},
});
