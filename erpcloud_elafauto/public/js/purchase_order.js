// Copyright (c) 2026, Globcom Qatar and contributors
// For license information, please see license.txt

frappe.ui.form.on("Purchase Order", {
	refresh(frm) {
		if (erpcloud_elafauto && erpcloud_elafauto.vehicle_picker) {
			erpcloud_elafauto.vehicle_picker.setup(frm);
		}
	},
});
