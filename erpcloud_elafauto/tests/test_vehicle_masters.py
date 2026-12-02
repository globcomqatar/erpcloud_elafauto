# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from erpcloud_elafauto.item_queries import vehicle_model_query, vehicle_trim_query


def _ensure_brand(name):
	if not frappe.db.exists("Brand", name):
		frappe.get_doc({"doctype": "Brand", "brand": name}).insert()
	return name


def _ensure_item_group():
	if not frappe.db.exists("Item Group", "All Item Groups"):
		frappe.get_doc(
			{
				"doctype": "Item Group",
				"item_group_name": "All Item Groups",
				"is_group": 1,
			}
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


def _ensure_uom():
	if not frappe.db.exists("UOM", "Nos"):
		frappe.get_doc({"doctype": "UOM", "uom_name": "Nos"}).insert()
	return "Nos"


class TestVehicleMasters(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.brand_a = _ensure_brand("EA-Test Brand A")
		self.brand_b = _ensure_brand("EA-Test Brand B")
		self.item_group = _ensure_item_group()
		self.uom = _ensure_uom()
		self.company = _ensure_company()

	def test_vehicle_model_requires_brand(self):
		doc = frappe.get_doc({"doctype": "Vehicle Model", "model_name": "No Brand Model"})
		with self.assertRaises(frappe.ValidationError):
			doc.insert()

	def test_vehicle_trim_requires_model(self):
		doc = frappe.get_doc({"doctype": "Vehicle Trim", "trim_name": "No Model Trim"})
		with self.assertRaises(frappe.ValidationError):
			doc.insert()

	def test_model_and_trim_save_with_parents(self):
		model = frappe.get_doc(
			{"doctype": "Vehicle Model", "brand": self.brand_a, "model_name": "Alsvin Test"}
		).insert()
		self.assertEqual(model.brand, self.brand_a)
		trim = frappe.get_doc(
			{"doctype": "Vehicle Trim", "model": model.name, "trim_name": "AA5 Test"}
		).insert()
		self.assertEqual(trim.model, model.name)

	def test_item_vehicle_fields_save(self):
		model = frappe.get_doc(
			{"doctype": "Vehicle Model", "brand": self.brand_a, "model_name": "Item Model"}
		).insert()
		trim = frappe.get_doc(
			{"doctype": "Vehicle Trim", "model": model.name, "trim_name": "Item Trim"}
		).insert()
		if not frappe.db.exists("Exterior Color", "EA Red"):
			frappe.get_doc({"doctype": "Exterior Color", "color_name": "EA Red"}).insert()
		if not frappe.db.exists("Interior Color", "EA Black"):
			frappe.get_doc({"doctype": "Interior Color", "color_name": "EA Black"}).insert()
		if not frappe.db.exists("Other Option", "Sunroof"):
			frappe.get_doc({"doctype": "Other Option", "option_name": "Sunroof"}).insert()

		item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": "EA-TEST-ITEM-VM",
				"item_name": "EA Test Item Vehicle Fields",
				"item_group": self.item_group,
				"stock_uom": self.uom,
				"is_stock_item": 1,
				"brand": self.brand_a,
				"vehicle_model": model.name,
				"vehicle_trim": trim.name,
				"exterior_color": "EA Red",
				"interior_color": "EA Black",
				"model_year": 2026,
				"other_options": [{"other_option": "Sunroof"}],
			}
		).insert()
		item.reload()
		self.assertEqual(item.vehicle_model, model.name)
		self.assertEqual(item.vehicle_trim, trim.name)
		self.assertEqual(item.exterior_color, "EA Red")
		self.assertEqual(item.interior_color, "EA Black")
		self.assertEqual(item.other_options[0].other_option, "Sunroof")

	def test_item_rejects_mismatched_model_brand(self):
		model_b = frappe.get_doc(
			{"doctype": "Vehicle Model", "brand": self.brand_b, "model_name": "Wrong Brand Model"}
		).insert()
		item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": "EA-TEST-ITEM-MISMATCH",
				"item_name": "EA Mismatch",
				"item_group": self.item_group,
				"stock_uom": self.uom,
				"is_stock_item": 0,
				"brand": self.brand_a,
				"vehicle_model": model_b.name,
				"model_year": 2026,
			}
		)
		with self.assertRaises(frappe.ValidationError):
			item.insert()

	def test_link_filter_queries_return_correct_subsets(self):
		model_a = frappe.get_doc(
			{"doctype": "Vehicle Model", "brand": self.brand_a, "model_name": "Query Model A"}
		).insert()
		model_b = frappe.get_doc(
			{"doctype": "Vehicle Model", "brand": self.brand_b, "model_name": "Query Model B"}
		).insert()
		trim_a = frappe.get_doc(
			{"doctype": "Vehicle Trim", "model": model_a.name, "trim_name": "Query Trim A"}
		).insert()
		trim_b = frappe.get_doc(
			{"doctype": "Vehicle Trim", "model": model_b.name, "trim_name": "Query Trim B"}
		).insert()

		models_a = [
			r[0]
			for r in vehicle_model_query("Vehicle Model", "", "name", 0, 50, {"brand": self.brand_a})
		]
		self.assertIn(model_a.name, models_a)
		self.assertNotIn(model_b.name, models_a)

		models_none = vehicle_model_query("Vehicle Model", "", "name", 0, 50, {"brand": ""})
		self.assertEqual(list(models_none), [])

		trims_a = [
			r[0]
			for r in vehicle_trim_query("Vehicle Trim", "", "name", 0, 50, {"model": model_a.name})
		]
		self.assertIn(trim_a.name, trims_a)
		self.assertNotIn(trim_b.name, trims_a)

		trims_none = vehicle_trim_query("Vehicle Trim", "", "name", 0, 50, {"model": ""})
		self.assertEqual(list(trims_none), [])

	def test_serial_no_unique_identifiers(self):
		item_code = "EA-TEST-SN-ITEM"
		if not frappe.db.exists("Item", item_code):
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": item_code,
					"item_name": "EA Serial Test Item",
					"item_group": self.item_group,
					"stock_uom": self.uom,
					"is_stock_item": 1,
					"has_serial_no": 1,
					"brand": self.brand_a,
					"model_year": 2026,
				}
			).insert()

		sn1 = frappe.get_doc(
			{
				"doctype": "Serial No",
				"company": self.company,
				"serial_no": "EA-SN-UNIQUE-1",
				"item_code": item_code,
				"vin_number": "VINTEST00000000001",
				"chassis_number": "CHS-TEST-0001",
				"engine_number": "ENG-TEST-0001",
			}
		).insert()
		self.assertEqual(sn1.vin_number, "VINTEST00000000001")

		dup_vin = frappe.get_doc(
			{
				"doctype": "Serial No",
				"company": self.company,
				"serial_no": "EA-SN-UNIQUE-2",
				"item_code": item_code,
				"vin_number": "VINTEST00000000001",
			}
		)
		with self.assertRaises(frappe.ValidationError):
			dup_vin.insert()

		dup_chs = frappe.get_doc(
			{
				"doctype": "Serial No",
				"company": self.company,
				"serial_no": "EA-SN-UNIQUE-3",
				"item_code": item_code,
				"chassis_number": "CHS-TEST-0001",
			}
		)
		with self.assertRaises(frappe.ValidationError):
			dup_chs.insert()

		dup_eng = frappe.get_doc(
			{
				"doctype": "Serial No",
				"company": self.company,
				"serial_no": "EA-SN-UNIQUE-4",
				"item_code": item_code,
				"engine_number": "ENG-TEST-0001",
			}
		)
		with self.assertRaises(frappe.ValidationError):
			dup_eng.insert()

		blank_a = frappe.get_doc(
			{
				"doctype": "Serial No",
				"company": self.company,
				"serial_no": "EA-SN-BLANK-1",
				"item_code": item_code,
			}
		).insert()
		blank_b = frappe.get_doc(
			{
				"doctype": "Serial No",
				"company": self.company,
				"serial_no": "EA-SN-BLANK-2",
				"item_code": item_code,
			}
		).insert()
		self.assertFalse(blank_a.vin_number)
		self.assertFalse(blank_b.vin_number)
