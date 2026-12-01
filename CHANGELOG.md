# Changelog

All notable changes to ERPCloud ElafAuto (`erpcloud_elafauto`) are recorded here.

The app version is `erpcloud_elafauto.__version__` (also the flit/pyproject dynamic version).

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
