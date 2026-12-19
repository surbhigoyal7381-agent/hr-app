// Slice 181 (ALV-704): an orange banner when loan, advance and loss recovery take more than the
// company's limit of gross pay. A warning only. The server works the answer out and hands it to
// the form (recovery_limit.slip_onload, HR roles only); this file only draws it, and has no rule of its own.
// Slice 186 (ALV-708): the notes and history on a slip are for HR only. The SERVER decides: it sends the
// `alvoraa_slip_notes` flag (with the one line of wording) in __onload to HR in scope, and to nobody else.
// This file only draws what it is sent. It holds no role rule and no wording of its own. Hiding the Activity
// area here is cosmetic; the notes themselves never reach a person the server did not send them to.
// Frappe's footer un-hides itself on every render_complete, and the FIRST one fires before any form script
// of ours has run (onload and refresh are queued behind it). So the footer's refresh is wrapped once, here,
// when this file loads, which is before any form (and so any footer) exists: no flag means the Activity area
// stays hidden in the same step, with no frame in which it shows. Other doctypes pass straight through.
if (frappe.ui.form.Footer && !frappe.ui.form.Footer.prototype.alvoraa_slip_notes_wrapped) {
	const original = frappe.ui.form.Footer.prototype.refresh;
	frappe.ui.form.Footer.prototype.alvoraa_slip_notes_wrapped = true;
	frappe.ui.form.Footer.prototype.refresh = function () {
		if (this.frm.doctype !== "Salary Slip") return original.apply(this, arguments);
		const flag = this.frm.doc.__onload && this.frm.doc.__onload.alvoraa_slip_notes;
		this.wrapper.find(".alvoraa-slip-notes-hint").remove();
		if (!flag) {
			this.parent.addClass("hide");
			return;
		}
		original.apply(this, arguments);
		const line = $("<div>", { class: "alvoraa-slip-notes-hint text-muted", role: "note" })
			.css({ "font-size": "12px", "margin-top": "var(--margin-xs)" })
			.append($("<span>", { "aria-hidden": "true" }).text("\u24D8 "), $("<span>").text(flag.hint || ""));
		this.wrapper.find(".comment-box").after(line);
	};
}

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
