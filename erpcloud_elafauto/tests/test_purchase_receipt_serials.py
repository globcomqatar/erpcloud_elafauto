# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

"""Purchase Receipt VIN/Chassis/Engine text fields written onto Serial Nos on submit."""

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


def _join(details, key):
	return "\n".join((d.get(key) or "") for d in details)


def _pr_defaults(company, supplier, warehouse):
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
	return pr


def _item_row_values(company, warehouse, item_code, qty, rate, details):
	serials = [d["serial_no"] for d in details]
	cost_center = frappe.get_cached_value("Company", company, "cost_center")
	uom = frappe.db.get_value("Item", item_code, "stock_uom")
	return {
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
		"vin_numbers": _join(details, "vin_number"),
		"chassis_numbers": _join(details, "chassis_number"),
		"engine_numbers": _join(details, "engine_number"),
		"cost_center": cost_center,
	}


def _build_pr(company, supplier, warehouse, item_code, qty, rate, details, do_not_save=False):
	"""Draft Purchase Receipt with Serial No plus VIN / Chassis / Engine text columns.

	Serial Nos are not pre-created; names come from the Serial No field.
	"""
	pr = _pr_defaults(company, supplier, warehouse)
	pr.append("items", _item_row_values(company, warehouse, item_code, qty, rate, details))
	if not do_not_save:
		pr.insert()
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

	def test_identifier_fields_sit_on_purchase_receipt_item_after_serial_no(self):
		"""VIN / Chassis / Engine are Small Text fields after Serial No; the dialog is gone."""
		pri = frappe.get_meta("Purchase Receipt Item")
		self.assertIsNone(pri.get_field("vehicle_details"))
		self.assertIsNone(pri.get_field("vehicle_details_btn"))
		pr = frappe.get_meta("Purchase Receipt")
		self.assertIsNone(pr.get_field("vehicle_details"))
		self.assertFalse(frappe.db.exists("DocType", "Purchase Receipt Vehicle Detail"))

		prev = "serial_no"
		for fieldname, label in (
			("vin_numbers", "VIN"),
			("chassis_numbers", "Chassis"),
			("engine_numbers", "Engine"),
		):
			df = pri.get_field(fieldname)
			self.assertIsNotNone(df, fieldname)
			self.assertEqual(df.fieldtype, "Small Text")
			self.assertEqual(df.label, label)
			self.assertEqual(df.insert_after, prev)
			self.assertIn("use_serial_batch_fields", df.depends_on or "")
			prev = fieldname

		sn = frappe.get_meta("Serial No")
		self.assertEqual(sn.get_field("vin_number").fieldtype, "Data")
		self.assertEqual(sn.get_field("chassis_number").fieldtype, "Data")
		self.assertEqual(sn.get_field("engine_number").fieldtype, "Data")

	def test_insert_with_temp_item_names_writes_ids_on_submit(self):
		"""Simulate the Desk payload: a new doc with a temporary item row name."""
		details = [
			{
				"serial_no": "EA-PR-CLI-SN-1",
				"vin_number": "VINPRCLI0000000001",
				"chassis_number": "CHS-PR-CLI-0001",
				"engine_number": "ENG-PR-CLI-0001",
			},
			{
				"serial_no": "EA-PR-CLI-SN-2",
				"vin_number": "VINPRCLI0000000002",
				"chassis_number": "CHS-PR-CLI-0002",
				"engine_number": "ENG-PR-CLI-0002",
			},
		]
		payload = _pr_defaults(self.company, self.supplier, self.warehouse).as_dict()
		payload.update(
			{
				"doctype": "Purchase Receipt",
				"name": "new-purchase-receipt-clientpath1",
				"__islocal": 1,
				"items": [
					{
						**_item_row_values(
							self.company, self.warehouse, self.item.name, 2, 64000, details
						),
						"doctype": "Purchase Receipt Item",
						"name": "new-purchase-receipt-item-clientpath1",
						"__islocal": 1,
						"idx": 1,
					}
				],
			}
		)
		pr = frappe.get_doc(payload)
		pr.insert()
		self.assertFalse(pr.items[0].name.startswith("new-"))
		self.assertEqual(pr.items[0].vin_numbers, "VINPRCLI0000000001\nVINPRCLI0000000002")
		for d in details:
			self.assertFalse(frappe.db.exists("Serial No", d["serial_no"]))
		pr.submit()
		self.assertEqual(frappe.db.get_value("Purchase Receipt", pr.name, "docstatus"), 1)
		for d in details:
			sn = frappe.get_doc("Serial No", d["serial_no"])
			self.assertEqual(sn.vin_number, d["vin_number"])
			self.assertEqual(sn.chassis_number, d["chassis_number"])
			self.assertEqual(sn.engine_number, d["engine_number"])
			self.assertEqual(sn.warehouse, self.warehouse)
			self.assertEqual(sn.purchase_document_no, pr.name)

	def test_submit_rejects_line_count_mismatch(self):
		pr = _build_pr(
			self.company,
			self.supplier,
			self.warehouse,
			self.item.name,
			qty=2,
			rate=64000,
			details=self.details,
		)
		pr.items[0].vin_numbers = self.details[0]["vin_number"]
		pr.save()
		with self.assertRaises(frappe.ValidationError) as cm:
			pr.submit()
		self.assertIn("VIN", str(cm.exception))
		self.assertEqual(frappe.db.get_value("Purchase Receipt", pr.name, "docstatus"), 0)

	def test_submit_rejects_blank_line_in_vin(self):
		pr = _build_pr(
			self.company,
			self.supplier,
			self.warehouse,
			self.item.name,
			qty=2,
			rate=64000,
			details=self.details,
		)
		pr.items[0].vin_numbers = self.details[0]["vin_number"] + "\n\n" + self.details[1]["vin_number"]
		# save trims trailing blanks only; mid-list blank remains for submit
		pr.save()
		with self.assertRaises(frappe.ValidationError) as cm:
			pr.submit()
		self.assertIn("blank line", str(cm.exception).lower())
		self.assertEqual(frappe.db.get_value("Purchase Receipt", pr.name, "docstatus"), 0)

	def test_crlf_paste_is_normalized_and_submits(self):
		details = [
			{
				"serial_no": "EA-PR-CRLF-SN-1",
				"vin_number": "VINPRCRLF000000001",
				"chassis_number": "CHS-PR-CRLF-0001",
				"engine_number": "ENG-PR-CRLF-0001",
			},
			{
				"serial_no": "EA-PR-CRLF-SN-2",
				"vin_number": "VINPRCRLF000000002",
				"chassis_number": "CHS-PR-CRLF-0002",
				"engine_number": "ENG-PR-CRLF-0002",
			},
		]
		pr = _build_pr(
			self.company,
			self.supplier,
			self.warehouse,
			self.item.name,
			qty=2,
			rate=64000,
			details=details,
		)
		pr.items[0].vin_numbers = "VINPRCRLF000000001\r\nVINPRCRLF000000002\r\n"
		pr.items[0].chassis_numbers = "CHS-PR-CRLF-0001\r\nCHS-PR-CRLF-0002"
		pr.items[0].engine_numbers = "ENG-PR-CRLF-0001\rENG-PR-CRLF-0002"
		pr.save()
		pr.reload()
		self.assertEqual(pr.items[0].vin_numbers, "VINPRCRLF000000001\nVINPRCRLF000000002")
		self.assertEqual(pr.items[0].chassis_numbers, "CHS-PR-CRLF-0001\nCHS-PR-CRLF-0002")
		self.assertEqual(pr.items[0].engine_numbers, "ENG-PR-CRLF-0001\nENG-PR-CRLF-0002")
		pr.submit()
		sn = frappe.get_doc("Serial No", "EA-PR-CRLF-SN-2")
		self.assertEqual(sn.vin_number, "VINPRCRLF000000002")
		self.assertEqual(sn.chassis_number, "CHS-PR-CRLF-0002")
		self.assertEqual(sn.engine_number, "ENG-PR-CRLF-0002")

	def test_resave_keeps_edited_identifiers(self):
		details = [
			{
				"serial_no": "EA-PR-EDIT-SN-1",
				"vin_number": "VINPREDIT000000001",
				"chassis_number": "CHS-PR-EDIT-0001",
				"engine_number": "ENG-PR-EDIT-0001",
			},
			{
				"serial_no": "EA-PR-EDIT-SN-2",
				"vin_number": "VINPREDIT000000002",
				"chassis_number": "CHS-PR-EDIT-0002",
				"engine_number": "ENG-PR-EDIT-0002",
			},
		]
		pr = _build_pr(
			self.company,
			self.supplier,
			self.warehouse,
			self.item.name,
			qty=2,
			rate=64000,
			details=details,
		)
		pr.items[0].vin_numbers = "VINPREDIT00000EDIT\nVINPREDIT000000002"
		pr.save()
		pr.reload()
		self.assertEqual(pr.items[0].vin_numbers.split("\n")[0], "VINPREDIT00000EDIT")
		pr.submit()
		self.assertEqual(frappe.get_doc("Serial No", "EA-PR-EDIT-SN-1").vin_number, "VINPREDIT00000EDIT")
		self.assertEqual(frappe.get_doc("Serial No", "EA-PR-EDIT-SN-2").vin_number, "VINPREDIT000000002")
