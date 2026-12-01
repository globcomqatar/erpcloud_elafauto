# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

from frappe import _


def get_data(data=None):
	"""Add Vehicle Model to the standard Brand Connections dashboard."""
	data = data or {}
	data.setdefault("fieldname", "brand")
	transactions = data.setdefault("transactions", [])
	for group in transactions:
		items = group.get("items") or []
		if "Vehicle Model" in items:
			return data
	transactions.append({"label": _("Vehicle"), "items": ["Vehicle Model"]})
	return data
