# Changelog

All notable changes to ERPCloud ElafAuto (`erpcloud_elafauto`) are recorded here.

The app version is `erpcloud_elafauto.__version__` (also the flit/pyproject dynamic version).

## 15.0.9 - 2026-12-02

Changes on top of 15.0.8 (Owner CLEAR, t1386u / t1387u). Item Name is now a suggestion that is kept, not a value that is rebuilt.

- **Model Year is now a Select, optional everywhere.** Options are `2035` down to `2000` (newest first) with a blank first option. The Int field of 15.0.8 and its mandatory rule are gone: no server or form enforcement, no range check. The only check left: a value, if set, must be one of the listed years. Placement is unchanged (after Interior Color; Other Options follows it). A set year is still added to the end of the generated name; a blank year is skipped.
- **Item Name is editable and never overwritten.** The read-only lock on the form is removed, and the "rebuilt on every save" behaviour of 15.0.8 is gone. For a vehicle Item (Brand or Model set) the server generates a name only when there is none: `item_name` is blank, or the document is NEW and `item_name` equals `item_code` (the placeholder the Item form copies in). A name that exists is never replaced on insert or on any later save. The 140-character guard now applies to a generated name only (a typed name is not checked by this app).
- **Live preview rule (Item form).** The suggestion is written into Item Name only on a NEW Item, and only if, at that moment, Item Name is empty, or still equals the last suggestion the script wrote, or equals Item Code. Once the user types their own name, the suggestion stops following the vehicle details. A saved Item is never rewritten by the preview. Over 140 characters the suggestion is not written; an orange alert is shown.
- **Description** is filled with the Item Name only when it is empty. It is no longer kept in step with later name changes.
- **New vehicle Items default to stock + serial numbers.** On the Item form, when a Brand or Model is first chosen on a NEW Item, Maintain Stock and Has Serial No are ticked once; the user can untick them and they are not ticked again on that form. Server side, for NEW vehicle Items saved outside the Desk form (API, Data Import, scripts): if Maintain Stock is on and Has Serial No is off, Has Serial No is set to 1. Desk form saves are skipped (the form already decided), non-stock Items and existing Items are never touched, and a script can opt out with `doc.flags.skip_vehicle_item_defaults = True`. Limit: Frappe cannot tell an omitted checkbox from an explicit 0, so an API caller who wants a non-serial vehicle Item must use that flag or untick it after the first save.
- **Migration.** Frappe refuses an Int to Select change on a Custom Field, so the fixture sync alone would fail on a site that has 15.0.8. New `pre_model_sync` patch `convert_model_year_to_select` changes the field at database level (Custom Field type and options, column int to varchar(140) through the standard schema updater), keeps stored years, and turns a stored `0` into empty. Safe to re-run; no effect on fresh installs. A year outside 2000 to 2035 (15.0.8 allowed 1990 to 1999) is kept in the database but must be changed before that Item can be saved again.
- Fixtures: `Item-model_year` is now `Select` with the options above; `Item-other_options` still follows it.
- No backfill, no rename of existing Items.

## 15.0.8 - 2026-12-02

- Item Name is generated from the Vehicle section (Owner CLEAR, Option 2: server hook plus live preview). Format: `{Brand} Model {model_name} Exterior Color {exterior} Interior Color {interior} {trim_name} {Other Options} {Model Year}`, e.g. `CHANGAN Model CS95 Exterior Color Black Interior Color Gray Full Option 2026`. Model and Trim use their title values, not the Link names. A blank part is skipped together with its label. Other Options are joined by a space (option name only, no remarks). The year is last.
- The name is rebuilt on every save of a vehicle Item (Brand or Model set), so it follows any change to the vehicle details. `item_name` is read-only on the form for vehicle Items; spare parts (no Brand or Model) stay manual and editable. `item_code` is never changed.
- Description is filled with the same text when empty. It also follows later name changes while it still equals the previous generated name; a description written by hand is never overwritten.
- A generated name longer than 140 characters (the standard Item Name limit) is rejected with a clear message. It is never truncated.
- New Item Custom Field **Model Year** (Int), directly after Interior Color; Other Options now follows it. Mandatory for vehicle Items (enforced on the server and in the form), range 1990 to next calendar year. Not mandatory at field level, so spare parts still save.
- Hook change: the Item `validate` hook is replaced by a `before_validate` hook (`erpcloud_elafauto.item_validation.before_validate`) that runs the existing Brand/Model/Trim consistency check, then the Model Year check, then the name build. It runs before ERPNext's own Item validate so ERPNext's "copy item name into an empty description" default does not pre-empt the generated text.
- Item form script: live preview through `erpcloud_elafauto.item_validation.get_item_name_preview` (same builder as the server). Opening an existing Item does not change its name.
- No backfill: existing Items keep their current names until they are next saved. Saving an existing Item with Brand or Model set requires a Model Year and then renames it.
- Custom Field fixtures only (`Item-model_year` new, `Item-other_options` moved). No patch needed; `bench migrate` applies them.

## 15.0.7 - 2026-12-01

- Frappe Cloud compatibility: add `[tool.bench.frappe-dependencies]` to `pyproject.toml` (`frappe` and `erpnext` both `>=15.0.0,<16.0.0`). Frappe Cloud refused to install the app without it ("Could not find a compatible Frappe version in pyproject.toml"). No functional change.

## 15.0.6 - 2026-12-01

- Purchase Receipt receiving (Owner CLEAR, Option A): drop the Vehicle Details dialog, button, hidden child table, and `Purchase Receipt Vehicle Detail` DocType. Enter VIN, Chassis and Engine as three Small Text fields on the Purchase Receipt Item row, immediately after Serial No (visible when Use Serial No / Batch Fields is on and the item has serial numbers). One value per line, in the same order as the Serial No lines (Excel-column paste; CR / CRLF is trimmed). On submit, after the v15 Serial and Batch Bundle creates the Serial Nos, identifiers are written by line position onto the existing Serial No VIN / Chassis / Engine fields. Submit requires matching line counts, rejects blank or duplicate lines, and rejects identifiers already used on another Serial No. The Serial No unique-identifier hook is unchanged.
- The 15.0.5 live-demo submit failure ("Vehicle Details are missing for Serial No …") was caused by the dialog keying hidden child rows to the item's temporary client name (`new-purchase-receipt-item-…`). After the first save that name is replaced by a hash, so submit could not match the stored rows even though Serial No on the item had been filled.

## 15.0.5 - 2026-12-01

- Fix: the Purchase Receipt item row form did not open (form present in the DOM at 0px height, no `grid-row-open` class), and Qty / Save could then appear stuck. Cause: the hidden `vehicle_details` Table Custom Field lived on Purchase Receipt Item (child-of-child). Opening the row form instantiates that Table as a Grid, and Frappe's `Grid.setup_fields` looks the field up on the parent DocType (`Purchase Receipt`), gets `None`, and `render()` throws before `grid-row-open` is applied. `.form-in-grid` stays `height: 0` until that class is set. The table is now a hidden field on Purchase Receipt, with `pr_detail` linking each row to its item. The Vehicle Details button stays on the item row form. Dialog behaviour is unchanged.

## 15.0.4 - 2026-12-01

- Purchase Receipt Vehicle Details (Option A): a dialog on a serial-tracked item row lets the user enter Serial No, VIN, Chassis and Engine for each received unit. Save writes a hidden child table on the item (`Purchase Receipt Vehicle Detail`) and syncs the serial numbers onto the row's Serial No field (use serial/batch fields mode). On submit, after Serial Nos are created via the v15 Serial and Batch Bundle path, VIN / Chassis / Engine are written to each Serial No. Submit requires all three identifiers, and rejects duplicate serial lines and duplicate VIN / Chassis / Engine within the receipt or against existing Serial Nos. The existing Serial No unique-identifier hook is unchanged.

## 15.0.3 - 2026-12-01

- Select Vehicle dialog: change handlers and Link queries read fields with `get_value` only. Mandatory validation (`get_values()`) runs on the Add Item action, so "Missing Values Required" no longer stacks while choosing Brand, Model, or Trim.
- Cascading Link queries always use the current selections, clear the Link search cache when a parent field changes (Model no longer stays empty from a stale cache), and auto-fill a field when exactly one option exists. Trim is required on Add Item only when more than one trim exists for the selected Model.
- Add Item fills a blank row already in the items table instead of leaving an empty row above the new line.
- After picking one of several matching Items, the dialog shows that item's code, name, Other Options, and (on Quotation) stock on hand before Add Item.

## 15.0.2 - 2026-12-01

- Select Vehicle picker (Option A) on Quotation and Purchase Order: a button above the items table opens a dialog with cascading Link fields Brand → Model → Trim → Exterior Color → Interior Color. Only combinations that exist on enabled Items are offered (sales items on Quotation, purchase items on Purchase Order). Exterior and Interior filter each other after Trim. Matching Other Options are shown read-only. Confirm adds the exact Item (qty 1) through the standard item_code path. If several Items still match, the user picks from a short list. Quotation shows stock on hand as information and does not block. Item code search is unchanged.
- Shared client utility (`vehicle_picker.js`) for later reuse on Sales Order and Delivery Note. Server methods are permission-checked.

## 15.0.1 - 2026-12-01

First release.

- Desk title, module, and workspace display name: ERPCloud ElafAuto.
- Vehicle masters: Vehicle Model (Link to standard Brand), Vehicle Trim (Link to Vehicle Model), Exterior Color, Interior Color, Other Option, and child table Item Vehicle Option.
- Item custom fields (Vehicle section, next to standard Brand): Model, Trim, Exterior Color, Interior Color, Other Options table. Model is filtered by Brand; Trim is filtered by Model.
- Serial No custom fields: VIN Number, Chassis Number, Engine Number (Data, unique), with a validate hook as a second uniqueness check.
