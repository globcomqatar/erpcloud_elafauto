# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe
from frappe import _


def validate_vehicle_links(doc, method=None):
	"""Keep Item Brand, Model, and Trim consistent (top-down hierarchy)."""
	if doc.get("vehicle_model"):
		model_brand = frappe.db.get_value("Vehicle Model", doc.vehicle_model, "brand")
		if not model_brand:
			frappe.throw(_("Vehicle Model {0} was not found.").format(doc.vehicle_model))
		if doc.get("brand") and doc.brand != model_brand:
			frappe.throw(
				_("Model {0} belongs to Brand {1}, not {2}.").format(
					doc.vehicle_model, model_brand, doc.brand
				)
			)
		if not doc.get("brand"):
			doc.brand = model_brand

	if doc.get("vehicle_trim"):
		trim_model = frappe.db.get_value("Vehicle Trim", doc.vehicle_trim, "model")
		if not trim_model:
			frappe.throw(_("Vehicle Trim {0} was not found.").format(doc.vehicle_trim))
		if doc.get("vehicle_model") and doc.vehicle_model != trim_model:
			frappe.throw(
				_("Trim {0} belongs to Model {1}, not {2}.").format(
					doc.vehicle_trim, trim_model, doc.vehicle_model
				)
			)
		if not doc.get("vehicle_model"):
			doc.vehicle_model = trim_model
			model_brand = frappe.db.get_value("Vehicle Model", trim_model, "brand")
			if model_brand and not doc.get("brand"):
				doc.brand = model_brand
