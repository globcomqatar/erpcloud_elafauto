// Copyright (c) 2026, Globcom Qatar and contributors
// For license information, please see license.txt

frappe.provide("erpcloud_elafauto.purchase_receipt_vehicle_details");

erpcloud_elafauto.purchase_receipt_vehicle_details.parse_serials = function (value) {
	if (!value) {
		return [];
	}
	return String(value)
		.replace(/,/g, "\n")
		.split("\n")
		.map((s) => s.trim())
		.filter(Boolean)
		.filter((s, i, arr) => arr.indexOf(s) === i);
};

erpcloud_elafauto.purchase_receipt_vehicle_details.row_serials = function (row) {
	const from_field = erpcloud_elafauto.purchase_receipt_vehicle_details.parse_serials(row.serial_no);
	if (from_field.length) {
		return Promise.resolve(from_field);
	}
	if (!row.serial_and_batch_bundle) {
		return Promise.resolve([]);
	}
	return frappe.db
		.get_list("Serial and Batch Entry", {
			filters: { parent: row.serial_and_batch_bundle },
			fields: ["serial_no", "idx"],
			order_by: "idx",
			limit: 500,
		})
		.then((entries) =>
			(entries || [])
				.map((e) => (e.serial_no || "").trim())
				.filter(Boolean)
		);
};

erpcloud_elafauto.purchase_receipt_vehicle_details.details_for_row = function (frm, row) {
	return (frm.doc.vehicle_details || []).filter((d) => (d.pr_detail || "") === row.name);
};

erpcloud_elafauto.purchase_receipt_vehicle_details.read_grid = function (dialog) {
	// Read table data directly. Do not call dialog.get_values() (mandatory validation).
	const field = dialog.fields_dict.details;
	if (field && field.grid && field.grid.get_data) {
		return field.grid.get_data() || [];
	}
	return (dialog.get_value && dialog.get_value("details")) || [];
};

erpcloud_elafauto.purchase_receipt_vehicle_details.open = function (frm, cdt, cdn) {
	const row = frappe.get_doc(cdt, cdn);
	if (!row.item_code) {
		frappe.msgprint(__("Select an Item first."));
		return;
	}

	const open_with = (serials) => {
		const existing = erpcloud_elafauto.purchase_receipt_vehicle_details
			.details_for_row(frm, row)
			.map((d) => ({
				serial_no: d.serial_no || "",
				vin_number: d.vin_number || "",
				chassis_number: d.chassis_number || "",
				engine_number: d.engine_number || "",
			}));
		let data = existing.length ? existing : serials.map((s) => ({ serial_no: s }));
		const qty = cint(row.qty) || 0;
		if (!data.length && qty) {
			data = Array.from({ length: qty }, () => ({ serial_no: "" }));
		}
		if (!data.length) {
			data = [{ serial_no: "" }];
		}

		const dialog = new frappe.ui.Dialog({
			title: __("Vehicle Details"),
			size: "large",
			fields: [
				{
					fieldtype: "HTML",
					fieldname: "help",
					options: `<p class="text-muted">${__("One row per received unit. Enter the Serial No, VIN, Chassis and Engine.")}</p>`,
				},
				{
					fieldtype: "Table",
					fieldname: "details",
					label: __("Vehicle Details"),
					cannot_add_rows: 0,
					in_place_edit: 1,
					data: data,
					fields: [
						{
							fieldtype: "Data",
							fieldname: "serial_no",
							label: __("Serial No"),
							in_list_view: 1,
							columns: 3,
						},
						{
							fieldtype: "Data",
							fieldname: "vin_number",
							label: __("VIN"),
							in_list_view: 1,
							columns: 3,
						},
						{
							fieldtype: "Data",
							fieldname: "chassis_number",
							label: __("Chassis"),
							in_list_view: 1,
							columns: 2,
						},
						{
							fieldtype: "Data",
							fieldname: "engine_number",
							label: __("Engine"),
							in_list_view: 1,
							columns: 2,
						},
					],
				},
			],
			primary_action_label: __("Save"),
			primary_action() {
				save_details(dialog, frm, cdt, cdn);
			},
		});
		dialog.show();
		const grid = dialog.fields_dict.details.grid;
		if (grid && grid.refresh) {
			grid.refresh();
		}
	};

	erpcloud_elafauto.purchase_receipt_vehicle_details.row_serials(row).then(open_with);
};

function save_details(dialog, frm, cdt, cdn) {
	const raw = erpcloud_elafauto.purchase_receipt_vehicle_details.read_grid(dialog);
	const rows = (raw || [])
		.map((d) => ({
			serial_no: (d.serial_no || "").trim(),
			vin_number: (d.vin_number || "").trim(),
			chassis_number: (d.chassis_number || "").trim(),
			engine_number: (d.engine_number || "").trim(),
		}))
		.filter((d) => d.serial_no || d.vin_number || d.chassis_number || d.engine_number);

	const row = frappe.get_doc(cdt, cdn);
	// Replace this item's rows on the parent Purchase Receipt table (not a child-of-child).
	(frm.doc.vehicle_details || []).slice().forEach((d) => {
		if ((d.pr_detail || "") === row.name) {
			frappe.model.clear_doc(d.doctype, d.name);
		}
	});
	rows.forEach((d) => {
		const child = frappe.model.add_child(
			frm.doc,
			"Purchase Receipt Vehicle Detail",
			"vehicle_details"
		);
		child.pr_detail = row.name;
		child.serial_no = d.serial_no;
		child.vin_number = d.vin_number;
		child.chassis_number = d.chassis_number;
		child.engine_number = d.engine_number;
	});

	const serials = rows.map((d) => d.serial_no).filter(Boolean);
	frappe.model.set_value(cdt, cdn, "use_serial_batch_fields", 1);
	frappe.model.set_value(cdt, cdn, "serial_no", serials.join("\n"));
	if (serials.length && cint(row.qty) !== serials.length) {
		frappe.model.set_value(cdt, cdn, "qty", serials.length);
		if (row.received_qty != null) {
			frappe.model.set_value(cdt, cdn, "received_qty", serials.length);
		}
	}
	frm.refresh_field("vehicle_details");
	frm.refresh_field("items");
	frm.dirty();
	dialog.hide();
}
