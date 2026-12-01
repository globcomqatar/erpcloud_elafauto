// Copyright (c) 2026, Globcom Qatar and contributors
// For license information, please see license.txt

const VEHICLE_ID_FIELDS = ["vin_numbers", "chassis_numbers", "engine_numbers"];

frappe.ui.form.on("Purchase Receipt", {
	refresh(frm) {
		toggle_vehicle_id_fields(frm);
	},
});

frappe.ui.form.on("Purchase Receipt Item", {
	item_code(frm, cdt, cdn) {
		toggle_row_vehicle_id_fields(frm, cdt, cdn);
	},
	use_serial_batch_fields(frm, cdt, cdn) {
		toggle_row_vehicle_id_fields(frm, cdt, cdn);
	},
	form_render(frm, cdt, cdn) {
		toggle_row_vehicle_id_fields(frm, cdt, cdn);
	},
});

function toggle_vehicle_id_fields(frm) {
	(frm.doc.items || []).forEach((row) => {
		if (row.name) {
			toggle_row_vehicle_id_fields(frm, row.doctype, row.name);
		}
	});
}

function toggle_row_vehicle_id_fields(frm, cdt, cdn) {
	const row = frappe.get_doc(cdt, cdn);
	const grid_row = frm.fields_dict.items && frm.fields_dict.items.grid.grid_rows_by_docname[cdn];
	const apply = (show) => {
		if (!grid_row || !grid_row.toggle_display) {
			return;
		}
		VEHICLE_ID_FIELDS.forEach((field) => grid_row.toggle_display(field, show));
	};
	const use_fields = cint(row.use_serial_batch_fields);
	if (!row.item_code || !use_fields) {
		apply(false);
		return;
	}
	frappe.db.get_value("Item", row.item_code, "has_serial_no", (r) => {
		apply(cint(r && r.has_serial_no) && use_fields);
	});
}
