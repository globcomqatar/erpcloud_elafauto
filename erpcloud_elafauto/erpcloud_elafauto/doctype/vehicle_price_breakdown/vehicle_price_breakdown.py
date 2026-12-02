# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import math

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.mapper import get_mapped_doc
from frappe.utils import cint, cstr, flt

PAYMENT_CASH = "Cash"
PAYMENT_INSTALMENT = "Instalment"
YEARS_CHARGED_OPTIONS = ("1", "2", "3", "4", "5")
MONTHS_PER_YEAR = 12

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
	precision=2,
):
	"""Price breakdown with flat interest per year.

	The instalment period is always Years Charged x 12 months (never typed). Returns a dict of the calculated values. The remark and free services never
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
	months = cint(years_charged) * MONTHS_PER_YEAR
	monthly_instalment = (
		flt(round_half_up(total_with_interest / months), precision) if months > 0 else 0.0
	)
	rounding_difference = (
		flt(monthly_instalment * months - total_with_interest, precision) if months > 0 else 0.0
	)
	out.update(
		{
			"instalment_months": months,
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

	# Mobile and QID come from the Customer when it has them; otherwise they are typed on the breakdown
	# (an empty value here never blanks something already typed, see set_source_details).
	details = {
		"customer": customer,
		"customer_name": source.get("customer_name") or cust.customer_name,
		"customer_qid": cstr(cust.qid).strip() or None,
		"mobile_no": cstr(cust.mobile_no).strip() or cstr(source.get("contact_mobile")).strip() or None,
		"email_id": source.get("contact_email") or cust.email_id,
		"address_display": source.get("address_display") or cust.primary_address,
		"company": source.company,
		"currency": source.currency,
	}
	details["customer_has_qid"] = 1 if details["customer_qid"] else 0
	details["customer_has_mobile"] = 1 if cstr(cust.mobile_no).strip() else 0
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


VEHICLE_FIELDS = ("vin_number", "engine_number", "chassis_number")


def _first_serial(value):
	"""First serial number of a (possibly multi-line) Serial No value."""
	for line in cstr(value).replace("\r", "\n").split("\n"):
		line = line.strip()
		if line:
			return line
	return None


def _row_serial_no(row):
	"""Serial No typed on a document row, if that row has such a field."""
	if not row:
		return None
	return _first_serial(row.get("serial_no"))


def _reserved_serial_no(sales_order, row_name):
	"""Serial No reserved for a Sales Order row (Stock Reservation Entry, Serial and Batch based)."""
	if not (sales_order and row_name):
		return None
	reservations = frappe.get_all(
		"Stock Reservation Entry",
		filters={
			"voucher_type": "Sales Order",
			"voucher_no": sales_order,
			"voucher_detail_no": row_name,
			"docstatus": 1,
			"status": ["not in", ["Cancelled", "Delivered"]],
		},
		pluck="name",
		order_by="creation asc",
	)
	for reservation in reservations:
		entries = frappe.get_all(
			"Serial and Batch Entry",
			filters={"parent": reservation, "parenttype": "Stock Reservation Entry"},
			fields=["serial_no", "delivered_qty"],
			order_by="idx asc",
		)
		for entry in entries:
			if entry.serial_no and not flt(entry.delivered_qty):
				return entry.serial_no
	return None


def vehicle_ids_of_serial_no(serial_no):
	"""VIN, Engine Number and Chassis Number stored on a Serial No by this app."""
	values = frappe.db.get_value(
		"Serial No",
		serial_no,
		["name", "item_code", "vin_number", "engine_number", "chassis_number"],
		as_dict=True,
	)
	if not values:
		return {}
	return {
		"serial_no": values.name,
		"vin_number": cstr(values.vin_number).strip() or None,
		"engine_number": cstr(values.engine_number).strip() or None,
		"chassis_number": cstr(values.chassis_number).strip() or None,
	}


def find_vehicle_ids(quotation=None, sales_order=None, item_code=None, item_row=None):
	"""Vehicle IDs for the unit that belongs to the document, or {} when none is known.

	Order: Serial No reserved for the Sales Order row, then a Serial No on the Sales Order row, then a
	Serial No on the Quotation row. The Serial No gives VIN, Engine Number and Chassis Number.
	"""
	serial_no = None
	if sales_order:
		so = frappe.get_doc("Sales Order", sales_order)
		row = _pick_item_row(so, item_code=item_code, item_row=item_row)
		if row:
			serial_no = _reserved_serial_no(so.name, row.name) or _row_serial_no(row)
			item_code = item_code or row.item_code
		if not serial_no:
			quotation = quotation or _quotation_of_sales_order(so)
	if not serial_no and quotation:
		qtn = frappe.get_doc("Quotation", quotation)
		serial_no = _row_serial_no(_pick_item_row(qtn, item_code=item_code))
	if not serial_no:
		return {}
	ids = vehicle_ids_of_serial_no(serial_no)
	if ids and item_code and frappe.db.get_value("Serial No", serial_no, "item_code") != item_code:
		return {}
	return ids


def _used_serials_elsewhere(sales_order=None, vpb=None):
	"""Serial Nos already taken: on another submitted breakdown, or reserved for another Sales Order."""
	used = set(
		frappe.get_all(
			"Vehicle Price Breakdown",
			filters={"docstatus": 1, "serial_no": ["is", "set"], "name": ["!=", vpb or ""]},
			pluck="serial_no",
		)
	)
	reservations = frappe.get_all(
		"Stock Reservation Entry",
		filters={
			"docstatus": 1,
			"status": ["not in", ["Cancelled", "Delivered"]],
			"voucher_no": ["!=", sales_order or ""],
		},
		pluck="name",
	)
	if reservations:
		used.update(
			frappe.get_all(
				"Serial and Batch Entry",
				filters={"parent": ["in", reservations], "parenttype": "Stock Reservation Entry"},
				pluck="serial_no",
			)
		)
	used.discard(None)
	return used


@frappe.whitelist()
def get_vin_options(item_code, quotation=None, sales_order=None, vpb=None):
	"""In-stock units of the vehicle Item for the VIN picker, shown by VIN.

	Active Serial Nos that sit in a warehouse of the document's company and have a VIN, minus units
	already on another submitted breakdown or reserved for another Sales Order. Reads Serial No for
	the user once the linked Quotation / Sales Order is readable (consultants may not read stock).
	"""
	source = _source_doc(quotation, sales_order)
	if not source or not item_code:
		return []
	if not frappe.has_permission(source.doctype, "read", source.name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	rows = frappe.get_all(
		"Serial No",
		filters={
			"item_code": item_code,
			"status": "Active",
			"warehouse": ["is", "set"],
			"company": source.company,
			"vin_number": ["is", "set"],
		},
		fields=["name", "vin_number", "engine_number", "chassis_number", "warehouse"],
		order_by="vin_number asc",
		limit_page_length=200,
	)
	taken = _used_serials_elsewhere(sales_order, vpb)
	options = []
	for row in rows:
		if row.name in taken:
			continue
		details = [
			x
			for x in (
				_("Chassis {0}").format(row.chassis_number) if row.chassis_number else None,
				_("Engine {0}").format(row.engine_number) if row.engine_number else None,
				row.warehouse,
			)
			if x
		]
		options.append({"value": row.vin_number, "label": row.vin_number, "description": " | ".join(details)})
	return options


@frappe.whitelist()
def get_vehicle_by_vin(item_code, vin_number):
	"""Serial No, Engine Number and Chassis Number of the unit with this VIN (empty when none)."""
	vin_number = cstr(vin_number).strip()
	if not (item_code and vin_number):
		return {}
	serial_no = frappe.db.get_value("Serial No", {"item_code": item_code, "vin_number": vin_number}, "name")
	return vehicle_ids_of_serial_no(serial_no) if serial_no else {}


@frappe.whitelist()
def get_source_details(quotation=None, sales_order=None, item_code=None):
	for doctype, name in (("Quotation", quotation), ("Sales Order", sales_order)):
		if name and not frappe.has_permission(doctype, "read", name):
			frappe.throw(
				_("You do not have permission to read {0} {1}.").format(_(doctype), name),
				frappe.PermissionError,
			)
	details = get_source_details_for(quotation, sales_order, item_code)
	# Vehicle IDs of the reserved / recorded unit; empty when no unit is known (then the user picks or types)
	details["vehicle"] = find_vehicle_ids(
		quotation, sales_order, details.get("item_code"), details.get("item_row")
	)
	return details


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
	def onload(self):
		# Mobile and QID are typed on the breakdown only while the Customer has none
		values = (
			frappe.db.get_value("Customer", self.customer, ["qid", "mobile_no"], as_dict=True)
			if self.customer
			else None
		) or frappe._dict()
		self.set_onload("customer_has_qid", 1 if cstr(values.qid).strip() else 0)
		self.set_onload("customer_has_mobile", 1 if cstr(values.mobile_no).strip() else 0)

	def validate(self):
		self.validate_source()
		self.set_source_details()
		self.validate_vehicle_ids()
		self.validate_payment_inputs()
		self.calculate()

	def before_submit(self):
		if not self.item_code:
			frappe.throw(_("Vehicle is required before submit."))
		self.validate_vehicle_not_used()

	def on_update(self):
		self.update_customer_details()

	def validate_vehicle_not_used(self):
		"""One unit, one submitted breakdown."""
		for fieldname in ("serial_no", "vin_number"):
			value = self.get(fieldname)
			if not value:
				continue
			other = frappe.db.get_value(
				"Vehicle Price Breakdown",
				{"docstatus": 1, fieldname: value, "name": ["!=", self.name]},
				"name",
			)
			if other:
				frappe.throw(
					_("{0} {1} is already on submitted Vehicle Price Breakdown {2}.").format(
						self.meta.get_label(fieldname), frappe.bold(value), other
					)
				)

	def update_customer_details(self):
		"""Write QID and mobile typed here back to the Customer, only where the Customer has none."""
		if not self.customer:
			return
		customer = frappe.db.get_value(
			"Customer",
			self.customer,
			["qid", "mobile_no", "customer_primary_contact", "customer_name"],
			as_dict=True,
		)
		if not customer:
			return
		qid = cstr(self.customer_qid).strip()
		if qid and not cstr(customer.qid).strip():
			frappe.db.set_value("Customer", self.customer, "qid", qid)
		mobile = cstr(self.mobile_no).strip()
		if mobile and not cstr(customer.mobile_no).strip():
			add_customer_mobile(self.customer, customer, mobile)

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
		details.pop("customer_has_qid", None)
		details.pop("customer_has_mobile", None)
		for key, value in details.items():
			if key == "quotation" and self.quotation:
				continue
			# QID and mobile: the Customer wins when it has a value; otherwise keep what was typed
			if key in ("customer_qid", "mobile_no") and not value:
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

	def validate_vehicle_ids(self):
		"""VIN, Engine Number and Chassis Number are typed or picked; the Serial No link is kept hidden.

		A VIN that belongs to a Serial No of the vehicle Item resolves to that unit (hidden Serial No link,
		and its Engine / Chassis Number when they are blank or the VIN was just changed). Any other VIN
		is a manual entry.
		"""
		for fieldname in VEHICLE_FIELDS:
			self.set(fieldname, cstr(self.get(fieldname)).strip() or None)

		if self.vin_number and self.item_code:
			unit = get_vehicle_by_vin(self.item_code, self.vin_number)
			if unit:
				# A different VIN picked on a saved draft takes over the unit's IDs; otherwise only
				# blanks are filled, so Engine / Chassis edited by hand are kept
				switched = not self.is_new() and self.has_value_changed("vin_number")
				self.serial_no = unit["serial_no"]
				for fieldname in ("engine_number", "chassis_number"):
					if unit[fieldname] and (switched or not self.get(fieldname)):
						self.set(fieldname, unit[fieldname])
			elif self.serial_no and vehicle_ids_of_serial_no(self.serial_no).get("vin_number") != self.vin_number:
				self.serial_no = None

		if not self.serial_no:
			return
		unit = vehicle_ids_of_serial_no(self.serial_no)
		if not unit:
			frappe.throw(_("Serial No {0} does not exist.").format(self.serial_no))
		item_code = frappe.db.get_value("Serial No", self.serial_no, "item_code")
		if self.item_code and item_code != self.item_code:
			frappe.throw(
				_("Serial No {0} belongs to Item {1}, not {2}.").format(
					self.serial_no, item_code, self.item_code
				)
			)
		for fieldname in VEHICLE_FIELDS:
			if not self.get(fieldname):
				self.set(fieldname, unit.get(fieldname))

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
				frappe.throw(_("Years Charged must be 1, 2, 3, 4 or 5."))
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
	if not (target.vin_number or target.engine_number or target.chassis_number):
		ids = find_vehicle_ids(
			target.quotation if source.doctype == "Quotation" else None,
			target.sales_order,
			target.item_code,
			target.item_row,
		)
		for key, value in ids.items():
			target.set(key, value)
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


def add_customer_mobile(customer_name, customer, mobile):
	"""Give a Customer without a mobile number one, through its primary Contact.

	Customer.mobile_no is read-only: ERPNext fetches it from the primary Contact's primary mobile
	number. So the number is added to that Contact (created and linked as primary when the Customer has
	none), the same way ERPNext's own Customer.create_primary_contact does it.
	"""
	if customer.customer_primary_contact and frappe.db.exists("Contact", customer.customer_primary_contact):
		contact = frappe.get_doc("Contact", customer.customer_primary_contact)
		contact.add_phone(mobile, is_primary_mobile_no=True)
		contact.save(ignore_permissions=True)
	else:
		contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": customer.customer_name or customer_name,
				"is_primary_contact": 1,
				"links": [{"link_doctype": "Customer", "link_name": customer_name}],
			}
		)
		contact.add_phone(mobile, is_primary_mobile_no=True)
		contact.insert(ignore_permissions=True)
	frappe.db.set_value(
		"Customer", customer_name, {"customer_primary_contact": contact.name, "mobile_no": mobile}
	)
