# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, cstr, getdate, nowdate, strip_html

# Standard Item.item_name is a Data field limited to 140 characters.
ITEM_NAME_MAX_LENGTH = 140
MODEL_YEAR_MIN = 1990


def before_validate(doc, method=None):
	"""Item before_validate hook.

	Runs before the standard Item.validate so that the generated Item Name and Description are in
	place when ERPNext applies its own defaults (it copies item_name into an empty description).
	"""
	validate_vehicle_links(doc)
	if is_vehicle_item(doc):
		validate_model_year(doc, required=True)
		set_vehicle_item_name(doc)
	else:
		# Spare parts and other non-vehicle items: item_name stays manual. Model Year is optional.
		validate_model_year(doc, required=False)


def is_vehicle_item(doc):
	"""A vehicle item is any Item with Brand or Model set (Trim implies Model and Brand)."""
	return bool(doc.get("brand") or doc.get("vehicle_model"))


def validate_model_year(doc, required=False):
	year = cint(doc.get("model_year"))
	if not year:
		if required:
			frappe.throw(
				_("Model Year is mandatory for vehicle items (when Brand or Model is set)."),
				title=_("Missing Model Year"),
			)
		return
	max_year = getdate(nowdate()).year + 1
	if not (MODEL_YEAR_MIN <= year <= max_year):
		frappe.throw(
			_("Model Year must be a 4-digit year between {0} and {1}.").format(MODEL_YEAR_MIN, max_year),
			title=_("Invalid Model Year"),
		)


def _title(doctype, name, title_field):
	"""Display title of a vehicle master (falls back to the record name)."""
	name = cstr(name).strip()
	if not name:
		return ""
	return cstr(frappe.db.get_value(doctype, name, title_field) or name).strip()


def build_item_name(
	brand=None,
	vehicle_model=None,
	vehicle_trim=None,
	exterior_color=None,
	interior_color=None,
	other_options=None,
	model_year=None,
):
	"""Build the vehicle Item Name.

	{brand} Model {model_name} Exterior Color {exterior} Interior Color {interior} {trim_name} {options} {year}

	Model and Trim use their title values (model_name / trim_name), not the Link names
	(e.g. CHANGAN-CS95). A blank part is skipped together with its literal label. Other Options
	are joined with a space (option name only, no remarks). Model Year is last.
	"""
	parts = []
	brand = cstr(brand).strip()
	if brand:
		parts.append(brand)

	model_title = _title("Vehicle Model", vehicle_model, "model_name")
	if model_title:
		parts.append("Model {0}".format(model_title))

	exterior = cstr(exterior_color).strip()
	if exterior:
		parts.append("Exterior Color {0}".format(exterior))

	interior = cstr(interior_color).strip()
	if interior:
		parts.append("Interior Color {0}".format(interior))

	trim_title = _title("Vehicle Trim", vehicle_trim, "trim_name")
	if trim_title:
		parts.append(trim_title)

	for option in other_options or []:
		option = cstr(option).strip()
		if option:
			parts.append(option)

	year = cint(model_year)
	if year:
		parts.append(str(year))

	return " ".join(" ".join(parts).split())


def build_item_name_from_doc(doc):
	return build_item_name(
		brand=doc.get("brand"),
		vehicle_model=doc.get("vehicle_model"),
		vehicle_trim=doc.get("vehicle_trim"),
		exterior_color=doc.get("exterior_color"),
		interior_color=doc.get("interior_color"),
		other_options=[row.other_option for row in (doc.get("other_options") or [])],
		model_year=doc.get("model_year"),
	)


def set_vehicle_item_name(doc):
	"""Overwrite item_name from the vehicle details; fill Description when it is empty.

	Description is also kept in step when it still equals the previously generated name (i.e. it
	was never edited by hand). A description written by hand is never overwritten.
	"""
	new_name = build_item_name_from_doc(doc)
	if len(new_name) > ITEM_NAME_MAX_LENGTH:
		frappe.throw(
			_(
				"The generated Item Name is {0} characters long; the limit is {1}. "
				"Shorten the Other Options or use shorter vehicle master names. "
				"Generated name: {2}"
			).format(len(new_name), ITEM_NAME_MAX_LENGTH, new_name),
			title=_("Item Name Too Long"),
		)

	if doc.is_new():
		previous_name = cstr(doc.get("item_name")).strip()
	else:
		previous_name = cstr(frappe.db.get_value("Item", doc.name, "item_name")).strip()

	description_text = strip_html(cstr(doc.get("description"))).strip()
	if not description_text or description_text == previous_name:
		doc.description = new_name

	doc.item_name = new_name


@frappe.whitelist()
def get_item_name_preview(values):
	"""Live preview for the Item form. Uses the same builder as the server hook."""
	if not frappe.has_permission("Item", "read"):
		frappe.throw(_("You do not have permission to read Item."), frappe.PermissionError)
	values = frappe.parse_json(values) if isinstance(values, str) else (values or {})
	name = build_item_name(
		brand=values.get("brand"),
		vehicle_model=values.get("vehicle_model"),
		vehicle_trim=values.get("vehicle_trim"),
		exterior_color=values.get("exterior_color"),
		interior_color=values.get("interior_color"),
		other_options=values.get("other_options") or [],
		model_year=values.get("model_year"),
	)
	return {"item_name": name, "length": len(name), "max_length": ITEM_NAME_MAX_LENGTH}


def validate_vehicle_links(doc, method=None):
	"""Keep Item Brand, Model, and Trim consistent (top-down hierarchy)."""
	if doc.get("vehicle_model"):
		model_brand = frappe.db.get_value("Vehicle Model", doc.vehicle_model, "brand")
		if not model_brand:
			frappe.throw(_("Vehicle Model {0} was not found.").format(doc.vehicle_model))
		if doc.get("brand") and doc.brand != model_brand:
			frappe.throw(
				_("Model {0} belongs to Brand {1}, not {2}.").format(
					doc.vehicle_model, model_brand, doc.brand
				)
			)
		if not doc.get("brand"):
			doc.brand = model_brand

	if doc.get("vehicle_trim"):
		trim_model = frappe.db.get_value("Vehicle Trim", doc.vehicle_trim, "model")
		if not trim_model:
			frappe.throw(_("Vehicle Trim {0} was not found.").format(doc.vehicle_trim))
		if doc.get("vehicle_model") and doc.vehicle_model != trim_model:
			frappe.throw(
				_("Trim {0} belongs to Model {1}, not {2}.").format(
					doc.vehicle_trim, trim_model, doc.vehicle_model
				)
			)
		if not doc.get("vehicle_model"):
			doc.vehicle_model = trim_model
			model_brand = frappe.db.get_value("Vehicle Model", trim_model, "brand")
			if model_brand and not doc.get("brand"):
				doc.brand = model_brand
