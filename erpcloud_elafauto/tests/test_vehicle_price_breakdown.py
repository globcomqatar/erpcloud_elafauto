# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import json
from pathlib import Path

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, flt, today

from erpcloud_elafauto.erpcloud_elafauto.doctype.vehicle_price_breakdown.vehicle_price_breakdown import (
	_row_serial_no,
	calculate_breakdown,
	find_vehicle_ids,
	get_vehicle_by_vin,
	get_vin_options,
	get_source_details,
	make_from_quotation,
	make_from_sales_order,
)
from erpcloud_elafauto.selling_dashboards import get_quotation_data, get_sales_order_data
from erpcloud_elafauto.tests.test_vehicle_picker import (
	_ensure_brand,
	_ensure_company,
	_ensure_customer_and_supplier,
	_ensure_item_price,
	_ensure_price_list,
	_ensure_uom,
	_make_color,
	_make_item,
	_make_model,
	_make_trim,
)

APP = Path(__file__).resolve().parents[1]
VPB = "Vehicle Price Breakdown"
SELLING = "EA-VPB Selling"


class TestVehiclePriceBreakdownCalculation(FrappeTestCase):
	"""Pure calculation, no documents."""

	def test_owner_sample_instalment(self):
		out = calculate_breakdown(
			48000,
			down_payment_amount=9000,
			payment_method="Instalment",
			interest_rate=7,
			years_charged=2,
		)
		self.assertEqual(out["balance"], 39000)
		self.assertEqual(out["loan_amount"], 39000)
		self.assertEqual(out["interest_amount"], 5460)
		self.assertEqual(out["total_with_interest"], 44460)
		# 2 years = 24 months; 44,460 / 24 = 1,852.5 -> 1,853 (halves up)
		self.assertEqual(out["instalment_months"], 24)
		self.assertEqual(out["monthly_instalment"], 1853)
		self.assertEqual(out["rounding_difference"], 12)
		self.assertEqual(out["total_deal_price"], 53460)

	def test_cash(self):
		out = calculate_breakdown(48000, down_payment_amount=9000, payment_method="Cash")
		self.assertEqual(out["balance"], 39000)
		self.assertNotIn("total_amount_due", out)
		self.assertEqual(out["loan_amount"], 0)
		self.assertEqual(out["interest_amount"], 0)
		self.assertEqual(out["monthly_instalment"], 0)
		self.assertEqual(out["total_deal_price"], 48000)

	def test_percentage_down_payment(self):
		out = calculate_breakdown(
			48000,
			down_payment_type="Percentage",
			down_payment_percent=18.75,
			payment_method="Instalment",
			interest_rate=7,
			years_charged=2,
		)
		self.assertEqual(out["down_payment_amount"], 9000)
		self.assertEqual(out["total_deal_price"], 53460)

	def test_amount_sets_percent(self):
		out = calculate_breakdown(48000, down_payment_amount=12000)
		self.assertAlmostEqual(out["down_payment_percent"], 25)

	def test_five_years(self):
		out = calculate_breakdown(
			48000,
			down_payment_amount=9000,
			payment_method="Instalment",
			interest_rate=7,
			years_charged=5,
		)
		# 39,000 x 7% x 5 = 13,650; 52,650 / 60 = 877.5 -> 878 (halves round up)
		self.assertEqual(out["interest_amount"], 13650)
		self.assertEqual(out["total_with_interest"], 52650)
		self.assertEqual(out["monthly_instalment"], 878)
		self.assertEqual(out["rounding_difference"], 30)
		self.assertEqual(out["total_deal_price"], 61650)

	def test_monthly_rounds_to_whole_unit(self):
		out = calculate_breakdown(
			10000, payment_method="Instalment", interest_rate=0, years_charged=1
		)
		# 12 months: 10,000 / 12 = 833.33 -> 833
		self.assertEqual(out["instalment_months"], 12)
		self.assertEqual(out["monthly_instalment"], 833)
		self.assertEqual(out["rounding_difference"], -4)


class TestVehiclePriceBreakdown(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.company = _ensure_company()
		self.customer, _ = _ensure_customer_and_supplier()
		frappe.db.set_value("Customer", self.customer, "qid", "29900000001")
		self.uom = _ensure_uom()
		brand = _ensure_brand("EA-VPB Brand")
		model = _make_model(brand, "VPB Alsvin")
		trim = _make_trim(model, "Full Option")
		_make_color("Exterior Color", "EA-VPB Black")
		_make_color("Interior Color", "EA-VPB Grey")
		self.item = _make_item(
			"EA-VPB-ALSVIN-FO-BLK",
			brand=brand,
			vehicle_model=model,
			vehicle_trim=trim,
			exterior_color="EA-VPB Black",
			interior_color="EA-VPB Grey",
			model_year="2026",
			has_serial_no=1,
		)
		self.part = _make_item("EA-VPB-FLOOR-MAT", is_stock_item=0)
		self.price_list = _ensure_price_list(SELLING, selling=1)
		_ensure_item_price(self.item.name, self.price_list, 48000, self.uom, selling=1)
		_ensure_item_price(self.part.name, self.price_list, 150, self.uom, selling=1)
		self.warehouse = frappe.db.get_value(
			"Warehouse", {"company": self.company, "is_group": 0}, "name"
		)
		if not frappe.db.exists("Serial No", "EA-VPB-SN-0001"):
			frappe.get_doc(
				{
					"doctype": "Serial No",
					"serial_no": "EA-VPB-SN-0001",
					"item_code": self.item.name,
					"chassis_number": "EA-VPB-CHS-0001",
					"engine_number": "EA-VPB-ENG-0001",
					"vin_number": "EA-VPB-VIN-0001",
					"company": self.company,
				}
			).insert()

	# helpers

	def _quotation(self, submit=False, items=None):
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
				"items": items or [{"item_code": self.item.name, "qty": 1}],
			}
		).insert()
		if submit:
			qtn.submit()
		return qtn

	def _sales_order(self, items=None):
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
				"items": items
				or [
					{
						"item_code": self.item.name,
						"qty": 1,
						"delivery_date": add_days(today(), 7),
						"warehouse": self.warehouse,
					}
				],
			}
		)
		return so.insert()

	def _instalment(self, doc):
		doc.update(
			{
				"payment_method": "Instalment",
				"down_payment_type": "Amount",
				"down_payment_amount": 9000,
				"interest_rate": 7,
				"years_charged": "2",
				"first_cheque_date": add_days(today(), 60),
			}
		)
		return doc

	# tests

	def test_create_from_quotation_prefills_customer_vehicle_and_price(self):
		qtn = self._quotation()
		vpb = make_from_quotation(qtn.name)
		self.assertEqual(vpb.doctype, VPB)
		self.assertEqual(vpb.quotation, qtn.name)
		self.assertFalse(vpb.sales_order)
		self.assertEqual(vpb.customer, self.customer)
		self.assertEqual(vpb.customer_qid, "29900000001")
		self.assertEqual(vpb.item_code, self.item.name)
		self.assertEqual(flt(vpb.selling_price), 48000)
		self.assertEqual(vpb.sales_consultant, "Administrator")
		self._instalment(vpb).insert()
		self.assertTrue(vpb.name.startswith("VPB-"))
		self.assertEqual(vpb.vehicle_model, self.item.vehicle_model)
		self.assertEqual(vpb.vehicle_trim, self.item.vehicle_trim)
		self.assertEqual(vpb.exterior_color, "EA-VPB Black")
		self.assertEqual(vpb.interior_color, "EA-VPB Grey")
		self.assertEqual(vpb.model_year, "2026")
		self.assertEqual(flt(vpb.balance), 39000)
		self.assertEqual(flt(vpb.interest_amount), 5460)
		self.assertEqual(flt(vpb.total_with_interest), 44460)
		self.assertEqual(vpb.instalment_months, 24)
		self.assertEqual(flt(vpb.monthly_instalment), 1853)
		self.assertEqual(flt(vpb.total_deal_price), 53460)

	def test_direct_sales_order_without_quotation(self):
		so = self._sales_order()
		vpb = make_from_sales_order(so.name)
		self.assertEqual(vpb.sales_order, so.name)
		self.assertFalse(vpb.quotation)
		vpb.vin_number = "EA-VPB-VIN-0001"
		self._instalment(vpb).insert()
		self.assertEqual(vpb.serial_no, "EA-VPB-SN-0001")
		self.assertEqual(vpb.chassis_number, "EA-VPB-CHS-0001")
		self.assertEqual(vpb.engine_number, "EA-VPB-ENG-0001")
		self.assertEqual(flt(vpb.total_deal_price), 53460)
		vpb.submit()
		self.assertEqual(vpb.docstatus, 1)

	def test_sales_order_from_quotation_links_both(self):
		from erpnext.selling.doctype.quotation.quotation import make_sales_order

		qtn = self._quotation(submit=True)
		so = make_sales_order(qtn.name)
		so.delivery_date = add_days(today(), 7)
		so.set_warehouse = self.warehouse
		for row in so.items:
			row.delivery_date = so.delivery_date
			row.warehouse = self.warehouse
		so.insert()
		vpb = make_from_sales_order(so.name)
		self.assertEqual(vpb.sales_order, so.name)
		self.assertEqual(vpb.quotation, qtn.name)
		vpb.insert()
		self.assertEqual(flt(vpb.selling_price), 48000)

	def test_cash_clears_instalment_fields(self):
		qtn = self._quotation()
		vpb = self._instalment(make_from_quotation(qtn.name))
		vpb.payment_method = "Cash"
		vpb.insert()
		self.assertEqual(flt(vpb.balance), 39000)
		self.assertEqual(flt(vpb.total_deal_price), 48000)
		for fieldname in ("interest_rate", "instalment_months", "loan_amount", "monthly_instalment"):
			self.assertFalse(flt(vpb.get(fieldname)), fieldname)
		self.assertFalse(vpb.years_charged)
		self.assertFalse(vpb.first_cheque_date)

	def test_percentage_down_payment_on_document(self):
		qtn = self._quotation()
		vpb = self._instalment(make_from_quotation(qtn.name))
		vpb.down_payment_type = "Percentage"
		vpb.down_payment_percent = 18.75
		vpb.down_payment_amount = 1
		vpb.insert()
		self.assertEqual(flt(vpb.down_payment_amount), 9000)
		self.assertEqual(flt(vpb.total_deal_price), 53460)

	def test_remark_and_free_services_do_not_change_totals(self):
		qtn = self._quotation()
		vpb = self._instalment(make_from_quotation(qtn.name))
		vpb.update(
			{
				"remark": "Offer: 3 months paid by Elaf",
				"free_registration": 1,
				"registration_note": "1 year free",
				"free_service": 1,
				"service_note": "2 yrs or 35k km",
			}
		)
		vpb.insert()
		self.assertEqual(flt(vpb.monthly_instalment), 1853)
		self.assertEqual(flt(vpb.total_deal_price), 53460)

	def test_five_year_option_on_document(self):
		qtn = self._quotation()
		vpb = self._instalment(make_from_quotation(qtn.name))
		vpb.years_charged = "5"
		vpb.insert()
		self.assertEqual(flt(vpb.interest_amount), 13650)
		self.assertEqual(flt(vpb.monthly_instalment), 878)

	def test_validations(self):
		qtn = self._quotation()

		def fresh():
			return self._instalment(make_from_quotation(qtn.name))

		vpb = fresh()
		vpb.down_payment_amount = 50000
		self.assertRaises(frappe.ValidationError, vpb.insert)

		vpb = fresh()
		vpb.down_payment_amount = -1
		self.assertRaises(frappe.ValidationError, vpb.insert)

		vpb = fresh()
		vpb.down_payment_type = "Percentage"
		vpb.down_payment_percent = 120
		self.assertRaises(frappe.ValidationError, vpb.insert)

		vpb = fresh()
		vpb.years_charged = "6"
		self.assertRaises(frappe.ValidationError, vpb.insert)

		vpb = fresh()
		vpb.years_charged = None
		self.assertRaises(frappe.ValidationError, vpb.insert)

		vpb = fresh()
		vpb.quotation = None
		self.assertRaises(frappe.ValidationError, vpb.insert)

		vpb = fresh()
		vpb.item_code = self.part.name
		self.assertRaises(frappe.ValidationError, vpb.insert)

		vpb = fresh()
		vpb.payment_method = "Bank"
		self.assertRaises(frappe.ValidationError, vpb.insert)

	def test_hidden_serial_no_must_belong_to_item(self):
		other = _make_item("EA-VPB-OTHER", has_serial_no=1)
		if not frappe.db.exists("Serial No", "EA-VPB-SN-OTHER"):
			frappe.get_doc(
				{
					"doctype": "Serial No",
					"serial_no": "EA-VPB-SN-OTHER",
					"item_code": other.name,
					"company": self.company,
				}
			).insert()
		vpb = self._instalment(make_from_quotation(self._quotation().name))
		vpb.serial_no = "EA-VPB-SN-OTHER"
		self.assertRaises(frappe.ValidationError, vpb.insert)

	def test_first_vehicle_row_is_picked(self):
		qtn = self._quotation(
			items=[{"item_code": self.part.name, "qty": 1}, {"item_code": self.item.name, "qty": 1}]
		)
		details = get_source_details(quotation=qtn.name)
		self.assertEqual(details["item_code"], self.item.name)
		self.assertEqual(flt(details["selling_price"]), 48000)
		# The user may pick another row
		details = get_source_details(quotation=qtn.name, item_code=self.part.name)
		self.assertEqual(flt(details["selling_price"]), 150)

	def test_cancelled_source_is_rejected(self):
		qtn = self._quotation(submit=True)
		qtn.cancel()
		self.assertRaises(frappe.ValidationError, make_from_quotation, qtn.name)

	def test_connections_dashboards(self):
		q = get_quotation_data({"fieldname": "prevdoc_docname", "transactions": []})
		self.assertEqual(q["non_standard_fieldnames"][VPB], "quotation")
		self.assertTrue(any(VPB in g["items"] for g in q["transactions"]))
		s = get_sales_order_data({"fieldname": "sales_order", "transactions": []})
		self.assertEqual(s["non_standard_fieldnames"][VPB], "sales_order")
		self.assertIn(VPB, frappe.get_meta("Quotation").get_dashboard_data()["non_standard_fieldnames"])
		self.assertIn(VPB, frappe.get_meta("Sales Order").get_dashboard_data()["non_standard_fieldnames"])

	def test_meta_and_print_format(self):
		meta = frappe.get_meta(VPB)
		self.assertTrue(meta.is_submittable)
		self.assertEqual(meta.get_field("payment_method").options.split("\n"), ["Cash", "Instalment"])
		self.assertEqual(
			[o for o in meta.get_field("years_charged").options.split("\n") if o], ["1", "2", "3", "4", "5"]
		)
		self.assertIsNone(meta.get_field("discount"))
		months = meta.get_field("instalment_months")
		self.assertTrue(months.read_only)
		self.assertFalse(months.mandatory_depends_on)
		for fieldname in ("interest_rate", "years_charged"):
			df = meta.get_field(fieldname)
			self.assertEqual(df.depends_on, "eval:doc.payment_method=='Instalment'")
			self.assertEqual(df.mandatory_depends_on, "eval:doc.payment_method=='Instalment'")
		self.assertTrue(frappe.db.exists("Print Format", VPB))
		self.assertEqual(meta.default_print_format, VPB)
		self.assertTrue(frappe.get_meta("Customer").get_field("qid"))

	def test_print_format_renders(self):
		vpb = self._instalment(make_from_quotation(self._quotation().name)).insert()
		html = frappe.get_print(VPB, vpb.name, print_format=VPB)
		self.assertIn("NEW VEHICLE PRICE BREAKDOWN FORM", html)
		self.assertIn("DOCUMENT CHECKLIST", html)
		self.assertIn("53,460", html)

	def test_create_buttons_and_hooks(self):
		from erpcloud_elafauto import hooks

		self.assertEqual(hooks.doctype_js["Sales Order"], "public/js/sales_order.js")
		for name, method in (
			("quotation.js", "make_from_quotation"),
			("sales_order.js", "make_from_sales_order"),
		):
			js = (APP / "public" / "js" / name).read_text()
			self.assertIn('__("Vehicle Price Breakdown")', js)
			self.assertIn('__("Create")', js)
			self.assertIn(method, js)
		self.assertIn("Quotation", hooks.override_doctype_dashboards)
		self.assertIn("Sales Order", hooks.override_doctype_dashboards)


	# ---- 15.1.1: layout, vehicle IDs, VIN picker, customer details -------------------------------------

	def _reserve(self, so, serial_no, status="Reserved"):
		"""A Stock Reservation Entry for the Sales Order row, written directly (unit-test fixture)."""
		sre = frappe.get_doc(
			{
				"doctype": "Stock Reservation Entry",
				"item_code": self.item.name,
				"warehouse": self.warehouse,
				"voucher_type": "Sales Order",
				"voucher_no": so.name,
				"voucher_detail_no": so.items[0].name,
				"company": self.company,
				"stock_uom": self.uom,
				"reserved_qty": 1,
				"voucher_qty": 1,
				"status": status,
				"has_serial_no": 1,
				"reservation_based_on": "Serial and Batch",
				"docstatus": 1,
				"sb_entries": [{"serial_no": serial_no, "qty": 1, "warehouse": self.warehouse}],
			}
		)
		sre.db_insert()
		for child in sre.sb_entries:
			child.parent, child.parenttype, child.parentfield = sre.name, sre.doctype, "sb_entries"
			child.db_insert()
		return sre

	def _unit(self, serial_no, vin, **values):
		doc = {
			"doctype": "Serial No",
			"serial_no": serial_no,
			"item_code": self.item.name,
			"company": self.company,
			"vin_number": vin,
			"chassis_number": f"CHS-{serial_no}",
			"engine_number": f"ENG-{serial_no}",
		}
		doc.update(values)
		name = frappe.get_doc(doc).insert().name
		frappe.db.set_value("Serial No", name, {"status": "Active", "warehouse": self.warehouse})
		return name

	def test_top_section_layout_and_naming_series(self):
		meta = frappe.get_meta(VPB)
		order = [f.fieldname for f in meta.fields]
		first_break = order.index("column_break_header")
		second_break = order.index("column_break_header2")
		left = [f for f in order[:first_break] if not meta.get_field(f).hidden]
		centre = order[first_break + 1 : second_break]
		right = [f for f in order[second_break + 1 : order.index("customer_section")] if not meta.get_field(f).hidden and f != "amended_from"]
		self.assertEqual(left, ["naming_series", "customer", "mobile_no", "customer_qid"])
		self.assertEqual(centre, ["quotation", "sales_order"])
		self.assertEqual(right, ["date", "company", "sales_consultant"])
		series = meta.get_field("naming_series")
		self.assertEqual(series.options, "VPB-.YYYY.-.#####")
		self.assertTrue(series.reqd)
		# the customer appears once in the first section
		self.assertTrue(meta.get_field("customer_name").hidden)
		self.assertEqual(meta.title_field, "customer_name")

	def test_total_amount_due_is_gone_and_balance_stays(self):
		meta = frappe.get_meta(VPB)
		self.assertIsNone(meta.get_field("total_amount_due"))
		self.assertTrue(meta.get_field("balance"))
		for name in ("vehicle_price_breakdown.py", "vehicle_price_breakdown.js"):
			text = (APP / "erpcloud_elafauto" / "doctype" / "vehicle_price_breakdown" / name).read_text()
			self.assertNotIn("total_amount_due", text)
		pf = (APP / "erpcloud_elafauto" / "print_format" / "vehicle_price_breakdown" / "vehicle_price_breakdown.json").read_text()
		self.assertNotIn("total_amount_due", pf)

	def test_sales_consultant_shows_full_name(self):
		meta = frappe.get_meta("User")
		self.assertEqual(meta.title_field, "full_name")
		self.assertTrue(meta.show_title_field_in_link)
		self.assertTrue(frappe.db.exists("Property Setter", "User-main-show_title_field_in_link"))
		df = frappe.get_meta(VPB).get_field("sales_consultant")
		self.assertEqual((df.fieldtype, df.options, df.default), ("Link", "User", "__user"))

	def test_vehicle_fields_and_hidden_serial_no(self):
		meta = frappe.get_meta(VPB)
		self.assertTrue(meta.get_field("serial_no").hidden)
		order = [f.fieldname for f in meta.fields]
		self.assertEqual(order[order.index("vin_number") : order.index("vin_number") + 3], ["vin_number", "engine_number", "chassis_number"])
		self.assertEqual(
			[meta.get_field(f).label for f in ("vin_number", "engine_number", "chassis_number")],
			["VIN", "Engine Number", "Chassis Number"],
		)
		for f in ("vin_number", "engine_number", "chassis_number"):
			self.assertFalse(meta.get_field(f).read_only)
			self.assertFalse(meta.get_field(f).hidden)

	def test_sales_order_with_reservation_fills_vin_engine_chassis(self):
		self._unit("EA-VPB-R1", "VIN-RES-1")
		so = self._sales_order()
		self._reserve(so, "EA-VPB-R1")
		vpb = make_from_sales_order(so.name)
		self.assertEqual(
			(vpb.vin_number, vpb.engine_number, vpb.chassis_number, vpb.serial_no),
			("VIN-RES-1", "ENG-EA-VPB-R1", "CHS-EA-VPB-R1", "EA-VPB-R1"),
		)
		self._instalment(vpb).insert()
		self.assertEqual(vpb.serial_no, "EA-VPB-R1")
		# still changeable while Draft
		vpb.engine_number = "ENG-CHANGED"
		vpb.save()
		self.assertEqual(vpb.engine_number, "ENG-CHANGED")

	def test_cancelled_or_delivered_reservation_is_ignored(self):
		self._unit("EA-VPB-R2", "VIN-RES-2")
		so = self._sales_order()
		self._reserve(so, "EA-VPB-R2", status="Cancelled")
		self.assertEqual(find_vehicle_ids(sales_order=so.name), {})

	def test_without_reservation_data_entry_is_the_fallback(self):
		so = self._sales_order()
		vpb = make_from_sales_order(so.name)
		self.assertFalse(vpb.vin_number or vpb.engine_number or vpb.chassis_number or vpb.serial_no)
		vpb.vin_number, vpb.engine_number, vpb.chassis_number = "TYPED-VIN", "TYPED-ENG", "TYPED-CHS"
		self._instalment(vpb).insert()
		self.assertEqual((vpb.vin_number, vpb.engine_number, vpb.chassis_number), ("TYPED-VIN", "TYPED-ENG", "TYPED-CHS"))
		self.assertFalse(vpb.serial_no)

	def test_row_serial_no_fallback_helper(self):
		self.assertEqual(_row_serial_no(frappe._dict(serial_no="A1\nA2")), "A1")
		self.assertIsNone(_row_serial_no(frappe._dict(item_code="x")))
		self.assertIsNone(_row_serial_no(None))

	def test_vin_picker_lists_only_available_units_by_vin(self):
		self._unit("EA-VPB-P1", "VIN-PICK-1")
		self._unit("EA-VPB-P2", "VIN-PICK-2")
		self._unit("EA-VPB-P3", "VIN-PICK-3")  # reserved for another Sales Order
		self._unit("EA-VPB-P4", "VIN-PICK-4")  # delivered
		self._unit("EA-VPB-P5", "VIN-PICK-5")  # used on a submitted breakdown
		frappe.db.set_value("Serial No", "EA-VPB-P4", "status", "Delivered")
		other = self._sales_order()
		self._reserve(other, "EA-VPB-P3")
		used = make_from_sales_order(self._sales_order().name)
		used.vin_number = "VIN-PICK-5"
		used.insert()
		used.submit()
		qtn = self._quotation()
		options = get_vin_options(self.item.name, quotation=qtn.name)
		vins = [o["value"] for o in options]
		self.assertIn("VIN-PICK-1", vins)
		self.assertIn("VIN-PICK-2", vins)
		for gone in ("VIN-PICK-3", "VIN-PICK-4", "VIN-PICK-5"):
			self.assertNotIn(gone, vins)
		first = next(o for o in options if o["value"] == "VIN-PICK-1")
		self.assertEqual(first["label"], "VIN-PICK-1")
		self.assertIn("CHS-EA-VPB-P1", first["description"])

	def test_vin_picker_needs_stock_in_a_warehouse(self):
		self._unit("EA-VPB-P6", "VIN-PICK-6")
		frappe.db.set_value("Serial No", "EA-VPB-P6", "warehouse", None)
		qtn = self._quotation()
		self.assertNotIn("VIN-PICK-6", [o["value"] for o in get_vin_options(self.item.name, quotation=qtn.name)])

	def test_picking_a_vin_from_a_quotation_fills_engine_chassis_and_serial(self):
		self._unit("EA-VPB-Q1", "VIN-Q-1")
		qtn = self._quotation()
		vpb = make_from_quotation(qtn.name)
		self.assertFalse(vpb.vin_number)
		self.assertEqual(get_vehicle_by_vin(self.item.name, "VIN-Q-1")["serial_no"], "EA-VPB-Q1")
		vpb.vin_number = "VIN-Q-1"
		self._instalment(vpb).insert()
		self.assertEqual((vpb.engine_number, vpb.chassis_number, vpb.serial_no), ("ENG-EA-VPB-Q1", "CHS-EA-VPB-Q1", "EA-VPB-Q1"))
		# picking another VIN switches the unit
		self._unit("EA-VPB-Q2", "VIN-Q-2")
		vpb.vin_number = "VIN-Q-2"
		vpb.save()
		self.assertEqual((vpb.engine_number, vpb.serial_no), ("ENG-EA-VPB-Q2", "EA-VPB-Q2"))
		# a VIN that is not in stock is kept as typed and drops the unit link
		vpb.vin_number = "NOT-IN-STOCK"
		vpb.save()
		self.assertFalse(vpb.serial_no)
		self.assertEqual(vpb.vin_number, "NOT-IN-STOCK")

	def test_same_unit_cannot_be_on_two_submitted_breakdowns(self):
		self._unit("EA-VPB-D1", "VIN-DUP-1")
		first = make_from_quotation(self._quotation().name)
		first.vin_number = "VIN-DUP-1"
		self._instalment(first).insert()
		first.submit()
		second = make_from_quotation(self._quotation().name)
		second.vin_number = "VIN-DUP-1"
		self._instalment(second).insert()
		self.assertRaises(frappe.ValidationError, second.submit)

	def test_customer_without_qid_and_mobile_gets_them_from_the_breakdown(self):
		frappe.db.set_value("Customer", self.customer, {"qid": None, "mobile_no": None, "customer_primary_contact": None})
		qtn = self._quotation()
		vpb = make_from_quotation(qtn.name)
		self.assertFalse(vpb.customer_qid or vpb.mobile_no)
		vpb.onload()
		self.assertEqual(vpb.get_onload("customer_has_qid"), 0)
		self.assertEqual(vpb.get_onload("customer_has_mobile"), 0)
		vpb.customer_qid, vpb.mobile_no = "29911111111", "55512345"
		self._instalment(vpb).insert()
		cust = frappe.db.get_value("Customer", self.customer, ["qid", "mobile_no", "customer_primary_contact"], as_dict=True)
		self.assertEqual(cust.qid, "29911111111")
		self.assertEqual(cust.mobile_no, "55512345")
		self.assertTrue(cust.customer_primary_contact)
		self.assertEqual(frappe.db.get_value("Contact", cust.customer_primary_contact, "mobile_no"), "55512345")
		# saving again keeps typed values (not blanked by the empty-source rule)
		vpb.reload()
		vpb.save()
		self.assertEqual((vpb.customer_qid, vpb.mobile_no), ("29911111111", "55512345"))

	def test_existing_customer_values_are_used_and_never_overwritten(self):
		frappe.db.set_value("Customer", self.customer, {"qid": "29900000001"})
		qtn = self._quotation()
		vpb = make_from_quotation(qtn.name)
		self.assertEqual(vpb.customer_qid, "29900000001")
		vpb.customer_qid = "99999999999"
		self._instalment(vpb).insert()
		self.assertEqual(vpb.customer_qid, "29900000001")  # the Customer wins
		self.assertEqual(frappe.db.get_value("Customer", self.customer, "qid"), "29900000001")
		vpb.onload()
		self.assertEqual(vpb.get_onload("customer_has_qid"), 1)

	def test_existing_mobile_is_not_overwritten(self):
		frappe.db.set_value("Customer", self.customer, {"mobile_no": "50000001"})
		qtn = self._quotation()
		vpb = make_from_quotation(qtn.name)
		self.assertEqual(vpb.mobile_no, "50000001")
		vpb.mobile_no = "59999999"
		self._instalment(vpb).insert()
		self.assertEqual(frappe.db.get_value("Customer", self.customer, "mobile_no"), "50000001")

	def test_instalment_months_follow_years_and_cannot_be_typed(self):
		qtn = self._quotation()
		for years, months in (("1", 12), ("2", 24), ("3", 36), ("4", 48), ("5", 60)):
			vpb = self._instalment(make_from_quotation(qtn.name))
			vpb.years_charged = years
			vpb.instalment_months = 7  # a typed value is ignored
			vpb.insert()
			self.assertEqual(vpb.instalment_months, months)
			total = flt(vpb.total_with_interest)
			self.assertEqual(flt(vpb.monthly_instalment), float(int(total / months + 0.5)))
		# 3 years: 39,000 + 39,000 x 7% x 3 = 47,190 / 36 = 1,310.83 -> 1,311
		vpb = self._instalment(make_from_quotation(qtn.name))
		vpb.years_charged = "3"
		vpb.insert()
		self.assertEqual(flt(vpb.total_with_interest), 47190)
		self.assertEqual(flt(vpb.monthly_instalment), 1311)
		self.assertEqual(flt(vpb.rounding_difference), 6)

	def test_months_cleared_for_cash_and_js_uses_twelve_times_years(self):
		vpb = self._instalment(make_from_quotation(self._quotation().name))
		vpb.payment_method = "Cash"
		vpb.insert()
		self.assertFalse(vpb.instalment_months)
		js = (APP / "erpcloud_elafauto" / "doctype" / "vehicle_price_breakdown" / "vehicle_price_breakdown.js").read_text()
		self.assertIn("cint(doc.years_charged) * 12", js)
