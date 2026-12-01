# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe


OLD_CUSTOM_FIELDS = (
	"Purchase Receipt Item-vehicle_details_btn",
	"Purchase Receipt Item-vehicle_details",
	"Purchase Receipt-vehicle_details",
)


def execute():
	"""Remove the 15.0.4/15.0.5 Vehicle Details dialog storage from this app only.

	Replaced by three Small Text fields (VIN / Chassis / Engine) on Purchase Receipt Item.
	Deletes only this app's Custom Fields and the Purchase Receipt Vehicle Detail DocType.
	"""
	for name in OLD_CUSTOM_FIELDS:
		if frappe.db.exists("Custom Field", name):
			frappe.delete_doc("Custom Field", name, force=1, ignore_permissions=True)

	if frappe.db.exists("DocType", "Purchase Receipt Vehicle Detail"):
		frappe.db.delete("Purchase Receipt Vehicle Detail")
		frappe.delete_doc("DocType", "Purchase Receipt Vehicle Detail", force=1, ignore_permissions=True)
