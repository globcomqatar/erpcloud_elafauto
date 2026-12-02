# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe

from erpcloud_elafauto.item_validation import MODEL_YEAR_OPTIONS

CUSTOM_FIELD = "Item-model_year"


def execute():
	"""15.0.9: Item.model_year changes from Int (15.0.8) to Select.

	Frappe refuses an Int -> Select change on a Custom Field (it is not an allowed fieldtype change),
	so the migrate fixture sync would fail. This pre_model_sync patch makes the change at database
	level instead, keeping the stored years:

	1. Custom Field fieldtype -> Select, with the 2035..2000 options (db-level update, no validate).
	2. The Item column is altered from int to varchar by the standard schema updater.
	3. A stored 0 (Int "empty") becomes NULL, so blank means blank.

	Safe to re-run; does nothing on sites that never had the Int field (fresh installs).
	"""
	if not frappe.db.exists("Custom Field", CUSTOM_FIELD):
		return

	fieldtype = frappe.db.get_value("Custom Field", CUSTOM_FIELD, "fieldtype")
	if fieldtype != "Select":
		frappe.db.set_value(
			"Custom Field",
			CUSTOM_FIELD,
			{"fieldtype": "Select", "options": MODEL_YEAR_OPTIONS},
			update_modified=False,
		)
		frappe.clear_cache(doctype="Item")
		frappe.db.updatedb("Item")

	if frappe.db.has_column("Item", "model_year"):
		frappe.db.sql("update `tabItem` set `model_year` = NULL where `model_year` in ('0', '')")
