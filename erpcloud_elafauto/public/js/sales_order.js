// Copyright (c) 2026, Globcom Qatar and contributors
// For license information, please see license.txt

frappe.ui.form.on("Sales Order", {
	refresh(frm) {
		// Select Vehicle picker (same dialog as Quotation); draft orders only, with or without a Quotation
		if (erpcloud_elafauto && erpcloud_elafauto.vehicle_picker) {
			erpcloud_elafauto.vehicle_picker.setup(frm);
		}
		// Saved, not cancelled
		if (!frm.is_new() && frm.doc.docstatus < 2) {
			frm.add_custom_button(
				__("Vehicle Price Breakdown"),
				() =>
					frappe.model.open_mapped_doc({
						method: "erpcloud_elafauto.erpcloud_elafauto.doctype.vehicle_price_breakdown.vehicle_price_breakdown.make_from_sales_order",
						frm: frm,
					}),
				__("Create")
			);
		}
	},
});
