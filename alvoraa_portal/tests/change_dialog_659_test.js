/* ALV-659: the Desk "Change monthly amount" dialog, run in plain Node with a small stub of Frappe's Dialog and call.
   It proves what the first real browser run found: the server's refusal sentence is shown (escaped) and the button is
   enabled again, the preview sits above the note, the money and months look like the portal card, and a plain
   deduction does not say "loan". Run: node alvoraa_portal/tests/change_dialog_659_test.js */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (got === want ? ok(m) : bad(m + ": got <" + got + "> want <" + want + ">"));
const has = (t, w, m) => (String(t).indexOf(w) >= 0 ? ok(m) : bad(m + ": missing <" + w + "> in <" + String(t).slice(0, 300) + ">"));
const hasNot = (t, w, m) => (String(t).indexOf(w) < 0 ? ok(m) : bad(m + ": should not show <" + w + ">"));

const src = fs.readFileSync(path.join(__dirname, "../alvoraa_portal/public/js/change_monthly_amount.js"), "utf8");
const escape_html = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

function run(doctype) {
  const calls = [];
  let dialog = null, result = "";
  const btn = {disabled: null, classes: new Set(["disabled"]),
    prop(k, v) { if (k === "disabled") this.disabled = v; return this; },
    removeClass(c) { this.classes.delete(c); return this; }};
  class Dialog {
    constructor(opts) { dialog = this; this.opts = opts; this.fields_dict = {value: {df: {}}, by: {df: {}}, start: {df: {}}};
      this.$body = {find: () => ({html: h => { result = h; }})}; this.values = {by: "Number of months", value: 8, start: "Next month", note: "Agreed by Mr Rao"}; }
    get_primary_btn() { return btn; }
    get_values() { return this.values; }
    show() {}
    hide() {}
  }
  const ctx = {
    console, setTimeout, clearTimeout, Intl, Math, JSON,
    __: (s, a) => (a || []).reduce((t, v, i) => t.split("{" + i + "}").join(v), s),
    get_currency_symbol: () => "₹", format_currency: v => "₹ " + Number(v).toLocaleString("en-IN"),   // the OLD dialog used this
    moment: d => ({format: () => { const [y, m] = String(d).slice(0, 10).split("-"); return MONTHS[+m - 1] + " " + y; }}),
    frappe: {provide(n) { ctx[n] = ctx[n] || {}; }, utils: {escape_html}, datetime: {get_today: () => "2026-12-12"}, user: {has_role: () => true},
      ui: {Dialog, form: {on() {}}}, show_alert() {}, msgprint() {},
      call(opts) { calls.push(opts); }},
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(src, ctx);
  ctx.alvoraa.change_amount({doctype, doc: {name: "ROW-1", currency: "INR"}, reload_doc() {}});
  return {ctx, calls, btn, get dialog() { return dialog; }, get result() { return result; }};
}
const body = text => ({_server_messages: JSON.stringify([JSON.stringify({message: text})])});
const wait = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  let t = run("Additional Salary");
  // the preview sits above the note, and the note is one line
  const names = t.dialog.opts.fields.map(f => f.fieldname || f.fieldtype);
  eq(names.indexOf("result") > -1 && names.indexOf("result") < names.indexOf("note"), true, "659 dialog: the preview box is above the note");
  eq(t.dialog.opts.fields.find(f => f.fieldname === "note").fieldtype, "Data", "659 dialog: the note is one line, so the preview stays on screen");

  // a good preview: the portal's look, and wording that fits a plain deduction
  t.dialog.fields_dict.value.df.onchange();
  await wait(450);
  eq(t.calls.length, 1, "659 dialog: one preview call");
  t.calls[0].callback({message: {owed: 20704, emi: 2588, k: 8, first_month: "2027-01-01", to_date: "2027-08-31", this_month_rolled: true, row: "ROW-1"}});
  has(t.result, "₹20,704", "659 dialog: money without a space, like the card");
  has(t.result, "August 2027", "659 dialog: a full month name, like the card");
  has(t.result, "for this deduction this month", "659 dialog: a plain deduction does not say loan");
  hasNot(t.result, "this loan", "659 dialog: no 'this loan' on a deduction");
  eq(t.btn.disabled, false, "659 dialog: a good preview enables the button");
  const loan = run("Employee Advance");
  loan.dialog.fields_dict.value.df.onchange(); await wait(450);
  loan.calls[0].callback({message: {owed: 100, emi: 50, k: 2, first_month: "2027-01-01", to_date: "2027-02-28", this_month_rolled: true}});
  has(loan.result, "for this loan this month", "659 dialog: a loan still says loan");

  // a refused preview shows the server's sentence, escaped
  t.dialog.fields_dict.value.df.onchange();
  await wait(450);
  t.calls[1].error(body("A draft salary slip exists <b>now</b>. Nothing was changed."));
  has(t.result, "A draft salary slip exists &lt;b&gt;now&lt;/b&gt;. Nothing was changed.", "659 dialog: a refused preview shows the server's sentence, escaped");
  hasNot(t.result, "This cannot be changed", "659 dialog: not the fallback");
  t.calls[1].error({responseJSON: body("Same sentence")});
  has(t.result, "Same sentence", "659 dialog: the body may also come wrapped as responseJSON");

  // a refused change shows the sentence and the button works again
  t.dialog.opts.primary_action(t.dialog.values);
  eq(t.btn.disabled, true, "659 dialog: the button is off while the change runs");
  const change = t.calls[t.calls.length - 1];
  eq(change.args.note, "Agreed by Mr Rao", "659 dialog: the note is sent");
  change.error(body("Someone changed this amount a moment ago. Open it again to see the new schedule. Nothing was changed."));
  has(t.result, "Someone changed this amount a moment ago", "659 dialog: a refused change shows the server's sentence");
  eq(t.btn.disabled, false, "659 dialog: a refused change enables the button again");
  eq(t.btn.classes.has("disabled"), false, "659 dialog: and it no longer looks pale");

  // nothing came back (a permission refusal sends no body)
  t.dialog.opts.primary_action(t.dialog.values);
  t.calls[t.calls.length - 1].error();
  has(t.result, "refused or did not reach the server", "659 dialog: no body gives a plain fallback sentence");
  eq(t.btn.disabled, false, "659 dialog: and the button is enabled again");

  console.log("### change dialog 659 test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
