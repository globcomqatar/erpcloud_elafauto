# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, flt

SALES_DOCTYPES = {
	"Quotation",
	"Sales Order",
	"Delivery Note",
	"Sales Invoice",
}
PURCHASE_DOCTYPES = {
	"Purchase Order",
	"Purchase Receipt",
	"Purchase Invoice",
}

# Item field used for each picker dimension
DIMENSIONS = {
	"brand": {"doctype": "Brand", "item_field": "brand", "title_field": "name"},
	"vehicle_model": {
		"doctype": "Vehicle Model",
		"item_field": "vehicle_model",
		"title_field": "model_name",
	},
	"vehicle_trim": {
		"doctype": "Vehicle Trim",
		"item_field": "vehicle_trim",
		"title_field": "trim_name",
	},
	"exterior_color": {
		"doctype": "Exterior Color",
		"item_field": "exterior_color",
		"title_field": "name",
	},
	"interior_color": {
		"doctype": "Interior Color",
		"item_field": "interior_color",
		"title_field": "name",
	},
}

UPSTREAM = {
	"brand": [],
	"vehicle_model": ["brand"],
	"vehicle_trim": ["brand", "vehicle_model"],
	"exterior_color": ["brand", "vehicle_model", "vehicle_trim"],
	"interior_color": ["brand", "vehicle_model", "vehicle_trim"],
}


def _as_dict(filters):
	if not filters:
		return {}
	if isinstance(filters, str):
		filters = frappe.parse_json(filters)
	return dict(filters)


def _assert_picker_access(source_doctype):
	if source_doctype not in SALES_DOCTYPES | PURCHASE_DOCTYPES:
		frappe.throw(_("Invalid document type for the vehicle picker."))
	if not frappe.has_permission(source_doctype, "read"):
		frappe.throw(
			_("You do not have permission to read {0}.").format(source_doctype),
			frappe.PermissionError,
		)
	if not frappe.has_permission("Item", "read"):
		frappe.throw(_("You do not have permission to read Item."), frappe.PermissionError)


def _is_sales(source_doctype):
	return source_doctype in SALES_DOCTYPES


def item_base_filters(source_doctype):
	"""Enabled items that can be sold or purchased, depending on the source document."""
	filters = {"disabled": 0}
	if _is_sales(source_doctype):
		filters["is_sales_item"] = 1
	else:
		filters["is_purchase_item"] = 1
	return filters


def _selection_filters(values, dimension=None):
	"""Item filters from the current dialog selections.

	Colors filter each other after Trim. A dimension does not filter on itself.
	"""
	filters = {}
	if dimension is None:
		fields = ("brand", "vehicle_model", "vehicle_trim", "exterior_color", "interior_color")
	else:
		fields = list(UPSTREAM.get(dimension, []))
		# Peer color: after Trim, Exterior and Interior narrow each other
		if dimension == "exterior_color":
			fields.append("interior_color")
		elif dimension == "interior_color":
			fields.append("exterior_color")
	for field in fields:
		value = (values.get(field) or "").strip()
		if value:
			filters[field] = value
	return filters


def _get_matching_items(source_doctype, values, extra_filters=None):
	filters = item_base_filters(source_doctype)
	filters.update(_selection_filters(values))
	if extra_filters:
		filters.update(extra_filters)
	# Only items that have a Brand (vehicle catalog)
	if "brand" not in filters:
		filters["brand"] = ["is", "set"]
	return frappe.get_list(
		"Item",
		filters=filters,
		fields=[
			"name",
			"item_name",
			"brand",
			"vehicle_model",
			"vehicle_trim",
			"exterior_color",
			"interior_color",
			"disabled",
			"is_sales_item",
			"is_purchase_item",
		],
		limit_page_length=2000,
		order_by="item_name, name",
	)


def _distinct_values(items, item_field):
	seen = []
	have = set()
	for item in items:
		value = item.get(item_field)
		if value and value not in have:
			have.add(value)
			seen.append(value)
	return seen


def _titles_for(dimension, names):
	if not names:
		return {}
	meta = DIMENSIONS[dimension]
	doctype = meta["doctype"]
	title_field = meta["title_field"]
	if title_field == "name":
		return {n: n for n in names}
	rows = frappe.get_list(
		doctype,
		filters={"name": ["in", names]},
		fields=["name", title_field],
		limit_page_length=len(names) + 10,
	)
	return {r.name: r.get(title_field) or r.name for r in rows}


def _other_options(item_code):
	# Child table has no independent read permission; parent Item read was already checked
	# via get_list / has_permission("Item").
	rows = frappe.get_all(
		"Item Vehicle Option",
		filters={"parent": item_code, "parenttype": "Item"},
		fields=["other_option", "remarks", "idx"],
		order_by="idx",
	)
	return [
		{"other_option": r.other_option, "remarks": r.remarks or ""}
		for r in rows
		if r.other_option
	]


def _stock_on_hand(item_code, company=None):
	"""Sum of Bin.actual_qty. Permission-checked via get_list on Bin.

	Returns None if the user cannot read Bin (stock is informational only).
	"""
	if not frappe.has_permission("Bin", "read"):
		return None
	filters = {"item_code": item_code}
	if company:
		warehouses = frappe.get_list(
			"Warehouse",
			filters={"company": company},
			pluck="name",
			limit_page_length=2000,
		)
		if not warehouses:
			return 0.0
		filters["warehouse"] = ["in", warehouses]
	rows = frappe.get_list(
		"Bin",
		filters=filters,
		fields=["actual_qty"],
		limit_page_length=5000,
	)
	return flt(sum(flt(r.actual_qty) for r in rows))


def _item_payload(item, source_doctype, company=None):
	data = {
		"item_code": item.name,
		"item_name": item.item_name,
		"brand": item.brand,
		"vehicle_model": item.vehicle_model,
		"vehicle_trim": item.vehicle_trim,
		"exterior_color": item.exterior_color,
		"interior_color": item.interior_color,
		"other_options": _other_options(item.name),
	}
	# Stock is shown on Quotation as information; also returned for purchase docs
	# but never used as a filter.
	if _is_sales(source_doctype) or source_doctype in PURCHASE_DOCTYPES:
		if _is_sales(source_doctype):
			data["stock_qty"] = _stock_on_hand(item.name, company=company)
	return data


@frappe.whitelist()
def get_picker_options(
	source_doctype,
	brand=None,
	vehicle_model=None,
	vehicle_trim=None,
	exterior_color=None,
	interior_color=None,
	company=None,
):
	"""Return cascading options and matching Items for the Select Vehicle dialog.

	Only values that exist on real, enabled Items (sales or purchase, per source)
	are returned. Exterior and Interior filter each other after Trim is chosen.
	"""
	_assert_picker_access(source_doctype)
	values = {
		"brand": brand,
		"vehicle_model": vehicle_model,
		"vehicle_trim": vehicle_trim,
		"exterior_color": exterior_color,
		"interior_color": interior_color,
	}

	def options_for(dimension, values_for_dim):
		if dimension == "vehicle_model" and not values_for_dim.get("brand"):
			return []
		if dimension == "vehicle_trim" and not values_for_dim.get("vehicle_model"):
			return []
		if dimension in ("exterior_color", "interior_color") and not values_for_dim.get(
			"vehicle_trim"
		):
			return []
		filters = item_base_filters(source_doctype)
		filters.update(_selection_filters(values_for_dim, dimension=dimension))
		if dimension == "brand":
			filters["brand"] = ["is", "set"]
		items = frappe.get_list(
			"Item",
			filters=filters,
			fields=[DIMENSIONS[dimension]["item_field"]],
			limit_page_length=2000,
		)
		names = _distinct_values(items, DIMENSIONS[dimension]["item_field"])
		titles = _titles_for(dimension, names)
		return [{"name": n, "title": titles.get(n) or n} for n in names]

	brands = options_for("brand", {})
	models = options_for("vehicle_model", values)
	trims = options_for("vehicle_trim", values)
	exterior_colors = options_for("exterior_color", values)
	interior_colors = options_for("interior_color", values)

	items = []
	# Matching items once Brand is chosen (narrows as more fields are set)
	if values.get("brand"):
		raw = _get_matching_items(source_doctype, values)
		items = [_item_payload(i, source_doctype, company=company) for i in raw]

	return {
		"brands": brands,
		"models": models,
		"trims": trims,
		"exterior_colors": exterior_colors,
		"interior_colors": interior_colors,
		"items": items,
	}


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def picker_link_query(doctype, txt, searchfield, start, page_len, filters):
	"""Link search for picker fields: only values present on eligible Items."""
	filters = _as_dict(filters)
	source_doctype = filters.get("source_doctype")
	dimension = filters.get("dimension")
	_assert_picker_access(source_doctype)
	if dimension not in DIMENSIONS:
		frappe.throw(_("Invalid picker field."))
	if DIMENSIONS[dimension]["doctype"] != doctype:
		frappe.throw(_("Picker field does not match the Link DocType."))

	values = {
		"brand": filters.get("brand"),
		"vehicle_model": filters.get("vehicle_model"),
		"vehicle_trim": filters.get("vehicle_trim"),
		"exterior_color": filters.get("exterior_color"),
		"interior_color": filters.get("interior_color"),
	}

	item_filters = item_base_filters(source_doctype)
	item_filters.update(_selection_filters(values, dimension=dimension))
	if dimension == "brand":
		item_filters["brand"] = ["is", "set"]
	elif dimension == "vehicle_model" and not values.get("brand"):
		return []
	elif dimension == "vehicle_trim" and not values.get("vehicle_model"):
		return []
	elif dimension in ("exterior_color", "interior_color") and not values.get("vehicle_trim"):
		return []
	elif dimension != "brand" and not item_filters.get("brand"):
		item_filters["brand"] = ["is", "set"]

	items = frappe.get_list(
		"Item",
		filters=item_filters,
		fields=[DIMENSIONS[dimension]["item_field"]],
		limit_page_length=2000,
	)
	names = _distinct_values(items, DIMENSIONS[dimension]["item_field"])
	titles = _titles_for(dimension, names)

	txt = (txt or "").strip().lower()
	start = cint(start)
	page_len = cint(page_len) or 20
	rows = []
	for name in names:
		title = titles.get(name) or name
		if txt and txt not in name.lower() and txt not in (title or "").lower():
			continue
		rows.append((name, title))
	return rows[start : start + page_len]
