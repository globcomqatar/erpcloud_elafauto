# ERPCloud ElafAuto — self-test notes (v15.0.6)

Date: 1 Dec 2026 (Asia/Riyadh). Local build only. No push, no staging or production change, no live customer data.

## Scope tested

Vehicle masters slice: Vehicle Model, Vehicle Trim, Exterior Color, Interior Color, Other Option, Item Vehicle Option (child table), Item vehicle fields, Serial No VIN / Chassis Number / Engine Number, Workspace "ERPCloud ElafAuto".

## Environment

- Isolated bench: `/home/box/elafauto-local/frappe-bench` (Frappe 15.125.0, ERPNext 15.124.3, Python 3.12.16, bench 5.31.1).
- Fresh site: `elafauto.local` only. Existing benches and sites were not migrated or written to.
- MariaDB 10.11.14 (portable tarball already on this box) at `127.0.0.1:3308`, datadir `/home/box/elafauto-mdb`. Redis 7.0.15 on `127.0.0.1:11020` (queue) and `127.0.0.1:13020` (cache). Web: `127.0.0.1:8020`.
- App source: `/workspace/erpcloud_elafauto` (symlink into the bench). Branch `feature/vehicle-masters`. Push remote disabled.

## Commands and results (actual)

1. `bench --site elafauto.local install-app erpcloud_elafauto` — succeeded. `list-apps` showed `erpcloud_elafauto 15.0.1 feature/vehicle-masters`.
2. Custom fields and unique indexes confirmed in MariaDB: `vin_number`, `chassis_number`, `engine_number` are unique indexes (`Non_unique=0`, NULL allowed). Item columns `vehicle_model`, `vehicle_trim`, `exterior_color`, `interior_color` present. Workspace name/title/module: ERPCloud ElafAuto.
3. `bench --site elafauto.local migrate` — succeeded (clean migrate on the fresh site).
4. `bench build` (full, for Desk assets) — succeeded, including `desk.bundle.js`. `bench build --app erpcloud_elafauto` also succeeded earlier (93 ms, no app JS bundles beyond the Item client script).
5. Unit tests:

```
bench --site elafauto.local set-config allow_tests true
bench --site elafauto.local run-tests --app erpcloud_elafauto --skip-test-records
```

Result: **Ran 7 tests in 0.695s — OK** (7 passed, 0 failed, 0 errors).

`--skip-test-records` was required: without it, Frappe tried to create ERPNext Company test records and failed with `LinkValidationError: Could not find Warehouse Type: Transit` (setup wizard was not run on this fresh site). The app tests create their own records, including a synthetic company after creating Warehouse Type Transit.

First run of `test_serial_no_unique_identifiers` failed with `MandatoryError: [Serial No, EA-SN-UNIQUE-1]: company`. The test was updated to set Company; the rerun above is the passing result.

## Cases covered

- Vehicle Model will not save without Brand.
- Vehicle Trim will not save without Model.
- Model and Trim save when parents are set.
- Item vehicle fields (model, trim, both colors, Other Options child rows) save.
- Item rejects a Model that belongs to a different Brand.
- `vehicle_model_query` / `vehicle_trim_query` return only the matching Brand/Model subset; empty Brand or Model returns no rows.
- Duplicate VIN, Chassis Number, or Engine Number on Serial No raises ValidationError; blank identifiers may be used on more than one Serial No.

## Uniqueness approach

Custom Field `unique=1` created unique indexes on Serial No. A validate hook also strips blanks to empty (so several Serial Nos may leave them unset) and throws a ValidationError before the database unique index. Both are in place.

## Synthetic demo data on the local site

- Brand: EA Demo Brand
- Vehicle Model: EA Demo Brand-Alsvin
- Vehicle Trim: EA Demo Brand-Alsvin-Full Option
- Exterior Color: EA Red, EA White
- Interior Color: EA Black, EA Beige
- Other Option: Sunroof, Leather Seats, Navigation
- Item: EA-DEMO-ALSVIN-FO-RED-2026
- Serial No: EA-DEMO-SN-0001 (VIN EADEMO00000000001, chassis EA-CHS-DEMO-0001, engine EA-ENG-DEMO-0001)

No personal data. Local Desk URLs use `http://elafauto.local:8020`.

## 15.0.2 — Select Vehicle picker (1 Dec 2026, Asia/Riyadh)

Local build only. No push, no staging or production change, no live customer data.

### Scope

Select Vehicle button above the items table on Quotation and Purchase Order. Dialog with cascading Link fields Brand → Model → Trim → Exterior Color → Interior Color. Server methods `get_picker_options` and `picker_link_query` are permission-checked and use `frappe.get_list` (no string-built SQL). Confirm adds the Item via `add_child` + `item_code` (qty default 1). Several matches show a short pick list. Quotation shows Bin `actual_qty` as information and never blocks. Purchase Order does not filter on stock. No 'create Item' control. Shared client utility: `public/js/vehicle_picker.js`.

### Commands and results (actual)

1. `bench --site elafauto.local run-tests --app erpcloud_elafauto --skip-test-records` — **Ran 14 tests in 1.519s — OK** (14 passed, 0 failed). This includes the original 7 vehicle-masters tests and 7 picker tests (cascading filters, exterior/interior peer filter, sales/purchase/disabled filtering, exact item + other options, link query cascade, permission denied without Item access, invalid source doctype).
2. `bench build --app erpcloud_elafauto` — succeeded (161 ms).
3. Synthetic demo data on `elafauto.local` only: second Brand (EA Fleet Brand); models CS35, Hunter, Uni-K; additional trims and colors; 8 new Items plus the existing Alsvin FO Red/Black (9 vehicle Items). Stock Entry `MAT-STE-2026-00001` posted 5 Nos of `EA-DEMO-CS35-FO-RED-2026` into Stores - EATC (non-serialized; the original Alsvin item stays serial-controlled). Draft Quotation `SAL-QTN-2026-00001` and draft Purchase Order `PUR-ORD-2026-00001` (not submitted).

### Picker behaviour checked in tests

- Brand A models do not include Brand B models; colors appear only after Trim; interior options narrow once exterior is set, and the reverse.
- Disabled items are omitted. Sales-only items appear on Quotation and not on Purchase Order; purchase-only items the other way around.
- A unique combination resolves to one Item; the same Brand/Model/Trim/colors with different Other Options returns two Items for the user to pick.
- A System User with no roles cannot call `get_picker_options` (PermissionError).

## 15.0.3 — Select Vehicle picker defect fixes (1 Dec 2026, Asia/Riyadh)

Local build only. No push, no staging or production change, no live customer data. Fixes from a browser demo of the 15.0.2 picker, still under the Owner's slice-2 CLEAR.

Commits on `feature/vehicle-masters` (no push):

- `ac4afc46bc4acb107d78e297d23f1922542fb3f4` chore: bump ERPCloud ElafAuto to 15.0.3
- `f1cf707dddb88c883aeb42bf0d8d3696a36349f9` fix: Select Vehicle dialog validation, link cache, and Add Item row
- `b1f7c6f87e61d4fd260474642d2c12d5b4f7030b` test: cover picker dialog contract and item_code UOM/rate fill
- `3e12aeaeaf01b9f347e483397281d025b10d4077` test: fix picker UOM/rate PO date and JS get_values check


### Defects fixed

1. Change handlers and Link `get_query` no longer call `dialog.get_values()`. They use `get_value` / `read_selection` only. Mandatory validation runs on the Add Item primary action. This stops stacked "Missing Values Required" popups while choosing Brand, Model, or Trim.
2. Cascading Link queries always pass the current selections. The Frappe Link search cache (`$input.cache`) is cleared when a parent field changes, so Model/Trim are not left empty from a stale earlier query. A field is auto-filled when exactly one option exists. Trim is required on Add Item only when more than one trim exists for the selected Model. Lookups and matching items work with Brand + Model alone. Link fields use `only_select` so no "create" action appears in the dropdown.
3. Add Item reuses a blank row already in the items table (`find_blank_item_row`) instead of leaving an empty first row above the new line.
4. After choosing one of several matching Items (radio list), the dialog shows that item's code, name, Other Options, and (on Quotation) stock on hand before Add Item.
5. UOM, rate, and amount from the standard `item_code` path (`erpnext.stock.get_item_details.get_item_details`, the method the client trigger calls) were checked on document values, not only the grid.

### Commands and results (actual)

1. `bench --site elafauto.local run-tests --app erpcloud_elafauto --skip-test-records` — **Ran 17 tests in 2.552s — OK** (17 passed, 0 failed). This is the previous 14 tests plus: Brand+Model is enough for item/trim lookup; picker JS does not call `get_values()` without ignore_errors; `get_item_details` plus inserted draft Quotation and Purchase Order fill UOM, rate, and amount.
2. `bench build --app erpcloud_elafauto` — succeeded (101.576 ms).

### UOM / rate / amount verification (document values)

On `elafauto.local`, `get_item_details` (same method the item_code client trigger calls):

- Quotation / EA Demo Selling / `EA-DEMO-CS35-FO-RED-2026`: UOM Nos, price_list_rate 75000, rate 75000, amount 75000 (QAR).
- Purchase Order / EA Demo Buying / `EA-FLEET-HUNTER-LX-WHITE-2026`: UOM Nos, price_list_rate 62000, rate 62000 (QAR).

Existing draft document rows (not submitted):

- Quotation `SAL-QTN-2026-00001` item `EA-DEMO-ALSVIN-FO-RED-2026`: UOM Nos, qty 1, rate 75000, amount 75000, price_list_rate 75000.
- Purchase Order `PUR-ORD-2026-00001` item `EA-FLEET-HUNTER-LX-WHITE-2026`: UOM Nos, qty 1, rate 62000, amount 62000, price_list_rate 62000.

Unit test `test_item_code_trigger_fills_uom_rate_and_amount` inserted a draft Quotation (qty 2 at 88000 → amount 176000) and a draft Purchase Order (qty 1 at 64000 → amount 64000); both assertions passed, documents were not submitted, and the test transaction rolled back.

### Decisions

- Trim is no longer always mandatory in the dialog. It is required on Add Item only when the selected Model has more than one trim; a single trim is auto-filled.
- Link search cache is a Frappe Control Link behaviour (cached by doctype + search term, not by filters). Clearing it on parent changes is a client-side fix; core was not edited.

## Local Purchase Receipt + Serial No demo (still 15.0.3, 1 Dec 2026, Asia/Riyadh)

No version bump. Added a self-test and prepared local demo data so a Purchase Receipt can be created in the Desk UI. Local only. No push, no staging or production change.

### Self-test (rolled back)

`erpcloud_elafauto/tests/test_purchase_receipt_serials.py` creates a serial-tracked vehicle Item, two Serial Nos with unique VIN / Chassis / Engine, submits a Purchase Receipt that links them through a Serial and Batch Bundle, asserts the Serial Nos exist with those identifiers and the warehouse set, and asserts a duplicate VIN is rejected. Test data is rolled back by `FrappeTestCase`. Serial / VIN values used in the test (`EA-PR-TEST-SN-1` / `VINPRTEST000000001`, etc.) are not used on the demo site records.

`bench --site elafauto.local run-tests --app erpcloud_elafauto --skip-test-records` — **Ran 18 tests in 2.932s — OK** (18 passed, 0 failed).

### Site data left ready for a live UI Purchase Receipt

- Item (already existed, `has_serial_no=1`): `EA-DEMO-ALSVIN-FO-RED-2026` (EA Demo Brand / Alsvin / Full Option / EA Red / EA Black). Buying price 62000 QAR on EA Demo Buying.
- Supplier: EA Demo Supplier. Warehouse: Stores - EATC. Company: EA Test Company.
- Two unreceived Serial Nos (no warehouse, not on a Purchase Receipt), for the serial entry dialog:

  - `EA-DEMO-UI-SN-0001` — VIN `EADEMOUI000000001`, Chassis `EA-CHS-UI-0001`, Engine `EA-ENG-UI-0001`
  - `EA-DEMO-UI-SN-0002` — VIN `EADEMOUI000000002`, Chassis `EA-CHS-UI-0002`, Engine `EA-ENG-UI-0002`

### Earlier local demo Purchase Receipt (cancelled)

A submitted sample Purchase Receipt `MAT-PRE-2026-00001` was created on this local site only (qty 2 of the same Item, Serial Nos `EA-DEMO-PR-SN-0001` / `EA-DEMO-PR-SN-0002`, VINs `EADEMOPR000000001` / `EADEMOPR000000002`). After the Owner asked to create the sample live in the browser, that receipt was **cancelled** (docstatus 2). Those Serial Nos were left Inactive and must not be reused in the UI flow.

## 15.0.4 — Purchase Receipt Vehicle Details (1 Dec 2026, Asia/Riyadh)

Local build only. No push, no staging or production change, no live customer data. Owner CLEAR to build Option A (Vehicle Details dialog) on Purchase Receipt, with Serial No entered together with VIN / Chassis / Engine at receiving time (not pre-filled on Serial No records).

### What was built

- Child DocType `Purchase Receipt Vehicle Detail` (serial_no, vin_number, chassis_number, engine_number).
- Hidden Table Custom Field `vehicle_details` and a **Vehicle Details** button on Purchase Receipt Item.
- Shared client util `public/js/purchase_receipt_vehicle_details.js` plus `public/js/purchase_receipt.js`. The dialog table is editable and rows are addable (one per received unit). Save writes the child table and syncs Serial Nos onto the item row's Serial No field (`use_serial_batch_fields`). Dialog handlers do not call `get_values()` without ignore_errors.
- Server: `validate` syncs the serial field from the child table; `before_submit` requires VIN, Chassis and Engine for every serial on a serial-tracked vehicle item and rejects duplicate serial lines and duplicate identifiers within the receipt or against existing Serial Nos; `on_submit` writes the three identifiers onto the Serial Nos created by the v15 Serial and Batch Bundle path. Nested child rows are loaded on `onload` and persisted on `after_insert` / `on_update` (Frappe does not save child-of-child automatically). The existing Serial No unique-identifier hook is unchanged. On cancel, nothing extra.

### Commands and results (actual)

1. `bench --site elafauto.local migrate` — succeeded. Custom fields `Purchase Receipt Item-vehicle_details` and `Purchase Receipt Item-vehicle_details_btn` present. Installed app version 15.0.4.
2. `bench --site elafauto.local run-tests --app erpcloud_elafauto --skip-test-records` — **Ran 22 tests in 3.896s — OK** (22 passed, 0 failed). New/updated tests in `test_purchase_receipt_serials.py`: submit writes typed identifiers onto newly created Serial Nos and links them to the receipt; missing VIN, duplicate VIN in the receipt, duplicate serial lines, and a VIN already on another Serial No are rejected. Test data is rolled back. Test serials/VINs (`EA-PR-TEST-SN-1`, `VINPRTEST000000001`, etc.) are not used on site demo records.
3. `bench build --app erpcloud_elafauto` — succeeded (158.633 ms). After restart, Desk at 127.0.0.1:8020: login HTTP 200; `/assets/erpcloud_elafauto/js/purchase_receipt_vehicle_details.js` HTTP 200 size **4861** (new asset); `/assets/erpcloud_elafauto/js/purchase_receipt.js` HTTP 200 size 1223.

### Local demo data removed

Deleted (local synthetic only):

- Draft Purchase Receipt `MAT-PRE-2026-00002` (referred to the pre-created UI serials)
- Cancelled Purchase Receipt `MAT-PRE-2026-00001`
- Serial Nos `EA-DEMO-UI-SN-0001`, `EA-DEMO-UI-SN-0002`, `EA-DEMO-PR-SN-0001`, `EA-DEMO-PR-SN-0002`

Left in place: Item `EA-DEMO-ALSVIN-FO-RED-2026` (`has_serial_no=1`), supplier EA Demo Supplier, warehouse Stores - EATC, company EA Test Company, and slice-1 Serial No `EA-DEMO-SN-0001` (VIN `EADEMO00000000001`) which was not part of this receipt demo. No pre-made serials are left for the live receiving flow.

### UI demo

1. Open http://elafauto.local:8020/app/purchase-receipt/new (login: Administrator).
2. Set Supplier **EA Demo Supplier** and warehouse **Stores - EATC**.
3. Add item **EA-DEMO-ALSVIN-FO-RED-2026**, qty 2, rate 62000 (EA Demo Buying).
4. Open the item row form and click **Vehicle Details**.
5. Enter two rows (Serial No, VIN, Chassis, Engine). Use new unique values; do not reuse `EADEMO00000000001`.
6. Click **Save** on the dialog — the Serial Nos appear in the row's Serial No field.
7. Save the receipt, then Submit. Open the new Serial Nos and confirm VIN / Chassis / Engine were written there.


## 15.0.5 — Purchase Receipt item row form fix (1 Dec 2026, Asia/Riyadh)

Local fix only. No push, no staging or production change, no live customer data. Defect found in the live demo of 15.0.4: on a new Purchase Receipt with item `EA-DEMO-ALSVIN-FO-RED-2026`, clicking the item row pencil / row number did nothing. In the DOM the row form existed ("Editing Row #1" and the Vehicle Details button) but its container was 0px high and the row never received the `grid-row-open` class. After adding the item, Total Quantity stayed 1 when Qty was changed to 2, and Ctrl+S / Save did nothing (no request, stayed "Not Saved"). No JS console errors were reported. A Save before the item was added showed normal validations.

### Root cause (not a guess)

Diagnosed from Frappe 15.125.0 source and the live site meta:

- CSS in `frappe/public/scss/common/grid.scss`: `.form-in-grid { height: 0; opacity: 0; overflow: hidden; }` until the row has `.grid-row-open`, which sets `height: auto`.
- `GridRow.show_form()` creates the GridRowForm, calls `render()`, and only then adds `grid-row-open`. If `render()` throws, the class is never applied — matching the 0px-high form that already contained the header and the Vehicle Details button (those fields sit before the Table in field order, so Layout had already created them).
- The hidden Table Custom Field `vehicle_details` lived on Purchase Receipt Item (child-of-child). Layout still instantiates hidden Table fields. The nested Grid's `setup_fields()` does `frappe.meta.get_docfield(this.frm.doctype, this.df.fieldname)` i.e. `get_docfield("Purchase Receipt", "vehicle_details")`. That lookup was `None` because the field was on Purchase Receipt Item. The next access (`this.df.reqd` / `get_field_display_status`) threw and aborted render. Verified on the site before the fix: `get_docfield("Purchase Receipt", "vehicle_details")` was None; the field existed only on Purchase Receipt Item (`hidden=1`). No Client Scripts on Purchase Receipt or Purchase Receipt Item. `hidden=1` is not enough to keep a Table out of the row-form layout.
- Qty totals and Save appearing stuck are consistent with the same uncaught exception aborting later form/grid handlers. They were not separately reproduced without a browser.

### Fix

Moved storage off the item row:

- Hidden Table Custom Field `vehicle_details` is now on **Purchase Receipt** (`insert_after` items).
- Child DocType `Purchase Receipt Vehicle Detail` has a `pr_detail` Data field (Purchase Receipt Item name), same pattern as ERPNext `po_detail` / `pr_detail`.
- The **Vehicle Details** button stays on the Purchase Receipt Item row form.
- Dialog design is unchanged (editable Serial No column, addable rows, hidden child table, submit-time write to Serial Nos). Client Save writes rows on the parent table filtered by `pr_detail`.
- Patch `erpcloud_elafauto.patches.v15_0.move_vehicle_details_to_purchase_receipt` deletes leftover Custom Field `Purchase Receipt Item-vehicle_details`. The child-of-child onload/persist hooks were removed; parent child tables save automatically.
- Regression test `test_vehicle_details_table_is_on_purchase_receipt_not_item`: no `vehicle_details` on Purchase Receipt Item meta; button present and not hidden; hidden Table on Purchase Receipt; `pr_detail` on the child DocType.

### Commands and results (actual)

1. `bench --site elafauto.local migrate` — succeeded. Patch deleted `Purchase Receipt Item-vehicle_details`. After migrate: Purchase Receipt Item has no `vehicle_details` field; button `vehicle_details_btn` is present and not hidden; Purchase Receipt has hidden Table `vehicle_details` (options `Purchase Receipt Vehicle Detail`). `get_docfield("Purchase Receipt", "vehicle_details")` is now defined (the lookup that used to throw). Installed app version 15.0.5.
2. `bench --site elafauto.local run-tests --app erpcloud_elafauto --skip-test-records` — **Ran 23 tests in 3.602s — OK** (23 passed, 0 failed). Previous 22 plus the new metadata regression. Test data rolled back.
3. `bench build --app erpcloud_elafauto` — succeeded (87.711 ms). `list-apps` shows `erpcloud_elafauto 15.0.5 feature/vehicle-masters`. Asset sizes after build: `/assets/erpcloud_elafauto/js/purchase_receipt_vehicle_details.js` **5411** bytes (was 4861 in 15.0.4); `purchase_receipt.js` **1169** bytes (was 1223). `app_include_js` URLs include `?v=15.0.5` so a stale cached copy of the 15.0.4 script is not reused. `assets.json` mtime feeds Frappe `build_version` / `_version_number` (localStorage metadata cache).

### Site data after the fix

No Purchase Receipts remain on `elafauto.local`. The only Serial No left is slice-1 `EA-DEMO-SN-0001` (VIN `EADEMO00000000001`). Unsaved UI drafts are fine; do not leave submitted demo receipts or extra Serial Nos behind.

### Live demo must pass (after a hard refresh)

1. Open a **new** Purchase Receipt as Administrator at http://127.0.0.1:8020/app/purchase-receipt/new (or http://elafauto.local:8020).
2. Set Supplier **EA Demo Supplier** and warehouse **Stores - EATC**.
3. Add item **EA-DEMO-ALSVIN-FO-RED-2026**.
4. Click the item row number / pencil: the row form must open (`grid-row-open` on the row, form height not 0). The **Vehicle Details** button must be visible on that form.
5. Change Qty to 2: **Total Quantity** must update to 2.
6. Ctrl+S / Save must send a request and leave the "Not Saved" state (normal validations if other required fields are still empty are expected).
7. Then use Vehicle Details as in 15.0.4: enter unique Serial No / VIN / Chassis / Engine (do not reuse `EADEMO00000000001`), Save the dialog, Save the receipt, Submit, and confirm identifiers on the new Serial Nos.

Playwright-free verification covered meta, the Grid.setup_fields lookup, the full test suite, and leftover-data checks. A real pencil-click / Total Quantity / Ctrl+S path in a browser was not driven from this box.


## 15.0.6 — VIN / Chassis / Engine fields on the Purchase Receipt item row (1 Dec 2026, Asia/Riyadh)

Local only. No push, no staging or production change, no live customer data. Owner CLEAR (typed): build Option A as three small text fields next to Serial No, and drop the Vehicle Details dialog.

### Root cause of the 15.0.5 submit failure (brief)

Draft `MAT-PRE-2026-00001` (local synthetic, later deleted) stored two `vehicle_details` rows with VIN / Chassis / Engine filled, and the item Serial No field had `EA-LIVE-0001` / `EA-LIVE-0002`. `pr_detail` was still the temporary client name `new-purchase-receipt-item-fytxwlaxmq`, while the saved item row name was `9o4tejmtos`. Submit looked up details by the saved item name, found none, and threw "Vehicle Details are missing for Serial No EA-LIVE-0001, EA-LIVE-0002." No EA-LIVE Serial Nos were created.

### What changed

- Removed: Vehicle Details button, hidden Table on Purchase Receipt, child DocType `Purchase Receipt Vehicle Detail`, and the dialog JS. Patch `replace_vehicle_details_dialog_with_item_fields` deletes only those app artifacts.
- Added: Custom Fields `vin_numbers`, `chassis_numbers`, `engine_numbers` (Small Text, labels VIN / Chassis / Engine, no descriptions) on Purchase Receipt Item, `insert_after` Serial No, `depends_on` `use_serial_batch_fields === 1`. Client script also hides them when the item does not have `has_serial_no`.
- Server: validate trims CR / CRLF / whitespace on pasted lines. before_submit (serial-tracked items) requires line counts equal to the v15 `get_serial_nos` count, no blank lines, no duplicates within a field or across rows, and identifiers not already used on another Serial No. on_submit writes the three values onto each Serial No by line position. Existing Serial No unique hook is unchanged.

### Commands and results (actual)

1. `bench --site elafauto.local migrate` — succeeded. Patch `replace_vehicle_details_dialog_with_item_fields` deleted the button, the hidden table field, and DocType `Purchase Receipt Vehicle Detail`. Custom Fields `vin_numbers`, `chassis_numbers`, `engine_numbers` (Small Text, labels VIN / Chassis / Engine) are on Purchase Receipt Item after `serial_no`, with `depends_on` `use_serial_batch_fields === 1`. Installed app version 15.0.6.
2. `bench --site elafauto.local run-tests --app erpcloud_elafauto --skip-test-records` — **Ran 28 tests in 4.367s — OK** (28 passed, 0 failed). Coverage includes submit write-through, missing VIN, duplicates, VIN already on another Serial No, line-count mismatch, blank lines, Windows CRLF paste, re-save after edit, a NEW-doc insert with a temporary item row name, and metadata (dialog artifacts gone; identifier fields present; Serial No vehicle fields still the write targets).
3. `bench build --app erpcloud_elafauto` — succeeded (87.077 ms). `list-apps` shows `erpcloud_elafauto 15.0.6 feature/vehicle-masters`. `/assets/erpcloud_elafauto/js/purchase_receipt.js` is 1374 bytes. The old `purchase_receipt_vehicle_details.js` is no longer served. `vehicle_picker.js` is cache-busted with `?v=15.0.6`.

### Site data

Local synthetic draft `MAT-PRE-2026-00001` was deleted after inspection, including cancelled leftover GL / Stock Ledger entries from the failed submit. No Purchase Receipts remain. The only Serial No left is slice-1 `EA-DEMO-SN-0001` (VIN `EADEMO00000000001`). No `EA-LIVE-0001` / `EA-LIVE-0002` Serial Nos were created.

### Live demo must pass (hard-refresh first)

1. Login as Administrator at http://127.0.0.1:8020/app/purchase-receipt/new
2. Supplier **EA Demo Supplier**, warehouse **Stores - EATC**.
3. Add item **EA-DEMO-ALSVIN-FO-RED-2026**, qty 2, rate 62000.
4. The item row form must open. After Serial No, VIN, Chassis and Engine fields must be visible (Use Serial No / Batch Fields on). There is no Vehicle Details button or dialog.
5. Enter two Serial Nos (one per line). Paste or type two VIN / Chassis / Engine values in the same order (do not reuse VIN `EADEMO00000000001`).
6. Qty change updates Total Quantity; Save works.
7. Submit. Open the new Serial Nos and confirm VIN / Chassis / Engine were written there.

A real browser click-through was not driven from this box (the desktop Chrome session was left for the Owner's demo; no Playwright; headless Desk driving was not run).

## 15.0.8 — Item Name auto-generation and Model Year (2 Dec 2026, Asia/Riyadh)

Local build only. No push, no staging or production change, no live customer data.

### Scope

Item Name built from the Vehicle section (server `before_validate` hook plus live preview on the Item form), new Item Custom Field Model Year (Int, after Interior Color, Other Options moved after it), Description fill, 140-character guard. Branch `feature/item-name-autogen` (off `feature/vehicle-masters`).

### Environment

Same isolated bench as above: `/home/box/elafauto-local/frappe-bench`, site `elafauto.local` (Frappe 15.125.0, ERPNext 15.124.3, Python 3.12).

### Commands and results (actual)

```
bench --site elafauto.local migrate
bench --site elafauto.local run-tests --app erpcloud_elafauto --skip-test-records
```

- Baseline before the change: Ran 28 tests, OK.
- After the change: **Ran 51 tests, OK** (28 earlier + 23 new in `tests/test_item_name_autogen.py`).
- Existing tests that create vehicle Items now set `model_year` (it is mandatory for vehicle Items): `_make_item` in `test_vehicle_picker.py`, and three inline Items in `test_vehicle_masters.py`.
- Migrate applied the fixtures: Item field order is brand, vehicle_section, vehicle_model, vehicle_trim, vehicle_column_break, exterior_color, interior_color, **model_year**, other_options. `Item-model_year` is Int, `reqd=0`.
- Existing demo Items on the local site were not changed (names unchanged, `model_year` empty): no backfill.

### New test cases

Owner sample format; titles (not Link names) used for Model and Trim; Other Options joined by space with year last; blank parts skip their literals; preview endpoint equals the builder; name overrides a typed name on insert; `item_code` unchanged; Description filled when empty (including empty rich-text HTML); a hand-written Description is kept; name and generated Description follow detail changes; remarks excluded; Trim-only infers Model and Brand; Model Year mandatory when Brand or Model is set; range 1990 to next year (1989, next year + 1, five digits, negative all rejected); Model Year not globally mandatory and ordered after Interior Color; spare part untouched; names over 140 rejected (nothing saved) and exactly 140 accepted.

### Not verified

The Item form was not driven in a browser (no Playwright; no UI login was scripted). `item.js` passed `node --check`, is served at `/assets/erpcloud_elafauto/js/item.js`, and the preview method it calls is covered by a unit test. Live preview, read-only name, and the mandatory marker on Model Year still need a visual check in Desk.

## 15.0.9 — Item Name kept, optional Select Model Year, new-vehicle stock/serial defaults (2 Dec 2026, Asia/Riyadh)

Local build only. No push, no PR change, no staging or production change, no live customer data.

### Scope

Branch `feature/item-name-autogen-v2`, one commit on top of the pushed tip `6849062` (same tree as local `49ce26b`), so the PR #3 branch can be fast-forwarded later.

1. Model Year: Int to Select (2035 down to 2000, blank first), optional everywhere, no range check; a value, if set, must be in the list.
2. Item Name: editable and kept. Generated only when the name is empty (or, on a new document, equal to Item Code); never overwritten on save; live preview only fills while the name is empty, still the last suggestion, or equal to Item Code, on a new Item.
3. New vehicle Items: Maintain Stock and Has Serial No default to on (form: once, client side; non-Desk inserts: server side).

### Environment

Same isolated bench: `/home/box/elafauto-local/frappe-bench`, site `elafauto.local`. Started from the 15.0.8 state (Int column).

### Migrate from 15.0.8 (actual)

Before: `tabItem.model_year` was `int(11)`, Custom Field `Int`. Sample years set on two demo Items (2026 and 1995); the rest were 0.

`bench --site elafauto.local migrate` — exit 0. The new pre_model_sync patch ran. After: column `varchar(140)`, Custom Field `Select` (not mandatory, after interior_color, options 2035..2000), 2026 kept as `'2026'`, 1995 kept as `'1995'` (outside the list; kept, not blocked until that Item is saved), zero rows left holding `0` (now NULL). Fixture sync then ran without a fieldtype error. The sample values were reset afterwards.

### Tests (actual)

```
bench --site elafauto.local run-tests --app erpcloud_elafauto --skip-test-records
```

Before the change (15.0.8): 51 tests. After: **Ran 71 tests, OK** (28 earlier tests + 43 in `tests/test_item_name_autogen.py`, rewritten for the new rules). The two 15.0.8 edits to `test_vehicle_masters.py` / `test_vehicle_picker.py` (a Model Year on every fixture Item) were removed; the picker helper now sets `doc.flags.skip_vehicle_item_defaults` so its explicit `has_serial_no` values stay as written.

### Browser check (actual)

Headless Chrome 156 driven through the DevTools protocol against `http://127.0.0.1:8020` as a temporary local-only System Manager user (created for the run, deleted afterwards, random password, never printed). **18 of 18 checks passed**: Model Year renders as a Select, newest first, not mandatory; field order interior_color, model_year, other_options; Item Name not read-only; Item Code copied into Item Name, then replaced by the suggestion when Brand is chosen; Maintain Stock and Has Serial No ticked once; suggestion follows Model, colours, Trim, and Model Year (year last); a typed name is not overwritten by later changes; unticked Has Serial No stays unticked; blank year gives a name without year; saving with no Model Year works and Description is filled from the name; after saving, changing details does not touch the name; a spare part form is untouched. The test Item created in the run was deleted.

### Not verified

Frappe Cloud staging (not touched). Data Import and REST API inserts were covered by unit tests, not by running an import. The Select choice list in a real mouse-driven dropdown was checked through the field definition, not by clicking the dropdown.

## 15.1.0 — Vehicle Price Breakdown (2 Dec 2026, Asia/Riyadh)

Local build only. No push, no PR, no staging or production change, no live customer data.

### Scope

Branch `feature/vehicle-price-breakdown`, local, on top of `63d6659` (15.0.9, PR #4 branch). New submittable DocType Vehicle Price Breakdown, Create buttons on Quotation and Sales Order, Connections on both, Print Format, Customer QID custom field, workspace shortcut. See CHANGELOG 15.1.0.

### Environment

Same isolated bench: `/home/box/elafauto-local/frappe-bench`, site `elafauto.local`, `http://127.0.0.1:8020`.

### Migrate and build (actual)

`bench --site elafauto.local migrate` — exit 0; DocType, Print Format, `Customer-qid` and the workspace shortcut present afterwards. `bench build --app erpcloud_elafauto` — done; `/assets/erpcloud_elafauto/js/sales_order.js` HTTP 200.

### Tests (actual)

```
bench --site elafauto.local run-tests --app erpcloud_elafauto --skip-test-records
```

Before: 71 tests. After: **Ran 92 tests, OK** (71 earlier + 21 in `tests/test_vehicle_price_breakdown.py`).

New cases: Owner sample (48,000 / 9,000 / 7% / 2 years / 36 months -> 39,000, 5,460, 44,460, 1,235, 53,460); Cash; percentage down payment (18.75% -> 9,000; 25% -> 12,000); 5-year option (13,650 interest, 877.5 -> 878 monthly, rounding difference 30); whole-unit rounding with a negative difference; create from Quotation (customer, QID, vehicle, price prefilled; VPB- series); direct Sales Order without Quotation with Serial No chassis / engine, then submit; Sales Order made from a Quotation links both; Cash clears instalment fields; remark and free services do not change totals; validations (down payment above price, negative, percent over 100, years 4, months 0, no source, vehicle not on the document, payment method Bank); Serial No of another Item rejected; first vehicle row picked over a spare part row and another row selectable; cancelled Quotation rejected; Connections data for Quotation and Sales Order; meta (submittable, options, depends_on / mandatory_depends_on, no discount field, default print format, Customer QID); print renders; Create buttons and hooks.

### Browser check (actual)

Headless Chrome 156 through the DevTools protocol, logged in as the local Administrator. **18 of 18 checks passed**: demo record opens with instalment fields visible and totals 53,460 / 1,235; Sales Order shows Create > Vehicle Price Breakdown; Sales Order Connections tab shows Vehicle Price Breakdown with count 1; the button opens a new pre-filled breakdown (customer, QID, vehicle, Cash Value 48,000); instalment inputs hidden for Cash; on Instalment they show and become mandatory, and the live calculation gives 39,000 / 5,460 / 44,460 / 1,235 / 53,460; 25% down payment gives 12,000; back to Cash hides and clears them; Quotation shows Create > Vehicle Price Breakdown; print preview renders the form, totals and checklist. The new form opened by the button was not saved.

### Local demo data

Customer `EA Demo VPB Customer` (QID / mobile / email are dummy values), Price List `EA Demo VPB Selling` (48,000 for `EA-DEMO-ALSVIN-FO-RED-2026`), Model Year 2026 set on that demo Item, draft Sales Order `SAL-ORD-2026-00001`, draft Vehicle Price Breakdown `VPB-2026-00001` (Instalment, Owner sample numbers, Serial No `EA-DEMO-SN-0001`).

### Not verified

Frappe Cloud staging (not touched). PDF download (wkhtmltopdf) was not run; the HTML print view was. The Quotation's Connections card was checked through the dashboard data and a unit test, not on screen (no demo breakdown is linked to a Quotation).

### 15.1.0 follow-up: Select Vehicle on Sales Order, Color Code, Model Code, automatic Item Code (2 Dec 2026, Asia/Riyadh)

Local only, two further commits on `feature/vehicle-price-breakdown` (57f3136 untouched). No push, no PR, no staging, no deploy.

- `bench --site elafauto.local migrate` and `bench build --app erpcloud_elafauto` ran clean. Site Item Naming By is "Item Code" (checked through `frappe.db.get_default`).
- Frappe order of events checked in `naming.set_new_name`: `before_naming` -> controller `autoname` -> `before_validate`. Hence the code is set in `before_naming`.
- Tests: 92 before, **114 after, OK** (`tests/test_codes_and_so_picker.py`, 22 tests). Colours / Trim fields and list flags, unique-if-set Color Code (trim, case-insensitive, blank never clashes, same code allowed on the other master), field order and `fetch_from` of Model Code, code builder (missing codes give no code), Interior Color and year excluded, preview endpoint, server fallback from blank code, typed code kept, duplicate generated code rejected with a clear message, no invention when codes are missing, opt-out flag, spare parts untouched, existing Item never renamed, Naming Series mode left alone, Sales Order picker served (with stock information), a direct Sales Order and a Sales Order made from a Quotation both insert, JS wiring. All earlier Item Name tests pass unchanged.
- Browser (headless Chrome, local Administrator): **20 of 20 checks passed**: Exterior / Interior Color lists show Color Name and Color Code; Vehicle Trim list shows Model Code; on a new Item Model Code is fetched read-only right after Trim, the code ALS3-R01 appears once Trim and Exterior are set, Interior Color does not change it, it follows Exterior Color to ALS3-W01, a typed code is kept when the colour changes again, Item Name is still generated; an existing Item opens clean with its own code; a new Sales Order shows Select Vehicle, the dialog cascades Brand / Model / Trim / colours, shows the matched Item with stock information, and Add Item fills the row (qty 1, rate 75,000); a saved draft Sales Order keeps both the picker and Create > Vehicle Price Breakdown. Nothing from the new forms was saved.
- Local demo values set for the check: Model Code `ALS3` on trim Alsvin Full Option; Color Code `R01` (EA Red), `W01` (EA White), `IBK` (EA Black interior).

Not verified: Frappe Cloud; Data Import of a CSV with blank Item Code (covered by the API-style unit test, not by an import run); submitting a Sales Order built with the picker; saving a Sales Order from the picker in the browser; Naming Series mode on the form (unit test only).

### 15.1.1 — Vehicle Price Breakdown fixes (2 Dec 2026, Asia/Riyadh)

Local only, one commit on `feature/vehicle-price-breakdown` on top of `db2a8e3`. No push, no PR, no staging, no deploy.

- Full suite: **131 tests, OK** (`bench --site elafauto.local run-tests --app erpcloud_elafauto`). `bench migrate` ran clean.
- Real stock reservation checked: Sales Order SAL-ORD-2026-00002 with a Stock Reservation Entry on serial EA-LIVE-0001 gave a breakdown with VIN, Engine, Chassis filled from that unit. A Quotation breakdown lists only EA-LIVE-0002 in the VIN picker (the other unit is reserved); picking it fills Engine, Chassis and the hidden Serial No.
- Browser (headless Chrome): three-column header, hidden Serial No, Instalment Months read-only and follows Years Charged live (12/24/36/48/60), Years Charged lists 1 to 5. Screenshots 20 to 24 under `/workspace/vpb-screens/`.
- A local Property Setter for `naming_series` options (created by Frappe on the first document) had to be removed locally so the new options show; a site that already has one keeps `VPB-.YYYY.-` as its option, which produces the same names.

Not verified: Frappe Cloud; PDF download; Data Import.

