# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import json
from pathlib import Path

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, flt, today

from erpcloud_elafauto.item_validation import (
	build_item_code,
	get_item_code_preview,
)
from erpcloud_elafauto.tests.test_vehicle_picker import (
	_ensure_brand,
	_ensure_company,
	_ensure_customer_and_supplier,
	_ensure_item_group,
	_ensure_item_price,
	_ensure_price_list,
	_ensure_uom,
	_make_color,
	_make_item,
	_make_model,
	_make_trim,
)
from erpcloud_elafauto.vehicle_picker import get_picker_options

APP = Path(__file__).resolve().parents[1]


def _set(doctype, name, **values):
	frappe.db.set_value(doctype, name, values)


class TestColorAndModelCodes(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.item_group = _ensure_item_group()
		self.uom = _ensure_uom()
		brand = _ensure_brand("EA-Code Brand")
		self.model = _make_model(brand, "CodeModel")
		self.trim = _make_trim(self.model, "CodeTrim")
		_set("Vehicle Trim", self.trim, model_code="MC77")
		self.trim_nocode = _make_trim(self.model, "NoCodeTrim")
		_make_color("Exterior Color", "EA-Code White")
		_make_color("Exterior Color", "EA-Code Plain")
		_make_color("Interior Color", "EA-Code Tan")
		_set("Exterior Color", "EA-Code White", color_code="WHT")
		_set("Exterior Color", "EA-Code Plain", color_code=None)
		_set("Interior Color", "EA-Code Tan", color_code="TAN")
		frappe.db.delete("Item", {"item_code": ["like", "MC77-%"]})

	def _item_doc(self, **values):
		doc = {
			"doctype": "Item",
			"item_group": self.item_group,
			"stock_uom": self.uom,
			"is_stock_item": 0,
			"brand": "EA-Code Brand",
			"vehicle_model": self.model,
			"vehicle_trim": self.trim,
			"exterior_color": "EA-Code White",
			"interior_color": "EA-Code Tan",
			"model_year": "2026",
		}
		doc.update(values)
		return frappe.get_doc(doc)

	# -- masters ----------------------------------------------------------------------

	def test_color_code_field_on_both_masters_shown_in_list(self):
		for doctype in ("Exterior Color", "Interior Color"):
			meta = frappe.get_meta(doctype)
			code = meta.get_field("color_code")
			name = meta.get_field("color_name")
			self.assertEqual(code.fieldtype, "Data")
			self.assertEqual(code.label, "Color Code")
			self.assertTrue(code.in_list_view)
			self.assertTrue(name.in_list_view)
			self.assertTrue(code.unique)
			self.assertFalse(code.reqd)
			self.assertEqual(meta.autoname, "field:color_name")
			self.assertEqual([f.fieldname for f in meta.fields][:2], ["color_name", "color_code"])

	def test_color_code_unique_optional_and_trimmed(self):
		a = frappe.get_doc({"doctype": "Exterior Color", "color_name": "EA-Code A", "color_code": " ax1 "}).insert()
		self.assertEqual(a.color_code, "ax1")
		self.assertEqual(a.name, "EA-Code A")
		dup = frappe.get_doc({"doctype": "Exterior Color", "color_name": "EA-Code B", "color_code": "AX1"})
		self.assertRaises(frappe.ValidationError, dup.insert)
		# Same code on the other master is fine
		frappe.get_doc({"doctype": "Interior Color", "color_name": "EA-Code A", "color_code": "AX1"}).insert()
		# Several colours without a code are fine (blank is stored as empty, not as a duplicate value)
		for n in ("EA-Code N1", "EA-Code N2"):
			c = frappe.get_doc({"doctype": "Exterior Color", "color_name": n, "color_code": "  "}).insert()
			self.assertFalse(c.color_code)
		# Saving the same record again is not a clash
		a.reload()
		a.save()

	def test_existing_colour_without_code_still_saves(self):
		doc = frappe.get_doc("Exterior Color", "EA-Code Plain")
		doc.save()
		self.assertFalse(doc.color_code)

	def test_model_code_on_trim_after_trim_name_and_on_item_after_trim(self):
		meta = frappe.get_meta("Vehicle Trim")
		order = [f.fieldname for f in meta.fields]
		self.assertEqual(order[order.index("trim_name") + 1], "model_code")
		self.assertTrue(meta.get_field("model_code").in_list_view)
		item_fields = [f.fieldname for f in frappe.get_meta("Item").fields]
		self.assertEqual(item_fields[item_fields.index("vehicle_trim") + 1], "model_code")
		df = frappe.get_meta("Item").get_field("model_code")
		self.assertEqual(df.fetch_from, "vehicle_trim.model_code")
		self.assertTrue(df.read_only)

	def test_item_model_code_is_fetched_from_trim(self):
		item = self._item_doc(item_code="EA-CODE-FETCH", item_name="x")
		item.insert()
		self.assertEqual(item.model_code, "MC77")

	# -- item code --------------------------------------------------------------------

	def test_build_item_code(self):
		out = build_item_code(self.trim, "EA-Code White")
		self.assertEqual(out["item_code"], "MC77-WHT")
		self.assertEqual((out["model_code"], out["color_code"]), ("MC77", "WHT"))
		self.assertIsNone(build_item_code(self.trim, "EA-Code Plain")["item_code"])
		self.assertIsNone(build_item_code(self.trim_nocode, "EA-Code White")["item_code"])
		self.assertIsNone(build_item_code(None, "EA-Code White")["item_code"])
		self.assertIsNone(build_item_code(self.trim, None)["item_code"])

	def test_interior_colour_and_year_are_not_in_the_code(self):
		item = self._item_doc(item_code="", interior_color="EA-Code Tan", model_year="2024").insert()
		self.assertEqual(item.item_code, "MC77-WHT")
		self.assertEqual(item.name, "MC77-WHT")

	def test_preview_endpoint(self):
		out = get_item_code_preview(self.trim, "EA-Code White")
		self.assertEqual(out["item_code"], "MC77-WHT")
		self.assertFalse(out["exists"])
		self.assertEqual(out["naming_by"], "Item Code")
		self._item_doc(item_code="").insert()
		self.assertTrue(get_item_code_preview(self.trim, "EA-Code White")["exists"])

	def test_server_fallback_generates_code_when_blank(self):
		item = self._item_doc(item_code="", item_name="").insert()
		self.assertEqual(item.item_code, "MC77-WHT")
		# Item Name is still generated by the 15.0.9 rules
		self.assertIn("Exterior Color EA-Code White", item.item_name)
		self.assertTrue(frappe.db.exists("Item", "MC77-WHT"))

	def test_typed_item_code_is_kept(self):
		item = self._item_doc(item_code="EA-CODE-TYPED", item_name="x").insert()
		self.assertEqual(item.name, "EA-CODE-TYPED")

	def test_duplicate_generated_code_gives_clear_error(self):
		self._item_doc(item_code="").insert()
		with self.assertRaises(frappe.ValidationError) as ctx:
			self._item_doc(item_code="", exterior_color="EA-Code White").insert()
		self.assertIn("MC77-WHT", str(ctx.exception))
		self.assertIn("already exists", str(ctx.exception))

	def test_blank_code_with_missing_codes_is_not_invented(self):
		doc = self._item_doc(item_code="", exterior_color="EA-Code Plain")
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_opt_out_flag(self):
		doc = self._item_doc(item_code="")
		doc.flags.skip_vehicle_item_code = True
		self.assertRaises(frappe.ValidationError, doc.insert)
		self.assertFalse(frappe.db.exists("Item", "MC77-WHT"))

	def test_spare_part_not_touched(self):
		doc = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": "",
				"item_name": "EA-Code Spare",
				"item_group": self.item_group,
				"stock_uom": self.uom,
				"is_stock_item": 0,
			}
		)
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_existing_item_never_changes(self):
		item = self._item_doc(item_code="EA-CODE-OLD", item_name="old name").insert()
		item.exterior_color = "EA-Code White"
		item.save()
		self.assertEqual(item.name, "EA-CODE-OLD")
		self.assertEqual(item.item_code, "EA-CODE-OLD")

	def test_naming_series_mode_is_left_alone(self):
		old = frappe.db.get_default("item_naming_by")
		try:
			frappe.db.set_default("item_naming_by", "Naming Series")
			doc = self._item_doc(item_code="", item_name="x")
			doc.naming_series = frappe.get_meta("Item").get_field("naming_series").options.split("\n")[0]
			doc.insert()
			self.assertNotEqual(doc.item_code, "MC77-WHT")
		finally:
			frappe.db.set_default("item_naming_by", old or "Item Code")

	def test_item_js_has_code_suggestion_rules(self):
		js = (APP / "public" / "js" / "item.js").read_text()
		self.assertIn("get_item_code_preview", js)
		self.assertIn("ea_code_may_be_replaced", js)
		self.assertIn("frm._ea_auto_code", js)

	def test_hooks_and_fixture(self):
		from erpcloud_elafauto import hooks

		self.assertEqual(
			hooks.doc_events["Item"]["before_naming"], "erpcloud_elafauto.item_validation.before_naming"
		)
		data = json.loads((APP / "fixtures" / "custom_field.json").read_text())
		row = next(x for x in data if x["name"] == "Item-model_code")
		self.assertEqual((row["insert_after"], row["read_only"], row["fetch_from"]), ("vehicle_trim", 1, "vehicle_trim.model_code"))


class TestSalesOrderPicker(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.company = _ensure_company()
		self.customer, _ = _ensure_customer_and_supplier()
		self.uom = _ensure_uom()
		brand = _ensure_brand("EA-SOP Brand")
		model = _make_model(brand, "SOP Model")
		trim = _make_trim(model, "SOP Trim")
		_make_color("Exterior Color", "EA-SOP Red")
		_make_color("Interior Color", "EA-SOP Black")
		self.item = _make_item(
			"EA-SOP-ITEM",
			brand=brand,
			vehicle_model=model,
			vehicle_trim=trim,
			exterior_color="EA-SOP Red",
			interior_color="EA-SOP Black",
		)
		self.brand, self.model = brand, model
		self.price_list = _ensure_price_list("EA-SOP Selling", selling=1)
		_ensure_item_price(self.item.name, self.price_list, 70000, self.uom, selling=1)
		self.warehouse = frappe.db.get_value("Warehouse", {"company": self.company, "is_group": 0}, "name")

	def test_server_serves_sales_order(self):
		out = get_picker_options(source_doctype="Sales Order", brand=self.brand, vehicle_model=self.model)
		self.assertEqual([b["name"] for b in out["brands"]].count(self.brand), 1)
		self.assertEqual([i["item_code"] for i in out["items"]], [self.item.name])
		# Stock is information on sales documents
		self.assertIn("stock_qty", out["items"][0])

	def test_direct_sales_order_from_picked_item(self):
		"""What the dialog does: item_code on a row goes through the standard path."""
		so = frappe.get_doc(
			{
				"doctype": "Sales Order",
				"customer": self.customer,
				"company": self.company,
				"currency": "QAR",
				"conversion_rate": 1,
				"selling_price_list": self.price_list,
				"plc_conversion_rate": 1,
				"price_list_currency": "QAR",
				"transaction_date": today(),
				"delivery_date": add_days(today(), 7),
				"set_warehouse": self.warehouse,
				"items": [{"item_code": self.item.name, "qty": 1, "delivery_date": add_days(today(), 7)}],
			}
		).insert()
		self.assertFalse(so.items[0].get("prevdoc_docname"))
		self.assertEqual(flt(so.items[0].rate), 70000)
		self.assertEqual(so.docstatus, 0)

	def test_sales_order_from_quotation_still_works(self):
		from erpnext.selling.doctype.quotation.quotation import make_sales_order

		qtn = frappe.get_doc(
			{
				"doctype": "Quotation",
				"quotation_to": "Customer",
				"party_name": self.customer,
				"company": self.company,
				"currency": "QAR",
				"conversion_rate": 1,
				"selling_price_list": self.price_list,
				"plc_conversion_rate": 1,
				"price_list_currency": "QAR",
				"transaction_date": today(),
				"valid_till": add_days(today(), 30),
				"items": [{"item_code": self.item.name, "qty": 1}],
			}
		).insert()
		qtn.submit()
		so = make_sales_order(qtn.name)
		so.delivery_date = add_days(today(), 7)
		for row in so.items:
			row.delivery_date = so.delivery_date
			row.warehouse = self.warehouse
		so.insert()
		self.assertEqual(so.items[0].prevdoc_docname, qtn.name)

	def test_sales_order_js_wires_picker_and_keeps_create_button(self):
		js = (APP / "public" / "js" / "sales_order.js").read_text()
		self.assertIn("erpcloud_elafauto.vehicle_picker.setup(frm)", js)
		self.assertIn("make_from_sales_order", js)
		picker = (APP / "public" / "js" / "vehicle_picker.js").read_text()
		self.assertIn("STOCK_DOCTYPES", picker)
		self.assertIn("source_doctype: frm.doctype", picker)
