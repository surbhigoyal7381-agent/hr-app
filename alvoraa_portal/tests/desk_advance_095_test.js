/* Slice 095: the Desk form script for Employee Advance (employee_advance_loans.js), run against a stub form.
   What it proves: a request marked not accepted loses the stock Payment and Deduction from Salary buttons
   and gets no HR buttons (F6); the Create deduction pop-up opens on NEXT month; HR sees "Mark as not
   accepted" only when the company allows it. The server refuses all of these too (test_advance_na_095.py).
   Run: node alvoraa_portal/tests/desk_advance_095_test.js */
const fs = require("fs"), path = require("path"), vm = require("vm");
const src = fs.readFileSync(path.join(__dirname, "..", "alvoraa_portal", "public", "js", "employee_advance_loans.js"), "utf8");
let pass = 0, fail = 0;
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want) ? (pass++, console.log("  PASS  " + m)) : (fail++, console.log("  FAIL  " + m + ": got " + JSON.stringify(got) + " want " + JSON.stringify(want))));

function run(doc, hrMayMark) {
  let handlers; const added = [], removed = [], dialogs = [];
  const frappe = {
    ui: {form: {on: (dt, h) => { handlers = h; }}, Dialog: function (o) { dialogs.push(o); this.show = () => {}; this.hide = () => {}; }},
    user: {has_role: r => ["HR Manager", "Loan Approver"].includes(r), full_name: u => u},
    datetime: {get_today: () => "2026-12-15", add_months: (d, n) => "2027-01-15", str_to_user: d => d},
    utils: {escape_html: s => s}, model: {can_create: () => true},
    db: {get_value: () => Promise.resolve({message: {alvoraa_hr_may_mark_na: hrMayMark ? 1 : 0, user_id: "x"}})},
    call: () => {}, msgprint: () => {},
  };
  const frm = {doc, is_new: () => false, dashboard: {set_headline: () => {}, add_comment: () => {}}, set_intro: () => {},
    add_custom_button: (label, fn, group) => added.push({label, group, fn}), remove_custom_button: (label, group) => removed.push([label, group || null]),
    reload_doc: () => {}};
  vm.runInNewContext(src, {frappe, __: (t, a) => (a || []).reduce((x, v, i) => x.replace("{" + i + "}", v), t), flt: Number});
  handlers.refresh(frm);
  return {added, removed, dialogs};
}
const base = {name: "HR-EAD-1", docstatus: 1, alvoraa_kind: "Advance", company: "C", employee: "E", employee_name: "Ramesh", paid_amount: 0};
(async () => {
  const wait = () => new Promise(r => setTimeout(r, 10));
  let r = run(Object.assign({}, base, {alvoraa_not_accepted: 1, alvoraa_not_accepted_by: "u", alvoraa_not_accepted_on: "2026-12-09 18:05:00", alvoraa_not_accepted_note: "n"}), true);
  await wait();
  eq(r.removed.some(x => x[0] === "Payment"), true, "F6: the stock Payment button is removed on a not-accepted request");
  eq(r.removed.some(x => x[0] === "Deduction from Salary"), true, "F6: the stock Deduction from Salary button is removed too (an advance as well as a loan)");
  eq(r.added.map(x => x.label), [], "F6: no HR button is added");
  r = run(Object.assign({}, base), true);
  await wait();
  eq(r.removed.some(x => x[0] === "Payment"), false, "control: an ordinary advance keeps its Payment button");
  eq(r.removed.some(x => x[0] === "Deduction from Salary"), false, "control: and its Deduction from Salary button");
  eq(r.added.map(x => x.label).sort(), ["Create deduction", "Mark as not accepted"], "control: HR gets both buttons when the company allows it");
  r = run(Object.assign({}, base), false);
  await wait();
  eq(r.added.map(x => x.label), ["Create deduction"], "company setting off: no Mark as not accepted button");
  r.added.find(x => x.label === "Create deduction").fn();
  const field = r.dialogs[0].fields[0];
  eq(field.default, "2027-01", "the Create deduction pop-up opens on next month (15 Dec gives 2027-01)");
  r = run(Object.assign({}, base, {paid_amount: 5000}), true);
  await wait();
  eq(r.added.map(x => x.label), ["Create deduction"], "once paid, HR is not offered Mark as not accepted");
  console.log("### desk advance 095 test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
