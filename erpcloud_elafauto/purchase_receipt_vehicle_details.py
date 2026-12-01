# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, cstr

from erpnext.stock.doctype.serial_no.serial_no import get_serial_nos

from erpcloud_elafauto.serial_no_validation import UNIQUE_FIELDS

# Purchase Receipt Item pasted columns -> Serial No field + short label
LINE_FIELDS = (
	("vin_numbers", "VIN", "vin_number"),
	("chassis_numbers", "Chassis", "chassis_number"),
	("engine_numbers", "Engine", "engine_number"),
)


def is_serial_item(item_code):
	if not item_code:
		return False
	return cint(frappe.db.get_value("Item", item_code, "has_serial_no"))


def parse_serial_nos(value):
	"""Same split as ERPNext v15 get_serial_nos (commas to newlines, strip, drop empties)."""
	return get_serial_nos(value) if value else []


def parse_pasted_lines(value):
	"""One value per line from a pasted Excel column.

	Converts CR / CRLF to LF, trims whitespace on each line, and drops only
	trailing empty lines (a final newline after paste). Mid-list or leading
	blank lines are kept so validation can reject them.
	"""
	text = cstr(value).replace("\r\n", "\n").replace("\r", "\n")
	if not text.strip():
		return []
	lines = [ln.strip() for ln in text.split("\n")]
	while lines and lines[-1] == "":
		lines.pop()
	return lines


def normalize_pasted_field(value):
	return "\n".join(parse_pasted_lines(value))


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


def _normalize_item_identifier_fields(item):
	for field, _label, _sn_field in LINE_FIELDS:
		raw = item.get(field)
		if raw is None or raw == "":
			continue
		item.set(field, normalize_pasted_field(raw))


def validate(doc, method=None):
	"""Trim pasted identifier columns. Completeness is enforced on before_submit."""
	for item in doc.get("items") or []:
		_normalize_item_identifier_fields(item)


def before_submit(doc, method=None):
	_validate_identifiers_for_submit(doc)


def _validate_identifiers_for_submit(doc):
	seen_values = {field: {} for field, _label, _sn in LINE_FIELDS}

	for item in doc.get("items") or []:
		if not is_serial_item(item.item_code):
			continue
		_normalize_item_identifier_fields(item)
		raw_serials = parse_serial_nos(item.get("serial_no"))
		if raw_serials and len(raw_serials) != len(set(raw_serials)):
			frappe.throw(
				_("Row {0}: Serial No is used more than once in this row.").format(item.idx)
			)
		serials = get_row_serial_nos(item)
		if not serials:
			frappe.throw(
				_("Row {0}: enter Serial No, VIN, Chassis and Engine before submit.").format(item.idx)
			)

		parsed = {}
		for field, label, _sn_field in LINE_FIELDS:
			lines = parse_pasted_lines(item.get(field))
			parsed[field] = lines
			if any(not line for line in lines):
				frappe.throw(
					_("Row {0}: {1} has a blank line. Enter one value per line, with no empty lines.").format(
						item.idx, label
					)
				)
			if len(lines) != len(serials):
				frappe.throw(
					_("Row {0}: {1} has {2} line(s) but there are {3} Serial No(s). Enter one {1} per Serial No, in the same order.").format(
						item.idx, label, len(lines), len(serials)
					)
				)
			counts = {}
			for line in lines:
				counts[line] = counts.get(line, 0) + 1
			dupes = [v for v, n in counts.items() if n > 1]
			if dupes:
				frappe.throw(
					_("Row {0}: {1} is used more than once in this row ({2}).").format(
						item.idx, label, ", ".join(dupes)
					)
				)

		for field, label, _sn_field in LINE_FIELDS:
			for line in parsed[field]:
				if line in seen_values[field]:
					other_row = seen_values[field][line]
					frappe.throw(
						_("{0} {1} is used more than once in this Purchase Receipt (rows {2} and {3}).").format(
							label, line, other_row, item.idx
						)
					)
				seen_values[field][line] = item.idx

				# VIN is required against existing Serial Nos; also check Chassis and Engine
				# so the existing unique hook does not fail mid-write on submit.
				existing = frappe.db.get_value(
					"Serial No",
					{_sn_field: line, "name": ["not in", serials]},
					"name",
				)
				if existing:
					frappe.throw(
						_("Row {0}: {1} {2} is already used on Serial No {3}.").format(
							item.idx, label, line, existing
						)
					)


def apply_vehicle_details_on_submit(doc, method=None):
	"""Write VIN / Chassis / Engine onto Serial Nos created by the receipt bundle."""
	for item in doc.get("items") or []:
		if not is_serial_item(item.item_code):
			continue
		serials = get_row_serial_nos(item)
		columns = {
			field: parse_pasted_lines(item.get(field)) for field, _label, _sn_field in LINE_FIELDS
		}
		for i, serial in enumerate(serials):
			if not frappe.db.exists("Serial No", serial):
				frappe.throw(
					_("Serial No {0} was not created when submitting this Purchase Receipt.").format(serial)
				)
			sn = frappe.get_doc("Serial No", serial)
			for field, _label, sn_field in LINE_FIELDS:
				values = columns[field]
				if i >= len(values):
					frappe.throw(
						_("Row {0}: {1} is missing a value for Serial No {2}.").format(
							item.idx, _label, serial
						)
					)
				sn.set(sn_field, values[i])
			sn.save()
