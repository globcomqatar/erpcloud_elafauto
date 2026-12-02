# Copyright (c) 2026, Globcom Qatar and contributors
# For license information, please see license.txt

import json
from pathlib import Path

import frappe
from frappe.tests.utils import FrappeTestCase

from erpcloud_elafauto.item_validation import (
	ITEM_NAME_MAX_LENGTH,
	MODEL_YEAR_OPTIONS,
	MODEL_YEARS,
	build_item_name,
	get_item_name_preview,
)
from erpcloud_elafauto.patches.v15_0.convert_model_year_to_select import (
	execute as convert_model_year_to_select,
)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "custom_field.json"
BRAND = "EA-Name Brand"
MODEL_NAME = "CS95 Name Test"
TRIM_NAME = "Full Option"


def _ensure(doctype, filters, values):
	name = frappe.db.get_value(doctype, filters, "name")
	if name:
		return name
	return frappe.get_doc({"doctype": doctype, **values}).insert().name


def _ensure_item_group():
	if not frappe.db.exists("Item Group", "All Item Groups"):
		frappe.get_doc(
			{"doctype": "Item Group", "item_group_name": "All Item Groups", "is_group": 1}
		).insert()
	if not frappe.db.exists("Item Group", "Products"):
		frappe.get_doc(
			{
				"doctype": "Item Group",
				"item_group_name": "Products",
				"parent_item_group": "All Item Groups",
				"is_group": 0,
			}
		).insert()
	return "Products"


def _ensure_uom():
	if not frappe.db.exists("UOM", "Nos"):
		frappe.get_doc({"doctype": "UOM", "uom_name": "Nos"}).insert()
	return "Nos"


class TestItemNameAutogen(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.item_group = _ensure_item_group()
		self.uom = _ensure_uom()
		self.brand = _ensure("Brand", {"name": BRAND}, {"brand": BRAND})
		self.model = _ensure(
			"Vehicle Model",
			{"brand": BRAND, "model_name": MODEL_NAME},
			{"brand": BRAND, "model_name": MODEL_NAME},
		)
		self.trim = _ensure(
			"Vehicle Trim",
			{"model": self.model, "trim_name": TRIM_NAME},
			{"model": self.model, "trim_name": TRIM_NAME},
		)
		for doctype, color in (
			("Exterior Color", "EA-Name Black"),
			("Exterior Color", "EA-Name Silver"),
			("Interior Color", "EA-Name Gray"),
		):
			_ensure(doctype, {"name": color}, {"color_name": color})
		for option in ("EA-Name Sunroof", "EA-Name Leather"):
			_ensure("Other Option", {"name": option}, {"option_name": option})

	def _item(self, item_code, **values):
		doc = {
			"doctype": "Item",
			"item_code": item_code,
			"item_name": values.pop("item_name", ""),
			"item_group": self.item_group,
			"stock_uom": self.uom,
			"is_stock_item": 0,
		}
		doc.update(values)
		return frappe.get_doc(doc)

	def _vehicle_item(self, item_code, **values):
		defaults = {
			"brand": BRAND,
			"vehicle_model": self.model,
			"vehicle_trim": self.trim,
			"exterior_color": "EA-Name Black",
			"interior_color": "EA-Name Gray",
			"model_year": "2026",
		}
		defaults.update(values)
		return self._item(item_code, **defaults)

	# -- name building -------------------------------------------------------------------

	def test_build_full_name_matches_owner_sample_format(self):
		name = build_item_name(
			brand=BRAND,
			vehicle_model=self.model,
			vehicle_trim=self.trim,
			exterior_color="EA-Name Black",
			interior_color="EA-Name Gray",
			model_year="2026",
		)
		self.assertEqual(
			name,
			"EA-Name Brand Model CS95 Name Test Exterior Color EA-Name Black "
			"Interior Color EA-Name Gray Full Option 2026",
		)

	def test_build_uses_titles_not_link_names(self):
		self.assertIn("-", self.model)
		name = build_item_name(brand=BRAND, vehicle_model=self.model, vehicle_trim=self.trim)
		self.assertNotIn(self.model, name)
		self.assertNotIn(self.trim, name)
		self.assertEqual(name, "EA-Name Brand Model CS95 Name Test Full Option")

	def test_build_other_options_joined_by_space_in_order_year_last(self):
		name = build_item_name(
			brand=BRAND,
			vehicle_model=self.model,
			other_options=["EA-Name Sunroof", "EA-Name Leather"],
			model_year="2025",
		)
		self.assertEqual(
			name, "EA-Name Brand Model CS95 Name Test EA-Name Sunroof EA-Name Leather 2025"
		)

	def test_build_blank_parts_skip_their_literals(self):
		name = build_item_name(brand=BRAND, interior_color="EA-Name Gray", model_year="2026")
		self.assertEqual(name, "EA-Name Brand Interior Color EA-Name Gray 2026")
		self.assertNotIn("Model ", name)
		self.assertNotIn("Exterior Color", name)
		self.assertEqual(build_item_name(), "")
		self.assertEqual(build_item_name(brand=BRAND, exterior_color="  "), BRAND)

	def test_build_blank_year_is_skipped(self):
		for blank in (None, "", "0", 0, "  "):
			self.assertEqual(build_item_name(brand=BRAND, model_year=blank), BRAND, repr(blank))

	def test_preview_endpoint_uses_same_builder(self):
		result = get_item_name_preview(
			{
				"brand": BRAND,
				"vehicle_model": self.model,
				"vehicle_trim": self.trim,
				"other_options": ["EA-Name Sunroof"],
				"model_year": "2026",
			}
		)
		self.assertEqual(
			result["item_name"], "EA-Name Brand Model CS95 Name Test Full Option EA-Name Sunroof 2026"
		)
		self.assertEqual(result["length"], len(result["item_name"]))
		self.assertEqual(result["max_length"], ITEM_NAME_MAX_LENGTH)

	# -- Item Name: generated only when there is no name ----------------------------------

	def test_new_vehicle_item_with_empty_name_gets_generated_name(self):
		item = self._vehicle_item("EA-NAME-FULL").insert()
		expected = (
			"EA-Name Brand Model CS95 Name Test Exterior Color EA-Name Black "
			"Interior Color EA-Name Gray Full Option 2026"
		)
		self.assertEqual(item.item_name, expected)
		self.assertEqual(frappe.db.get_value("Item", item.name, "item_name"), expected)

	def test_new_vehicle_item_keeps_typed_name(self):
		item = self._vehicle_item("EA-NAME-TYPED", item_name="My Own Name").insert()
		self.assertEqual(item.item_name, "My Own Name")
		self.assertEqual(frappe.db.get_value("Item", item.name, "item_name"), "My Own Name")

	def test_new_vehicle_item_with_name_equal_to_item_code_gets_generated_name(self):
		# The Item form copies item_code into an empty item_name; that placeholder is replaced.
		item = self._vehicle_item("EA-NAME-PLACEHOLDER", item_name="EA-NAME-PLACEHOLDER").insert()
		self.assertTrue(item.item_name.startswith("EA-Name Brand Model CS95 Name Test"))

	def test_saved_vehicle_item_name_is_never_overwritten(self):
		item = self._vehicle_item("EA-NAME-KEEP").insert()
		generated = item.item_name
		item.exterior_color = "EA-Name Silver"
		item.model_year = "2027"
		item.append("other_options", {"other_option": "EA-Name Sunroof"})
		item.save()
		item.reload()
		self.assertEqual(item.item_name, generated)

	def test_hand_edited_name_survives_later_saves(self):
		item = self._vehicle_item("EA-NAME-EDIT").insert()
		item.item_name = "Renamed by the user"
		item.save()
		item.interior_color = "EA-Name Gray"
		item.model_year = "2030"
		item.save()
		self.assertEqual(frappe.db.get_value("Item", item.name, "item_name"), "Renamed by the user")

	def test_existing_name_equal_to_item_code_is_not_replaced_on_later_save(self):
		# The placeholder rule applies to NEW documents only.
		item = self._item("EA-NAME-LATER", item_name="EA-NAME-LATER").insert()
		item.brand = BRAND
		item.vehicle_model = self.model
		item.save()
		self.assertEqual(item.item_name, "EA-NAME-LATER")

	def test_existing_spare_part_that_becomes_vehicle_keeps_its_name(self):
		item = self._item("EA-NAME-BECOMES", item_name="Seat Cover").insert()
		item.brand = BRAND
		item.vehicle_model = self.model
		item.save()
		self.assertEqual(item.item_name, "Seat Cover")

	def test_item_code_is_not_changed(self):
		item = self._vehicle_item("EA-NAME-CODE").insert()
		self.assertEqual(item.item_code, "EA-NAME-CODE")
		self.assertEqual(item.name, "EA-NAME-CODE")

	def test_remarks_are_not_part_of_the_name(self):
		item = self._vehicle_item(
			"EA-NAME-REMARKS",
			other_options=[{"other_option": "EA-Name Sunroof", "remarks": "panoramic"}],
		).insert()
		self.assertTrue(item.item_name.endswith("EA-Name Sunroof 2026"))
		self.assertNotIn("panoramic", item.item_name)

	def test_trim_only_infers_model_and_brand_for_the_name(self):
		item = self._item("EA-NAME-TRIMONLY", vehicle_trim=self.trim, model_year="2026").insert()
		self.assertEqual(item.brand, BRAND)
		self.assertEqual(item.item_name, "EA-Name Brand Model CS95 Name Test Full Option 2026")

	# -- Description: filled only when empty ---------------------------------------------

	def test_description_filled_when_empty(self):
		item = self._vehicle_item("EA-NAME-DESC-EMPTY").insert()
		self.assertEqual(item.description, item.item_name)

	def test_description_empty_html_counts_as_empty(self):
		item = self._vehicle_item(
			"EA-NAME-DESC-HTML", description='<div class="ql-editor read-mode"><p><br></p></div>'
		).insert()
		self.assertEqual(item.description, item.item_name)

	def test_existing_description_is_kept(self):
		item = self._vehicle_item("EA-NAME-DESC-KEPT", description="Fleet special, hand written").insert()
		self.assertEqual(item.description, "Fleet special, hand written")
		item.exterior_color = "EA-Name Silver"
		item.save()
		self.assertEqual(item.description, "Fleet special, hand written")

	def test_description_not_changed_when_name_changes_later(self):
		item = self._vehicle_item("EA-NAME-DESC-STAY").insert()
		first_description = item.description
		item.item_name = "Edited name"
		item.exterior_color = "EA-Name Silver"
		item.save()
		self.assertEqual(item.description, first_description)

	def test_description_follows_a_typed_name_when_empty(self):
		item = self._vehicle_item("EA-NAME-DESC-TYPED", item_name="Typed Vehicle Name").insert()
		self.assertEqual(item.description, "Typed Vehicle Name")

	# -- Model Year: optional Select -----------------------------------------------------

	def test_model_year_is_optional_for_vehicle_items(self):
		item = self._vehicle_item("EA-NAME-NOYEAR", model_year="").insert()
		self.assertFalse(item.model_year)
		self.assertFalse(item.item_name.endswith("2026"))
		self.assertTrue(item.item_name.endswith("Full Option"))

	def test_model_year_set_is_added_at_the_end(self):
		item = self._vehicle_item("EA-NAME-YEAR", model_year="2031").insert()
		self.assertTrue(item.item_name.endswith("Full Option 2031"))

	def test_model_year_values_must_be_in_the_list(self):
		for bad in ("1999", "2036", "20260", "abc", "-5"):
			with self.assertRaises(frappe.ValidationError, msg=bad):
				self._vehicle_item("EA-NAME-BADYEAR", model_year=bad).insert()
		for good in ("2000", "2035"):
			item = self._vehicle_item("EA-NAME-GOODYEAR-{0}".format(good), model_year=good).insert()
			self.assertTrue(item.item_name.endswith(good))

	def test_model_year_bad_value_rejected_on_spare_part_too(self):
		with self.assertRaises(frappe.ValidationError):
			self._item("EA-NAME-SPARE-BADYEAR", item_name="Filter", model_year="1980").insert()

	def test_model_year_options_are_2035_down_to_2000_with_blank_first(self):
		self.assertEqual(MODEL_YEARS[0], "2035")
		self.assertEqual(MODEL_YEARS[-1], "2000")
		self.assertEqual(len(MODEL_YEARS), 36)
		self.assertTrue(MODEL_YEAR_OPTIONS.startswith("\n2035\n2034\n"))
		self.assertTrue(MODEL_YEAR_OPTIONS.endswith("\n2001\n2000"))

	def test_model_year_field_definition(self):
		df = frappe.get_meta("Item").get_field("model_year")
		self.assertEqual(df.fieldtype, "Select")
		self.assertFalse(df.reqd)
		self.assertEqual(df.options, MODEL_YEAR_OPTIONS)
		self.assertEqual(df.insert_after, "interior_color")
		self.assertEqual(frappe.get_meta("Item").get_field("other_options").insert_after, "model_year")

	def test_fixture_matches_the_code_options(self):
		fixture = json.loads(Path(FIXTURE).read_text())
		field = next(f for f in fixture if f["name"] == "Item-model_year")
		self.assertEqual(field["fieldtype"], "Select")
		self.assertEqual(field["options"], MODEL_YEAR_OPTIONS)
		self.assertEqual(field["reqd"], 0)
		self.assertEqual(field["insert_after"], "interior_color")
		other = next(f for f in fixture if f["name"] == "Item-other_options")
		self.assertEqual(other["insert_after"], "model_year")

	def test_model_year_sits_between_interior_color_and_other_options(self):
		order = [df.fieldname for df in frappe.get_meta("Item").fields]
		self.assertEqual(order.index("model_year"), order.index("interior_color") + 1)
		self.assertEqual(order.index("other_options"), order.index("model_year") + 1)

	def test_conversion_patch_clears_zero_and_is_rerunnable(self):
		item = self._vehicle_item("EA-NAME-PATCH", model_year="2026").insert()
		frappe.db.sql("update `tabItem` set model_year = '0' where name = %s", item.name)
		convert_model_year_to_select()
		self.assertIsNone(frappe.db.get_value("Item", item.name, "model_year"))
		keep = self._vehicle_item("EA-NAME-PATCH-KEEP", model_year="2028").insert()
		convert_model_year_to_select()
		self.assertEqual(frappe.db.get_value("Item", keep.name, "model_year"), "2028")

	# -- spare parts ---------------------------------------------------------------------

	def test_spare_part_is_untouched(self):
		item = self._item("EA-NAME-SPARE", item_name="Brake Pad Front", description="Hand text").insert()
		self.assertEqual(item.item_name, "Brake Pad Front")
		self.assertEqual(item.description, "Hand text")
		self.assertFalse(item.get("model_year"))
		self.assertFalse(item.has_serial_no)
		item.item_name = "Brake Pad Front Left"
		item.save()
		self.assertEqual(frappe.db.get_value("Item", item.name, "item_name"), "Brake Pad Front Left")

	def test_spare_part_with_colors_but_no_brand_or_model_is_untouched(self):
		item = self._item(
			"EA-NAME-SPARE-COLOR", item_name="Seat Cover", exterior_color="EA-Name Black"
		).insert()
		self.assertEqual(item.item_name, "Seat Cover")
		self.assertFalse(item.has_serial_no)

	# -- length (generated names only) ---------------------------------------------------

	def test_generated_name_over_140_characters_is_rejected_not_truncated(self):
		long_options = []
		for i in range(12):
			option = "EA-Name Long Option Number {0:02d}".format(i)
			_ensure("Other Option", {"name": option}, {"option_name": option})
			long_options.append({"other_option": option})
		item = self._vehicle_item("EA-NAME-LONG", other_options=long_options)
		with self.assertRaises(frappe.ValidationError) as ctx:
			item.insert()
		self.assertIn(str(ITEM_NAME_MAX_LENGTH), str(ctx.exception))
		self.assertFalse(frappe.db.exists("Item", "EA-NAME-LONG"))

	def test_typed_name_is_not_subject_to_the_generated_name_guard(self):
		long_options = []
		for i in range(12):
			option = "EA-Name Long Option Number {0:02d}".format(i)
			_ensure("Other Option", {"name": option}, {"option_name": option})
			long_options.append({"other_option": option})
		item = self._vehicle_item(
			"EA-NAME-LONG-TYPED", item_name="Short typed name", other_options=long_options
		).insert()
		self.assertEqual(item.item_name, "Short typed name")

	def test_generated_name_of_exactly_140_characters_is_accepted(self):
		base = build_item_name(brand=BRAND, vehicle_model=self.model, model_year="2026")
		pad = ITEM_NAME_MAX_LENGTH - len(base) - 1
		option = "P" * pad
		_ensure("Other Option", {"name": option}, {"option_name": option})
		item = self._vehicle_item(
			"EA-NAME-EXACT",
			vehicle_trim=None,
			exterior_color=None,
			interior_color=None,
			other_options=[{"other_option": option}],
		).insert()
		self.assertEqual(len(item.item_name), ITEM_NAME_MAX_LENGTH)

	# -- new vehicle item defaults: Maintain Stock + Has Serial No ------------------------

	def test_new_vehicle_item_defaults_to_serial_no_when_not_saved_from_desk(self):
		item = self._vehicle_item("EA-NAME-SERIAL", is_stock_item=1).insert()
		self.assertEqual(item.is_stock_item, 1)
		self.assertEqual(item.has_serial_no, 1)

	def test_new_vehicle_item_defaults_when_only_brand_is_set(self):
		item = self._item("EA-NAME-SERIAL-BRAND", brand=BRAND, is_stock_item=1).insert()
		self.assertEqual(item.has_serial_no, 1)

	def test_default_leaves_non_stock_items_alone(self):
		item = self._vehicle_item("EA-NAME-NONSTOCK", is_stock_item=0).insert()
		self.assertEqual(item.is_stock_item, 0)
		self.assertEqual(item.has_serial_no, 0)

	def test_default_is_skipped_when_saved_from_desk_form(self):
		frappe.form_dict["cmd"] = "frappe.desk.form.save.savedocs"
		try:
			item = self._vehicle_item("EA-NAME-DESKSAVE", is_stock_item=1, has_serial_no=0).insert()
		finally:
			frappe.form_dict.pop("cmd", None)
		self.assertEqual(item.has_serial_no, 0)

	def test_default_can_be_skipped_with_flag(self):
		doc = self._vehicle_item("EA-NAME-FLAG", is_stock_item=1, has_serial_no=0)
		doc.flags.skip_vehicle_item_defaults = True
		item = doc.insert()
		self.assertEqual(item.has_serial_no, 0)

	def test_default_does_not_apply_to_spare_parts(self):
		item = self._item("EA-NAME-SPARE-DEFAULT", item_name="Wiper", is_stock_item=1).insert()
		self.assertEqual(item.has_serial_no, 0)

	def test_default_is_editable_afterwards_and_not_reapplied(self):
		item = self._vehicle_item("EA-NAME-EDITABLE", is_stock_item=1).insert()
		self.assertEqual(item.has_serial_no, 1)
		item.has_serial_no = 0
		item.save()
		item.reload()
		self.assertEqual(item.has_serial_no, 0)

	def test_existing_items_are_not_changed_when_they_become_vehicle_items(self):
		item = self._item("EA-NAME-EXISTING", item_name="Old Item", is_stock_item=1).insert()
		self.assertEqual(item.has_serial_no, 0)
		item.brand = BRAND
		item.vehicle_model = self.model
		item.save()
		self.assertEqual(item.has_serial_no, 0)
