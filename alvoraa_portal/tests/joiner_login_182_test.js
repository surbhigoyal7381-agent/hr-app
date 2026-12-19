/* Slice 182 (ALV-711), review R4: the new Desk code on the joiner form, driven for real.
   Runs the REAL alvoraa_joiner_submission.js in a bare vm with a stub server and stub
   widgets, and reads what the form and the dialogs are given to show.

   Covers: the banner, the state lines, the Issue dialog, the wrong-number confirm and
   result screens, and the "no new password could be made" screen.

   Run: node alvoraa_portal/tests/joiner_login_182_test.js */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const src = fs.readFileSync(path.join(__dirname, "../alvoraa_portal/public/js/alvoraa_joiner_submission.js"), "utf8");
let pass = 0, fail = 0;
const check = (name, ok, detail) => {
	if (ok) { pass++; console.log("  PASS  " + name); }
	else { fail++; console.log("  FAIL  " + name + (detail ? "  -> " + detail : "")); }
};

/* A stand-in for a jQuery element: remembers what it was given, hands back
   the same kind of thing for find(), and keeps click handlers. */
function el() {
	const o = { html_: "", handlers: {}, kids: {}, focused: false };
	o.html = (x) => { if (x === undefined) return o.html_; o.html_ = x; return o; };
	o.find = (sel) => (o.kids[sel] = o.kids[sel] || el());
	o.on = (ev, fn) => { o.handlers[ev] = fn; return o; };
	o.focus = () => { o.focused = true; return o; };
	o.text = () => o;
	return o;
}

function world(replies) {
	const w = { dialogs: [], msgprints: [], calls: [], headline: null, comments: [], reloads: 0, handlers: null };
	const layoutMessage = el();
	const ctx = {
		window: {},
		setTimeout: () => 0,
		navigator: {},
		open_url_post() {},
		frappe: {
			ui: {
				form: { on: (dt, h) => { w.handlers = h; } },
				Dialog: function (opts) {
					const body = el();
					const wrapper = el();
					this.opts = opts;
					this.fields_dict = { body: { $wrapper: body } };
					this.$wrapper = wrapper;
					this.body = body;
					this.shown = false;
					this.show = () => { this.shown = true; };
					this.hide = () => { this.shown = false; if (this.onhide) this.onhide(); };
					w.dialogs.push(this);
				},
			},
			call: (o) => {
				w.calls.push(o);
				const r = replies[o.method];
				if (r instanceof Error) { o.error && o.error(); return { then: () => {} }; }
				return { then: (cb) => cb({ message: r }) };
			},
			utils: { escape_html: (s) => String(s) },
			msgprint: (m) => w.msgprints.push(m),
			user: { has_role: () => false },
			model: { can_create: () => false },
		},
		__: (s, args) => String(s).replace(/\{(\d+)\}/g, (_, i) => (args && args[i] !== undefined ? args[i] : "")),
	};
	w.layoutMessage = layoutMessage;
	w.frm = (doc, login_state, write = 1) => ({
		doc, perm: [{ write }], is_new: () => false, reload_doc: () => { w.reloads++; },
		add_custom_button() {}, set_df_property() {}, get_field() { return null; },
		layout: { message: layoutMessage },
		dashboard: {
			add_comment: (text, colour) => w.comments.push({ text, colour }),
			set_headline: (html, colour) => {
				w.headline = { html, colour };
				layoutMessage.kids[".alvoraa-login-state"] = el();
			},
		},
		__onload: undefined,
	});
	vm.createContext(ctx);
	vm.runInContext(src, ctx);
	w.ctx = ctx;
	return w;
}

function refreshed(doc, login_state, replies = {}, write = 1) {
	const w = world(replies);
	const frm = w.frm(doc, login_state, write);
	frm.doc = doc;
	frm.doc.__onload = login_state ? { login_state } : {};
	w.handlers.refresh(frm);
	w.form = frm;
	return w;
}

const made = { name: "SUB-1", status: "Made an employee", employee: "HR-EMP-1" };

/* ---- the banner -------------------------------------------------------- */
let w = refreshed({ name: "SUB-1", status: "Submitted" }, null);
const banner = (w.comments[0] || {}).text || "";
check("R2 banner: says the date is filled in with today",
      banner.indexOf("The joining date is filled in with today's date. Change it to their real first working day") === 0, banner);
check("R2 banner: says earlier or later, and warns about the absent days",
      banner === "The joining date is filled in with today's date. Change it to their real first working day, earlier or later — any day before their real start marks them absent for every day since.", banner);
check("R2 banner: the old 'will not fill in' wording is gone", !/will not fill in/.test(banner), banner);

/* ---- the four state lines ---------------------------------------------- */
const states = [
	[{ kind: "unused", first_name: "Priya", date: "10 Dec 2026" }, /Login not used yet\./, "gray", true, true],
	[{ kind: "stuck", first_name: "Priya", date: "11 Dec 2026" }, /has not chosen their own password yet/, "orange", true, true],
	[{ kind: "expired", first_name: "Priya", date: "17 Dec 2026", days: 7 }, /The starting password expired on 17 Dec 2026/, "orange", true, true],
	[{ kind: "chose", first_name: "Priya", date: "12 Dec 2026" }, /They have chosen their own password/, "green", false, true],
];
for (const [state, rx, colour, issue, wrong] of states) {
	w = refreshed(made, state);
	const h = (w.headline || {}).html || "";
	check("state " + state.kind + ": the line says it", rx.test(h), h);
	check("state " + state.kind + ": colour " + colour, (w.headline || {}).colour === colour);
	check("state " + state.kind + ": Issue button " + (issue ? "shown" : "absent"), /data-act="issue"/.test(h) === issue, h);
	check("state " + state.kind + ": Sent to wrong number " + (wrong ? "shown" : "absent"), /data-act="wrong"/.test(h) === wrong, h);
}
w = refreshed(made, { kind: "not_ready", first_name: "Priya", words: "The login is not ready. Ask a System Manager." });
check("state not_ready: the words show, Issue shown, wrong number absent",
      /The login is not ready/.test(w.headline.html) && /data-act="issue"/.test(w.headline.html) && !/data-act="wrong"/.test(w.headline.html));
w = refreshed(made, { kind: "no_login", first_name: "Priya", words: "No login was made." });
check("state no_login: no buttons at all", !/data-act=/.test(w.headline.html));
w = refreshed(made, { kind: "unused", first_name: "Priya", date: "" }, {}, 0);
check("a reader without write rights sees the line and no buttons", /Login not used yet/.test(w.headline.html) && !/data-act=/.test(w.headline.html));
w = refreshed(made, null);
check("no login story: no headline is set", w.headline === null);

/* ---- Issue a new password ---------------------------------------------- */
const MSG = "LOGIN MESSAGE TEXT";
w = refreshed(made, { kind: "unused", first_name: "Priya", date: "" },
	{ "alvoraa_portal.joiner_login.issue_a_new_password": { outcome: "made", message: MSG, first_name: "Priya" } });
const box = w.layoutMessage.kids[".alvoraa-login-state"];
check("Issue: the button is wired to a click", typeof (box.kids["[data-act=issue]"] || {}).handlers === "object"
      && typeof box.kids["[data-act=issue]"].handlers.click === "function");
box.kids["[data-act=issue]"].handlers.click();
let dlg = w.dialogs[0];
check("Issue: asks the server for this row only",
      w.calls[0].method === "alvoraa_portal.joiner_login.issue_a_new_password" && w.calls[0].args.submission === "SUB-1");
check("Issue: a dialog opens with the message and the 'earlier one stops working' warning",
      dlg && dlg.shown && dlg.body.html_.indexOf(MSG) >= 0 && /The earlier one stops working/.test(dlg.body.html_), dlg && dlg.body.html_);
check("Issue: the dialog has a Copy button", dlg.opts.primary_action_label === "Copy message" && typeof dlg.opts.primary_action === "function");
dlg.hide();
check("Issue: closing the dialog reloads the form", w.reloads === 1);

w = refreshed(made, { kind: "unused", first_name: "Priya", date: "" },
	{ "alvoraa_portal.joiner_login.issue_a_new_password": { outcome: "not_made", words: "The login is not ready. Switch it on." } });
w.layoutMessage.kids[".alvoraa-login-state"].kids["[data-act=issue]"].handlers.click();
check("Issue: a login that is not ready shows its words and opens no message box",
      w.dialogs.length === 0 && /Switch it on/.test(w.msgprints[0].message));
w = refreshed(made, { kind: "unused", first_name: "Priya", date: "" },
	{ "alvoraa_portal.joiner_login.issue_a_new_password": { outcome: "stale", first_name: "Priya" } });
w.layoutMessage.kids[".alvoraa-login-state"].kids["[data-act=issue]"].handlers.click();
check("Issue: after they chose a password, no message is shown", w.dialogs.length === 0 && /already chosen their own password/.test(w.msgprints[0].message));

/* ---- Sent to wrong number: confirm, then result ------------------------ */
const WRONG = "alvoraa_portal.joiner_login.sent_to_wrong_number";
const result = {
	outcome: "cancelled", finding: "none", lead: "The old password is cancelled.",
	detail: "We found no sign-in with it before you pressed this.", message: "NEW MESSAGE",
	first_name: "Priya", words: "",
	second_deadline: { lead: "Tell your IT or legal contact now", detail: "One of them can allow as little as six hours.", strong: false },
	recorded_at: "17 Dec 2026 10:00", recorded_by: "Hira HR",
};
w = refreshed(made, { kind: "unused", first_name: "Priya", date: "" }, { [WRONG]: result });
w.layoutMessage.kids[".alvoraa-login-state"].kids["[data-act=wrong]"].handlers.click();
dlg = w.dialogs[0];
check("wrong number: pressing the button opens a confirm and calls nothing yet", dlg && dlg.shown && w.calls.length === 0);
check("wrong number: the confirm says it cannot be undone and names the four things",
      /cannot undo this/.test(dlg.body.html_) && /Stops the password/.test(dlg.body.html_) && /Saves a record/.test(dlg.body.html_));
check("wrong number: the safe button is Go back", dlg.opts.secondary_action_label === "Go back");
dlg.opts.secondary_action();
check("wrong number: Go back changes nothing", w.calls.length === 0);
dlg.opts.primary_action();
check("wrong number: the second button makes the call", w.calls.length === 1 && w.calls[0].method === WRONG && w.calls[0].args.submission === "SUB-1");
let res = w.dialogs[w.dialogs.length - 1];
check("wrong number result: says the old password is cancelled, and shows the new message",
      /The old password is cancelled/.test(res.opts.title) && res.body.html_.indexOf("NEW MESSAGE") >= 0);
check("wrong number result: shows the four things the company must do, with the six-hour line",
      /What your company needs to do now/.test(res.body.html_) && /six hours/.test(res.body.html_) && !/72/.test(res.body.html_));
check("wrong number result: says a record was saved and that it holds no password",
      /Record saved/.test(res.body.html_) && /no password/.test(res.body.html_));
check("wrong number result: has a Copy button", res.opts.primary_action_label === "Copy message");

/* F3: no new password could be made, but the old one is dead and the record is saved */
w = refreshed(made, { kind: "unused", first_name: "Priya", date: "" },
	{ [WRONG]: { ...result, message: null, words: "We could not make a new password just now. The old password no longer works and the record is saved. Press Issue a new password on the joining form to make one." } });
w.layoutMessage.kids[".alvoraa-login-state"].kids["[data-act=wrong]"].handlers.click();
w.dialogs[0].opts.primary_action();
res = w.dialogs[w.dialogs.length - 1];
check("no new password: the screen says the old one no longer works and to press Issue",
      /no longer works/.test(res.body.html_) && /Press Issue a new password/.test(res.body.html_), res.body.html_);
check("no new password: there is no empty message box and no Copy button",
      !/textarea/.test(res.body.html_) && res.opts.primary_action_label === undefined && res.opts.primary_action === undefined);
check("no new password: the record and the company's duties are still shown",
      /Record saved/.test(res.body.html_) && /What your company needs to do now/.test(res.body.html_));

/* the call fails: nothing was changed, said plainly */
w = refreshed(made, { kind: "unused", first_name: "Priya", date: "" }, { [WRONG]: new Error("x") });
w.layoutMessage.kids[".alvoraa-login-state"].kids["[data-act=wrong]"].handlers.click();
w.dialogs[0].opts.primary_action();
res = w.dialogs[w.dialogs.length - 1];
check("wrong number fails: says the old password still works and not to wait",
      /old password still works/.test(res.body.html_) && /Do not wait for the button/.test(res.body.html_), res.body.html_);

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
