# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import math

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.mapper import get_mapped_doc
from frappe.utils import cint, flt

PAYMENT_CASH = "Cash"
PAYMENT_INSTALMENT = "Instalment"
YEARS_CHARGED_OPTIONS = ("1", "2", "3", "5")

INSTALMENT_FIELDS = (
	"interest_rate",
	"years_charged",
	"instalment_months",
	"first_cheque_date",
	"loan_amount",
	"interest_amount",
	"total_with_interest",
	"monthly_instalment",
	"rounding_difference",
)


def calculate_breakdown(
	selling_price,
	down_payment_type="Amount",
	down_payment_amount=0,
	down_payment_percent=0,
	payment_method=PAYMENT_CASH,
	interest_rate=0,
	years_charged=0,
	instalment_months=0,
	precision=2,
):
	"""Price breakdown with flat interest per year.

	Returns a dict of the calculated values. The remark and free services never
	take part in this calculation.
	"""
	selling_price = flt(selling_price, precision)
	if down_payment_type == "Percentage":
		down_payment_percent = flt(down_payment_percent)
		down_payment_amount = flt(selling_price * down_payment_percent / 100.0, precision)
	else:
		down_payment_amount = flt(down_payment_amount, precision)
		down_payment_percent = (
			flt(down_payment_amount * 100.0 / selling_price, 6) if selling_price else 0.0
		)

	balance = flt(selling_price - down_payment_amount, precision)
	out = {
		"down_payment_amount": down_payment_amount,
		"down_payment_percent": down_payment_percent,
		"balance": balance,
		"total_amount_due": balance,
		"loan_amount": 0.0,
		"interest_amount": 0.0,
		"total_with_interest": 0.0,
		"monthly_instalment": 0.0,
		"rounding_difference": 0.0,
		"total_deal_price": selling_price,
	}
	if payment_method != PAYMENT_INSTALMENT:
		return out

	loan_amount = balance
	interest_amount = flt(loan_amount * flt(interest_rate) / 100.0 * cint(years_charged), precision)
	total_with_interest = flt(loan_amount + interest_amount, precision)
	months = cint(instalment_months)
	monthly_instalment = (
		flt(round_half_up(total_with_interest / months), precision) if months > 0 else 0.0
	)
	rounding_difference = (
		flt(monthly_instalment * months - total_with_interest, precision) if months > 0 else 0.0
	)
	out.update(
		{
			"loan_amount": loan_amount,
			"interest_amount": interest_amount,
			"total_with_interest": total_with_interest,
			"monthly_instalment": monthly_instalment,
			"rounding_difference": rounding_difference,
			"total_deal_price": flt(total_with_interest + down_payment_amount, precision),
		}
	)
	return out


def round_half_up(value):
	"""Round to a whole currency unit, halves away from zero (1234.5 -> 1235)."""
	value = flt(value)
	return math.copysign(math.floor(abs(value) + 0.5), value)


def _is_vehicle_item(item_code):
	if not item_code:
		return False
	values = frappe.db.get_value("Item", item_code, ["brand", "vehicle_model"], as_dict=True)
	return bool(values and (values.brand or values.vehicle_model))


def _source_doc(quotation=None, sales_order=None):
	"""The document the price and vehicle come from: Sales Order first, then Quotation."""
	if sales_order:
		return frappe.get_doc("Sales Order", sales_order)
	if quotation:
		return frappe.get_doc("Quotation", quotation)
	return None


def _pick_item_row(source, item_code=None, item_row=None):
	rows = list(source.get("items") or [])
	if not rows:
		return None
	if item_row:
		for row in rows:
			if row.name == item_row and (not item_code or row.item_code == item_code):
				return row
	if item_code:
		for row in rows:
			if row.item_code == item_code:
				return row
		return None
	for row in rows:
		if _is_vehicle_item(row.item_code):
			return row
	return rows[0]


def _quotation_of_sales_order(so):
	for row in so.get("items") or []:
		if row.get("prevdoc_docname"):
			return row.prevdoc_docname
	return None


def get_source_details_for(quotation=None, sales_order=None, item_code=None, item_row=None):
	source = _source_doc(quotation, sales_order)
	if not source:
		return {}
	if source.docstatus == 2:
		frappe.throw(_("{0} {1} is cancelled.").format(_(source.doctype), source.name))

	if source.doctype == "Quotation":
		if source.quotation_to != "Customer":
			frappe.throw(_("Quotation {0} is not for a Customer.").format(source.name))
		customer = source.party_name
	else:
		customer = source.customer

	cust = (
		frappe.db.get_value(
			"Customer",
			customer,
			["customer_name", "qid", "mobile_no", "email_id", "primary_address"],
			as_dict=True,
		)
		if customer
		else None
	) or frappe._dict()

	details = {
		"customer": customer,
		"customer_name": source.get("customer_name") or cust.customer_name,
		"customer_qid": cust.qid,
		"mobile_no": source.get("contact_mobile") or cust.mobile_no,
		"email_id": source.get("contact_email") or cust.email_id,
		"address_display": source.get("address_display") or cust.primary_address,
		"company": source.company,
		"currency": source.currency,
	}
	if source.doctype == "Sales Order" and not quotation:
		details["quotation"] = _quotation_of_sales_order(source)

	row = _pick_item_row(source, item_code=item_code, item_row=item_row)
	if row:
		details.update(
			{"item_code": row.item_code, "item_row": row.name, "selling_price": flt(row.rate)}
		)
	else:
		details.update({"item_row": None, "selling_price": 0})
	return details


@frappe.whitelist()
def get_source_details(quotation=None, sales_order=None, item_code=None):
	for doctype, name in (("Quotation", quotation), ("Sales Order", sales_order)):
		if name and not frappe.has_permission(doctype, "read", name):
			frappe.throw(
				_("You do not have permission to read {0} {1}.").format(_(doctype), name),
				frappe.PermissionError,
			)
	return get_source_details_for(quotation, sales_order, item_code)


@frappe.whitelist()
def get_vehicle_item_codes(quotation=None, sales_order=None):
	"""Item codes on the linked document, for the Vehicle field filter."""
	source = _source_doc(quotation, sales_order)
	if not source:
		return []
	if not frappe.has_permission(source.doctype, "read", source.name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	seen = []
	for row in source.get("items") or []:
		if row.item_code and row.item_code not in seen:
			seen.append(row.item_code)
	return seen


class VehiclePriceBreakdown(Document):
	def validate(self):
		self.validate_source()
		self.set_source_details()
		self.validate_serial_no()
		self.validate_payment_inputs()
		self.calculate()

	def before_submit(self):
		if not self.item_code:
			frappe.throw(_("Vehicle is required before submit."))

	def validate_source(self):
		if not self.quotation and not self.sales_order:
			frappe.throw(_("Set a Quotation or a Sales Order."))
		if self.quotation and self.sales_order:
			linked = {
				row.prevdoc_docname
				for row in frappe.get_doc("Sales Order", self.sales_order).items
				if row.get("prevdoc_docname")
			}
			if linked and self.quotation not in linked:
				frappe.throw(
					_("Sales Order {0} was not made from Quotation {1}.").format(
						self.sales_order, self.quotation
					)
				)

	def set_source_details(self):
		if self.docstatus != 0:
			return
		details = get_source_details_for(
			self.quotation, self.sales_order, self.item_code, self.item_row
		)
		if self.item_code and not details.get("item_row"):
			source = self.sales_order or self.quotation
			frappe.throw(_("Item {0} is not on {1}.").format(self.item_code, source))
		for key, value in details.items():
			if key == "quotation" and self.quotation:
				continue
			self.set(key, value)
		# Vehicle details follow the Item (fetch_from also runs on save, this keeps the rule explicit)
		if self.item_code:
			item = frappe.db.get_value(
				"Item",
				self.item_code,
				["brand", "vehicle_model", "vehicle_trim", "exterior_color", "interior_color", "model_year"],
				as_dict=True,
			)
			if item:
				self.update(item)

	def validate_serial_no(self):
		if not self.serial_no:
			self.chassis_number = None
			self.engine_number = None
			return
		sn = frappe.db.get_value(
			"Serial No", self.serial_no, ["item_code", "chassis_number", "engine_number"], as_dict=True
		)
		if not sn:
			frappe.throw(_("Serial No {0} does not exist.").format(self.serial_no))
		if self.item_code and sn.item_code != self.item_code:
			frappe.throw(
				_("Serial No {0} belongs to Item {1}, not {2}.").format(
					self.serial_no, sn.item_code, self.item_code
				)
			)
		self.chassis_number = sn.chassis_number
		self.engine_number = sn.engine_number

	def validate_payment_inputs(self):
		if self.payment_method not in (PAYMENT_CASH, PAYMENT_INSTALMENT):
			frappe.throw(_("Payment Method must be Cash or Instalment."))
		selling_price = flt(self.selling_price)
		if self.down_payment_type == "Percentage":
			pct = flt(self.down_payment_percent)
			if pct < 0 or pct > 100:
				frappe.throw(_("Down Payment % must be between 0 and 100."))
		else:
			amount = flt(self.down_payment_amount)
			if amount < 0:
				frappe.throw(_("Down Payment cannot be negative."))
			if amount > selling_price:
				frappe.throw(_("Down Payment cannot be more than the Cash Value."))

		if self.payment_method == PAYMENT_INSTALMENT:
			if flt(self.interest_rate) < 0:
				frappe.throw(_("Interest Rate cannot be negative."))
			if cstr_years(self.years_charged) not in YEARS_CHARGED_OPTIONS:
				frappe.throw(_("Years Charged must be 1, 2, 3 or 5."))
			if cint(self.instalment_months) <= 0:
				frappe.throw(_("Instalment Months must be more than 0."))
		else:
			for fieldname in INSTALMENT_FIELDS:
				self.set(fieldname, None)

	def calculate(self):
		precision = self.precision("balance") or 2
		values = calculate_breakdown(
			self.selling_price,
			down_payment_type=self.down_payment_type,
			down_payment_amount=self.down_payment_amount,
			down_payment_percent=self.down_payment_percent,
			payment_method=self.payment_method,
			interest_rate=self.interest_rate,
			years_charged=self.years_charged,
			instalment_months=self.instalment_months,
			precision=cint(precision),
		)
		if self.payment_method != PAYMENT_INSTALMENT:
			for key in INSTALMENT_FIELDS:
				values.pop(key, None)
		self.update(values)


def cstr_years(value):
	return str(cint(value)) if value not in (None, "") else ""


def _set_missing(source, target):
	target.run_method("set_source_details")
	target.run_method("calculate")


@frappe.whitelist()
def make_from_quotation(source_name, target_doc=None):
	def postprocess(source, target):
		target.quotation = source.name
		_set_missing(source, target)

	return get_mapped_doc(
		"Quotation",
		source_name,
		{
			"Quotation": {
				"doctype": "Vehicle Price Breakdown",
				"field_no_map": ["naming_series", "amended_from"],
			}
		},
		target_doc,
		postprocess,
		ignore_child_tables=True,
	)


@frappe.whitelist()
def make_from_sales_order(source_name, target_doc=None):
	def postprocess(source, target):
		target.sales_order = source.name
		target.quotation = _quotation_of_sales_order(source)
		_set_missing(source, target)

	return get_mapped_doc(
		"Sales Order",
		source_name,
		{
			"Sales Order": {
				"doctype": "Vehicle Price Breakdown",
				"field_no_map": ["naming_series", "amended_from"],
			}
		},
		target_doc,
		postprocess,
		ignore_child_tables=True,
	)
