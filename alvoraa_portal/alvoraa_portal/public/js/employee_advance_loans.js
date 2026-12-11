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
			frm.set_intro("<b>" + __("Started before Alvora") + "</b> " + __("These figures came from the old books and cannot be edited here. To correct them, cancel this record and have a second person confirm a new one.") +
				"<div>" + __("Signed balance sheet held: {0}. This is a record only. Nothing is blocked if the answer is No.", [frm.doc.alvoraa_open_signed ? __("Yes") : __("No")]) + "</div>", "blue");
			if (frm.doc.alvoraa_kind === "Advance") {
				frm.set_df_property("alvoraa_emi", "label", __("Monthly amount"));
			}
			return;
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
		const act = (method, args) => frappe.call({
			method: "alvoraa_portal.hr_api." + method, type: "POST", args: Object.assign({name: frm.doc.name}, args),
			callback: () => frm.reload_doc(),
		});
		if (frm.doc.alvoraa_kind === "Loan") {
			if (!frm.doc.alvoraa_docs_received) {
				frm.add_custom_button(__("Documents received"), () => act("set_advance_documents", {received: 1}), __("HR"));
			} else if (!frm.doc.alvoraa_docs_returned) {
				frm.add_custom_button(__("Documents returned"), () => act("set_advance_documents", {returned: 1}), __("HR"));
			}
		}
		// ALV-625: a submitted slip already covers the month. The server writes nothing and sends the
		// words back. "Go back" is the main button, so the safe choice is the easy one.
		const warn = (text, month) => {
			const w = new frappe.ui.Dialog({
				title: __("This month's salary slip is already submitted"),
				fields: [{fieldtype: "HTML", options: "<p class='alvoraa-slip-warning'></p>"}],
				primary_action_label: __("Go back"),
				primary_action() { w.hide(); },
				secondary_action_label: __("Create anyway"),
				secondary_action() { w.hide(); make(month, 1); },
			});
			w.show();
			w.$body.find(".alvoraa-slip-warning").text(text);
		};
		const make = (month, confirmed) => frappe.call({
			method: "alvoraa_portal.hr_api.create_advance_deduction", type: "POST",
			args: {name: frm.doc.name, salary_month: month, confirmed: confirmed},
			callback: (r) => {
				if (r.message && r.message.needs_confirm) warn(r.message.message, month);
				else frm.reload_doc();
			},
		});
		if (!frm.doc.alvoraa_deduction) {
			frm.add_custom_button(__("Create deduction"), () => {
				const d = new frappe.ui.Dialog({
					title: __("Create deduction"),
					fields: [{
						fieldname: "salary_month", fieldtype: "Data", reqd: 1,
						label: __("First salary month (YYYY-MM)"),
						// ALV-644 (11 Dec 2026): an advance comes off THIS month's salary; a loan's first EMI is next month.
						default: (frm.doc.alvoraa_kind === "Loan"
							? frappe.datetime.add_months(frappe.datetime.get_today(), 1)
							: frappe.datetime.get_today()).slice(0, 7),
					}],
					primary_action_label: __("Create"),
					primary_action(v) { d.hide(); make(v.salary_month, 0); },
				});
				d.show();
			}, __("HR"));
		}
	},
});
