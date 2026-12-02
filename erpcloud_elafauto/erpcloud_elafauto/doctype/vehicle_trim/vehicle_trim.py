# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class VehicleTrim(Document):
	def validate(self):
		if not self.model:
			frappe.throw(_("Model is required."))
		if not self.trim_name:
			frappe.throw(_("Trim Name is required."))
		self.model_code = (self.model_code or "").strip() or None
