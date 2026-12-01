# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

from frappe import _


def get_data():
	return {
		"fieldname": "model",
		"non_standard_fieldnames": {"Item": "vehicle_model"},
		"transactions": [
			{"label": _("Vehicle"), "items": ["Vehicle Trim"]},
			{"label": _("Stock"), "items": ["Item"]},
		],
	}
