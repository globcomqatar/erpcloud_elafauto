// Copyright (c) 2026, Globcom Qatar and contributors
// For license information, please see license.txt

const VPB_METHOD =
	"erpcloud_elafauto.erpcloud_elafauto.doctype.vehicle_price_breakdown.vehicle_price_breakdown";

const VPB_INSTALMENT_FIELDS = [
	"interest_rate",
	"years_charged",
	"instalment_months",
	"first_cheque_date",
	"loan_amount",
	"interest_amount",
	"total_with_interest",
	"monthly_instalment",
	"rounding_difference",
];

function vpb_round_half_up(value) {
	const v = flt(value);
	return Math.sign(v) * Math.floor(Math.abs(v) + 0.5);
}

function vpb_calculate(frm) {
	if (frm.doc.docstatus !== 0) return;
	const doc = frm.doc;
	const prec = precision("balance", doc) || 2;
	const selling_price = flt(doc.selling_price, prec);
	let down_amount = flt(doc.down_payment_amount, prec);
	let down_percent = flt(doc.down_payment_percent);
	if (doc.down_payment_type === "Percentage") {
		down_amount = flt((selling_price * down_percent) / 100, prec);
	} else {
		down_percent = selling_price ? flt((down_amount * 100) / selling_price, 6) : 0;
	}
	const balance = flt(selling_price - down_amount, prec);
	const values = {
		down_payment_amount: down_amount,
		down_payment_percent: down_percent,
		balance: balance,
		total_deal_price: selling_price,
	};
	if (doc.payment_method === "Instalment") {
		const loan = balance;
		const interest = flt(
			((loan * flt(doc.interest_rate)) / 100) * cint(doc.years_charged),
			prec
		);
		const total_with_interest = flt(loan + interest, prec);
		const months = cint(doc.years_charged) * 12;
		const monthly = months > 0 ? flt(vpb_round_half_up(total_with_interest / months), prec) : 0;
		Object.assign(values, {
			loan_amount: loan,
			interest_amount: interest,
			instalment_months: months,
			total_with_interest: total_with_interest,
			monthly_instalment: monthly,
			rounding_difference:
				months > 0 ? flt(monthly * months - total_with_interest, prec) : 0,
			total_deal_price: flt(total_with_interest + down_amount, prec),
		});
	}
	const changed = {};
	Object.keys(values).forEach((key) => {
		if (flt(doc[key]) !== flt(values[key])) changed[key] = values[key];
	});
	if (Object.keys(changed).length) frm.set_value(changed);
}

function vpb_pull_source(frm, opts) {
	if (frm.doc.docstatus !== 0) return;
	if (!frm.doc.quotation && !frm.doc.sales_order) return;
	frappe.call({
		method: `${VPB_METHOD}.get_source_details`,
		args: {
			quotation: frm.doc.quotation || null,
			sales_order: frm.doc.sales_order || null,
			item_code: frm.doc.item_code || null,
		},
		callback(r) {
			if (!r.message) return;
			const values = Object.assign({}, r.message);
			const vehicle = values.vehicle || {};
			frm._vpb_customer_has = {
				qid: !!values.customer_has_qid,
				mobile: !!values.customer_has_mobile,
			};
			delete values.vehicle;
			delete values.customer_has_qid;
			delete values.customer_has_mobile;
			if (frm.doc.quotation) delete values.quotation;
			// Mobile and QID typed here are kept when the Customer has none
			if (!values.customer_qid) delete values.customer_qid;
			if (!values.mobile_no) delete values.mobile_no;
			// The reserved / recorded unit fills VIN, Engine and Chassis unless the user already has a unit
			if (!(opts && opts.keep_vehicle) && vehicle.vin_number !== undefined) {
				Object.assign(values, {
					vin_number: vehicle.vin_number || "",
					engine_number: vehicle.engine_number || "",
					chassis_number: vehicle.chassis_number || "",
					serial_no: vehicle.serial_no || "",
				});
			}
			frm.set_value(values).then(() => {
				vpb_calculate(frm);
				vpb_toggle_customer_fields(frm);
				vpb_load_vin_options(frm);
			});
		},
	});
}

// Mobile and QID are data entry only while the Customer has none
function vpb_toggle_customer_fields(frm) {
	if (frm.doc.docstatus !== 0) return;
	const has = frm._vpb_customer_has || {
		qid: !!(frm.doc.__onload && frm.doc.__onload.customer_has_qid),
		mobile: !!(frm.doc.__onload && frm.doc.__onload.customer_has_mobile),
	};
	frm.set_df_property("customer_qid", "read_only", has.qid ? 1 : 0);
	frm.set_df_property("mobile_no", "read_only", has.mobile ? 1 : 0);
}

// VIN picker: in-stock units of the vehicle Item, shown by VIN. Any other VIN can still be typed.
function vpb_load_vin_options(frm) {
	const field = frm.fields_dict.vin_number;
	if (!field || frm.doc.docstatus !== 0 || !frm.doc.item_code) return;
	field.df.ignore_validation = 1;
	frappe.call({
		method: `${VPB_METHOD}.get_vin_options`,
		args: {
			item_code: frm.doc.item_code,
			quotation: frm.doc.quotation || null,
			sales_order: frm.doc.sales_order || null,
			vpb: frm.is_new() ? null : frm.doc.name,
		},
		callback(r) {
			field.set_data(r.message || []);
		},
	});
}

function vpb_fill_from_vin(frm) {
	if (!frm.doc.item_code || !frm.doc.vin_number) return;
	frappe.call({
		method: `${VPB_METHOD}.get_vehicle_by_vin`,
		args: { item_code: frm.doc.item_code, vin_number: frm.doc.vin_number },
		callback(r) {
			const unit = r.message || {};
			if (!unit.serial_no) {
				frm.set_value("serial_no", "");
				return;
			}
			frm.set_value({
				serial_no: unit.serial_no,
				engine_number: unit.engine_number || frm.doc.engine_number,
				chassis_number: unit.chassis_number || frm.doc.chassis_number,
			});
		},
	});
}

frappe.ui.form.on("Vehicle Price Breakdown", {
	setup(frm) {
		frm.set_query("item_code", () => {
			const names = frm._vpb_item_codes || [];
			return { filters: { name: ["in", names.length ? names : [""]] } };
		});
		frm.set_query("sales_order", () => {
			const filters = { docstatus: ["!=", 2] };
			if (frm.doc.customer) filters.customer = frm.doc.customer;
			return { filters };
		});
		frm.set_query("quotation", () => {
			const filters = { docstatus: ["!=", 2], quotation_to: "Customer" };
			if (frm.doc.customer) filters.party_name = frm.doc.customer;
			return { filters };
		});
	},

	refresh(frm) {
		vpb_load_item_codes(frm);
		vpb_toggle_customer_fields(frm);
		vpb_load_vin_options(frm);
	},

	vin_number: vpb_fill_from_vin,

	quotation(frm) {
		vpb_load_item_codes(frm);
		vpb_pull_source(frm);
	},

	sales_order(frm) {
		vpb_load_item_codes(frm);
		vpb_pull_source(frm);
	},

	item_code(frm) {
		// A new vehicle means a new unit
		frm.set_value({ item_row: "", serial_no: "", vin_number: "", engine_number: "", chassis_number: "" });
		if (frm.doc.item_code) vpb_pull_source(frm);
	},

	payment_method(frm) {
		if (frm.doc.payment_method !== "Instalment") {
			const cleared = {};
			VPB_INSTALMENT_FIELDS.forEach((f) => {
				if (frm.doc[f]) cleared[f] = null;
			});
			if (Object.keys(cleared).length) frm.set_value(cleared);
		}
		vpb_calculate(frm);
	},

	down_payment_type: vpb_calculate,
	down_payment_amount: vpb_calculate,
	down_payment_percent: vpb_calculate,
	selling_price: vpb_calculate,
	interest_rate: vpb_calculate,
	years_charged: vpb_calculate,
});

function vpb_load_item_codes(frm) {
	if (!frm.doc.quotation && !frm.doc.sales_order) {
		frm._vpb_item_codes = [];
		return;
	}
	frappe.call({
		method: `${VPB_METHOD}.get_vehicle_item_codes`,
		args: {
			quotation: frm.doc.quotation || null,
			sales_order: frm.doc.sales_order || null,
		},
		callback(r) {
			frm._vpb_item_codes = r.message || [];
		},
	});
}
