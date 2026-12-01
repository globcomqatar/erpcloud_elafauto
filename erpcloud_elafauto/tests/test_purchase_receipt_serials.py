# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

"""Purchase Receipt + Serial No vehicle identifiers (local self-test)."""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt, today

from erpnext.stock.doctype.serial_and_batch_bundle.test_serial_and_batch_bundle import (
	get_serial_nos_from_bundle,
	make_serial_batch_bundle,
)

from erpcloud_elafauto.tests.test_vehicle_masters import (
	_ensure_company,
	_ensure_item_group,
	_ensure_uom,
)
from erpcloud_elafauto.tests.test_vehicle_picker import (
	_ensure_brand,
	_make_color,
	_make_item,
	_make_model,
	_make_trim,
)


def _ensure_supplier():
	if not frappe.db.exists("Supplier Group", "All Supplier Groups"):
		frappe.get_doc(
			{"doctype": "Supplier Group", "supplier_group_name": "All Supplier Groups", "is_group": 1}
		).insert()
	if not frappe.db.exists("Supplier Group", "Local"):
		frappe.get_doc(
			{
				"doctype": "Supplier Group",
				"supplier_group_name": "Local",
				"parent_supplier_group": "All Supplier Groups",
				"is_group": 0,
			}
		).insert()
	name = "EA Demo Supplier"
	if not frappe.db.exists("Supplier", name):
		frappe.get_doc(
			{"doctype": "Supplier", "supplier_name": name, "supplier_group": "Local", "country": "Qatar"}
		).insert()
	return name


def _warehouse_for(company):
	name = frappe.db.get_value(
		"Warehouse", {"company": company, "is_group": 0, "name": ["like", "Stores%"]}, "name"
	)
	if name:
		return name
	return frappe.db.get_value("Warehouse", {"company": company, "is_group": 0}, "name")


def _ensure_serial_no(serial_no, item_code, company, vin, chassis, engine):
	if frappe.db.exists("Serial No", serial_no):
		doc = frappe.get_doc("Serial No", serial_no)
		changed = False
		for field, value in (
			("vin_number", vin),
			("chassis_number", chassis),
			("engine_number", engine),
		):
			if doc.get(field) != value:
				doc.set(field, value)
				changed = True
		if changed:
			doc.save()
		return doc
	return frappe.get_doc(
		{
			"doctype": "Serial No",
			"serial_no": serial_no,
			"item_code": item_code,
			"company": company,
			"vin_number": vin,
			"chassis_number": chassis,
			"engine_number": engine,
		}
	).insert()


def submit_serial_purchase_receipt(
	item_code, serial_rows, company, supplier, warehouse, qty, rate
):
	"""Create and submit a Purchase Receipt that links Serial Nos via a bundle.

	serial_rows: list of dicts with serial_no, vin_number, chassis_number, engine_number.
	Serial Nos are inserted first so VIN / Chassis / Engine are already populated.
	"""
	serial_names = []
	for row in serial_rows:
		_ensure_serial_no(
			row["serial_no"],
			item_code,
			company,
			row["vin_number"],
			row["chassis_number"],
			row["engine_number"],
		)
		serial_names.append(row["serial_no"])

	bundle = make_serial_batch_bundle(
		frappe._dict(
			{
				"item_code": item_code,
				"warehouse": warehouse,
				"company": company,
				"qty": qty,
				"rate": rate,
				"voucher_type": "Purchase Receipt",
				"serial_nos": serial_names,
				"posting_date": today(),
				"do_not_submit": 1,
			}
		)
	)

	pr = frappe.new_doc("Purchase Receipt")
	pr.company = company
	pr.supplier = supplier
	pr.posting_date = today()
	pr.currency = "QAR"
	pr.conversion_rate = 1
	pr.set_warehouse = warehouse
	if frappe.db.exists("Price List", "EA Demo Buying"):
		pr.buying_price_list = "EA Demo Buying"
		pr.price_list_currency = "QAR"
		pr.plc_conversion_rate = 1
	cost_center = frappe.get_cached_value("Company", company, "cost_center")
	uom = frappe.db.get_value("Item", item_code, "stock_uom")
	pr.append(
		"items",
		{
			"item_code": item_code,
			"warehouse": warehouse,
			"qty": qty,
			"received_qty": qty,
			"rate": rate,
			"uom": uom,
			"stock_uom": uom,
			"conversion_factor": 1,
			"stock_qty": qty,
			"serial_and_batch_bundle": bundle.name,
			"use_serial_batch_fields": 0,
			"cost_center": cost_center,
		},
	)
	pr.insert()
	pr.submit()
	pr.reload()
	return pr


class TestPurchaseReceiptSerialNos(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.company = _ensure_company()
		self.item_group = _ensure_item_group()
		self.uom = _ensure_uom()
		self.supplier = _ensure_supplier()
		self.warehouse = _warehouse_for(self.company)
		self.assertTrue(self.warehouse, "A non-group warehouse is required for the company")
		self.brand = _ensure_brand("EA-Picker Brand A")
		_make_color("Exterior Color", "EA-Picker Red")
		_make_color("Interior Color", "EA-Picker Black")
		self.model = _make_model(self.brand, "Picker Model A1")
		self.trim = _make_trim(self.model, "Full Option")
		self.item = _make_item(
			"EA-PR-TEST-SN-ITEM",
			item_name="EA PR Serial Test Vehicle",
			item_group=self.item_group,
			stock_uom=self.uom,
			is_stock_item=1,
			has_serial_no=1,
			is_sales_item=1,
			is_purchase_item=1,
			brand=self.brand,
			vehicle_model=self.model,
			vehicle_trim=self.trim,
			exterior_color="EA-Picker Red",
			interior_color="EA-Picker Black",
		)

	def test_purchase_receipt_creates_linked_serial_nos_with_vehicle_ids(self):
		rows = [
			{
				"serial_no": "EA-PR-TEST-SN-1",
				"vin_number": "VINPRTEST000000001",
				"chassis_number": "CHS-PR-TEST-0001",
				"engine_number": "ENG-PR-TEST-0001",
			},
			{
				"serial_no": "EA-PR-TEST-SN-2",
				"vin_number": "VINPRTEST000000002",
				"chassis_number": "CHS-PR-TEST-0002",
				"engine_number": "ENG-PR-TEST-0002",
			},
		]
		pr = submit_serial_purchase_receipt(
			item_code=self.item.name,
			serial_rows=rows,
			company=self.company,
			supplier=self.supplier,
			warehouse=self.warehouse,
			qty=2,
			rate=64000,
		)
		self.assertEqual(pr.docstatus, 1)
		self.assertEqual(flt(pr.items[0].qty), 2)
		bundle = pr.items[0].serial_and_batch_bundle
		self.assertTrue(bundle)
		linked = get_serial_nos_from_bundle(bundle)
		self.assertEqual(sorted(linked), ["EA-PR-TEST-SN-1", "EA-PR-TEST-SN-2"])

		for row in rows:
			sn = frappe.get_doc("Serial No", row["serial_no"])
			self.assertEqual(sn.item_code, self.item.name)
			self.assertEqual(sn.vin_number, row["vin_number"])
			self.assertEqual(sn.chassis_number, row["chassis_number"])
			self.assertEqual(sn.engine_number, row["engine_number"])
			self.assertEqual(sn.warehouse, self.warehouse)
			self.assertEqual(sn.company, self.company)

		# VIN uniqueness (hook + unique custom field)
		dup = frappe.get_doc(
			{
				"doctype": "Serial No",
				"serial_no": "EA-PR-TEST-SN-DUP",
				"item_code": self.item.name,
				"company": self.company,
				"vin_number": "VINPRTEST000000001",
			}
		)
		with self.assertRaises(frappe.ValidationError):
			dup.insert()
