# Changelog

All notable changes to ERPCloud ElafAuto (`erpcloud_elafauto`) are recorded here.

The app version is `erpcloud_elafauto.__version__` (also the flit/pyproject dynamic version).

## 15.0.1 - 2026-12-01

First release.

- Desk title, module, and workspace display name: ERPCloud ElafAuto.
- Vehicle masters: Vehicle Model (Link to standard Brand), Vehicle Trim (Link to Vehicle Model), Exterior Color, Interior Color, Other Option, and child table Item Vehicle Option.
- Item custom fields (Vehicle section, next to standard Brand): Model, Trim, Exterior Color, Interior Color, Other Options table. Model is filtered by Brand; Trim is filtered by Model.
- Serial No custom fields: VIN Number, Chassis Number, Engine Number (Data, unique), with a validate hook as a second uniqueness check.
