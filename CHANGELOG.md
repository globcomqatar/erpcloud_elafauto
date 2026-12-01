# Changelog

All notable changes to ERPCloud ElafAuto (`erpcloud_elafauto`) are recorded here.

The app version is `erpcloud_elafauto.__version__` (also the flit/pyproject dynamic version).

## 15.0.2 - 2026-12-01

- Select Vehicle picker (Option A) on Quotation and Purchase Order: a button above the items table opens a dialog with cascading Link fields Brand → Model → Trim → Exterior Color → Interior Color. Only combinations that exist on enabled Items are offered (sales items on Quotation, purchase items on Purchase Order). Exterior and Interior filter each other after Trim. Matching Other Options are shown read-only. Confirm adds the exact Item (qty 1) through the standard item_code path. If several Items still match, the user picks from a short list. Quotation shows stock on hand as information and does not block. Item code search is unchanged.
- Shared client utility (`vehicle_picker.js`) for later reuse on Sales Order and Delivery Note. Server methods are permission-checked.

## 15.0.1 - 2026-12-01

First release.

- Desk title, module, and workspace display name: ERPCloud ElafAuto.
- Vehicle masters: Vehicle Model (Link to standard Brand), Vehicle Trim (Link to Vehicle Model), Exterior Color, Interior Color, Other Option, and child table Item Vehicle Option.
- Item custom fields (Vehicle section, next to standard Brand): Model, Trim, Exterior Color, Interior Color, Other Options table. Model is filtered by Brand; Trim is filtered by Model.
- Serial No custom fields: VIN Number, Chassis Number, Engine Number (Data, unique), with a validate hook as a second uniqueness check.
