// Slice 095: HR's steps on an approved advance or loan, on the Desk form.
// The buttons are a convenience. The server decides: who may do each step, in what order,
// and what each one refuses (advance_loans.set_documents, advance_loans.create_deduction).
frappe.ui.form.on("Employee Advance", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.alvoraa_kind) return;
		if (frm.doc.alvoraa_opening) {
			// Slice 174: an old loan or advance brought in from earlier records. None of the 095 steps apply: nobody is
			// asked to accept it, nothing is paid and no deduction is made by hand. The server refuses all of these too.
			frm.remove_custom_button(__("Payment"), __("Create"));
			frm.remove_custom_button(__("Payment"));
			frm.remove_custom_button(__("Deduction from Salary"), __("Create"));
			frm.remove_custom_button(__("Deduction from Salary"));
			frm.set_intro("<b>" + __("Started before Alvora") + "</b> " + __("These figures came from the old books and cannot be edited here. Ask the Alvora team to cancel this record.") +
				"<div>" + __("Signed balance sheet held: {0}. This is a record only. Nothing is blocked if the answer is No.", [frm.doc.alvoraa_open_signed ? __("Yes") : __("No")]) + "</div>", "blue");
			if (frm.doc.alvoraa_kind === "Advance") {
				frm.set_df_property("alvoraa_emi", "label", __("Monthly amount"));
			}
			// ALV-659: a live old loan can have its monthly amount changed. The server refuses anything else.
			if (frm.doc.docstatus === 1 && frm.doc.alvoraa_open_state === "Live" && frm.doc.alvoraa_deduction && frappe.user.has_role("HR Manager")) {
				frm.add_custom_button(__("Change monthly amount"), () => alvoraa.change_amount(frm), __("HR"));
			}
			return;
		}
		if (frm.doc.docstatus === 1 && frm.doc.alvoraa_paid_on) {
			// D-5: hrms's own status ("Unpaid") follows Paid Amount, which only a Payment Entry sets. It is left alone
			// (setting it by hand would change what Full and Final asks for, ALV-654), so the form shows our own pill.
			frm.page.set_indicator(__("Paid on {0}", [day(frm.doc.alvoraa_paid_on)]), "green");
		}
		if (frm.doc.docstatus === 0 && frm.doc.alvoraa_declined) {
			frm.dashboard.set_headline(__("Declined. The employee can read your note."));
		}
		if (frm.doc.docstatus === 0 && !frm.doc.alvoraa_declined && frappe.user.has_role("Loan Approver")) {
			frm.add_custom_button(__("Decline"), () => {
				const d = new frappe.ui.Dialog({
					title: __("Decline this request"),
					fields: [
						{fieldtype: "HTML", options: "<p class='text-muted'>" +
							__("The employee will read your note. Say what they can do next.") + "</p>"},
						{fieldname: "note", fieldtype: "Small Text", reqd: 1, label: __("Note for the employee")},
					],
					primary_action_label: __("Decline request"),
					primary_action(v) {
						const note = (v.note || "").trim();
						if (!note) { frappe.msgprint(__("Write a note. The employee will read it.")); return; }
						d.hide();
						frappe.call({
							method: "alvoraa_portal.hr_api.decline_advance_request", type: "POST",
							args: {name: frm.doc.name, note: note}, callback: () => frm.reload_doc(),
						});
					},
				});
				d.show();
			});
		}
		if (frm.doc.docstatus !== 1) return;
		const na = frm.doc.alvoraa_not_accepted, accepted = frm.doc.alvoraa_accepted;
		if (na) {
			// Not accepted by the employee, or lapsed (nobody marked it: the system closed it). No buttons.
			const closed = __("This request is closed, like a declined one. Nothing is paid or taken from salary. It does not count as an advance this month or as an open loan.");
			if (!frm.doc.alvoraa_not_accepted_by) {
				frm.set_intro("<b>" + __("Not accepted in time") + "</b> " + __("The employee did not answer by the last day.") +
					" " + frappe.datetime.str_to_user(frm.doc.alvoraa_not_accepted_on) + "<div>" + closed + "</div>", "orange");
			} else {
				frm.set_intro(
					"<b>" + __("Not accepted") + "</b> " + __("by {0}, {1}.", [frappe.utils.escape_html(frappe.user.full_name(frm.doc.alvoraa_not_accepted_by)),
						frappe.datetime.str_to_user(frm.doc.alvoraa_not_accepted_on)]) +
					"<div>" + __("Note: {0}", ["\"" + frappe.utils.escape_html(frm.doc.alvoraa_not_accepted_note || "") + "\""]) + "</div>" +
					"<div>" + closed + "</div>", "orange");
			}
		} else if (!accepted) {
			// 9 Dec 2026: every approval waits for the employee. Nobody on the HR side can act until then.
			frappe.db.get_value("Company", frm.doc.company, "alvoraa_accept_days").then(r => {
				const days = (r.message && r.message.alvoraa_accept_days) || 7;
				const by = frappe.datetime.add_days((frm.doc.alvoraa_decided_on || "").slice(0, 10), days);
				frm.set_intro(__("Waiting for the employee to accept (by {0}).", [frappe.datetime.str_to_user(by)]), "blue");
			});
		}
		if (frm.doc.alvoraa_kind || na || !accepted) {
			// ALV-626: Create deduction is the one way to deduct an advance OR a loan, so the stock
			// button goes for every request that has a kind - a loan would be taken all in one month,
			// and an advance would get a second row. A request with no kind (made on Desk) keeps it.
			// A request that is not accepted, or not yet accepted, is neither paid nor deducted (the server refuses both too).
			frm.remove_custom_button(__("Deduction from Salary"));
			frm.remove_custom_button(__("Deduction from Salary"), __("Create"));
		}
		if (na || !accepted) {
			frm.remove_custom_button(__("Payment"), __("Create"));
			frm.remove_custom_button(__("Payment"));
		}
		if (frm.doc.alvoraa_kind === "Loan" && accepted && !na && !frm.doc.alvoraa_docs_received) {
			// F4: when the company names documents, the loan is not paid until they are received (the server refuses too).
			frappe.db.get_value("Company", frm.doc.company, "alvoraa_loan_docs").then(r => {
				if (r.message && r.message.alvoraa_loan_docs && r.message.alvoraa_loan_docs.trim()) {
					frm.remove_custom_button(__("Payment"), __("Create"));
					frm.remove_custom_button(__("Payment"));
				}
			});
		}
		if (!frappe.user.has_role("HR Manager") || na || !accepted) return;
		hr_steps(frm);
	},
});

// ── Slice 175: HR's steps. One tick starts the deduction; one more click writes down the payment. ──
// The words are the agreed ones (01b). The server decides every rule; this only shows its answers.
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const ymd = (d) => String(d).slice(0, 10).split("-").map(Number);
const day = (d) => { const p = ymd(d); return p[2] + " " + __(MONTHS[p[1] - 1]) + " " + p[0]; };
const month = (d) => { const p = ymd(d); return __(MONTHS[p[1] - 1]) + " " + p[0]; };
const money = (frm, v) => format_currency(v, frm.doc.currency, 0);
const first_name = (frm) => (frm.doc.employee_name || "").split(" ")[0];

function call(frm, method, args, done) {
	frappe.call({
		method: "alvoraa_portal.hr_api." + method, type: "POST", args: Object.assign({name: frm.doc.name}, args),
		callback: (r) => done ? done(r.message || {}) : frm.reload_doc(),
		// A refusal shows the server's own words. A timeout does not say whether it went through.
		error: (xhr) => { if (!xhr || !xhr.status) frappe.msgprint(__("It may have gone through. Reload the form to check before you try again.")); },
	});
}

// The sentence for a slip already submitted: "Go back" is the main button, so the safe choice is the easy one.
function slip_dialog(title, message, nothing_saved, go_on, go_on_label) {
	const w = new frappe.ui.Dialog({
		title: title,
		fields: [{fieldtype: "HTML", options: "<p class='alvoraa-slip-warning'></p><p class='alvoraa-slip-saved'></p>"}],
		primary_action_label: __("Go back"),
		primary_action() { w.hide(); },
		secondary_action_label: go_on_label,
		secondary_action() { w.hide(); go_on(); },
	});
	w.show();
	w.$body.find(".alvoraa-slip-warning").text(message);
	if (nothing_saved) w.$body.find(".alvoraa-slip-saved").html("<b>" + __("Nothing has been saved yet.") + "</b> " + __("Documents received is not ticked."));
}

function tick(frm, confirmed) {
	call(frm, "set_advance_documents", {received: 1, confirmed: confirmed}, (m) => {
		if (m.needs_confirm) {
			slip_dialog(__("A salary slip for that month is already submitted"), m.message, true, () => tick(frm, 1), __("Go on anyway"));
			return;
		}
		frappe.show_alert({indicator: "green", message: __("Done. Documents received and deduction made: {0} a month, {1} to {2}.",
			[money(frm, m.amount), month(m.first_month), month(m.last_month)])});
		frm.reload_doc();
	});
}

function record_dialog(frm) {
	const changing = !!frm.doc.alvoraa_paid_on, first = first_name(frm);
	const d = new frappe.ui.Dialog({
		title: changing ? __("Change payment record") : __("Record payment"),
		fields: [
			{fieldtype: "HTML", options: "<p class='text-muted'>" + frappe.utils.escape_html(
				__("Write down what you have already paid to {0}. Alvora does not move money. {0} will see this date on their card.", [first])) + "</p>"},
			{fieldname: "paid_on", fieldtype: "Date", label: __("Paid on"), reqd: 1, default: frm.doc.alvoraa_paid_on || frappe.datetime.get_today()},
			{fieldname: "paid_by", fieldtype: "Select", label: __("Paid by"), options: "\n" + __("Cash") + "\n" + __("Bank transfer"),
			 default: ""},
		],
		primary_action_label: __("Record payment"),
		primary_action(v) {
			// The select shows translated words; the server takes the English ones.
			const by = v.paid_by === __("Bank transfer") ? "Bank transfer" : (v.paid_by === __("Cash") ? "Cash" : "");
			d.hide();
			call(frm, "record_advance_payment", {paid_on: v.paid_on, paid_by: by}, (m) => {
				frappe.show_alert({indicator: "green", message: __("Payment recorded: paid on {0}, by {1}. {2}'s card now says Paid on {0}.",
					[day(m.paid_on), m.paid_by === "Cash" ? __("cash") : __("bank transfer"), first])});
				frm.reload_doc();
			});
		},
	});
	d.show();
}

function hr_steps(frm) {
	const doc = frm.doc, loan = doc.alvoraa_kind === "Loan", first = first_name(frm);
	const bar = (html, colour) => frm.set_intro(html, colour || "blue");
	const show = (company) => {
		const names_docs = loan && company.alvoraa_loan_docs && company.alvoraa_loan_docs.trim();
		const paid_line = doc.alvoraa_paid_on
			? "<b>" + __("Paid on {0}, by {1}.", [day(doc.alvoraa_paid_on), __(doc.alvoraa_paid_by || "")]) + "</b> "
			: "";
		if (!doc.alvoraa_deduction) {
			if (names_docs && !doc.alvoraa_docs_received) {
				// The site's next month, worked out from the browser's date: the server uses its own and decides.
				const next = frappe.datetime.add_months(frappe.datetime.get_today(), 1), n = doc.alvoraa_months || 0;
				bar(__("Ticking Documents received also starts the deduction:") + " <b>" + __("{0} a month, {1} to {2} ({3} months).",
					[money(frm, doc.alvoraa_emi), month(next), month(frappe.datetime.add_months(next, n - 1)), n]) + "</b>");
				frm.page.set_primary_action(__("Documents received, start deduction"), () => tick(frm, 0));
			} else {
				// AC-13: the usual reason is a slip already submitted for the month the deduction would start in.
				// The same month the server uses (a loan: next month, an advance: this month), from the browser's date.
				const start = (loan ? frappe.datetime.add_months(frappe.datetime.get_today(), 1) : frappe.datetime.get_today()).slice(0, 7) + "-01";
				const failed = (why) => bar("<b>" + __("{0} accepted on {1}, but the deduction was not made.", [frappe.utils.escape_html(first), day((doc.alvoraa_accepted_on || "").slice(0, 10))]) + "</b> "
					+ why + " " + __("Use Create deduction. Nothing is deducted until you do."), "orange");
				failed(__("Only HR can decide what to do."));
				frappe.db.get_value("Salary Slip", {employee: doc.employee, docstatus: 1,
					start_date: ["<=", frappe.datetime.add_days(frappe.datetime.add_months(start, 1), -1)], end_date: [">=", start]}, "name").then(r => {
					const slip = r.message && r.message.name;
					if (slip) failed(__("A salary slip for {0} is already submitted ({1}), and only HR can decide what to do.", [month(start), slip]));
				});
			}
		}
		if (!doc.alvoraa_deduction) return;
		// ALV-659: the server refuses a finished or switched-off deduction, and says why.
		frm.add_custom_button(__("Change monthly amount"), () => alvoraa.change_amount(frm), __("HR"));
		frappe.db.get_value("Additional Salary", doc.alvoraa_deduction, ["from_date", "to_date", "payroll_date", "amount"]).then(r => {
			const a = r.message || {};
			const made = loan
				? __("{0} a month, {1} to {2}.", [money(frm, a.amount), month(a.from_date), month(a.to_date)])
				: __("{0} in one go from {1} salary.", [money(frm, a.amount), month(a.payroll_date)]);
			// ALV-659: an uneven change has one more month, with its own amount, after the recurring row ends.
			const last_to = a.to_date && doc.alvoraa_final_emi ? frappe.datetime.add_months(a.to_date, 1) : a.to_date;
			const over = last_to && String(last_to).slice(0, 7) < frappe.datetime.get_today().slice(0, 7);
			if (loan && doc.alvoraa_docs_received && !doc.alvoraa_docs_returned && over) {
				bar("<b>" + __("Fully repaid.") + "</b> " + __("The last EMI was in {0}. Give {1} the documents back, then tick Documents returned.", [month(last_to), frappe.utils.escape_html(first)]));
				frm.page.set_primary_action(__("Documents returned"), () => call(frm, "set_advance_documents", {returned: 1}));
				return;
			}
			const head = loan && doc.alvoraa_docs_received
				? "<b>" + __("Documents received on {0}. Deduction made:", [day(doc.alvoraa_docs_received_on)]) + "</b> "
				: "<b>" + __("{0} accepted on {1}. Deduction made:", [frappe.utils.escape_html(first), day((doc.alvoraa_accepted_on || "").slice(0, 10))]) + "</b> ";
			if (doc.alvoraa_paid_on) {
				bar(paid_line + __("Deduction made:") + " " + made);
				frm.add_custom_button(__("Change payment record"), () => record_dialog(frm), __("HR"));
			} else if (flt(doc.paid_amount) > 0) {
				// A submitted Payment Entry sets Paid Amount. The card already says Paid, so there is nothing to record.
				bar(head + made + " " + __("Paid through a Payment Entry. {0}'s card says Paid, so there is nothing to record here.", [frappe.utils.escape_html(first)]));
			} else {
				bar(head + made + " " + __("Payment not recorded yet. {0}'s card says Waiting until you record it.", [frappe.utils.escape_html(first)]));
				frm.page.set_primary_action(__("Record payment"), () => record_dialog(frm));
			}
			if (loan && doc.alvoraa_docs_received && !doc.alvoraa_docs_returned && !over) {
				frm.add_custom_button(__("Documents returned"), () => call(frm, "set_advance_documents", {returned: 1}), __("HR"));
			}
		});
	};
	frappe.db.get_value("Company", doc.company, "alvoraa_loan_docs").then(r => show(r.message || {}));
	// ALV-625: Create deduction stays, with its own month and its own slip warning, for what the accept could not do.
	const make = (m, confirmed) => call(frm, "create_advance_deduction", {salary_month: m, confirmed: confirmed}, (res) => {
		if (res.needs_confirm) slip_dialog(__("This month's salary slip is already submitted"), res.message, false, () => make(m, 1), __("Create anyway"));
		else frm.reload_doc();
	});
	if (!doc.alvoraa_deduction) {
		frm.add_custom_button(__("Create deduction"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Create deduction"),
				fields: [{
					fieldname: "salary_month", fieldtype: "Data", reqd: 1,
					label: __("First salary month (YYYY-MM)"),
					// ALV-644 (11 Dec 2026): an advance comes off THIS month's salary; a loan's first EMI is next month.
					default: (doc.alvoraa_kind === "Loan"
						? frappe.datetime.add_months(frappe.datetime.get_today(), 1)
						: frappe.datetime.get_today()).slice(0, 7),
				}],
				primary_action_label: __("Create"),
				primary_action(v) { d.hide(); make(v.salary_month, 0); },
			});
			d.show();
		}, __("HR"));
	}
}
