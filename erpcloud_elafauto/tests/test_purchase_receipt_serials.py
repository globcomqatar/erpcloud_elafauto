# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

"""Purchase Receipt Vehicle Details: typed serials + VIN/Chassis/Engine written on submit."""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import cint, flt, today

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


def _build_pr(company, supplier, warehouse, item_code, qty, rate, details, do_not_save=False):
	"""Draft Purchase Receipt with use-serial-batch-fields and vehicle-detail rows.

	Serial Nos are not pre-created; names come from the child table / serial field.
	"""
	serials = [d["serial_no"] for d in details]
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
			"use_serial_batch_fields": 1,
			"serial_no": "\n".join(serials),
			"cost_center": cost_center,
		},
	)
	if not do_not_save:
		pr.insert()
		item_row = pr.items[0]
		for d in details:
			pr.append(
				"vehicle_details",
				{
					"pr_detail": item_row.name,
					"serial_no": d["serial_no"],
					"vin_number": d.get("vin_number") or "",
					"chassis_number": d.get("chassis_number") or "",
					"engine_number": d.get("engine_number") or "",
				},
			)
		pr.save()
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
		# Tests must not reuse demo serial names or VINs
		self.details = [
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

	def test_submit_writes_typed_vehicle_ids_to_new_serial_nos(self):
		pr = _build_pr(
			self.company,
			self.supplier,
			self.warehouse,
			self.item.name,
			qty=2,
			rate=64000,
			details=self.details,
		)
		# Serial Nos must not exist before submit
		for d in self.details:
			self.assertFalse(frappe.db.exists("Serial No", d["serial_no"]))
		pr.submit()
		self.assertEqual(pr.docstatus, 1)
		self.assertEqual(flt(pr.items[0].qty), 2)
		self.assertTrue(pr.items[0].serial_and_batch_bundle or pr.items[0].serial_no)
		for d in self.details:
			self.assertTrue(frappe.db.exists("Serial No", d["serial_no"]))
			sn = frappe.get_doc("Serial No", d["serial_no"])
			self.assertEqual(sn.item_code, self.item.name)
			self.assertEqual(sn.vin_number, d["vin_number"])
			self.assertEqual(sn.chassis_number, d["chassis_number"])
			self.assertEqual(sn.engine_number, d["engine_number"])
			self.assertEqual(sn.warehouse, self.warehouse)
			self.assertEqual(sn.company, self.company)
			self.assertEqual(sn.purchase_document_no, pr.name)

	def test_submit_rejects_missing_vehicle_ids(self):
		incomplete = [
			{
				"serial_no": "EA-PR-TEST-SN-MISS",
				"vin_number": "",
				"chassis_number": "CHS-PR-TEST-MISS",
				"engine_number": "ENG-PR-TEST-MISS",
			}
		]
		pr = _build_pr(
			self.company,
			self.supplier,
			self.warehouse,
			self.item.name,
			qty=1,
			rate=64000,
			details=incomplete,
		)
		with self.assertRaises(frappe.ValidationError):
			pr.submit()
		# Frappe sets docstatus=1 on the in-memory doc before before_submit; the saved draft stays 0.
		self.assertEqual(frappe.db.get_value("Purchase Receipt", pr.name, "docstatus"), 0)
		self.assertFalse(frappe.db.exists("Serial No", "EA-PR-TEST-SN-MISS"))

	def test_submit_rejects_duplicate_vin_in_receipt(self):
		dup = [
			dict(self.details[0]),
			{
				"serial_no": "EA-PR-TEST-SN-2",
				"vin_number": self.details[0]["vin_number"],
				"chassis_number": "CHS-PR-TEST-0002",
				"engine_number": "ENG-PR-TEST-0002",
			},
		]
		pr = _build_pr(
			self.company,
			self.supplier,
			self.warehouse,
			self.item.name,
			qty=2,
			rate=64000,
			details=dup,
		)
		with self.assertRaises(frappe.ValidationError):
			pr.submit()

	def test_submit_rejects_duplicate_serial_lines(self):
		dup_serial = [
			dict(self.details[0]),
			{
				"serial_no": self.details[0]["serial_no"],
				"vin_number": "VINPRTEST000000009",
				"chassis_number": "CHS-PR-TEST-0009",
				"engine_number": "ENG-PR-TEST-0009",
			},
		]
		pr = _build_pr(
			self.company,
			self.supplier,
			self.warehouse,
			self.item.name,
			qty=2,
			rate=64000,
			details=dup_serial,
		)
		with self.assertRaises(frappe.ValidationError):
			pr.submit()

	def test_submit_rejects_vin_already_on_another_serial_no(self):
		existing = frappe.get_doc(
			{
				"doctype": "Serial No",
				"serial_no": "EA-PR-TEST-SN-EXISTING",
				"item_code": self.item.name,
				"company": self.company,
				"vin_number": "VINPRTESTUSED00001",
				"chassis_number": "CHS-PR-TEST-USED",
				"engine_number": "ENG-PR-TEST-USED",
			}
		).insert()
		clash = [
			{
				"serial_no": "EA-PR-TEST-SN-NEW",
				"vin_number": existing.vin_number,
				"chassis_number": "CHS-PR-TEST-NEW",
				"engine_number": "ENG-PR-TEST-NEW",
			}
		]
		pr = _build_pr(
			self.company,
			self.supplier,
			self.warehouse,
			self.item.name,
			qty=1,
			rate=64000,
			details=clash,
		)
		with self.assertRaises(frappe.ValidationError):
			pr.submit()

	def test_vehicle_details_table_is_on_purchase_receipt_not_item(self):
		"""Regression: a Table field on Purchase Receipt Item breaks the row form.

		Frappe Grid.setup_fields looks up the Table field on the parent DocType.
		If it lives on Purchase Receipt Item, that lookup is None and render()
		throws before grid-row-open is applied, so the form stays 0px high.
		"""
		pri = frappe.get_meta("Purchase Receipt Item")
		self.assertIsNone(
			pri.get_field("vehicle_details"),
			"vehicle_details must not be a child-of-child field on Purchase Receipt Item",
		)
		btn = pri.get_field("vehicle_details_btn")
		self.assertIsNotNone(btn)
		self.assertEqual(btn.fieldtype, "Button")
		self.assertFalse(cint(btn.hidden))

		pr = frappe.get_meta("Purchase Receipt")
		table = pr.get_field("vehicle_details")
		self.assertIsNotNone(table)
		self.assertEqual(table.fieldtype, "Table")
		self.assertEqual(table.options, "Purchase Receipt Vehicle Detail")
		self.assertTrue(cint(table.hidden))

		child = frappe.get_meta("Purchase Receipt Vehicle Detail")
		self.assertTrue(child.istable)
		self.assertIsNotNone(child.get_field("pr_detail"))
		self.assertIsNotNone(child.get_field("serial_no"))
		self.assertIsNotNone(child.get_field("vin_number"))
