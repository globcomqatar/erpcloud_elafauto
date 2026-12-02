# ERPCloud ElafAuto

Enterprise Resource Planning ERPCloud Custom Development for ElafAuto Qatar.

Technical name: `erpcloud_elafauto`. Desk title and module: **ERPCloud ElafAuto**.

Current version: **15.1.0**. See [CHANGELOG.md](CHANGELOG.md).

This custom app holds ElafAuto-specific extensions for ERPNext v15. It does not change Frappe or ERPNext core. Standard Brand is reused. Vehicle Model, Vehicle Trim, Exterior Color, Interior Color, and Other Option are masters in this app. Item gains vehicle Link fields, an optional Model Year (Select) field, and an Other Options table; for a new vehicle Item the Item Name is suggested from these details (never overwriting a name that exists), and Maintain Stock and Has Serial No default to on. Serial No gains VIN, Chassis Number, and Engine Number. Quotations, Sales Orders and Purchase Orders have a Select Vehicle picker that resolves an existing Item from Brand, Model, Trim, and colors. Purchase Receipts have a Vehicle Details dialog to enter Serial No, VIN, Chassis and Engine when receiving a vehicle. A Vehicle Price Breakdown document (Create menu on Quotation and Sales Order) records the cash or instalment price breakdown for a customer and vehicle, with a print format in the ElafAuto form layout. Customer gains a QID field. Exterior and Interior Color have an optional Color Code, Vehicle Trim has a Model Code, and a new Item gets the suggested Item Code `{Model Code}-{Color Code}`.

## Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch develop
bench install-app erpcloud_elafauto
```

Required app: `erpnext` (ERPNext v15).

## Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/erpcloud_elafauto
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

## License

mit
