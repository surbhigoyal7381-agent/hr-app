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
			const held = on_hold(frm.doc);
			const first = first_name(frm);
			frm.set_intro("<b>" + __("Started before Alvora") + "</b> " + __("These figures came from the old books and cannot be edited here. Ask the Alvora team to cancel this record.") +
				"<div>" + __("Signed balance sheet held: {0}.", [frm.doc.alvoraa_open_signed ? __("Yes") : __("No")]) + "</div>" +
				(held ? "<div><b>" + __("On hold. Nothing is deducted until a signed acknowledgment slip is confirmed.") + "</b> " +
					__("{0} keeps full pay while the loan is on hold. Print the slip, take it to {0}, then confirm it here.", [frappe.utils.escape_html(first)]) + "</div>" : ""),
				held ? "orange" : "blue");
			if (frm.doc.alvoraa_kind === "Advance") {
				frm.set_df_property("alvoraa_emi", "label", __("Monthly amount"));
			}
			// ALV-659: a live old loan can have its monthly amount changed. The server refuses anything else.
			if (frm.doc.docstatus === 1 && frm.doc.alvoraa_open_state === "Live" && frm.doc.alvoraa_deduction && frappe.user.has_role("HR Manager")) {
				frm.add_custom_button(__("Change monthly amount"), () => alvoraa.change_amount(frm), __("HR"));
			}
			// Slice 176: print the slip, take it to the employee, then confirm it with the signed scan. The server decides who may.
			if (frappe.user.has_role("HR Manager")) {
				if (held) {
					frm.add_custom_button(__("Print acknowledgment slip"), () => print_slip(frm));
					frm.page.set_primary_action(__("Confirm signed slip"), () => confirm_dialog(frm));
				} else if (frm.doc.alvoraa_slip_file) {
					frm.add_custom_button(__("Open signed slip"), () => open_scan(frm), __("HR"));
				}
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

// ── Slices 175 and 176: HR's steps. Nothing is deducted until HR records the payment (or confirms the signed slip). ──
// The words are the agreed ones (01b). The server decides every rule; this only shows its answers.
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const ymd = (d) => String(d).slice(0, 10).split("-").map(Number);
const day = (d) => { const p = ymd(d); return p[2] + " " + __(MONTHS[p[1] - 1]) + " " + p[0]; };
const month = (d) => { const p = ymd(d); return __(MONTHS[p[1] - 1]) + " " + p[0]; };
const money = (frm, v) => format_currency(v, frm.doc.currency, 0);
const first_name = (frm) => (frm.doc.employee_name || "").split(" ")[0];
// An old loan with no signed sheet, no confirmed slip and nothing deducted (the server's own test is `is_on_hold`).
const on_hold = (d) => d.docstatus === 1 && d.alvoraa_opening && d.alvoraa_open_state === "Live" && !d.alvoraa_open_signed
	&& !d.alvoraa_slip_signed_on && !d.alvoraa_deduction;

function call(frm, method, args, done, failed) {
	frappe.call({
		method: "alvoraa_portal.hr_api." + method, type: "POST", args: Object.assign({name: frm.doc.name}, args),
		callback: (r) => done ? done(r.message || {}) : frm.reload_doc(),
		// A refusal shows the server's own words. A timeout does not say whether it went through.
		error: (xhr) => { if (failed) failed(); if (!xhr || !xhr.status) frappe.msgprint(__("It may have gone through. Reload the form to check before you try again.")); },
	});
}

// For the dialog's one line only: the month after today, then on past any month a submitted slip already covers.
// The server works out the real month and its answer is what the toast shows.
function open_month(frm, done) {
	const step = (start, closed, tries) => {
		const end = frappe.datetime.add_days(frappe.datetime.add_months(start, 1), -1);
		frappe.db.get_value("Salary Slip", {employee: frm.doc.employee, docstatus: 1, start_date: ["<=", end], end_date: [">=", start]}, "name").then(r => {
			if (r.message && r.message.name && tries < 12) step(frappe.datetime.add_months(start, 1).slice(0, 7) + "-01", closed || start, tries + 1);
			else done(start, closed);
		});
	};
	step(frappe.datetime.add_months(frappe.datetime.get_today(), 1).slice(0, 7) + "-01", null, 0);
}

function record_dialog(frm) {
	const changing = !!frm.doc.alvoraa_paid_on, first = first_name(frm), loan = frm.doc.alvoraa_kind === "Loan";
	const today = frappe.datetime.get_today();
	const cash_word = __("Cash"), bank_word = __("Bank transfer");
	const d = new frappe.ui.Dialog({
		title: changing ? __("Change payment record") : __("Record payment"),
		fields: [
			{fieldtype: "HTML", options: "<p class='text-muted'>" + frappe.utils.escape_html(
				__("Write down what you have already paid to {0}. Alvora does not move money. The deduction starts only after you save this.", [first])) + "</p>"},
			{fieldname: "paid_on", fieldtype: "Date", label: __("Paid on"), reqd: 1, default: frm.doc.alvoraa_paid_on || today},
			{fieldname: "paid_by", fieldtype: "Select", label: __("Paid by"), options: "\n" + cash_word + "\n" + bank_word,
			 default: frm.doc.alvoraa_paid_by === "Bank transfer" ? bank_word : (frm.doc.alvoraa_paid_by === "Cash" ? cash_word : "")},
			{fieldname: "bank_ref", fieldtype: "Data", label: __("Bank reference (UTR)"), description: __("The reference on your bank statement for this transfer."),
			 depends_on: "eval:doc.paid_by=='" + bank_word + "'", default: frm.doc.alvoraa_pay_ref || ""},
			{fieldname: "receipt_held", fieldtype: "Check", label: __("I hold the signed cash receipt from {0}", [first]),
			 depends_on: "eval:doc.paid_by=='" + cash_word + "'", default: frm.doc.alvoraa_receipt_held ? 1 : 0},
			{fieldname: "receipt_on", fieldtype: "Date", label: __("Date on the receipt"),
			 depends_on: "eval:doc.paid_by=='" + cash_word + "'", default: frm.doc.alvoraa_receipt_on || today},
			{fieldname: "when", fieldtype: "HTML", options: "<p class='alvoraa-when' role='status'></p>"},
		],
		primary_action_label: __("Record payment"),
		primary_action(v) {
			// The select shows translated words; the server takes the English ones.
			const by = v.paid_by === bank_word ? "Bank transfer" : (v.paid_by === cash_word ? "Cash" : "");
			const btn = d.get_primary_btn();
			btn.prop("disabled", true).text(__("Saving..."));
			call(frm, "record_advance_payment", {paid_on: v.paid_on, paid_by: by, bank_ref: v.bank_ref || "",
				receipt_held: v.receipt_held ? 1 : 0, receipt_on: v.receipt_on || ""}, (m) => {
				d.hide();
				const how = m.paid_by === "Cash" ? __("cash") : __("bank transfer");
				frappe.show_alert({indicator: "green", message: m.first_month
					? __("Payment recorded: paid on {0}, by {1}. Deduction starts with the {2} salary. {3}'s card now says so.", [day(m.paid_on), how, month(m.first_month), first])
					: __("Payment recorded: paid on {0}, by {1}.", [day(m.paid_on), how])});
				frm.reload_doc();
			}, () => btn.prop("disabled", false).text(__("Record payment")));
		},
	});
	d.show();
	if (!changing) {
		open_month(frm, (start, closed) => {
			const line = d.$wrapper.find(".alvoraa-when");
			const how = loan ? __("{0} a month, {1} to {2}", [money(frm, frm.doc.alvoraa_emi), month(start), month(frappe.datetime.add_months(start, (frm.doc.alvoraa_months || 1) - 1))])
				: __("{0} in one go", [money(frm, frm.doc.advance_amount)]);
			if (closed) line.html("<span class='text-warning'><b>" + __("The salary for {0} is already closed.", [month(closed)]) + "</b> " +
				__("The deduction will start with the {0} salary instead. {1} will see that month on the card.", [month(start), frappe.utils.escape_html(first)]) + "</span>");
			else line.html("<b>" + __("The deduction will start with the {0} salary", [month(start)]) + "</b> (" + how + ").");
		});
	}
}

// The scan goes up as a form: a file cannot travel as a plain argument. The server checks everything before it writes.
function post_form(method, fields, file, done, failed) {
	const body = new FormData();
	Object.keys(fields).forEach((k) => body.append(k, fields[k]));
	if (file) body.append("file", file);
	fetch("/api/method/alvoraa_portal.hr_api." + method, {method: "POST", body: body, credentials: "same-origin",
		headers: {"X-Frappe-CSRF-Token": frappe.csrf_token, "Accept": "application/json"}}).then((r) => (
		r.ok && r.headers.get("content-type") && r.headers.get("content-type").indexOf("application/json") < 0
			? r.blob().then((b) => done({blob: b}))
			: r.json().then((j) => (r.ok ? done(j.message || {}) : failed(server_text(j)))))
	).catch(() => failed(__("It may have gone through. Reload the form to check before you try again.")));
}

function server_text(j) {
	try {
		const all = JSON.parse(j._server_messages || "[]").map((m) => JSON.parse(m).message);
		return all.join(" ").replace(/<[^>]*>/g, "") || __("Something went wrong. Nothing was saved.");
	} catch (e) { return __("Something went wrong. Nothing was saved."); }
}

function confirm_dialog(frm) {
	const first = first_name(frm), emi = money(frm, frm.doc.alvoraa_emi);
	const sig = __("Signature"), thumb = __("Thumbprint");
	const d = new frappe.ui.Dialog({
		title: __("Confirm signed slip"),
		fields: [
			{fieldtype: "HTML", options: "<p class='text-muted'>" + frappe.utils.escape_html(
				__("Confirm only when you hold the slip {0} has signed. The deduction of {1} a month starts after you save this.", [first, emi])) + "</p>"},
			{fieldname: "signed_on", fieldtype: "Date", label: __("Date signed"), reqd: 1, default: frappe.datetime.get_today()},
			{fieldname: "how", fieldtype: "Select", label: __("How {0} signed", [first]), options: "\n" + sig + "\n" + thumb},
			{fieldname: "witness", fieldtype: "Data", label: __("Witness name"), description: __("Needed for a thumbprint.")},
			{fieldtype: "HTML", options: "<label for='alvoraa-slip-file'>" + __("Scan or photo of the signed slip") + "</label><br>" +
				"<input type='file' id='alvoraa-slip-file' accept='application/pdf,image/jpeg,image/png' required>"},
			{fieldtype: "HTML", options: "<p class='alvoraa-problem text-danger' role='alert'></p>"},
		],
		primary_action_label: __("Confirm signed slip"),
		primary_action(v) {
			const how = v.how === thumb ? "Thumbprint" : (v.how === sig ? "Signature" : "");
			const input = d.$wrapper.find("#alvoraa-slip-file")[0];
			const btn = d.get_primary_btn();
			btn.prop("disabled", true).text(__("Saving..."));
			post_form("release_advance_hold", {name: frm.doc.name, signed_on: v.signed_on || "", how: how, witness: v.witness || ""},
				input && input.files && input.files[0], (m) => {
					d.hide();
					frappe.show_alert({indicator: "green", message: __("Signed slip confirmed. The hold is lifted: {0} a month starts with the {1} salary. {2}'s card now says so.",
						[emi, month(m.first_month), first])});
					frm.reload_doc();
				}, (text) => {
					d.$wrapper.find(".alvoraa-problem").text(text);
					btn.prop("disabled", false).text(__("Confirm signed slip"));
				});
		},
	});
	d.show();
}

function open_scan(frm) {
	post_form("open_advance_slip", {name: frm.doc.name}, null, (m) => window.open(URL.createObjectURL(m.blob)), (text) => frappe.msgprint(text));
}

function print_slip(frm) {
	window.open("/printview?doctype=Employee%20Advance&name=" + encodeURIComponent(frm.doc.name) +
		"&format=Loan%20acknowledgment%20slip&no_letterhead=1");
}

function hr_steps(frm) {
	const doc = frm.doc, loan = doc.alvoraa_kind === "Loan";
	const name = frappe.utils.escape_html(first_name(frm));
	const accepted_on = day((doc.alvoraa_accepted_on || "").slice(0, 10));
	const bar = (html, colour) => frm.set_intro(html, colour || "blue");
	const show = (company) => {
		const names_docs = loan && company.alvoraa_loan_docs && company.alvoraa_loan_docs.trim();
		if (!doc.alvoraa_paid_on && !doc.alvoraa_deduction && flt(doc.paid_amount) <= 0) {
			// Nothing is deducted and nothing is recorded. Documents first for a loan whose company names them, then the payment.
			if (names_docs && !doc.alvoraa_docs_received) {
				bar("<b>" + __("{0} accepted on {1}.", [name, accepted_on]) + "</b> " +
					__("Tick Documents received when you hold the {0}. This does not start the deduction.", [frappe.utils.escape_html(company.alvoraa_loan_docs)]) + " <b>" +
					__("Deduction not started.") + "</b> " + __("It starts when you record the payment."));
				frm.page.set_primary_action(__("Documents received"), () => call(frm, "set_advance_documents", {received: 1}));
			} else {
				bar("<b>" + (loan && doc.alvoraa_docs_received
					? __("Documents received on {0}. Deduction not started.", [day(doc.alvoraa_docs_received_on)])
					: __("{0} accepted on {1}. Deduction not started.", [name, accepted_on])) + "</b> " + __("It starts when you record the payment."));
				frm.page.set_primary_action(__("Record payment"), () => record_dialog(frm));
			}
			return;
		}
		if (!doc.alvoraa_deduction) {
			// A payment is on record (or a Payment Entry set Paid Amount) and the deduction was cancelled or never made: the one repair door.
			if (doc.alvoraa_paid_on) {
				bar("<b>" + __("Paid on {0}, by {1}.", [day(doc.alvoraa_paid_on), __(doc.alvoraa_paid_by || "")]) + "</b> " +
					__("No deduction exists. Use Create deduction to start it in the first open salary month."), "orange");
				frm.add_custom_button(__("Change payment record"), () => record_dialog(frm), __("HR"));
			}
			frm.page.set_primary_action(__("Create deduction"), () => call(frm, "create_advance_deduction", {}));
			return;
		}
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
				bar("<b>" + __("Fully repaid.") + "</b> " + __("The last EMI was in {0}. Give {1} the documents back, then tick Documents returned.", [month(last_to), name]));
				frm.page.set_primary_action(__("Documents returned"), () => call(frm, "set_advance_documents", {returned: 1}));
				return;
			}
			const head = loan && doc.alvoraa_docs_received
				? "<b>" + __("Documents received on {0}. Deduction made:", [day(doc.alvoraa_docs_received_on)]) + "</b> "
				: "<b>" + __("{0} accepted on {1}. Deduction made:", [name, accepted_on]) + "</b> ";
			if (doc.alvoraa_paid_on) {
				const proof = doc.alvoraa_paid_by === "Bank transfer"
					? __("Bank reference {0}.", [frappe.utils.escape_html(doc.alvoraa_pay_ref || "")])
					: __("Signed cash receipt held, dated {0}.", [doc.alvoraa_receipt_on ? day(doc.alvoraa_receipt_on) : ""]);
				bar("<b>" + __("Paid on {0}, by {1}.", [day(doc.alvoraa_paid_on), __(doc.alvoraa_paid_by || "")]) + "</b> " + proof + " <b>" + __("Deduction made:") + "</b> " + made);
				frm.add_custom_button(__("Change payment record"), () => record_dialog(frm), __("HR"));
			} else if (flt(doc.paid_amount) > 0) {
				// A submitted Payment Entry sets Paid Amount. The card already says Paid, so there is nothing to record.
				bar(head + made + " " + __("Paid through a Payment Entry. {0}'s card says Paid, so there is nothing to record here.", [name]));
			} else {
				// A request made before slice 176: a deduction exists and no payment is on record. Recording it is what makes it lawful.
				bar(head + made + " " + __("Payment not recorded yet. Record it with its proof."), "orange");
				frm.page.set_primary_action(__("Record payment"), () => record_dialog(frm));
			}
			if (loan && doc.alvoraa_docs_received && !doc.alvoraa_docs_returned && !over) {
				frm.add_custom_button(__("Documents returned"), () => call(frm, "set_advance_documents", {returned: 1}), __("HR"));
			}
		});
	};
	frappe.db.get_value("Company", doc.company, "alvoraa_loan_docs").then(r => show(r.message || {}));
}
