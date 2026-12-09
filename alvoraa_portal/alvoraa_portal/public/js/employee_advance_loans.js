// Slice 095: HR's steps on an approved advance or loan, on the Desk form.
// The buttons are a convenience. The server decides: who may do each step, in what order,
// and what each one refuses (advance_loans.set_documents, advance_loans.create_deduction).
frappe.ui.form.on("Employee Advance", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.alvoraa_kind) return;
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
		if (frm.doc.alvoraa_not_accepted) {
			// Prototype v8, a_na and h_na: who, when, the note, and no buttons.
			const by = frm.doc.alvoraa_not_accepted_by;
			frappe.db.get_value("Employee", frm.doc.employee, "user_id").then(r => {
				const forEmp = r.message && r.message.user_id !== by;
				const who = frappe.utils.escape_html(frappe.user.full_name(by)) +
					(forEmp ? " (HR), " + __("for {0}", [frappe.utils.escape_html(frm.doc.employee_name || "")]) : "");
				frm.set_intro(
					"<b>" + __("Not accepted") + "</b> " + __("by {0}, {1}.", [who, frappe.datetime.str_to_user(frm.doc.alvoraa_not_accepted_on)]) +
					"<div>" + __("Note: {0}", ["\"" + frappe.utils.escape_html(frm.doc.alvoraa_not_accepted_note || "") + "\""]) + "</div>" +
					"<div>" + __("This request is closed, like a declined one. Nothing is paid or taken from salary. It does not count as an advance this month or as an open loan.") + "</div>",
					"orange");
			});
		}
		if (frm.doc.alvoraa_kind === "Loan" || frm.doc.alvoraa_not_accepted) {
			// A loan is taken monthly; the stock button would take it all in one month.
			// A request marked not accepted is neither paid nor deducted (the server refuses both too).
			frm.remove_custom_button(__("Deduction from Salary"));
			frm.remove_custom_button(__("Deduction from Salary"), __("Create"));
		}
		if (frm.doc.alvoraa_not_accepted) {
			frm.remove_custom_button(__("Payment"), __("Create"));
			frm.remove_custom_button(__("Payment"));
		}
		if (!frappe.user.has_role("HR Manager") || frm.doc.alvoraa_not_accepted) return;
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
		if (!frm.doc.alvoraa_deduction && !flt(frm.doc.paid_amount)) {
			frappe.db.get_value("Company", frm.doc.company, "alvoraa_hr_may_mark_na").then(r => {
				if (!r.message || !r.message.alvoraa_hr_may_mark_na) {
					frm.set_intro(__("Only the employee can mark this as not accepted. (Company setting: HR may not mark it for them.)"));
					return;
				}
				frm.dashboard.add_comment(__("Possible until you pay. Use it when the employee tells you they do not want it."), "blue", true);
				frm.add_custom_button(__("Mark as not accepted"), () => {
					const d = new frappe.ui.Dialog({
						title: __("Mark as not accepted, for the employee"),
						fields: [
							{fieldtype: "HTML", options: "<p class='text-muted'>" +
								__("Use this when {0} tells you they do not want it. No payment or deduction can be made after this. The approvers, HR and the employee get a notice.",
									[frappe.utils.escape_html(frm.doc.employee_name || "")]) + "</p>"},
							{fieldname: "note", fieldtype: "Small Text", reqd: 1, label: __("Note (required)"),
								description: __("Say how you were told. For example: Ramesh phoned on 9 Dec.")},
						],
						primary_action_label: __("Mark as not accepted"),
						primary_action(v) {
							const note = (v.note || "").trim();
							if (!note) { frappe.msgprint(__("Write a note. Say how you were told.")); return; }
							d.hide();
							act("mark_advance_not_accepted_for_employee", {note: note});
						},
					});
					d.show();
				}, __("HR"));
			});
		}
		if (!frm.doc.alvoraa_deduction) {
			frm.add_custom_button(__("Create deduction"), () => {
				const d = new frappe.ui.Dialog({
					title: __("Create deduction"),
					fields: [{
						fieldname: "salary_month", fieldtype: "Data", reqd: 1,
						label: __("First salary month (YYYY-MM)"),
						// Salary for this month is usually closed by the time HR pays: start next month.
						default: frappe.datetime.add_months(frappe.datetime.get_today(), 1).slice(0, 7),
					}],
					primary_action_label: __("Create"),
					primary_action(v) { d.hide(); act("create_advance_deduction", {salary_month: v.salary_month}); },
				});
				d.show();
			}, __("HR"));
		}
	},
});
