# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import json
from pathlib import Path

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, flt, today

from erpcloud_elafauto.erpcloud_elafauto.doctype.vehicle_price_breakdown.vehicle_price_breakdown import (
	calculate_breakdown,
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
			instalment_months=36,
		)
		self.assertEqual(out["balance"], 39000)
		self.assertEqual(out["loan_amount"], 39000)
		self.assertEqual(out["interest_amount"], 5460)
		self.assertEqual(out["total_with_interest"], 44460)
		self.assertEqual(out["monthly_instalment"], 1235)
		self.assertEqual(out["rounding_difference"], 0)
		self.assertEqual(out["total_deal_price"], 53460)
		self.assertEqual(out["total_amount_due"], 39000)

	def test_cash(self):
		out = calculate_breakdown(48000, down_payment_amount=9000, payment_method="Cash")
		self.assertEqual(out["balance"], 39000)
		self.assertEqual(out["total_amount_due"], 39000)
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
			instalment_months=36,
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
			instalment_months=60,
		)
		# 39,000 x 7% x 5 = 13,650; 52,650 / 60 = 877.5 -> 878 (halves round up)
		self.assertEqual(out["interest_amount"], 13650)
		self.assertEqual(out["total_with_interest"], 52650)
		self.assertEqual(out["monthly_instalment"], 878)
		self.assertEqual(out["rounding_difference"], 30)
		self.assertEqual(out["total_deal_price"], 61650)

	def test_monthly_rounds_to_whole_unit(self):
		out = calculate_breakdown(
			10000, payment_method="Instalment", interest_rate=0, years_charged=1, instalment_months=3
		)
		self.assertEqual(out["monthly_instalment"], 3333)
		self.assertEqual(out["rounding_difference"], -1)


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
				"instalment_months": 36,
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
		self.assertEqual(flt(vpb.monthly_instalment), 1235)
		self.assertEqual(flt(vpb.total_deal_price), 53460)

	def test_direct_sales_order_without_quotation(self):
		so = self._sales_order()
		vpb = make_from_sales_order(so.name)
		self.assertEqual(vpb.sales_order, so.name)
		self.assertFalse(vpb.quotation)
		vpb.serial_no = "EA-VPB-SN-0001"
		self._instalment(vpb).insert()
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
		self.assertEqual(flt(vpb.total_amount_due), 39000)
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
		self.assertEqual(flt(vpb.monthly_instalment), 1235)
		self.assertEqual(flt(vpb.total_deal_price), 53460)

	def test_five_year_option_on_document(self):
		qtn = self._quotation()
		vpb = self._instalment(make_from_quotation(qtn.name))
		vpb.years_charged = "5"
		vpb.instalment_months = 60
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
		vpb.years_charged = "4"
		self.assertRaises(frappe.ValidationError, vpb.insert)

		vpb = fresh()
		vpb.interest_rate = None
		vpb.instalment_months = 0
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

	def test_serial_no_must_belong_to_item(self):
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
			[o for o in meta.get_field("years_charged").options.split("\n") if o], ["1", "2", "3", "5"]
		)
		self.assertIsNone(meta.get_field("discount"))
		for fieldname in ("interest_rate", "years_charged", "instalment_months"):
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
