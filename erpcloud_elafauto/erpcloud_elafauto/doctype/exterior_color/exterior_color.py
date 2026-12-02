# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

from erpcloud_elafauto.item_validation import validate_color_code

from frappe.model.document import Document


class ExteriorColor(Document):
	def validate(self):
		validate_color_code(self)
