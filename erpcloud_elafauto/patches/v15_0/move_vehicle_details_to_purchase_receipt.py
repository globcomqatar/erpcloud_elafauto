# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe


def execute():
	"""Remove the child-of-child Table field from Purchase Receipt Item.

	A Table field on a child DocType is instantiated inside the row form.
	Frappe Grid.setup_fields looks up the field on the parent DocType
	(Purchase Receipt), gets None, and the row-form render throws — leaving
	.form-in-grid at height 0 because .grid-row-open is never added.
	Storage now lives on Purchase Receipt (hidden Table vehicle_details).
	"""
	name = "Purchase Receipt Item-vehicle_details"
	if frappe.db.exists("Custom Field", name):
		frappe.delete_doc("Custom Field", name, force=1, ignore_permissions=True)
