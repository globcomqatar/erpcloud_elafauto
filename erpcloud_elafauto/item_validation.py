# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, cstr, strip_html

# Standard Item.item_name is a Data field limited to 140 characters.
ITEM_NAME_MAX_LENGTH = 140

# Model Year is a Select field, newest first, with a leading blank option.
MODEL_YEAR_FIRST = 2000
MODEL_YEAR_LAST = 2035
MODEL_YEARS = [str(year) for year in range(MODEL_YEAR_LAST, MODEL_YEAR_FIRST - 1, -1)]
MODEL_YEAR_OPTIONS = "\n".join([""] + MODEL_YEARS)

# Desk form saves arrive through this command; API, Data Import and scripts do not.
DESK_SAVE_COMMANDS = ("frappe.desk.form.save.savedocs",)


def before_validate(doc, method=None):
	"""Item before_validate hook.

	Runs before the standard Item.validate so that a generated Item Name and Description are in
	place when ERPNext applies its own defaults (it copies item_name into an empty description).
	Only vehicle Items (Brand or Model set) are touched; spare parts are left alone.
	"""
	validate_vehicle_links(doc)
	validate_model_year(doc)
	if not is_vehicle_item(doc):
		return
	if doc.is_new():
		apply_new_vehicle_item_defaults(doc)
	set_vehicle_item_name(doc)


def before_naming(doc, method=None):
	"""Item before_naming hook: suggest Item Code from Model Code and Color Code.

	Frappe names an Item right after before_naming and before before_validate, so the code has to
	be set here. Only for NEW vehicle Items whose Item Code is blank, so a code the caller supplied
	is never touched, and only while Item Naming By is "Item Code" (with "Naming Series" the
	series owns the code). Saved Items are never renamed. Opt out with
	`doc.flags.skip_vehicle_item_code = True` (`skip_vehicle_item_defaults` also opts out).
	"""
	if doc.flags.get("skip_vehicle_item_code") or doc.flags.get("skip_vehicle_item_defaults"):
		return
	if cstr(doc.get("item_code")).strip():
		return
	if not (is_vehicle_item(doc) or doc.get("vehicle_trim")):
		return
	if frappe.db.get_default("item_naming_by") == "Naming Series":
		return
	code = build_item_code(doc.get("vehicle_trim"), doc.get("exterior_color"))["item_code"]
	if not code:
		return
	if frappe.db.exists("Item", code):
		frappe.throw(
			_("Item Code {0} (Model Code and Exterior Color Code) already exists. Type a different Item Code.").format(
				frappe.bold(code)
			),
			title=_("Duplicate Item Code"),
		)
	doc.item_code = code


def is_vehicle_item(doc):
	"""A vehicle item is any Item with Brand or Model set (Trim implies Model and Brand)."""
	return bool(doc.get("brand") or doc.get("vehicle_model"))


def validate_model_year(doc):
	"""Model Year is optional. A value, if set, must be one of the Select options."""
	year = cstr(doc.get("model_year")).strip()
	if year and year not in MODEL_YEARS:
		frappe.throw(
			_("Model Year {0} is not valid. Choose a year from {1} to {2}.").format(
				year, MODEL_YEAR_FIRST, MODEL_YEAR_LAST
			),
			title=_("Invalid Model Year"),
		)


def apply_new_vehicle_item_defaults(doc):
	"""Default Maintain Stock and Has Serial No for a NEW vehicle Item that is not saved from Desk.

	On the Item form the client script sets both once, when a Brand or Model is first chosen, and the
	user may then change them; the server must not undo that, so Desk form saves are skipped.
	Frappe cannot tell an omitted checkbox from an explicit 0, so for every other insert (API, Data
	Import, scripts) the rule is: Maintain Stock is on and Has Serial No is off -> Has Serial No = 1.
	Items with Maintain Stock off are never touched. A script that really wants a non-serial vehicle
	item sets `doc.flags.skip_vehicle_item_defaults = True` (or edits the item after the first save).
	"""
	if doc.flags.get("skip_vehicle_item_defaults"):
		return
	if frappe.form_dict.get("cmd") in DESK_SAVE_COMMANDS:
		return
	if cint(doc.get("is_stock_item")) and not cint(doc.get("has_serial_no")):
		doc.has_serial_no = 1


def validate_color_code(doc, method=None):
	"""Color Code on Exterior / Interior Color: optional, trimmed, unique among the same master."""
	code = cstr(doc.get("color_code")).strip()
	doc.color_code = code or None
	if not code:
		return
	clash = frappe.db.sql(
		f"select name from `tab{doc.doctype}` where lower(color_code) = %s and name != %s limit 1",
		(code.lower(), doc.name or ""),
	)
	if clash:
		frappe.throw(
			_("Color Code {0} is already used by {1} {2}.").format(
				frappe.bold(code), _(doc.doctype), clash[0][0]
			),
			title=_("Duplicate Color Code"),
		)


SEPARATOR = "-"


def build_item_code(vehicle_trim=None, exterior_color=None):
	"""Item Code = {Model Code}-{Color Code}.

	Model Code comes from the Vehicle Trim, Color Code from the Exterior Color. The Interior Color
	and the Model Year are not part of the code. item_code is None until both codes are known.
	"""
	model_code = ""
	color_code = ""
	if cstr(vehicle_trim).strip():
		model_code = cstr(frappe.db.get_value("Vehicle Trim", vehicle_trim, "model_code")).strip()
	if cstr(exterior_color).strip():
		color_code = cstr(frappe.db.get_value("Exterior Color", exterior_color, "color_code")).strip()
	item_code = SEPARATOR.join([model_code, color_code]) if model_code and color_code else None
	return {"item_code": item_code, "model_code": model_code, "color_code": color_code}


@frappe.whitelist()
def get_item_code_preview(vehicle_trim=None, exterior_color=None):
	"""Live Item Code suggestion for the Item form. Same builder as the server hook."""
	if not frappe.has_permission("Item", "read"):
		frappe.throw(_("You do not have permission to read Item."), frappe.PermissionError)
	out = build_item_code(vehicle_trim, exterior_color)
	out["exists"] = bool(out["item_code"] and frappe.db.exists("Item", out["item_code"]))
	out["naming_by"] = frappe.db.get_default("item_naming_by") or "Item Code"
	return out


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
	"""Generate item_name for a vehicle Item only when there is no name yet.

	A name that exists is never overwritten, on insert or on any later save. "No name yet" means:
	- item_name is blank, or
	- the document is NEW and item_name equals item_code (ERPNext's own placeholder: the Item form
	  copies item_code into an empty item_name).
	The 140-character guard applies to a generated name only. Description is filled with the Item
	Name when it is empty; a description that exists is never changed.
	"""
	current_name = cstr(doc.get("item_name")).strip()
	item_code = cstr(doc.get("item_code")).strip()
	needs_name = not current_name or (doc.is_new() and item_code and current_name == item_code)

	if needs_name:
		new_name = build_item_name_from_doc(doc)
		if len(new_name) > ITEM_NAME_MAX_LENGTH:
			frappe.throw(
				_(
					"The generated Item Name is {0} characters long; the limit is {1}. "
					"Shorten the Other Options or use shorter vehicle master names, "
					"or type the Item Name yourself. Generated name: {2}"
				).format(len(new_name), ITEM_NAME_MAX_LENGTH, new_name),
				title=_("Item Name Too Long"),
			)
		if new_name:
			doc.item_name = new_name

	if not strip_html(cstr(doc.get("description"))).strip() and cstr(doc.get("item_name")).strip():
		doc.description = doc.item_name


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
