// Copyright (c) 2026, Globcom Qatar and contributors
// For license information, please see license.txt

frappe.ui.form.on("Quotation", {
	refresh(frm) {
		if (erpcloud_elafauto && erpcloud_elafauto.vehicle_picker) {
			erpcloud_elafauto.vehicle_picker.setup(frm);
		}
		// Saved, not cancelled, for a Customer
		if (!frm.is_new() && frm.doc.docstatus < 2 && frm.doc.quotation_to === "Customer") {
			frm.add_custom_button(
				__("Vehicle Price Breakdown"),
				() =>
					frappe.model.open_mapped_doc({
						method: "erpcloud_elafauto.erpcloud_elafauto.doctype.vehicle_price_breakdown.vehicle_price_breakdown.make_from_quotation",
						frm: frm,
					}),
				__("Create")
			);
		}
	},
});
