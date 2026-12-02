# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import re
from pathlib import Path

import frappe
from frappe.utils import flt
from frappe.tests.utils import FrappeTestCase

from erpcloud_elafauto.vehicle_picker import get_picker_options, picker_link_query


def _ensure_brand(name):
	if not frappe.db.exists("Brand", name):
		frappe.get_doc({"doctype": "Brand", "brand": name}).insert()
	return name


def _ensure_item_group():
	if not frappe.db.exists("Item Group", "All Item Groups"):
		frappe.get_doc(
			{"doctype": "Item Group", "item_group_name": "All Item Groups", "is_group": 1}
		).insert()
	if not frappe.db.exists("Item Group", "Products"):
		frappe.get_doc(
			{
				"doctype": "Item Group",
				"item_group_name": "Products",
				"parent_item_group": "All Item Groups",
				"is_group": 0,
			}
		).insert()
	return "Products"


def _ensure_uom():
	if not frappe.db.exists("UOM", "Nos"):
		frappe.get_doc({"doctype": "UOM", "uom_name": "Nos"}).insert()
	return "Nos"


def _make_model(brand, model_name):
	existing = frappe.db.get_value(
		"Vehicle Model", {"brand": brand, "model_name": model_name}, "name"
	)
	if existing:
		return existing
	return frappe.get_doc(
		{"doctype": "Vehicle Model", "brand": brand, "model_name": model_name}
	).insert().name


def _make_trim(model, trim_name):
	existing = frappe.db.get_value(
		"Vehicle Trim", {"model": model, "trim_name": trim_name}, "name"
	)
	if existing:
		return existing
	return frappe.get_doc(
		{"doctype": "Vehicle Trim", "model": model, "trim_name": trim_name}
	).insert().name


def _make_color(doctype, color_name):
	if not frappe.db.exists(doctype, color_name):
		field = "color_name"
		frappe.get_doc({"doctype": doctype, field: color_name}).insert()
	return color_name


def _make_item(item_code, **kwargs):
	if frappe.db.exists("Item", item_code):
		return frappe.get_doc("Item", item_code)
	vals = {
		"doctype": "Item",
		"item_code": item_code,
		"item_name": kwargs.pop("item_name", item_code),
		"item_group": kwargs.pop("item_group", None) or _ensure_item_group(),
		"stock_uom": kwargs.pop("stock_uom", None) or _ensure_uom(),
		"is_stock_item": kwargs.pop("is_stock_item", 1),
		"has_serial_no": kwargs.pop("has_serial_no", 0),
		"is_sales_item": kwargs.pop("is_sales_item", 1),
		"is_purchase_item": kwargs.pop("is_purchase_item", 1),
		"disabled": kwargs.pop("disabled", 0),
	}
	vals.update(kwargs)
	doc = frappe.get_doc(vals)
	# These fixtures set has_serial_no explicitly; keep the server-side new-vehicle default out of it
	doc.flags.skip_vehicle_item_defaults = True
	return doc.insert()



def _ensure_warehouse_types():
	for name in ("Transit", "Work In Progress"):
		if not frappe.db.exists("Warehouse Type", name):
			doc = frappe.new_doc("Warehouse Type")
			doc.name = name
			doc.insert()


def _ensure_company():
	_ensure_warehouse_types()
	name = "EA Test Company"
	if not frappe.db.exists("Company", name):
		frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": name,
				"abbr": "EATC",
				"default_currency": "QAR",
				"country": "Qatar",
			}
		).insert()
	return name


def _ensure_customer_and_supplier():
	if not frappe.db.exists("Customer Group", "All Customer Groups"):
		frappe.get_doc(
			{"doctype": "Customer Group", "customer_group_name": "All Customer Groups", "is_group": 1}
		).insert()
	if not frappe.db.exists("Customer Group", "Commercial"):
		frappe.get_doc(
			{
				"doctype": "Customer Group",
				"customer_group_name": "Commercial",
				"parent_customer_group": "All Customer Groups",
				"is_group": 0,
			}
		).insert()
	if not frappe.db.exists("Territory", "All Territories"):
		frappe.get_doc({"doctype": "Territory", "territory_name": "All Territories", "is_group": 1}).insert()
	if not frappe.db.exists("Territory", "Qatar"):
		frappe.get_doc(
			{
				"doctype": "Territory",
				"territory_name": "Qatar",
				"parent_territory": "All Territories",
				"is_group": 0,
			}
		).insert()
	if not frappe.db.exists("Supplier Group", "All Supplier Groups"):
		frappe.get_doc(
			{"doctype": "Supplier Group", "supplier_group_name": "All Supplier Groups", "is_group": 1}
		).insert()
	if not frappe.db.exists("Supplier Group", "Services"):
		frappe.get_doc(
			{
				"doctype": "Supplier Group",
				"supplier_group_name": "Services",
				"parent_supplier_group": "All Supplier Groups",
				"is_group": 0,
			}
		).insert()
	customer = "EA Picker Test Customer"
	if not frappe.db.exists("Customer", customer):
		frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": customer,
				"customer_group": "Commercial",
				"territory": "Qatar",
			}
		).insert()
	supplier = "EA Picker Test Supplier"
	if not frappe.db.exists("Supplier", supplier):
		frappe.get_doc(
			{
				"doctype": "Supplier",
				"supplier_name": supplier,
				"supplier_group": "Services",
			}
		).insert()
	return customer, supplier


def _ensure_price_list(name, selling=0, buying=0):
	if not frappe.db.exists("Price List", name):
		frappe.get_doc(
			{
				"doctype": "Price List",
				"price_list_name": name,
				"currency": "QAR",
				"selling": selling,
				"buying": buying,
				"enabled": 1,
			}
		).insert()
	return name


def _ensure_item_price(item_code, price_list, rate, uom, selling=0, buying=0):
	existing = frappe.db.exists(
		"Item Price", {"item_code": item_code, "price_list": price_list, "uom": uom}
	)
	if existing:
		doc = frappe.get_doc("Item Price", existing)
		if flt(doc.price_list_rate) != flt(rate):
			doc.price_list_rate = rate
			doc.save()
		return doc.name
	return (
		frappe.get_doc(
			{
				"doctype": "Item Price",
				"item_code": item_code,
				"price_list": price_list,
				"price_list_rate": rate,
				"currency": "QAR",
				"uom": uom,
				"selling": selling,
				"buying": buying,
			}
		)
		.insert()
		.name
	)

class TestVehiclePicker(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.item_group = _ensure_item_group()
		self.uom = _ensure_uom()
		self.brand_a = _ensure_brand("EA-Picker Brand A")
		self.brand_b = _ensure_brand("EA-Picker Brand B")
		_make_color("Exterior Color", "EA-Picker Red")
		_make_color("Exterior Color", "EA-Picker White")
		_make_color("Interior Color", "EA-Picker Black")
		_make_color("Interior Color", "EA-Picker Beige")
		if not frappe.db.exists("Other Option", "EA-Picker Sunroof"):
			frappe.get_doc({"doctype": "Other Option", "option_name": "EA-Picker Sunroof"}).insert()

		self.model_a1 = _make_model(self.brand_a, "Picker Model A1")
		self.model_a2 = _make_model(self.brand_a, "Picker Model A2")
		self.model_b1 = _make_model(self.brand_b, "Picker Model B1")
		self.trim_a1_fo = _make_trim(self.model_a1, "Full Option")
		self.trim_a1_std = _make_trim(self.model_a1, "Standard")
		self.trim_a2_fo = _make_trim(self.model_a2, "Full Option")
		self.trim_b1_lx = _make_trim(self.model_b1, "LX")

		# Sales + purchase, unique combo
		self.item_a1_fo_red_black = _make_item(
			"EA-PICK-A1-FO-RED-BLK",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_fo,
			exterior_color="EA-Picker Red",
			interior_color="EA-Picker Black",
			other_options=[{"other_option": "EA-Picker Sunroof"}],
		)
		# Same brand/model/trim, different colors
		self.item_a1_fo_white_beige = _make_item(
			"EA-PICK-A1-FO-WHT-BGE",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_fo,
			exterior_color="EA-Picker White",
			interior_color="EA-Picker Beige",
		)
		# Same colors as first but Standard trim
		self.item_a1_std_red_black = _make_item(
			"EA-PICK-A1-STD-RED-BLK",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_std,
			exterior_color="EA-Picker Red",
			interior_color="EA-Picker Black",
		)
		# Second model under brand A
		self.item_a2 = _make_item(
			"EA-PICK-A2-FO-RED-BLK",
			brand=self.brand_a,
			vehicle_model=self.model_a2,
			vehicle_trim=self.trim_a2_fo,
			exterior_color="EA-Picker Red",
			interior_color="EA-Picker Black",
		)
		# Brand B
		self.item_b1 = _make_item(
			"EA-PICK-B1-LX-WHT-BLK",
			brand=self.brand_b,
			vehicle_model=self.model_b1,
			vehicle_trim=self.trim_b1_lx,
			exterior_color="EA-Picker White",
			interior_color="EA-Picker Black",
		)
		# Two items with the same full vehicle combo (list-to-pick case)
		self.item_a1_fo_red_black_b = _make_item(
			"EA-PICK-A1-FO-RED-BLK-B",
			item_name="Picker A1 FO Red Black Base",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_fo,
			exterior_color="EA-Picker Red",
			interior_color="EA-Picker Black",
		)
		# Filter cases
		self.item_sales_only = _make_item(
			"EA-PICK-SALES-ONLY",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_fo,
			exterior_color="EA-Picker Red",
			interior_color="EA-Picker Beige",
			is_sales_item=1,
			is_purchase_item=0,
		)
		self.item_purchase_only = _make_item(
			"EA-PICK-PURCHASE-ONLY",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_fo,
			exterior_color="EA-Picker White",
			interior_color="EA-Picker Black",
			is_sales_item=0,
			is_purchase_item=1,
		)
		self.item_disabled = _make_item(
			"EA-PICK-DISABLED",
			brand=self.brand_b,
			vehicle_model=self.model_b1,
			vehicle_trim=self.trim_b1_lx,
			exterior_color="EA-Picker Red",
			interior_color="EA-Picker Beige",
			disabled=1,
		)

	def _codes(self, result):
		return [i["item_code"] for i in result["items"]]

	def _names(self, options):
		return [o["name"] for o in options]

	def test_cascading_filters_by_brand_model_trim(self):
		empty = get_picker_options(source_doctype="Quotation")
		self.assertIn(self.brand_a, self._names(empty["brands"]))
		self.assertIn(self.brand_b, self._names(empty["brands"]))
		self.assertEqual(empty["models"], [])
		self.assertEqual(empty["items"], [])

		by_brand = get_picker_options(source_doctype="Quotation", brand=self.brand_a)
		self.assertIn(self.model_a1, self._names(by_brand["models"]))
		self.assertIn(self.model_a2, self._names(by_brand["models"]))
		self.assertNotIn(self.model_b1, self._names(by_brand["models"]))
		self.assertEqual(by_brand["trims"], [])
		codes = self._codes(by_brand)
		self.assertIn(self.item_a1_fo_red_black.name, codes)
		self.assertNotIn(self.item_b1.name, codes)

		by_model = get_picker_options(
			source_doctype="Quotation", brand=self.brand_a, vehicle_model=self.model_a1
		)
		self.assertIn(self.trim_a1_fo, self._names(by_model["trims"]))
		self.assertIn(self.trim_a1_std, self._names(by_model["trims"]))
		self.assertNotIn(self.trim_a2_fo, self._names(by_model["trims"]))
		self.assertEqual(by_model["exterior_colors"], [])

		by_trim = get_picker_options(
			source_doctype="Quotation",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_fo,
		)
		self.assertIn("EA-Picker Red", self._names(by_trim["exterior_colors"]))
		self.assertIn("EA-Picker White", self._names(by_trim["exterior_colors"]))
		# Standard-trim-only colors should not leak
		codes = self._codes(by_trim)
		self.assertIn(self.item_a1_fo_red_black.name, codes)
		self.assertIn(self.item_a1_fo_white_beige.name, codes)
		self.assertNotIn(self.item_a1_std_red_black.name, codes)

	def test_exterior_and_interior_filter_each_other(self):
		ext_red = get_picker_options(
			source_doctype="Quotation",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_fo,
			exterior_color="EA-Picker Red",
		)
		# Red is paired with Black (two items) and Beige (sales-only item)
		self.assertIn("EA-Picker Black", self._names(ext_red["interior_colors"]))
		self.assertIn("EA-Picker Beige", self._names(ext_red["interior_colors"]))
		# Exterior options for this trim still include White so the user can change color
		self.assertIn("EA-Picker Red", self._names(ext_red["exterior_colors"]))
		self.assertIn("EA-Picker White", self._names(ext_red["exterior_colors"]))
		codes = self._codes(ext_red)
		self.assertNotIn(self.item_a1_fo_white_beige.name, codes)
		self.assertIn(self.item_a1_fo_red_black.name, codes)

		int_beige = get_picker_options(
			source_doctype="Quotation",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_fo,
			interior_color="EA-Picker Beige",
		)
		# Beige is on White+Beige and sales-only Red+Beige
		self.assertIn("EA-Picker White", self._names(int_beige["exterior_colors"]))
		self.assertIn("EA-Picker Red", self._names(int_beige["exterior_colors"]))

		# Both colors: unique sales item with sunroof plus the second same-combo item
		# Red+Black has TWO items (A and B)
		both = get_picker_options(
			source_doctype="Quotation",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_fo,
			exterior_color="EA-Picker Red",
			interior_color="EA-Picker Black",
		)
		codes = self._codes(both)
		self.assertIn(self.item_a1_fo_red_black.name, codes)
		self.assertIn(self.item_a1_fo_red_black_b.name, codes)
		self.assertNotIn(self.item_a1_fo_white_beige.name, codes)
		self.assertEqual(len(codes), 2)

	def test_sales_purchase_and_disabled_filtering(self):
		qtn = get_picker_options(
			source_doctype="Quotation",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_fo,
		)
		qtn_codes = self._codes(qtn)
		self.assertIn(self.item_sales_only.name, qtn_codes)
		self.assertNotIn(self.item_purchase_only.name, qtn_codes)
		self.assertNotIn(self.item_disabled.name, qtn_codes)

		po = get_picker_options(
			source_doctype="Purchase Order",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_fo,
		)
		po_codes = self._codes(po)
		self.assertIn(self.item_purchase_only.name, po_codes)
		self.assertNotIn(self.item_sales_only.name, po_codes)
		self.assertNotIn(self.item_disabled.name, po_codes)

		# Disabled brand-B color combo must not appear at all
		po_b = get_picker_options(source_doctype="Purchase Order", brand=self.brand_b)
		self.assertNotIn(self.item_disabled.name, self._codes(po_b))
		# Disabled item is the only Red/Beige on brand B, so that color pair should be absent
		trims = get_picker_options(
			source_doctype="Quotation",
			brand=self.brand_b,
			vehicle_model=self.model_b1,
			vehicle_trim=self.trim_b1_lx,
		)
		self.assertNotIn("EA-Picker Red", self._names(trims["exterior_colors"]))
		self.assertIn("EA-Picker White", self._names(trims["exterior_colors"]))

	def test_resolves_exact_item_and_other_options(self):
		result = get_picker_options(
			source_doctype="Quotation",
			brand=self.brand_a,
			vehicle_model=self.model_a2,
			vehicle_trim=self.trim_a2_fo,
			exterior_color="EA-Picker Red",
			interior_color="EA-Picker Black",
		)
		self.assertEqual(self._codes(result), [self.item_a2.name])
		self.assertEqual(result["items"][0]["item_name"], self.item_a2.item_name)

		with_opts = get_picker_options(
			source_doctype="Quotation",
			brand=self.brand_a,
			vehicle_model=self.model_a1,
			vehicle_trim=self.trim_a1_fo,
			exterior_color="EA-Picker Red",
			interior_color="EA-Picker Black",
		)
		by_code = {i["item_code"]: i for i in with_opts["items"]}
		opts = [o["other_option"] for o in by_code[self.item_a1_fo_red_black.name]["other_options"]]
		self.assertEqual(opts, ["EA-Picker Sunroof"])
		self.assertEqual(by_code[self.item_a1_fo_red_black_b.name]["other_options"], [])
		# Stock key is present on Quotation (informational; may be 0)
		self.assertIn("stock_qty", with_opts["items"][0])

		po = get_picker_options(
			source_doctype="Purchase Order",
			brand=self.brand_a,
			vehicle_model=self.model_a2,
			vehicle_trim=self.trim_a2_fo,
			exterior_color="EA-Picker Red",
			interior_color="EA-Picker Black",
		)
		self.assertEqual(self._codes(po), [self.item_a2.name])
		self.assertNotIn("stock_qty", po["items"][0])

	def test_link_query_respects_cascade(self):
		models = picker_link_query(
			"Vehicle Model",
			"",
			"name",
			0,
			50,
			{"source_doctype": "Quotation", "dimension": "vehicle_model", "brand": self.brand_a},
		)
		model_names = [r[0] for r in models]
		self.assertIn(self.model_a1, model_names)
		self.assertNotIn(self.model_b1, model_names)

		no_brand = picker_link_query(
			"Vehicle Model",
			"",
			"name",
			0,
			50,
			{"source_doctype": "Quotation", "dimension": "vehicle_model", "brand": ""},
		)
		self.assertEqual(list(no_brand), [])

		colors = picker_link_query(
			"Exterior Color",
			"",
			"name",
			0,
			50,
			{
				"source_doctype": "Quotation",
				"dimension": "exterior_color",
				"brand": self.brand_a,
				"vehicle_model": self.model_a1,
				"vehicle_trim": self.trim_a1_fo,
				"interior_color": "EA-Picker Beige",
			},
		)
		color_names = [r[0] for r in colors]
		self.assertIn("EA-Picker White", color_names)
		self.assertIn("EA-Picker Red", color_names)  # sales-only Red+Beige

	def test_permission_denied_without_item_access(self):
		email = "ea_picker_noperm@example.com"
		if not frappe.db.exists("User", email):
			user = frappe.get_doc(
				{
					"doctype": "User",
					"email": email,
					"first_name": "Picker",
					"last_name": "NoPerm",
					"send_welcome_email": 0,
					"user_type": "System User",
				}
			)
			user.insert(ignore_permissions=True)
		# No roles that can read Item or Quotation
		frappe.set_user(email)
		try:
			with self.assertRaises(frappe.PermissionError):
				get_picker_options(source_doctype="Quotation")
		finally:
			frappe.set_user("Administrator")

	def test_invalid_source_doctype_is_rejected(self):
		with self.assertRaises(frappe.ValidationError):
			get_picker_options(source_doctype="Item")

	def test_brand_and_model_are_enough_for_item_lookup(self):
		"""Lookups and matching items work with Brand + Model; Trim is optional until confirm."""
		by_model = get_picker_options(
			source_doctype="Quotation", brand=self.brand_a, vehicle_model=self.model_a1
		)
		trims = self._names(by_model["trims"])
		self.assertIn(self.trim_a1_fo, trims)
		self.assertIn(self.trim_a1_std, trims)
		codes = self._codes(by_model)
		self.assertIn(self.item_a1_fo_red_black.name, codes)
		self.assertIn(self.item_a1_std_red_black.name, codes)
		self.assertNotIn(self.item_a2.name, codes)

		trims_query = picker_link_query(
			"Vehicle Trim",
			"",
			"name",
			0,
			50,
			{
				"source_doctype": "Quotation",
				"dimension": "vehicle_trim",
				"brand": self.brand_a,
				"vehicle_model": self.model_a1,
			},
		)
		trim_names = [r[0] for r in trims_query]
		self.assertIn(self.trim_a1_fo, trim_names)
		self.assertIn(self.trim_a1_std, trim_names)
		self.assertNotIn(self.trim_a2_fo, trim_names)

	def test_picker_js_does_not_validate_until_primary_action(self):
		js_path = Path(frappe.get_app_path("erpcloud_elafauto", "public", "js", "vehicle_picker.js"))
		js = js_path.read_text()
		code_only = re.sub(r"//.*?$", "", js, flags=re.M)
		bare_get_values = re.findall(r"\.get_values\s*\(\s*\)", code_only)
		self.assertEqual(
			bare_get_values,
			[],
			"change handlers and Link queries must not call get_values() without ignore_errors",
		)
		self.assertIn("read_selection", js)
		self.assertIn("get_value(", js)
		self.assertIn("clear_link_cache", js)
		self.assertIn("$input.cache", js)
		self.assertIn("only_select", js)
		self.assertIn("find_blank_item_row", js)
		self.assertIn('primary_action_label: __("Add Item")', js)
		self.assertIn("elafauto-selected-item-detail", js)
		# Trim starts optional; required only when several trims exist
		self.assertIn('set_df_property("vehicle_trim", "reqd"', js)

	def test_item_code_trigger_fills_uom_rate_and_amount(self):
		"""The standard get_item_details path used by the item_code trigger fills UOM, rate, amount."""
		from erpnext.stock.get_item_details import get_item_details

		company = _ensure_company()
		customer, supplier = _ensure_customer_and_supplier()
		selling = _ensure_price_list("EA-Picker Selling", selling=1)
		buying = _ensure_price_list("EA-Picker Buying", buying=1)
		_ensure_item_price(self.item_a2.name, selling, 88000, self.uom, selling=1)
		_ensure_item_price(self.item_a2.name, buying, 64000, self.uom, buying=1)

		qtn_args = {
			"item_code": self.item_a2.name,
			"customer": customer,
			"quotation_to": "Customer",
			"currency": "QAR",
			"conversion_rate": 1,
			"price_list": selling,
			"price_list_currency": "QAR",
			"plc_conversion_rate": 1,
			"company": company,
			"doctype": "Quotation",
			"name": "New Quotation 1",
			"qty": 2,
			"conversion_factor": 0,
			"uom": None,
			"stock_uom": self.uom,
			"child_doctype": "Quotation Item",
			"ignore_pricing_rule": 0,
		}
		qtn_out = get_item_details(qtn_args)
		self.assertEqual(qtn_out.get("uom") or qtn_out.get("stock_uom"), self.uom)
		self.assertEqual(flt(qtn_out.get("price_list_rate")), 88000)
		self.assertEqual(flt(qtn_out.get("rate") or qtn_out.get("price_list_rate")), 88000)

		qtn = frappe.get_doc(
			{
				"doctype": "Quotation",
				"quotation_to": "Customer",
				"party_name": customer,
				"company": company,
				"currency": "QAR",
				"selling_price_list": selling,
				"conversion_rate": 1,
				"plc_conversion_rate": 1,
				"price_list_currency": "QAR",
				"items": [{"item_code": self.item_a2.name, "qty": 2}],
			}
		)
		qtn.insert()
		self.assertEqual(len(qtn.items), 1)
		row = qtn.items[0]
		self.assertEqual(row.item_code, self.item_a2.name)
		self.assertEqual(row.uom, self.uom)
		self.assertEqual(flt(row.rate), 88000)
		self.assertEqual(flt(row.amount), 176000)
		self.assertEqual(qtn.docstatus, 0)

		po = frappe.get_doc(
			{
				"doctype": "Purchase Order",
				"supplier": supplier,
				"company": company,
				"currency": "QAR",
				"buying_price_list": buying,
				"conversion_rate": 1,
				"plc_conversion_rate": 1,
				"price_list_currency": "QAR",
				"schedule_date": frappe.utils.today(),
				"items": [{"item_code": self.item_a2.name, "qty": 1, "schedule_date": frappe.utils.today()}],
			}
		)
		# Warehouse is mandatory for stock items on this company's PO
		warehouse = frappe.db.get_value("Warehouse", {"company": company, "is_group": 0}, "name")
		if warehouse:
			po.set_warehouse = warehouse
			po.items[0].warehouse = warehouse
		po.insert()
		self.assertEqual(po.items[0].uom, self.uom)
		self.assertEqual(flt(po.items[0].rate), 64000)
		self.assertEqual(flt(po.items[0].amount), 64000)
		self.assertEqual(po.docstatus, 0)
