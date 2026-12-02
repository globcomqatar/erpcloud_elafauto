# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

from frappe import _

VPB = "Vehicle Price Breakdown"


def _add_vpb(data, link_fieldname):
	data = data or {}
	data.setdefault("non_standard_fieldnames", {})[VPB] = link_fieldname
	transactions = data.setdefault("transactions", [])
	for group in transactions:
		if VPB in (group.get("items") or []):
			return data
	transactions.append({"label": _("Vehicle"), "items": [VPB]})
	return data


def get_quotation_data(data=None):
	"""Add Vehicle Price Breakdown to the standard Quotation Connections dashboard."""
	return _add_vpb(data, "quotation")


def get_sales_order_data(data=None):
	"""Add Vehicle Price Breakdown to the standard Sales Order Connections dashboard."""
	return _add_vpb(data, "sales_order")
