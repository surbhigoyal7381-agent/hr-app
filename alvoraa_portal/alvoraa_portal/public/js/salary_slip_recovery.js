// Slice 181 (ALV-704): an orange banner when loan, advance and loss recovery take more than the
// company's limit of gross pay. A warning only. The server works the answer out and hands it to
// the form (recovery_limit.slip_onload, HR roles only); this file only draws it, and has no rule of its own.
frappe.ui.form.on("Salary Slip", {
	refresh(frm) {
		const r = frm.doc.__onload && frm.doc.__onload.alvoraa_recovery;
		if (!r || r.state !== "over" || frm.doc.docstatus === 2) return;
		const money = (v) =>
			(get_currency_symbol(frm.doc.currency) || "") + new Intl.NumberFormat("en-IN").format(Math.round(v));
		const esc = frappe.utils.escape_html;
		const parts = Object.keys(r.parts).map((k) => `${esc(k)} ${money(r.parts[k])}`);
		parts.push(`${esc(__("Total"))} ${money(r.total)}`);
		const submit = frm.doc.docstatus === 0 ? `<div>${esc(__("You can still submit this slip."))}</div>` : "";
		frm.dashboard.set_headline_alert(
			`<span role="status"><b>${esc(__("Over limit"))}</b> ` +
				esc(
					__("Loan and advance recovery is {0}, which is {1}% of gross pay {2} on this slip. The company limit is {3}%.", [
						money(r.total), r.pct, money(r.gross), r.limit,
					])
				) +
				`<div>${parts.join(" · ")}</div>${submit}</span>`,
			"orange",
			true
		);
		if (frm.doc.docstatus === 0) frm.page.set_indicator(__("Draft · Over limit"), "orange");
	},
});
