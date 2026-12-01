# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import frappe
from frappe.desk.reportview import build_match_conditions


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def vehicle_model_query(doctype, txt, searchfield, start, page_len, filters):
	"""Link search for Vehicle Model, restricted to the Item's Brand."""
	filters = _as_dict(filters)
	brand = filters.get("brand")
	if not brand:
		return []

	txt = "%{}%".format(txt or "")
	match = build_match_conditions("Vehicle Model")
	match = (" and " + match) if match else ""

	return frappe.db.sql(
		"""
		select
			vm.name, vm.model_name, vm.brand
		from
			`tabVehicle Model` vm
		where
			vm.brand = %(brand)s
			and (vm.name like %(txt)s or vm.model_name like %(txt)s)
			{match}
		order by
			vm.model_name
		limit %(start)s, %(page_len)s
		""".format(match=match),
		{"brand": brand, "txt": txt, "start": start, "page_len": page_len},
	)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def vehicle_trim_query(doctype, txt, searchfield, start, page_len, filters):
	"""Link search for Vehicle Trim, restricted to the chosen Vehicle Model."""
	filters = _as_dict(filters)
	model = filters.get("model")
	if not model:
		return []

	txt = "%{}%".format(txt or "")
	match = build_match_conditions("Vehicle Trim")
	match = (" and " + match) if match else ""

	return frappe.db.sql(
		"""
		select
			vt.name, vt.trim_name, vt.model
		from
			`tabVehicle Trim` vt
		where
			vt.model = %(model)s
			and (vt.name like %(txt)s or vt.trim_name like %(txt)s)
			{match}
		order by
			vt.trim_name
		limit %(start)s, %(page_len)s
		""".format(match=match),
		{"model": model, "txt": txt, "start": start, "page_len": page_len},
	)


def _as_dict(filters):
	if not filters:
		return {}
	if isinstance(filters, str):
		filters = frappe.parse_json(filters)
	return dict(filters)
