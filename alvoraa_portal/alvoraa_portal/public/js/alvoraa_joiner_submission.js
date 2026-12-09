/* The buttons on the joiner submission form (slice 078 step 6, 079, 082).
 *
 * Desk, not a new portal screen: HR reviews a submission here, HR Manager
 * already has Desk, and a second screen for a handful of actions would be a
 * surface before an answer.
 *
 * WHAT IS DELIBERATELY NOT HERE, and slice 082 narrowed this rather than
 * dropping it: nothing fills in a date. "Make their employee record" opens a
 * new, UNSAVED Employee form with the six details and the name on it and NO
 * date of any kind, and HR types the real first working day before they press
 * Save. A back-dated joining date makes Frappe mark the person Absent for every
 * day since and deleting those rows does not help - a logged DTC fault, not a
 * theory. Nothing here saves an Employee; HR's own Save does.
 *
 * Neither button is a permission. Both endpoints check the caller's rights on
 * the row and on the Employee, server side, every time.
 */
frappe.ui.form.on("Alvoraa Joiner Submission", {
	refresh(frm) {
		/* The password is shown ONCE, by the call that makes it, and is
		   stored nowhere we can read back: Frappe's own password store is the
		   only copy. If HR loses it, they cancel and make another. */
		if (frm.is_new()) return;

		/* Said on the form rather than left to a refusal: the button is
		   absent until HR has typed what the person will sign in with. An
		   absent control is an answer; a control that refuses is a guess. */
		if (frm.doc.status === "Invited" && !frm.doc.user && !frm.doc.login_id) {
			frm.dashboard.add_comment(
				__("Type the mobile number or email you reached this person on, in "
				 + "“Signs in with”, and save. Then you can make their sign-in."),
				"orange", true);
		}

		if (frm.doc.status === "Invited" && !frm.doc.user && frm.doc.login_id) {
			frm.add_custom_button(__("Make the sign-in"), () => makeSignIn(frm));
		}

		/* Slice 082. Only a submitted invite that nobody has linked yet, and
		   only while there is still something on it to copy. */
		if (frm.doc.status === "Submitted" && !frm.doc.employee
				&& !frm.doc.erased_on) {
			frm.dashboard.add_comment(
				__("It will not fill in the joining date. Type the real first "
				 + "working day — a date in the past marks them absent for "
				 + "every day since."),
				"blue", true);

			if (frappe.model.can_create("Employee")) {
				frm.add_custom_button(__("Make their employee record"),
				                      () => makeEmployeeRecord(frm));
			}
			if (frm.perm[0] && frm.perm[0].write) {
				frm.add_custom_button(__("Link the employee record"),
				                      () => linkEmployeeRecord(frm));
			}
		}

		if (["Invited", "Submitted"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Cancel this invite"), () => {
				frappe.prompt(
					[{
						fieldname: "reason", fieldtype: "Select", reqd: 1,
						label: __("Why"),
						options: ["By HR", "The joiner is not coming",
						          "Sent to the wrong person",
						          "A newer sign-in was made"].join("\n"),
					}],
					(v) => frappe.call({
						method: "alvoraa_portal.joiner_invite.cancel_invite",
						args: { submission: frm.doc.name, reason: v.reason },
						freeze: true,
					}).then(() => frm.reload_doc()),
					__("Cancel this invite"), __("Cancel the invite"));
			});
		}

		/* ALV-423. The way back after a cancel.
		 *
		 * A cancelled or expired invite is terminal on purpose - the
		 * controller's `_refuse_a_revival` is what keeps a dead link dead - and
		 * that is not in question here. What was missing is that a terminal row
		 * offered HR NO action at all, so the only route was to build a fresh
		 * record by hand and retype the person, and nothing on the screen said
		 * so. HR's natural move is the button in front of them, which answers
		 * "This invite is already Cancelled" - which is why the report that
		 * came back was that the system would not let them invite the person
		 * again. The refusal was right; the missing path was not.
		 *
		 * **"Made an employee" is deliberately not here.** That person has been
		 * hired; there is nothing to re-invite.
		 */
		if (["Cancelled", "Expired"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Invite again"), () => inviteAgain(frm));
		}

		/* Counsel, 29 October 2026. A candidate who never joined has no login,
		   so they cannot see or export anything themselves - HR has to be able
		   to answer "what do you hold about me" and "delete it" in one click,
		   without a developer. */
		/* HR User can invite and cancel but may not export or erase: the
		   server refuses them (`HR_ROLES` in joiner_invite.py), and these
		   buttons are simply not shown, so nobody is offered a refusal. */
		const may_export_or_erase = frappe.user.has_role("HR Manager")
			|| frappe.user.has_role("System Manager");

		if (may_export_or_erase) frm.add_custom_button(__("Export everything held"), () => {
			open_url_post("/api/method/alvoraa_portal.joiner_invite.export_submission",
			              { submission: frm.doc.name });
		}, __("Their rights"));

		if (may_export_or_erase && !frm.doc.erased_on) {
			frm.add_custom_button(__("Purge on their request"), () => {
				frappe.warn(
					__("Delete everything this person sent?"),
					__("Their details and every file they uploaded are deleted "
					 + "for good. This cannot be undone, and it ignores legal "
					 + "hold - use it when the person has asked."),
					() => frappe.call({
						method: "alvoraa_portal.joiner_invite.purge_submission",
						args: { submission: frm.doc.name },
						freeze: true,
					}).then(() => frm.reload_doc()),
					__("Delete it"), true);
			}, __("Their rights"));
		}

		if (frm.doc.erased_on) {
			frm.dashboard.add_comment(
				__("The details were erased on {0}: {1}",
				   [frappe.datetime.str_to_user(frm.doc.erased_on),
				    frm.doc.erased_why || ""]),
				"blue", true);
		}
	},
});

/* The six-line message HR sends, shown ONCE (01b §3, M1 and M2).
 *
 * It is designed rather than left to whoever writes the SMS template, because a
 * joiner's whole experience of us begins as six lines of text on a lock screen.
 * Each line earns its place: a short typeable address, the thing they already
 * carry as a username, a password they can read off paper or down a telephone,
 * a weekday and a date rather than "7 days", and a named person with a phone
 * number.
 *
 * The password is in no log line, no Version row and no field, and there is no
 * endpoint that reads it back. If HR loses it they cancel and make another,
 * which leaves a cleaner trail than a reissue.
 */
function makeSignIn(frm) {
	frappe.call({
		method: "alvoraa_portal.joiner_invite.make_sign_in",
		args: { submission: frm.doc.name },
		freeze: true,
	}).then((r) => {
		const d = (r && r.message) || {};
		const esc = frappe.utils.escape_html;
		const who = frappe.session.user_fullname || "";
		const contact = [(d.contact || {}).phone, (d.contact || {}).email]
			.filter(Boolean).join(" or ");
		const finishBy = d.expires_on
			? frappe.datetime.str_to_user(d.expires_on) : "";
		const message = [
			`${frappe.boot.sysdefaults.company || ""} — ${__("before your first day")}`,
			"",
			__("Please fill in a few details before you start. About 5 minutes on your phone."),
			"",
			`${__("Open")}:          ${d.address || ""}`,
			`${__("Sign in with")}:  ${d.username || ""}`,
			`${__("Password")}:      ${d.password || ""}`,
			"",
			`${__("Finish by")} ${finishBy}.`,
			__("Keep this message — you need it if you stop and come back."),
			"",
			`${__("Questions")}: ${who}${contact ? ", " + contact : ""}`,
		].join("\n");

		frappe.msgprint({
			title: __("{0} can now sign in", [frm.doc.full_name || ""]),
			indicator: "green",
			message: `
				<p><b>${__("You will not see this password again.")}</b> ${__(
					"Send these lines however you already reach this person — a text "
					+ "message, WhatsApp, or printed on a slip. If it is lost there is "
					+ "nothing to look up: cancel this invite and make another.")}</p>
				<p><textarea readonly rows="13"
				   style="width:100%;font-family:monospace;font-size:12px"
				   onclick="this.select()">${esc(message)}</textarea></p>
				<p>${__("Copy it with Ctrl+C after clicking in the box.")}</p>
				<p class="text-muted"><b>${__("They cannot see anything else.")}</b> ${__(
					"This sign-in opens their own form and nothing else here. They are "
					+ "not an employee, not in your headcount, not on the organisation "
					+ "chart, and not a paid seat until they start.")}</p>`,
		});
		frm.reload_doc();
	});
}

/* ALV-423. A new, UNSAVED invite for the same person.
 *
 * **It carries exactly the two things HR typed, and nothing the joiner sent.**
 * Name and "Signs in with" are HR's own entry on the old row. The joiner's
 * mobile, personal email, address, emergency contact and uploaded documents
 * are deliberately left where they are: copying them would put a second copy
 * of one person's details on a second row with its own clock, and the whole
 * retention design turns on there being one row to erase. HR can still read
 * the old row, and the old row still erases on its own schedule.
 *
 * Nothing is written here. `frappe.new_doc` hands HR an unsaved form through
 * `frappe.route_options` (`create_new.js:364-385`), and because this DocType
 * sets no `quick_entry` the full form opens rather than a dialog
 * (`quick_entry.js:55-70`). Read in the installed source, v16.33.1.
 *
 * **No new permission and no new endpoint.** HR already holds create on this
 * DocType - verified by inserting a row as an HR Manager, 21 Nov 2026 - and
 * the duplicate check still runs server side when they press "Make the
 * sign-in", so two live invites on one address are no more possible than
 * before. The old row is not touched, so its link stays dead.
 */
function inviteAgain(frm) {
	frappe.new_doc("Alvoraa Joiner Submission", {
		full_name: frm.doc.full_name,
		login_id: frm.doc.login_id,
	});
}

/* Slice 082, US-1. The six details and the name onto a new, UNSAVED Employee.
 *
 * `frappe.new_doc("Employee", values)` is Frappe's own mechanism, the one
 * `Employee Onboarding` uses to hand HR a filled-in form: the values go into
 * `frappe.route_options`, `frappe.model.get_new_doc` copies them onto the new
 * document (`create_new.js:60-67`), and because `Employee` has no quick entry
 * the full form opens instead of a dialog (`quick_entry.js:57-70`). Read in the
 * installed source, v16.33.1, not from memory.
 *
 * The server decides what crosses. This function names no field at all, so the
 * map cannot drift away from `COLUMN_FOR_TICK` - which is the whole reason the
 * prefill is an endpoint rather than a list in here.
 */
function makeEmployeeRecord(frm) {
	frappe.call({
		method: "alvoraa_portal.joiner_to_employee.details_for_a_new_employee",
		args: { submission: frm.doc.name },
		freeze: true,
	}).then((r) => {
		if (!r || !r.message) return;
		frappe.new_doc("Employee", r.message);
	});
}

/* Slice 082, US-3 and 082-SEC-6. Name the person before anything is written.
 *
 * Linking the WRONG employee is the worst thing that can happen here and it
 * cannot be undone - "Made an employee" is terminal. So HR picks the record,
 * is shown the name on it, and says yes to that name. The name comes from the
 * Employee row itself, not from this form, so a confirmation cannot agree with
 * the mistake.
 */
function linkEmployeeRecord(frm) {
	frappe.prompt(
		[{
			fieldname: "employee", fieldtype: "Link", options: "Employee",
			reqd: 1, label: __("Their employee record"),
			description: __("The record you have just saved for this person."),
		}],
		(v) => frappe.call({
			method: "alvoraa_portal.joiner_to_employee.what_will_be_copied",
			args: { submission: frm.doc.name, employee: v.employee },
		}).then((got) => {
				/* Escaped: `frappe.warn` and `frappe.msgprint` render HTML, and
				   all of this came out of the database. The person is named by
				   the Employee row itself, with designation, branch and joining
				   date, so a confirmation cannot agree with the mistake
				   (slice 100: and the files are listed BEFORE the press). */
				const g = (got && got.message) || {};
				const e = frappe.utils.escape_html;
				const named = e(g.employee_name || v.employee);
				const about = [g.designation, g.branch, g.date_of_joining]
					.filter(Boolean).map(e).join(", ");
				const docs = (g.documents || []).map(e).join(", ");
				frappe.warn(
					__("Link this invite to {0}?", [named]),
					__("Everything this person sent becomes part of {0} ({1}), "
					 + "their joiner sign-in is closed, and this cannot be "
					 + "undone. Check the name is the right one.",
					   [named, v.employee])
					+ (about ? " (" + about + ")" : "")
					+ " " + __("Their photograph, if they sent one, becomes "
					 + "{0}'s staff photo.", [named])
					+ " " + (docs
						? __("These documents will be copied to {0}: {1}.", [named, docs])
						: __("They sent no documents to copy.")),
					() => linkItNow(frm, v.employee),
					__("Link it"), true);
			}),
		__("Link the employee record"), __("Next"));
}

function linkItNow(frm, employee) {
	frappe.call({
		method: "alvoraa_portal.joiner_to_employee.link_the_employee",
		args: { submission: frm.doc.name, employee: employee },
		freeze: true,
	}).then((r) => {
		const d = (r && r.message) || {};
		/* Rendered as HTML by `msgprint`, and both came out of the database -
		   so escaped, the way `makeSignIn` above already does it. */
		const who = frappe.utils.escape_html(d.employee_name || "");
		const which = frappe.utils.escape_html(d.employee || "");
		const e = frappe.utils.escape_html;
		/* Real counts, computed from what actually moved. And the documents are
		   told the truth: nothing moves them to the employee record yet, so
		   this must not claim a tick that does not exist. */
		const lines = [
			__("{0} details are now on {1} ({2}), and their joiner sign-in is closed.",
			   [d.details, who, which]),
		];
		/* The photograph is copied, not moved: it becomes their staff picture. */
		const photo = {
			copied: __("Their photograph is now their staff picture."),
			none_held: __("No photograph is on this invite.")
			  + (d.invite_older_than_document_days
			    ? " " + __("Files on an invite are deleted after {0} days.",
			               [d.document_days])
			    : ""),
			already_has_one: __("They already had a picture, so the photograph was "
			                  + "not copied."),
			could_not_copy: __("Their photograph could not be copied. Add a "
			                 + "picture on the employee record if you want one."),
		}[d.photograph];
		if (photo) lines.push(photo);
		/* Slice 100: the documents are COPIED, and the count is what happened. */
		const copied = d.documents_copied || 0;
		const failed = d.documents_not_copied || 0;
		const first = (who.split(" ")[0]) || who;
		const on = frappe.utils.escape_html(d.delete_on || "");
		if (copied + failed) {
			lines.push(__("Documents: {0} of {1} copied.", [copied, copied + failed]));
		} else {
			lines.push(__("They uploaded no documents."));
		}
		if (copied) {
			lines.push(__("Open the {0} document(s) copied to {1} from the Positions page.",
			              [copied, who]));
		}
		/* AC-14. The amber note names the type that did not copy: without it
		   HR cannot tell which of the files to add by hand. */
		const alerts = (d.documents_not_copied_types || []).map((type) => !d.legal_hold
			? __("Nothing is lost yet. The original {0} stays on this invite until {1}. "
			   + "Add it on {2}'s record before then.", [e(type), on, first])
			: __("Nothing is lost yet. The original {0} stays on this invite while a "
			   + "legal hold is on. Add it on {1}'s record.", [e(type), first]));
		if (failed && !alerts.length) {
			alerts.push(__("Nothing is lost yet. Add the missing document on {0}'s record.",
			               [first]));
		}
		if (alerts.length) {
			const link = `<a href="/app/employee/${e(d.employee || "")}">${which}</a>`;
			alerts.forEach((a) => lines.push(
				`<span role="alert" style="color:#b45309">${a} ${link}</span>`));
		} else if (copied) {
			lines.push(!d.legal_hold
				? __("The copies on this invite are deleted on {0}. The ones on {1}'s record stay.",
				     [on, first])
				: __("The copies on this invite are kept while a legal hold is on."));
		}
		frappe.msgprint({
			title: __("{0} is now an employee", [who]),
			indicator: "green",
			message: lines.map((l) => `<p>${l}</p>`).join(""),
		});
		frm.reload_doc();
	});
}
