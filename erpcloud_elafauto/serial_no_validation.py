# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe
from frappe import _

UNIQUE_FIELDS = (
	("vin_number", "VIN Number"),
	("chassis_number", "Chassis Number"),
	("engine_number", "Engine Number"),
)


def validate_unique_identifiers(doc, method=None):
	"""Enforce unique VIN, Chassis Number, and Engine Number on Serial No.

	Custom Field unique=1 also adds a unique index. This hook:
	- treats blank values as empty (so more than one Serial No may leave them unset)
	- raises a clear ValidationError before the database unique index
	"""
	for fieldname, label in UNIQUE_FIELDS:
		value = (doc.get(fieldname) or "").strip()
		if not value:
			doc.set(fieldname, None)
			continue
		doc.set(fieldname, value)
		existing = frappe.db.exists(
			"Serial No",
			{fieldname: value, "name": ("!=", doc.name or "")},
		)
		if existing:
			frappe.throw(
				_("{0} {1} is already used on Serial No {2}.").format(label, value, existing)
			)
