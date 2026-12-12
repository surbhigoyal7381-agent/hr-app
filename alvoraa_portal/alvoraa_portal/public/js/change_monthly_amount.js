// ALV-659: HR Manager changes the monthly amount of a running loan, advance or deduction.
// The button is a convenience. The server decides: who may, what is refused, and every number
// (advance_change.preview and advance_change.change). The dialog only shows its answer before anything is saved.
frappe.provide("alvoraa");

alvoraa.change_amount = function (frm) {
	const doctype = frm.doctype, name = frm.doc.name;
	// The same look as the portal card: "₹20,704" and "August 2027" (format_currency would give "₹ 20,704").
	const money = (v) => (get_currency_symbol(frm.doc.currency) || "") + new Intl.NumberFormat("en-IN").format(Math.round(v));
	const outside = __("If you also deduct this outside Alvora (your own payroll or register), change it there too, from the same month.");
	const mon = (d) => moment(String(d).slice(0, 10)).format("MMMM YYYY");
	const d = new frappe.ui.Dialog({
		title: __("Change monthly amount"),
		fields: [
			{fieldtype: "HTML", fieldname: "intro", options: "<p class='text-muted'>" +
				__("What is still owed stays the same. No new interest is added. Type the new number of months, or the new monthly amount.") + " " + frappe.utils.escape_html(outside) + "</p>"},
			{fieldname: "by", fieldtype: "Select", label: __("Change by"), options: [__("Number of months"), __("Monthly amount")].join("\n"), default: __("Number of months")},
			{fieldname: "value", fieldtype: "Int", label: __("New value"), reqd: 1},
			{fieldname: "start", fieldtype: "Select", label: __("Starts in"), options: [__("Next month"), __("This month")].join("\n"), default: __("Next month")},
			{fieldtype: "HTML", fieldname: "result", options: "<div class='alvoraa-change-result' role='status' aria-live='polite'></div>"},
			{fieldname: "note", fieldtype: "Data", length: 140, label: __("Who in management agreed, and the date"), reqd: 1},
		],
		primary_action_label: __("Change monthly amount"),
		primary_action(v) {
			d.get_primary_btn().prop("disabled", true);
			frappe.call({
				method: "alvoraa_portal.hr_api.change_monthly_amount", type: "POST", args: args(v, true),
				callback: () => { d.hide(); frappe.show_alert({indicator: "green", message: __("The monthly amount is changed.") + " " + outside}, 12); frm.reload_doc(); },
				error: (body) => {
					// In this Frappe the callback gets the response body itself, or nothing (a permission refusal).
					d.get_primary_btn().prop("disabled", false).removeClass("disabled");
					show("<div class='alert alert-warning'>" + frappe.utils.escape_html(
						reason(body) || __("The change was refused or did not reach the server. Reload the form to check before you try again.")) + "</div>");
				},
			});
		},
	});
	let shown = null;     // the running deduction the last preview was worked out on: the server refuses if it has moved on
	const by_months = (v) => v.by !== __("Monthly amount");
	function args(v, with_note) {
		const a = {doctype: doctype, name: name, start: v.start === __("This month") ? frappe.datetime.get_today().slice(0, 7) : null};
		a[by_months(v) ? "months" : "amount"] = v.value;
		if (with_note) { a.note = v.note; a.shown = shown; }
		return a;
	}
	// The server's own sentence from a failed call: `_server_messages` is a JSON list of JSON strings.
	function reason(body) {
		try {
			const b = (body && body.responseJSON) || body || {};
			return JSON.parse(b._server_messages).map((m) => JSON.parse(m).message).join(" ");
		} catch (e) { return ""; }
	}
	const show = (html) => d.$body.find(".alvoraa-change-result").html(html);
	let timer = null;
	function preview() {
		clearTimeout(timer);
		timer = setTimeout(() => {
			const v = d.get_values(true) || {};
			d.get_primary_btn().prop("disabled", true);
			if (!v.value) { show(""); return; }
			frappe.call({
				method: "alvoraa_portal.hr_api.preview_monthly_amount", type: "POST", args: args(v, false), silent: true, freeze: false,
				callback: (r) => {
					const p = r.message || {};
					shown = p.row;
					let t = __("Still owed: {0}. New: {1} a month for {2} months, from {3} to {4}.",
						[money(p.owed), money(p.emi), p.k, mon(p.first_month), mon(p.to_date)]);
					if (p.final) t += " " + __("Then {0} in {1}, the last month.", [money(p.final), mon(p.final_on)]);
					if (p.old_final_row) t += " " + __("The old last-month row {0} ({1} in {2}) is switched off.", [p.old_final_row, money(p.old_final), mon(p.old_final_on)]);
					if (p.this_month_rolled) t += " " + (doctype === "Additional Salary"
						? __("This month's slip is not made yet, so nothing is taken for this deduction this month. That amount is spread into the new months.")
						: __("This month's slip is not made yet, so nothing is taken for this loan this month. That amount is spread into the new months."));
					show("<div class='alert alert-info'>" + frappe.utils.escape_html(t) + "</div>");
					d.get_primary_btn().prop("disabled", false);
				},
				error: (xhr) => {
					// The server's own words, shown here instead of a pop-up on every key press.
					show("<div class='alert alert-warning'>" + frappe.utils.escape_html(reason(xhr) || __("This cannot be changed. Nothing was changed.")) + "</div>");
				},
			});
		}, 400);
	}
	d.fields_dict.value.df.onchange = preview;
	d.fields_dict.by.df.onchange = preview;
	d.fields_dict.start.df.onchange = preview;
	d.show();
	d.get_primary_btn().prop("disabled", true);
};

frappe.ui.form.on("Additional Salary", {
	refresh(frm) {
		// A running, recurring deduction. The server refuses the rest: a deduction a loan request owns, an earning, a one-time row.
		if (frm.doc.docstatus !== 1 || frm.doc.disabled || !frm.doc.is_recurring || frm.doc.type !== "Deduction") return;
		if (!frappe.user.has_role("HR Manager")) return;
		frm.add_custom_button(__("Change monthly amount"), () => alvoraa.change_amount(frm), __("HR"));
	},
});
