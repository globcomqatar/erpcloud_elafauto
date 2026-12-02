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
		total_amount_due: balance,
		total_deal_price: selling_price,
	};
	if (doc.payment_method === "Instalment") {
		const loan = balance;
		const interest = flt(
			((loan * flt(doc.interest_rate)) / 100) * cint(doc.years_charged),
			prec
		);
		const total_with_interest = flt(loan + interest, prec);
		const months = cint(doc.instalment_months);
		const monthly = months > 0 ? flt(vpb_round_half_up(total_with_interest / months), prec) : 0;
		Object.assign(values, {
			loan_amount: loan,
			interest_amount: interest,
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

function vpb_pull_source(frm) {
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
			if (frm.doc.quotation) delete values.quotation;
			frm.set_value(values).then(() => vpb_calculate(frm));
		},
	});
}

frappe.ui.form.on("Vehicle Price Breakdown", {
	setup(frm) {
		frm.set_query("item_code", () => {
			const names = frm._vpb_item_codes || [];
			return { filters: { name: ["in", names.length ? names : [""]] } };
		});
		frm.set_query("serial_no", () => ({
			filters: { item_code: frm.doc.item_code || "" },
		}));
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
	},

	quotation(frm) {
		vpb_load_item_codes(frm);
		vpb_pull_source(frm);
	},

	sales_order(frm) {
		vpb_load_item_codes(frm);
		vpb_pull_source(frm);
	},

	item_code(frm) {
		frm.set_value("item_row", "");
		if (frm.doc.serial_no) frm.set_value("serial_no", "");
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
	instalment_months: vpb_calculate,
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
