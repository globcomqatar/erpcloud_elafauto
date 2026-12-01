# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, cstr

from erpnext.stock.doctype.serial_no.serial_no import get_serial_nos

from erpcloud_elafauto.serial_no_validation import UNIQUE_FIELDS

DETAILS_FIELD = "vehicle_details"
DETAILS_DOCTYPE = "Purchase Receipt Vehicle Detail"
ITEM_LINK_FIELD = "pr_detail"


def is_serial_item(item_code):
	if not item_code:
		return False
	return cint(frappe.db.get_value("Item", item_code, "has_serial_no"))


def is_vehicle_item(item_code):
	"""Serial-tracked item in the vehicle catalog (Brand or Model is set)."""
	if not item_code:
		return False
	vals = frappe.db.get_value(
		"Item", item_code, ["has_serial_no", "brand", "vehicle_model"], as_dict=True
	)
	if not vals or not cint(vals.has_serial_no):
		return False
	return bool(vals.brand or vals.vehicle_model)


def parse_serial_nos(value):
	return get_serial_nos(value) if value else []


def get_row_serial_nos(row):
	"""Serial numbers on a Purchase Receipt Item: serial field first, else the bundle."""
	serials = parse_serial_nos(row.get("serial_no"))
	if serials:
		return _unique_keep_order(serials)
	bundle = row.get("serial_and_batch_bundle")
	if not bundle:
		return []
	entries = frappe.get_all(
		"Serial and Batch Entry",
		filters={"parent": bundle, "serial_no": ["is", "set"]},
		fields=["serial_no", "idx"],
		order_by="idx",
	)
	return _unique_keep_order([e.serial_no for e in entries if e.serial_no])


def _unique_keep_order(values):
	seen = set()
	out = []
	for value in values:
		value = cstr(value).strip()
		if value and value not in seen:
			seen.add(value)
			out.append(value)
	return out


def _detail_serial(row):
	return cstr(row.get("serial_no")).strip()


def details_for_item(doc, item):
	"""Vehicle-detail rows on the Purchase Receipt that belong to this item row."""
	if not item or not item.name:
		return []
	rows = []
	for d in doc.get(DETAILS_FIELD) or []:
		if cstr(d.get(ITEM_LINK_FIELD)) == cstr(item.name):
			rows.append(d)
	return rows


def _normalize_details(doc):
	item_names = {cstr(i.name) for i in doc.get("items") or [] if i.name}
	for d in doc.get(DETAILS_FIELD) or []:
		if d.get("serial_no"):
			d.serial_no = cstr(d.serial_no).strip()
		for field, _label in UNIQUE_FIELDS:
			if d.get(field):
				d.set(field, cstr(d.get(field)).strip())
		link = cstr(d.get(ITEM_LINK_FIELD)).strip()
		if link:
			d.set(ITEM_LINK_FIELD, link)
		if link and item_names and link not in item_names:
			# stale pointer; leave it for validation to report if needed
			pass


def sync_serial_field_from_details(doc, item):
	"""Keep the standard Serial No field in sync with this item's vehicle-detail rows."""
	serials = [_detail_serial(d) for d in details_for_item(doc, item) if _detail_serial(d)]
	if not serials:
		return
	item.serial_no = "\n".join(serials)
	item.use_serial_batch_fields = 1


def validate(doc, method=None):
	_normalize_details(doc)
	for item in doc.get("items") or []:
		if details_for_item(doc, item):
			sync_serial_field_from_details(doc, item)


def before_submit(doc, method=None):
	_validate_vehicle_details_for_submit(doc)


def _validate_vehicle_details_for_submit(doc):
	seen_serials = {}
	seen_ids = {field: {} for field, _label in UNIQUE_FIELDS}

	for item in doc.get("items") or []:
		if not is_vehicle_item(item.item_code):
			continue
		sync_serial_field_from_details(doc, item)
		serials = get_row_serial_nos(item)
		item_details = details_for_item(doc, item)
		details = {_detail_serial(d): d for d in item_details if _detail_serial(d)}

		if len(details) != len(item_details):
			frappe.throw(
				_("Row {0}: each vehicle detail line must have a unique Serial No.").format(item.idx)
			)

		if not serials:
			frappe.throw(
				_("Row {0}: enter Serial No, VIN, Chassis and Engine in Vehicle Details before submit.").format(
					item.idx
				)
			)

		missing_serials = [s for s in serials if s not in details]
		if missing_serials:
			frappe.throw(
				_("Row {0}: Vehicle Details are missing for Serial No {1}.").format(
					item.idx, ", ".join(missing_serials)
				)
			)

		for serial in serials:
			d = details[serial]
			blank = [label for field, label in UNIQUE_FIELDS if not cstr(d.get(field)).strip()]
			if blank:
				frappe.throw(
					_("Row {0}, Serial No {1}: enter {2}.").format(item.idx, serial, ", ".join(blank))
				)

			if serial in seen_serials:
				frappe.throw(
					_("Serial No {0} is used more than once in this Purchase Receipt (rows {1} and {2}).").format(
						serial, seen_serials[serial], item.idx
					)
				)
			seen_serials[serial] = item.idx

			for field, label in UNIQUE_FIELDS:
				value = cstr(d.get(field)).strip()
				if value in seen_ids[field]:
					other_row, other_serial = seen_ids[field][value]
					frappe.throw(
						_("{0} {1} is used more than once in this Purchase Receipt (Serial No {2} and {3}).").format(
							label, value, other_serial, serial
						)
					)
				seen_ids[field][value] = (item.idx, serial)

				existing = frappe.db.get_value(
					"Serial No",
					{field: value, "name": ["!=", serial]},
					"name",
				)
				if existing:
					frappe.throw(
						_("{0} {1} is already used on Serial No {2}.").format(label, value, existing)
					)


def apply_vehicle_details_on_submit(doc, method=None):
	"""Write VIN / Chassis / Engine onto Serial Nos created by the receipt bundle."""
	for item in doc.get("items") or []:
		if not is_vehicle_item(item.item_code):
			continue
		for d in details_for_item(doc, item):
			serial = _detail_serial(d)
			if not serial:
				continue
			if not frappe.db.exists("Serial No", serial):
				frappe.throw(
					_("Serial No {0} was not created when submitting this Purchase Receipt.").format(serial)
				)
			sn = frappe.get_doc("Serial No", serial)
			for field, _label in UNIQUE_FIELDS:
				sn.set(field, cstr(d.get(field)).strip())
			sn.save()
