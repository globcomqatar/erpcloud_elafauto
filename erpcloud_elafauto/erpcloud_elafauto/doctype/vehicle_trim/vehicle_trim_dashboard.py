# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

from frappe import _


def get_data():
	return {
		"fieldname": "vehicle_trim",
		"transactions": [
			{"label": _("Stock"), "items": ["Item"]},
		],
	}
