# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class VehicleModel(Document):
	def validate(self):
		if not self.brand:
			frappe.throw(_("Brand is required."))
		if not self.model_name:
			frappe.throw(_("Model Name is required."))
