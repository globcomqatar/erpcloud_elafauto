// Copyright (c) 2026, Globcom Qatar and contributors
// For license information, please see license.txt

frappe.ui.form.on("Purchase Receipt", {
	refresh(frm) {
		toggle_vehicle_details_buttons(frm);
	},
});

frappe.ui.form.on("Purchase Receipt Item", {
	vehicle_details_btn(frm, cdt, cdn) {
		erpcloud_elafauto.purchase_receipt_vehicle_details.open(frm, cdt, cdn);
	},
	item_code(frm, cdt, cdn) {
		toggle_vehicle_details_buttons(frm);
	},
	form_render(frm, cdt, cdn) {
		toggle_row_button(frm, cdt, cdn);
	},
});

function toggle_vehicle_details_buttons(frm) {
	(frm.doc.items || []).forEach((row) => {
		if (row.name) {
			toggle_row_button(frm, row.doctype, row.name);
		}
	});
}

function toggle_row_button(frm, cdt, cdn) {
	const row = frappe.get_doc(cdt, cdn);
	const grid_row = frm.fields_dict.items && frm.fields_dict.items.grid.grid_rows_by_docname[cdn];
	const apply = (show) => {
		if (grid_row && grid_row.toggle_display) {
			grid_row.toggle_display("vehicle_details_btn", show);
			grid_row.toggle_display("vehicle_details", false);
		}
	};
	if (!row.item_code) {
		apply(false);
		return;
	}
	frappe.db.get_value("Item", row.item_code, "has_serial_no", (r) => {
		apply(cint(r && r.has_serial_no));
	});
}
