# ERPCloud ElafAuto — self-test notes (v15.0.2)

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
