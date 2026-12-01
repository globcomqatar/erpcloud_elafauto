// Copyright (c) 2026, Globcom Qatar and contributors
// For license information, please see license.txt

frappe.provide("erpcloud_elafauto.vehicle_picker");

erpcloud_elafauto.vehicle_picker.setup = function (frm) {
	if (!frm.fields_dict.items || !frm.fields_dict.items.grid) {
		return;
	}
	if (frm.doc.docstatus !== 0) {
		frm.get_field("items").grid.wrapper.find(".elafauto-select-vehicle-wrap").remove();
		return;
	}
	const grid = frm.get_field("items").grid;
	const $wrap = grid.wrapper;
	$wrap.find(".elafauto-select-vehicle-wrap").remove();
	const $bar = $(`
		<div class="elafauto-select-vehicle-wrap" style="margin: 0 0 8px 0;">
			<button type="button" class="btn btn-sm btn-primary elafauto-select-vehicle">
				${__("Select Vehicle")}
			</button>
		</div>
	`);
	$bar.find("button").on("click", () => erpcloud_elafauto.vehicle_picker.open(frm));
	$wrap.prepend($bar);
};

erpcloud_elafauto.vehicle_picker.open = function (frm) {
	const state = { selected_item: null, items: [] };

	const link_query = (dimension) => () => {
		const values = dialog.get_values() || {};
		// get_values() may be null if required fields are empty; read fields directly
		const current = {
			brand: dialog.get_value("brand") || "",
			vehicle_model: dialog.get_value("vehicle_model") || "",
			vehicle_trim: dialog.get_value("vehicle_trim") || "",
			exterior_color: dialog.get_value("exterior_color") || "",
			interior_color: dialog.get_value("interior_color") || "",
		};
		return {
			query: "erpcloud_elafauto.vehicle_picker.picker_link_query",
			filters: {
				source_doctype: frm.doctype,
				dimension: dimension,
				brand: current.brand,
				vehicle_model: current.vehicle_model,
				vehicle_trim: current.vehicle_trim,
				exterior_color: current.exterior_color,
				interior_color: current.interior_color,
			},
		};
	};

	const dialog = new frappe.ui.Dialog({
		title: __("Select Vehicle"),
		fields: [
			{
				fieldtype: "Link",
				fieldname: "brand",
				label: __("Brand"),
				options: "Brand",
				reqd: 1,
				onchange: () => on_field_change("brand"),
			},
			{
				fieldtype: "Link",
				fieldname: "vehicle_model",
				label: __("Model"),
				options: "Vehicle Model",
				reqd: 1,
				onchange: () => on_field_change("vehicle_model"),
			},
			{
				fieldtype: "Link",
				fieldname: "vehicle_trim",
				label: __("Trim"),
				options: "Vehicle Trim",
				reqd: 1,
				onchange: () => on_field_change("vehicle_trim"),
			},
			{
				fieldtype: "Column Break",
			},
			{
				fieldtype: "Link",
				fieldname: "exterior_color",
				label: __("Exterior Color"),
				options: "Exterior Color",
				onchange: () => on_field_change("exterior_color"),
			},
			{
				fieldtype: "Link",
				fieldname: "interior_color",
				label: __("Interior Color"),
				options: "Interior Color",
				onchange: () => on_field_change("interior_color"),
			},
			{
				fieldtype: "Int",
				fieldname: "qty",
				label: __("Qty"),
				default: 1,
			},
			{ fieldtype: "Section Break" },
			{ fieldtype: "HTML", fieldname: "details_html" },
		],
		primary_action_label: __("Add Item"),
		primary_action() {
			add_selected();
		},
	});

	["brand", "vehicle_model", "vehicle_trim", "exterior_color", "interior_color"].forEach(
		(dim) => {
			dialog.fields_dict[dim].get_query = link_query(dim);
		}
	);

	const downstream = {
		brand: ["vehicle_model", "vehicle_trim", "exterior_color", "interior_color"],
		vehicle_model: ["vehicle_trim", "exterior_color", "interior_color"],
		vehicle_trim: ["exterior_color", "interior_color"],
		exterior_color: [],
		interior_color: [],
	};

	function on_field_change(field) {
		(downstream[field] || []).forEach((name) => {
			if (dialog.get_value(name)) {
				dialog.set_value(name, "");
			}
		});
		state.selected_item = null;
		refresh_matches();
	}

	function current_filters() {
		return {
			source_doctype: frm.doctype,
			brand: dialog.get_value("brand") || "",
			vehicle_model: dialog.get_value("vehicle_model") || "",
			vehicle_trim: dialog.get_value("vehicle_trim") || "",
			exterior_color: dialog.get_value("exterior_color") || "",
			interior_color: dialog.get_value("interior_color") || "",
			company: frm.doc.company || "",
		};
	}

	function escape_html(text) {
		return frappe.utils.escape_html(text == null ? "" : String(text));
	}

	function render_other_options(options) {
		if (!options || !options.length) {
			return `<p class="text-muted">${__("No other options on this item.")}</p>`;
		}
		const items = options
			.map((o) => {
				const remark = o.remarks ? ` — ${escape_html(o.remarks)}` : "";
				return `<li>${escape_html(o.other_option)}${remark}</li>`;
			})
			.join("");
		return `<p><strong>${__("Other Options")}</strong></p><ul>${items}</ul>`;
	}

	function render_stock(item) {
		if (frm.doctype !== "Quotation") {
			return "";
		}
		if (item.stock_qty == null) {
			return `<p class="text-muted">${__("Stock on hand is not available.")}</p>`;
		}
		return `<p>${__("Stock on hand")}: <strong>${format_number(item.stock_qty)}</strong> <span class="text-muted">(${__("information only, does not block")})</span></p>`;
	}

	function render_details() {
		const $wrap = dialog.fields_dict.details_html.$wrapper;
		const items = state.items || [];
		if (!dialog.get_value("brand")) {
			$wrap.html(`<p class="text-muted">${__("Select Brand, then Model and Trim.")}</p>`);
			return;
		}
		if (!items.length) {
			$wrap.html(`<p class="text-muted">${__("No matching items for this selection.")}</p>`);
			return;
		}
		if (items.length === 1) {
			state.selected_item = items[0].item_code;
			const item = items[0];
			$wrap.html(`
				<p>${__("Item")}: <strong>${escape_html(item.item_code)}</strong>
				— ${escape_html(item.item_name || "")}</p>
				${render_stock(item)}
				${render_other_options(item.other_options)}
			`);
			return;
		}
		// Several items still match — show a short list to pick one
		if (
			state.selected_item &&
			!items.some((i) => i.item_code === state.selected_item)
		) {
			state.selected_item = null;
		}
		const rows = items
			.map((item) => {
				const checked = item.item_code === state.selected_item ? "checked" : "";
				const opts = (item.other_options || [])
					.map((o) => escape_html(o.other_option))
					.join(", ");
				const stock =
					frm.doctype === "Quotation" && item.stock_qty != null
						? ` · ${__("Stock")}: ${format_number(item.stock_qty)}`
						: "";
				return `<label style="display:block; margin-bottom: 8px; padding: 6px 8px; border: 1px solid var(--border-color); border-radius: 4px;">
					<input type="radio" name="elafauto_pick_item" value="${escape_html(item.item_code)}" ${checked} />
					<strong>${escape_html(item.item_code)}</strong> — ${escape_html(item.item_name || "")}${stock}
					<div class="text-muted" style="margin-left: 1.4em;">${opts || __("No other options")}</div>
				</label>`;
			})
			.join("");
		$wrap.html(`
			<p>${__("Several items match. Pick one.")}</p>
			<div class="elafauto-item-choices">${rows}</div>
		`);
		$wrap.find("input[name=elafauto_pick_item]").on("change", function () {
			state.selected_item = this.value;
		});
	}

	function refresh_matches() {
		const trim_set = !!dialog.get_value("vehicle_trim");
		dialog.set_df_property("exterior_color", "hidden", 0);
		dialog.set_df_property("interior_color", "hidden", 0);
		dialog.fields_dict.exterior_color.df.hidden = 0;
		dialog.fields_dict.interior_color.df.read_only = 0;
		// Colors are only offered after Trim (fields stay visible but empty until then)
		frappe.call({
			method: "erpcloud_elafauto.vehicle_picker.get_picker_options",
			args: current_filters(),
			freeze: false,
			callback(r) {
				if (!r.message) {
					state.items = [];
					render_details();
					return;
				}
				state.items = r.message.items || [];
				render_details();
			},
		});
	}

	function add_selected() {
		if (!state.selected_item) {
			if ((state.items || []).length > 1) {
				frappe.msgprint(__("Several items match. Pick one."));
				return;
			}
			if ((state.items || []).length === 1) {
				state.selected_item = state.items[0].item_code;
			} else {
				frappe.msgprint(__("No matching item for this selection."));
				return;
			}
		}
		const qty = cint(dialog.get_value("qty")) || 1;
		erpcloud_elafauto.vehicle_picker.add_item(frm, state.selected_item, qty);
		dialog.hide();
	}

	dialog.show();
	refresh_matches();
};

erpcloud_elafauto.vehicle_picker.add_item = function (frm, item_code, qty) {
	const row = frm.add_child("items");
	const qty_value = cint(qty) || 1;
	return frappe.model
		.set_value(row.doctype, row.name, "item_code", item_code)
		.then(() => {
			// Set qty after item_code so the standard trigger can fill UOM/price first.
			return frappe.model.set_value(row.doctype, row.name, "qty", qty_value);
		})
		.then(() => {
			frm.refresh_field("items");
		});
};
