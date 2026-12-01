# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, cstr

from erpnext.stock.doctype.serial_no.serial_no import get_serial_nos

from erpcloud_elafauto.serial_no_validation import UNIQUE_FIELDS

DETAILS_FIELD = "vehicle_details"
DETAILS_DOCTYPE = "Purchase Receipt Vehicle Detail"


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


def _detail_rows(item):
	return list(item.get(DETAILS_FIELD) or [])


def _detail_serial(row):
	return cstr(row.get("serial_no") if not isinstance(row, dict) else row.get("serial_no")).strip()


def load_vehicle_details(doc, method=None):
	"""Load nested vehicle-detail rows (Frappe does not fetch child-of-child automatically)."""
	if not getattr(doc, "meta", None) or not doc.meta.get_field("items"):
		return
	for item in doc.get("items") or []:
		if not item.name:
			item.set(DETAILS_FIELD, item.get(DETAILS_FIELD) or [])
			continue
		# Keep in-memory rows (e.g. unsaved form payload) if already present
		if item.get(DETAILS_FIELD):
			continue
		rows = frappe.get_all(
			DETAILS_DOCTYPE,
			filters={
				"parent": item.name,
				"parenttype": "Purchase Receipt Item",
				"parentfield": DETAILS_FIELD,
			},
			fields=["name", "serial_no", "vin_number", "chassis_number", "engine_number", "idx"],
			order_by="idx",
		)
		item.set(DETAILS_FIELD, rows)


def onload(doc, method=None):
	load_vehicle_details(doc)


def _normalize_details(item):
	docs = []
	for idx, row in enumerate(_detail_rows(item), start=1):
		if isinstance(row, Document):
			d = row
		else:
			data = dict(row)
			data["doctype"] = DETAILS_DOCTYPE
			d = frappe.get_doc(data)
		d.parent = item.name
		d.parenttype = "Purchase Receipt Item"
		d.parentfield = DETAILS_FIELD
		d.idx = idx
		if d.get("serial_no"):
			d.serial_no = cstr(d.serial_no).strip()
		for field, _label in UNIQUE_FIELDS:
			if d.get(field):
				d.set(field, cstr(d.get(field)).strip())
		docs.append(d)
	item.set(DETAILS_FIELD, docs)
	return docs


def persist_vehicle_details(doc, method=None):
	"""Save nested vehicle-detail rows under each Purchase Receipt Item."""
	if doc.flags.get("in_vehicle_details_persist"):
		return
	if not frappe.db.exists("DocType", DETAILS_DOCTYPE):
		return
	doc.flags.in_vehicle_details_persist = True
	try:
		for item in doc.get("items") or []:
			if not item.name:
				continue
			_normalize_details(item)
			item.update_child_table(DETAILS_FIELD)
	finally:
		doc.flags.in_vehicle_details_persist = False


def sync_serial_field_from_details(item):
	"""Keep the standard Serial No field in sync with the vehicle-detail rows."""
	serials = [_detail_serial(d) for d in _detail_rows(item) if _detail_serial(d)]
	if not serials:
		return
	item.serial_no = "\n".join(serials)
	item.use_serial_batch_fields = 1


def validate(doc, method=None):
	# Sync typed serials onto the item row so drafts and submit use the same list.
	for item in doc.get("items") or []:
		if _detail_rows(item):
			_normalize_details(item)
			sync_serial_field_from_details(item)


def before_submit(doc, method=None):
	load_vehicle_details(doc)
	_validate_vehicle_details_for_submit(doc)


def _validate_vehicle_details_for_submit(doc):
	seen_serials = {}
	seen_ids = {field: {} for field, _label in UNIQUE_FIELDS}

	for item in doc.get("items") or []:
		if not is_vehicle_item(item.item_code):
			continue
		_normalize_details(item)
		sync_serial_field_from_details(item)
		serials = get_row_serial_nos(item)
		details = { _detail_serial(d): d for d in _detail_rows(item) if _detail_serial(d) }

		if len(details) != len(_detail_rows(item)):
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
			blank = [
				label
				for field, label in UNIQUE_FIELDS
				if not cstr(d.get(field)).strip()
			]
			if blank:
				frappe.throw(
					_("Row {0}, Serial No {1}: enter {2}.").format(
						item.idx, serial, ", ".join(blank)
					)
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
	load_vehicle_details(doc)
	for item in doc.get("items") or []:
		if not is_vehicle_item(item.item_code):
			continue
		for d in _detail_rows(item):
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
