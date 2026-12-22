/* The buttons on the joiner submission form (slice 078 step 6, 079, 082).
 *
 * Desk, not a new portal screen: HR reviews a submission here, HR Manager
 * already has Desk, and a second screen for a handful of actions would be a
 * surface before an answer.
 *
 * THE JOINING DATE (slice 082, changed by slice 182): "Make their employee
 * record" opens a new, UNSAVED Employee form with the six details, the name and
 * today's date as the joining date. The blue banner tells HR to change it to the
 * real first working day, because a back-dated joining date makes Frappe mark
 * the person Absent for every day since and deleting those rows does not help -
 * a logged DTC fault, not a theory. Nothing here saves an Employee; HR's own
 * Save does.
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
		showTheJoining(frm);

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

		/* Slice 189: HR keeps these three buttons. The manager presses Joined on Home; HR does not. */
		const j = (frm.doc.__onload || {}).joining || {};
		if (["Invited", "Submitted"].includes(frm.doc.status) && !frm.doc.employee && !frm.doc.joined_on
				&& frm.doc.agreed_joining_date) {
			frm.add_custom_button(__("Set a new date"), () => setNewDate(frm), __("Joining"));
			frm.add_custom_button(__("Mark did not join"), () => markDidNotJoin(frm), __("Joining"));
		}
		if (frm.doc.employee && frm.doc.files_not_copied) {
			frm.add_custom_button(__("Try copying the files again"), () => {
				frappe.call({method: "alvoraa_portal.joiner_joined.retry_copy",
					args: {submission: frm.doc.name}, freeze: true}).then(() => frm.reload_doc());
			}, __("Joining"));
		}
		/* Counsel C8b: HR Managers undo a mistaken press for 7 days after the joining day. The server decides. */
		if (frm.doc.joined_on && frappe.user.has_role("HR Manager")) {
			frm.add_custom_button(__("Undo the Joined press"), () => undoThePress(frm), __("Joining"));
		}
		if (j.missing && j.missing.length && frm.doc.login_id && !frm.doc.user) {
			frm.dashboard.add_comment(
				__("Before you can make the sign-in, still needed: {0}.", [j.missing.join(", ")]), "orange", true);
		}

		/* Slice 082. Only a submitted invite that nobody has linked yet, and
		   only while there is still something on it to copy. */
		if (frm.doc.status === "Submitted" && !frm.doc.employee
				&& !frm.doc.erased_on) {
			frm.dashboard.add_comment(
				__("The joining date is filled in with today's date. Change it to "
				 + "their real first working day, earlier or later — any day "
				 + "before their real start marks them absent for every day since."),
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

		showTheLogin(frm);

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
	/* Slice 182. If HR has just saved the one Employee that was opened from this
	   form, it is already chosen. Nothing is linked until HR presses Next and
	   then Link and make their login. Two candidates, or none, leave it empty. */
	const e = frappe.utils.escape_html;
	const guess = () => frappe.db.get_list("Employee", {
		filters: {
			owner: frappe.session.user, employee_name: frm.doc.full_name,
			creation: [">=", frappe.datetime.get_today()], user_id: ["is", "not set"],
		},
		fields: ["name"], limit: 3,
	}).then((rows) => (rows && rows.length === 1)
		? frappe.db.get_list("Alvoraa Joiner Submission", {
			filters: { employee: rows[0].name }, fields: ["name"], limit: 1,
		}).then((used) => (used && used.length ? "" : rows[0].name))
		: "");
	guess().catch(() => "").then((suggested) => frappe.prompt(
		[{
			fieldname: "employee", fieldtype: "Link", options: "Employee",
			reqd: 1, label: __("Their employee record"), default: suggested || "",
			description: suggested
				? __("The record you have just saved for this person. Filled in for you. "
				   + "Change it if it is the wrong one.")
				: __("The record you have just saved for this person."),
		}],
		(v) => frappe.call({
			method: "alvoraa_portal.joiner_to_employee.what_will_be_copied",
			args: { submission: frm.doc.name, employee: v.employee },
		}).then((got) => {
				/* Escaped: `frappe.warn` renders HTML and all of this came out of
				   the database. The person is named by the Employee row itself, so
				   a confirmation cannot agree with the mistake. */
				const g = (got && got.message) || {};
				const named = e(g.employee_name || v.employee);
				const about = [g.designation, g.branch, g.date_of_joining]
					.filter(Boolean).map(e).join(", ");
				const docs = (g.documents || []).map(e).join(", ");
				frappe.warn(
					__("Link this invite to {0}?", [named]),
					__("Everything this person sent becomes part of {0} ({1}).",
					   [named, v.employee])
					+ (about ? " (" + about + ")" : "")
					+ " " + __("Their joiner sign-in becomes their employee login, with a "
					 + "new username and a starting password. This cannot be undone. "
					 + "Check the name is the right one.")
					+ " " + __("Their photograph, if they sent one, becomes {0}'s staff photo.", [named])
					+ " " + (docs
						? __("These documents will be copied to {0}: {1}.", [named, docs])
						: __("They sent no documents to copy.")),
					() => linkItNow(frm, v.employee),
					__("Link and make their login"), true);
			}),
		__("Link the employee record"), __("Next")));
}

/* The message box, used by the link, by Issue a new password and by Sent to
   wrong number. ONE build of the text: Copy writes exactly what the box holds.
   The password is in this response only. Nothing here stores or logs it. */
function messageBlock(d, note) {
	const e = frappe.utils.escape_html;
	/* Sent to wrong number, and no new password could be made: the old one is
	   dead and the record is saved, so say that instead of an empty box. */
	if (!d.message) {
		return `<div role="alert" style="border-left:4px solid #d97706;background:#fff4e5;padding:8px 10px;border-radius:4px;color:#7a4300">${e(d.words || "")}</div>`;
	}
	return `<div class="sec"><b>${__("Send this to {0} on WhatsApp", [e(d.first_name || "")])}</b></div>
		<p class="text-muted small">${note || __("Hindi and English in one message. Copy it, open WhatsApp, paste.")}</p>
		<label class="sr-only" for="alvoraa-login-message">${__("Login message")}</label>
		<textarea readonly id="alvoraa-login-message" class="form-control"
			style="height:340px;font-size:16px;line-height:1.45">${e(d.message || "")}</textarea>
		<div id="alvoraa-copy-status" role="status" aria-live="polite" class="small" style="min-height:20px;margin-top:6px"></div>`;
}

function copyTheMessage(dialog) {
	const ta = dialog.$wrapper.find("#alvoraa-login-message")[0];
	const status = dialog.$wrapper.find("#alvoraa-copy-status");
	const btn = dialog.$wrapper.find(".btn-modal-primary");
	const good = () => {
		btn.text(__("Copied"));
		status.text(__("Copied. Now open WhatsApp and paste it."));
		setTimeout(() => btn.text(__("Copy message")), 4000);
	};
	const bad = () => {
		ta.focus(); ta.select();
		status.text(__("Copying did not work here. The message is selected: press Ctrl+C, "
		             + "or on a phone hold and choose Copy."));
	};
	if (navigator.clipboard && navigator.clipboard.writeText) {
		navigator.clipboard.writeText(ta.value).then(good, () => {
			try { ta.select(); document.execCommand("copy") ? good() : bad(); } catch (x) { bad(); }
		});
	} else {
		try { ta.select(); document.execCommand("copy") ? good() : bad(); } catch (x) { bad(); }
	}
}

function showTheMessage(frm, title, d, above, below, note) {
	const dlg = new frappe.ui.Dialog({
		title: title,
		fields: [{ fieldtype: "HTML", fieldname: "body" }],
		primary_action_label: d.message ? __("Copy message") : undefined,
		primary_action: d.message ? () => copyTheMessage(dlg) : undefined,
		secondary_action_label: __("Close"),
		secondary_action: () => dlg.hide(),
	});
	dlg.fields_dict.body.$wrapper.html((above || "") + messageBlock(d, note) + (below || ""));
	dlg.show();
	setTimeout(() => dlg.$wrapper.find(".btn-modal-primary").focus(), 200);
	dlg.onhide = () => frm.reload_doc();
	return dlg;
}

function linkItNow(frm, employee) {
	frappe.call({
		method: "alvoraa_portal.joiner_to_employee.link_the_employee",
		args: { submission: frm.doc.name, employee: employee },
		freeze: true,
		/* This press takes several seconds - measured 8-13 s on dev (ALV-711),
		 * because ERPNext's own employee save is most of it. frappe.dom.freeze
		 * renders "msg || ''", so with no message HR sees a blank grey screen
		 * and cannot tell it is working. Hindi first, then English, the same
		 * order as the joiner's own message. Surbhi chose this wording,
		 * 18 Dec 2026. */
		freeze_message: "जोड़ा जा रहा है। इसमें कुछ सेकंड लग सकते हैं।<br>"
			+ __("Linking. This can take a few seconds."),
	}).then((r) => {
		const d = (r && r.message) || {};
		/* Rendered as HTML, and both came out of the database - so escaped. */
		const who = frappe.utils.escape_html(d.employee_name || "");
		const which = frappe.utils.escape_html(d.employee || "");
		const e = frappe.utils.escape_html;
		const login = d.login || {};
		const made = login.outcome === "made";
		/* Real counts, computed from what actually moved. */
		const lines = [
			made
				? __("{0} details are now on {1} ({2}). Their joiner sign-in is now their employee login.",
				     [d.details, who, which])
				: login.reason === "switch_off" || login.fixable
					? __("{0} details are now on {1} ({2}). Their joiner sign-in is kept, not yet an employee login.",
					     [d.details, who, which])
					: __("{0} details are now on {1} ({2}).", [d.details, who, which]),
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
		/* The amber note names the type that did not copy. */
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
		const moved = `<div class="text-muted small" style="border-top:1px solid #eee;margin-top:12px;padding-top:8px">${lines.map((l) => `<p style="margin:0 0 3px">${l}</p>`).join("")}</div>`;
		const title = __("{0} is now an employee", [who]);
		if (made) {
			showTheMessage(frm, title, login, "", moved);
			return;
		}
		/* No login yet, and HR is told why in words. The link has completed. */
		const alertBox = `<div role="alert" style="border-left:4px solid #d97706;background:#fff4e5;padding:8px 10px;border-radius:4px;margin:0 0 10px;color:#7a4300">${e(login.words || "")}</div>`;
		frappe.msgprint({ title: title, indicator: "orange", message: alertBox + moved });
		frm.reload_doc();
	}, () => {
		/* If the failure came at the last step the link may have gone through, so
		   the words say what to check before pressing again. */
		frm.reload_doc();
	});
}

/* Slice 182. What the form says about the login, with the two buttons. The state
   is computed on the server when the form loads and is never stored. */
function showTheLogin(frm) {
	const s = (frm.doc.__onload || {}).login_state;
	if (!s) return;
	const e = frappe.utils.escape_html;
	const first = e(s.first_name || "");
	let words, colour, issue = true, wrong = true;
	if (s.kind === "unused") {
		colour = "gray";
		words = __("<b>Login not used yet.</b>") + (s.date ? " " + __("Made on {0}.", [e(s.date)]) : "");
	} else if (s.kind === "stuck") {
		colour = "orange";
		words = __("<b>Signed in on {0}, but has not chosen their own password yet.</b> They may be stuck on the password page.", [e(s.date)]);
	} else if (s.kind === "expired") {
		colour = "orange";
		words = __("<b>The starting password expired on {0}.</b> {1} did not choose their own password within {2} days. Issue a new one.", [e(s.date), first, s.days]);
	} else if (s.kind === "chose") {
		colour = "green"; issue = false;
		words = __("<b>Signed in on {0}.</b> They have chosen their own password.", [e(s.date)]);
	} else if (s.kind === "not_ready") {
		colour = "orange"; wrong = false;
		words = e(s.words || "");
	} else {
		colour = "orange"; issue = false; wrong = false;
		words = e(s.words || "");
	}
	const may_write = frm.perm[0] && frm.perm[0].write;
	const html = `<div class="alvoraa-login-state">
		<div style="display:flex;gap:10px;align-items:center;justify-content:space-between;flex-wrap:wrap">
			<span>${words}</span>
			${issue && may_write ? `<span><button class="btn btn-default btn-sm" data-act="issue">${__("Issue a new password")}</button></span>` : ""}
		</div>
		${wrong && may_write ? `<div style="display:flex;gap:10px;align-items:center;justify-content:flex-end;flex-wrap:wrap;border-top:1px solid rgba(0,0,0,.1);margin-top:8px;padding-top:7px;font-size:12px">
			<span>${__("Did the message go to the wrong number?")}</span>
			<button class="btn btn-default btn-xs" data-act="wrong">${__("Sent to wrong number")}</button></div>` : ""}
	</div>`;
	frm.dashboard.set_headline(html, colour, true);
	const box = frm.layout.message.find(".alvoraa-login-state");
	box.find("[data-act=issue]").on("click", () => issueANewPassword(frm));
	box.find("[data-act=wrong]").on("click", () => confirmWrongNumber(frm));
}

function issueANewPassword(frm) {
	frappe.call({
		method: "alvoraa_portal.joiner_login.issue_a_new_password",
		args: { submission: frm.doc.name }, freeze: true,
	}).then((r) => {
		const d = (r && r.message) || {};
		const e = frappe.utils.escape_html;
		if (d.outcome === "made") {
			/* Both sentences: the routine button must not be a way to bury a
			   message that went to the wrong number. */
			const above = `<div class="alert alert-secondary" style="padding:7px 10px;font-size:13px">
				${__("A new password is made each time you press the button. <b>The earlier one stops working.</b> If you already sent a message, send this one instead.")}<br>
				<span class="text-muted">${__("Did the first message go to the wrong number? Close this box and press <b>Sent to wrong number</b> on the form. That keeps the record your company needs.")}</span></div>`;
			showTheMessage(frm, __("Issue a new password"), d, above, "",
				__("Same message, with the new password. Copy it, open WhatsApp, paste."));
		} else if (d.outcome === "stale") {
			frappe.msgprint({ title: __("Nothing to show"), indicator: "orange",
				message: `<p><b>${__("{0} has already chosen their own password.", [e(d.first_name || "")])}</b> ${__("The starting password no longer works, so there is no message to copy.")}</p><p class="text-muted">${__("Reload this form to see their state.")}</p>` });
		} else {
			frappe.msgprint({ title: __("The login is not ready"), indicator: "orange",
				message: e(d.words || "") });
			frm.reload_doc();
		}
	});
}

function confirmWrongNumber(frm) {
	const e = frappe.utils.escape_html;
	const first = e((((frm.doc.__onload || {}).login_state) || {}).first_name || "");
	const dlg = new frappe.ui.Dialog({
		title: __("Sent to the wrong number?"),
		fields: [{ fieldtype: "HTML", fieldname: "body" }],
		primary_action_label: __("Stop the old password"),
		primary_action: () => { dlg.hide(); pressWrongNumber(frm); },
		secondary_action_label: __("Go back"),
		secondary_action: () => dlg.hide(),
	});
	dlg.fields_dict.body.$wrapper.html(`
		<p>${__("It happens. Telling us straight away is the right thing to do. Pressing the button below does four things at once:")}</p>
		<ul>
			<li>${__("<b>Stops the password in that message from working.</b> Anyone signed in on this account is signed out.")}</li>
			<li>${__("<b>Makes a new password</b> for {0}.", [first])}</li>
			<li>${__("<b>Checks whether anyone signed in</b> before you pressed.")}</li>
			<li>${__("<b>Saves a record</b> for your company's breach report. It holds the time, your name and what we found. It never holds a password.")}</li>
		</ul>
		<p>${__("You cannot undo this. {0}'s username stays the same. Not sure it went to the wrong number? Press <b>Go back</b>. Nothing changes.", [first])}</p>`);
	dlg.show();
	/* Focus lands on Go back, so a stray Enter changes nothing. */
	setTimeout(() => dlg.$wrapper.find(".btn-modal-secondary").focus(), 200);
}

function pressWrongNumber(frm) {
	frappe.call({
		method: "alvoraa_portal.joiner_login.sent_to_wrong_number",
		args: { submission: frm.doc.name }, freeze: true, silent: true,
		error: () => {
			/* Nothing was changed. Said first and plainly, then what to do. */
			const d = new frappe.ui.Dialog({
				title: __("Nothing was changed"),
				fields: [{ fieldtype: "HTML", fieldname: "body" }],
				primary_action_label: __("Try again"),
				primary_action: () => { d.hide(); pressWrongNumber(frm); },
				secondary_action_label: __("Close"), secondary_action: () => d.hide(),
			});
			d.fields_dict.body.$wrapper.html(`
				<div role="alert" style="border-left:4px solid #d97706;background:#fff4e5;padding:8px 10px;border-radius:4px;margin-bottom:10px;color:#7a4300">${__("<b>The old password still works.</b> Something went wrong and no change was made. Press <b>Sent to wrong number</b> again.")}</div>
				<p>${__("<b>Do not wait for the button.</b> If it fails again, write down the time you found out and tell your company's data protection contact now. The report starts from when you found out, not from when the button works.")}</p>`);
			d.show();
		},
	}).then((r) => {
		const d = (r && r.message) || {};
		if (d.outcome !== "cancelled") { frm.reload_doc(); return; }
		const e = frappe.utils.escape_html;
		const first = e(d.first_name || "");
		const warn = d.finding !== "none";
		const found = `<div role="status" style="border-left:4px solid ${warn ? "#d97706" : "#2563eb"};background:${warn ? "#fff4e5" : "#eef5ff"};padding:8px 10px;border-radius:4px;margin-bottom:10px"><b>${e(d.lead)}</b> ${e(d.detail)}</div>`;
		/* Counsel, 17 Dec 2026: the shorter deadline. Wording approved by Surbhi
		   (outside prototype v2, with her yes). Shown in every state, stronger
		   where a sign-in was recorded or could not be checked. */
		const sd = d.second_deadline || {};
		const todo = `<div style="background:#f6f6f7;border:1px solid #e2e2e2;border-radius:8px;padding:8px 12px;margin-bottom:10px">
			<div><b>${__("What your company needs to do now")}</b></div>
			<ol style="margin:4px 0 4px 18px;padding:0;line-height:1.5">
				<li>${__("<b>Tell {0}.</b> Their name, username, app link and password went to another number.", [first])}</li>
				<li>${__("<b>Tell the Data Protection Board.</b> Your company makes this report, not Alvora.")}</li>
				<li>${__("<b>Write down when you found out.</b> The report counts from then, not from when you pressed the button.")}</li>
				<li style="${sd.strong ? "color:#7a4300;font-weight:600" : ""}"><b>${e(sd.lead || "")}</b> ${e(sd.detail || "")}</li>
			</ol>
			<p class="text-muted small" style="margin:0">${__("This screen does not send those notices. Ask your data protection contact how to send them.")}</p></div>`;
		const rec = `<p class="text-muted small">${__("<b>Record saved:</b> “Joiner login sent to wrong number”, {0}, by {1}. It holds what we found and no password.", [e(d.recorded_at), e(d.recorded_by)])}</p>`;
		const note = `<div class="small" style="border:1px solid #e2e2e2;background:#f6f6f7;border-radius:8px;padding:7px 10px;margin-bottom:10px">${__("Check the number on {0}'s employee record before you send. <b>Closed this box too soon?</b> Press <b>Issue a new password</b> on the form and send that one.", [first])}</div>`;
		showTheMessage(frm, __("The old password is cancelled"), d, found + todo + rec + note, "",
			__("The new message, with the new password. Copy it, open WhatsApp, paste."));
	});
}


/* Slice 189. The Joining block: the three file buttons and the Joining status lines.
 * Names of file types only - never a file name, a byte or a link. The files are HR's alone: the
 * server marks the three types "HR only", so nobody else is shown them anywhere. */
const HR_FILE_TYPES = ["Joiner CV", "Joiner offer letter", "Joiner interview documents"];

function showTheJoining(frm) {
	const j = (frm.doc.__onload || {}).joining || {};
	const e = frappe.utils.escape_html;
	const have = j.files || [];
	const may = ["Invited", "Submitted"].includes(frm.doc.status) && !frm.doc.erased_on;
	const files = frm.get_field("joining_files_html");
	if (files) {
		files.$wrapper.html(HR_FILE_TYPES.map((t, i) => `
			<div class="form-group" style="display:flex;gap:12px;align-items:center;margin-bottom:8px">
				<div style="min-width:220px"><b>${e(__(t))}</b>${i < 2 ? " *" : ""}</div>
				<div>${have.includes(t) ? e(__("Added")) : e(__("Not added"))}</div>
				${may ? `<button type="button" class="btn btn-xs btn-default" data-type="${i}">${e(have.includes(t) ? __("Replace") : __("Attach file"))}</button>` : ""}
			</div>`).join("") + `<p class="text-muted small">${e(__("PDF, JPG or PNG, up to 5 MB. Only HR sees these files."))}</p>`);
		files.$wrapper.find("button[data-type]").on("click", (ev) => {
			const type = HR_FILE_TYPES[+ev.currentTarget.getAttribute("data-type")];
			attachAFile(frm, type);
		});
	}
	const status = frm.get_field("joining_status_html");
	if (!status) return;
	const lines = [];
	const day = (d) => (d ? frappe.datetime.str_to_user(d) : "");
	if (frm.doc.agreed_joining_date && frm.doc.reporting_manager) {
		lines.push(__("Joining {0}. Reports to {1}.", [day(frm.doc.agreed_joining_date), j.manager_name || ""]));
	}
	if (frm.doc.not_here_on && !frm.doc.joined_on) {
		lines.push(__("{0} said: not here yet.", [j.manager_name || ""]) + (frm.doc.not_here_reason
			? " \u201c" + __(frm.doc.not_here_reason) + "\u201d" : " " + __("No reason given."))
			+ " " + __("Nothing was cancelled. Only you can set a new date or mark did not join."));
	}
	if (frm.doc.joined_on) {
		lines.push(__("{0} marked this person as joined on {1}.", [j.joined_by_name || "", day(frm.doc.joined_on)]));
	}
	if (frm.doc.employee) {
		lines.push(__("Employee record made and linked: {0}. The sign-in message was shown to the manager once.", [frm.doc.employee]));
		if (frm.doc.files_not_copied) lines.push(__("Some files did not copy. Use Joining, Try copying the files again."));
	}
	if (frm.doc.joined_on && !frm.doc.employee) {
		lines.push(j.details_missing
			? __("They have not sent their details. No record was made. Ask them to send the form, then press Make their employee record.")
			: __("The record was not made. Press Make their employee record."));
	}
	if (frm.doc.cancel_reason === "The joiner is not coming") {
		lines.push(__("Marked as did not join. The files are erased on the usual schedule."));
	}
	if (j.slip_warning) {
		lines.push(__("Salary slips for this period are already made. Their days from {0} are not in them. Add those days as arrears.", [day(frm.doc.joined_on)]));
	}
	status.$wrapper.html(lines.length ? lines.map((l) => `<p>${e(l)}</p>`).join("")
		: `<p class="text-muted">${e(__("Nothing yet."))}</p>`);
}

/* The browser reads the file; the server checks it (type, size, magic bytes) and stores it private. */
function attachAFile(frm, type) {
	const input = document.createElement("input");
	input.type = "file";
	input.accept = ".pdf,.jpg,.jpeg,.png";
	input.onchange = () => {
		const f = input.files && input.files[0];
		if (!f) return;
		if (f.size > 5 * 1024 * 1024) {
			frappe.msgprint({title: __("That file is too big"), indicator: "red",
				message: __("Choose a file of 5 MB or less.")});
			return;
		}
		const reader = new FileReader();
		reader.onload = () => {
			frappe.call({method: "alvoraa_portal.joiner_joined.upload_hr_file", freeze: true,
				args: {submission: frm.doc.name, document_type: type, data: reader.result}})
				.then(() => frm.reload_doc());
		};
		reader.readAsDataURL(f);
	};
	input.click();
}

function setNewDate(frm) {
	frappe.prompt({fieldname: "date", fieldtype: "Date", label: __("New joining day"), reqd: 1,
		description: __("Today or a later day, up to 4 months ahead.")},
	(v) => frappe.call({method: "alvoraa_portal.joiner_joined.set_new_date", freeze: true,
		args: {submission: frm.doc.name, date: v.date}}).then(() => frm.reload_doc()),
	__("Set a new date"), __("Save"));
}

function markDidNotJoin(frm) {
	frappe.confirm(__("Mark this person as did not join? The row leaves the manager's list and the files are erased on the usual schedule."),
		() => frappe.call({method: "alvoraa_portal.joiner_joined.did_not_join", freeze: true,
			args: {submission: frm.doc.name}}).then(() => frm.reload_doc()));
}

function undoThePress(frm) {
	frappe.confirm(__("Undo the Joined press? The employee record is deleted if it has no attendance, leave or pay history, the sign-in password stops working, and the person is due again. Payroll and Leadership are told. This works for 7 days after the joining day."),
		() => frappe.call({method: "alvoraa_portal.joiner_joined.undo_the_press", freeze: true,
			args: {submission: frm.doc.name}}).then((r) => {
			const out = (r && r.message) || {};
			frappe.msgprint(out.payroll_had_acted
				? __("Undone. Payroll had already ticked Done for this person, so check their payroll setup.")
				: (out.words || __("Undone.")));
			frm.reload_doc();
		}));
}
