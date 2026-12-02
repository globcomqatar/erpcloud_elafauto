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

// Read dialog fields without validation. Never call dialog.get_values() from
// change handlers or Link get_query — get_values() without ignore_errors
// msgprints "Missing Values Required" for empty mandatory fields.
erpcloud_elafauto.vehicle_picker.read_selection = function (dialog) {
	return {
		brand: dialog.get_value("brand") || "",
		vehicle_model: dialog.get_value("vehicle_model") || "",
		vehicle_trim: dialog.get_value("vehicle_trim") || "",
		exterior_color: dialog.get_value("exterior_color") || "",
		interior_color: dialog.get_value("interior_color") || "",
	};
};

erpcloud_elafauto.vehicle_picker.clear_link_cache = function (field) {
	if (field && field.$input) {
		field.$input.cache = {};
	}
};

erpcloud_elafauto.vehicle_picker.clear_field_quietly = function (dialog, name) {
	const field = dialog.fields_dict[name];
	if (!field) {
		return;
	}
	const current = field.get_value ? field.get_value() : field.value;
	if (!current) {
		erpcloud_elafauto.vehicle_picker.clear_link_cache(field);
		return;
	}
	const onchange = field.df.onchange;
	field.df.onchange = null;
	field.value = "";
	if (field.doc) {
		field.doc[field.df.fieldname] = "";
	}
	if (field.set_input) {
		field.set_input("");
	}
	if (field.set_mandatory) {
		field.set_mandatory("");
	}
	field.df.onchange = onchange;
	erpcloud_elafauto.vehicle_picker.clear_link_cache(field);
};

// Sales documents that show stock on hand as information (never blocks)
erpcloud_elafauto.vehicle_picker.STOCK_DOCTYPES = ["Quotation", "Sales Order"];

erpcloud_elafauto.vehicle_picker.shows_stock = function (frm) {
	return erpcloud_elafauto.vehicle_picker.STOCK_DOCTYPES.includes(frm.doctype);
};

erpcloud_elafauto.vehicle_picker.find_blank_item_row = function (items) {
	return (items || []).find((row) => !cstr(row.item_code).trim()) || null;
};

erpcloud_elafauto.vehicle_picker.open = function (frm) {
	const state = { selected_item: null, items: [] };
	let refresh_seq = 0;

	const link_query = (dimension) => () => {
		const current = erpcloud_elafauto.vehicle_picker.read_selection(dialog);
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
			page_length: 50,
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
				only_select: 1,
				onchange: () => on_field_change("brand"),
			},
			{
				fieldtype: "Link",
				fieldname: "vehicle_model",
				label: __("Model"),
				options: "Vehicle Model",
				reqd: 1,
				only_select: 1,
				onchange: () => on_field_change("vehicle_model"),
			},
			{
				fieldtype: "Link",
				fieldname: "vehicle_trim",
				label: __("Trim"),
				options: "Vehicle Trim",
				reqd: 0,
				only_select: 1,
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
				only_select: 1,
				onchange: () => on_field_change("exterior_color"),
			},
			{
				fieldtype: "Link",
				fieldname: "interior_color",
				label: __("Interior Color"),
				options: "Interior Color",
				only_select: 1,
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

	function clear_all_link_caches() {
		["brand", "vehicle_model", "vehicle_trim", "exterior_color", "interior_color"].forEach(
			(name) => {
				erpcloud_elafauto.vehicle_picker.clear_link_cache(dialog.fields_dict[name]);
			}
		);
	}

	function on_field_change(field) {
		(downstream[field] || []).forEach((name) => {
			erpcloud_elafauto.vehicle_picker.clear_field_quietly(dialog, name);
		});
		clear_all_link_caches();
		state.selected_item = null;
		refresh_matches();
	}

	function current_filters() {
		const current = erpcloud_elafauto.vehicle_picker.read_selection(dialog);
		current.source_doctype = frm.doctype;
		current.company = frm.doc.company || "";
		return current;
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
		if (!erpcloud_elafauto.vehicle_picker.shows_stock(frm)) {
			return "";
		}
		if (item.stock_qty == null) {
			return `<p class="text-muted">${__("Stock on hand is not available.")}</p>`;
		}
		return `<p>${__("Stock on hand")}: <strong>${format_number(item.stock_qty)}</strong> <span class="text-muted">(${__("information only, does not block")})</span></p>`;
	}

	function render_item_detail(item) {
		return `
			<p>${__("Item")}: <strong>${escape_html(item.item_code)}</strong>
			— ${escape_html(item.item_name || "")}</p>
			${render_stock(item)}
			${render_other_options(item.other_options)}
		`;
	}

	function render_details() {
		const $wrap = dialog.fields_dict.details_html.$wrapper;
		const items = state.items || [];
		if (!dialog.get_value("brand")) {
			$wrap.html(
				`<p class="text-muted">${__("Select Brand, then Model. Trim is filled automatically when only one exists.")}</p>`
			);
			return;
		}
		if (!items.length) {
			$wrap.html(`<p class="text-muted">${__("No matching items for this selection.")}</p>`);
			return;
		}
		if (items.length === 1) {
			state.selected_item = items[0].item_code;
			$wrap.html(render_item_detail(items[0]));
			return;
		}
		if (state.selected_item && !items.some((i) => i.item_code === state.selected_item)) {
			state.selected_item = null;
		}
		const rows = items
			.map((item) => {
				const checked = item.item_code === state.selected_item ? "checked" : "";
				const opts = (item.other_options || [])
					.map((o) => escape_html(o.other_option))
					.join(", ");
				const stock =
					erpcloud_elafauto.vehicle_picker.shows_stock(frm) && item.stock_qty != null
						? ` · ${__("Stock")}: ${format_number(item.stock_qty)}`
						: "";
				return `<label style="display:block; margin-bottom: 8px; padding: 6px 8px; border: 1px solid var(--border-color); border-radius: 4px;">
					<input type="radio" name="elafauto_pick_item" value="${escape_html(item.item_code)}" ${checked} />
					<strong>${escape_html(item.item_code)}</strong> — ${escape_html(item.item_name || "")}${stock}
					<div class="text-muted" style="margin-left: 1.4em;">${opts || __("No other options")}</div>
				</label>`;
			})
			.join("");
		let selected_detail = "";
		if (state.selected_item) {
			const selected = items.find((i) => i.item_code === state.selected_item);
			if (selected) {
				selected_detail = `<div class="elafauto-selected-item-detail" style="margin-top: 12px; padding-top: 8px; border-top: 1px solid var(--border-color);">
					${render_item_detail(selected)}
				</div>`;
			}
		}
		$wrap.html(`
			<p>${__("Several items match. Pick one.")}</p>
			<div class="elafauto-item-choices">${rows}</div>
			${selected_detail}
		`);
		$wrap.find("input[name=elafauto_pick_item]").on("change", function () {
			state.selected_item = this.value;
			render_details();
		});
	}

	function maybe_autofill(data) {
		const pairs = [
			["vehicle_model", data.models],
			["vehicle_trim", data.trims],
			["exterior_color", data.exterior_colors],
			["interior_color", data.interior_colors],
		];
		for (const [fname, opts] of pairs) {
			if (!dialog.get_value(fname) && opts && opts.length === 1) {
				dialog.set_value(fname, opts[0].name);
				return true;
			}
		}
		return false;
	}

	function drop_invalid_colors(data) {
		let dropped = false;
		const checks = [
			["exterior_color", data.exterior_colors],
			["interior_color", data.interior_colors],
		];
		for (const [fname, opts] of checks) {
			const current = dialog.get_value(fname);
			const names = (opts || []).map((o) => o.name);
			if (current && names.length && names.indexOf(current) === -1) {
				erpcloud_elafauto.vehicle_picker.clear_field_quietly(dialog, fname);
				dropped = true;
			}
		}
		return dropped;
	}

	function refresh_matches() {
		const seq = ++refresh_seq;
		frappe.call({
			method: "erpcloud_elafauto.vehicle_picker.get_picker_options",
			args: current_filters(),
			freeze: false,
			callback(r) {
				if (seq !== refresh_seq) {
					return;
				}
				const data = r.message || {};
				state.items = data.items || [];

				const trims = data.trims || [];
				const model_set = !!dialog.get_value("vehicle_model");
				dialog.set_df_property("vehicle_trim", "reqd", model_set && trims.length > 1 ? 1 : 0);

				if (drop_invalid_colors(data)) {
					refresh_matches();
					return;
				}
				if (maybe_autofill(data)) {
					// Field onchange clears caches and refreshes with the new value.
					return;
				}
				if (
					state.selected_item &&
					!state.items.some((i) => i.item_code === state.selected_item)
				) {
					state.selected_item = null;
				}
				if (!state.selected_item && state.items.length === 1) {
					state.selected_item = state.items[0].item_code;
				}
				render_details();
			},
		});
	}

	function add_selected() {
		// Dialog already ran mandatory validation before this primary action.
		const model = dialog.get_value("vehicle_model");
		const trim = dialog.get_value("vehicle_trim");
		if (model && dialog.fields_dict.vehicle_trim.df.reqd && !trim) {
			frappe.msgprint(__("Please select a Trim."));
			return;
		}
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

	clear_all_link_caches();
	dialog.show();
	refresh_matches();
};

erpcloud_elafauto.vehicle_picker.add_item = function (frm, item_code, qty) {
	const qty_value = cint(qty) || 1;
	// Reuse the standard empty first row instead of adding a second row under it.
	let row = erpcloud_elafauto.vehicle_picker.find_blank_item_row(frm.doc.items);
	if (!row) {
		row = frm.add_child("items");
	}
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
