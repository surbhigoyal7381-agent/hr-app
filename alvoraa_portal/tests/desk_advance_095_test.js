/* Slice 095: the Desk form script for Employee Advance (employee_advance_loans.js), run against a stub form.
   What it proves: a request marked not accepted, or approved but not yet accepted by the employee, loses the stock
   Payment and Deduction from Salary buttons and gets no HR buttons; the Create deduction pop-up opens on THIS month for an advance, NEXT month for a loan (ALV-644).
   The server refuses all of these too (test_advance_na_095.py).
   ALV-626, 9 Dec 2026 (her decision D2): the stock Deduction from Salary button is now removed for an
   ACCEPTED advance as well, not only for a loan, because the server refuses that route for every request
   that carries a kind. The Payment control below is unchanged - that half still guards the accept rule.
   Run: node alvoraa_portal/tests/desk_advance_095_test.js */
const fs = require("fs"), path = require("path"), vm = require("vm");
const src = fs.readFileSync(path.join(__dirname, "..", "alvoraa_portal", "public", "js", "employee_advance_loans.js"), "utf8");
let pass = 0, fail = 0;
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want) ? (pass++, console.log("  PASS  " + m)) : (fail++, console.log("  FAIL  " + m + ": got " + JSON.stringify(got) + " want " + JSON.stringify(want))));

function run(doc, docsPolicy, slip) {
  let handlers; const added = [], removed = [], dialogs = [], intros = [], primary = [], pills = [];
  const frappe = {
    ui: {form: {on: (dt, h) => { handlers = h; }}, Dialog: function (o) { dialogs.push(o); this.show = () => {}; this.hide = () => {}; }},
    user: {has_role: r => ["HR Manager", "Loan Approver"].includes(r), full_name: u => u},
    datetime: {get_today: () => "2026-12-15", add_months: (d, n) => "2027-01-15", add_days: (d, n) => "2026-12-16", str_to_user: d => d},
    utils: {escape_html: s => s}, model: {can_create: () => true},
    db: {get_value: (dt) => Promise.resolve({message: dt === "Salary Slip" ? (slip ? {name: slip} : null) : {alvoraa_accept_days: 7, alvoraa_loan_docs: docsPolicy || ""}})},
    call: () => {}, msgprint: () => {}, show_alert: () => {},
  };
  const frm = {doc, is_new: () => false, dashboard: {set_headline: () => {}, add_comment: () => {}}, set_intro: t => intros.push(t),
    add_custom_button: (label, fn, group) => added.push({label, group, fn}), remove_custom_button: (label, group) => removed.push([label, group || null]),
    reload_doc: () => {}, page: {set_primary_action: (label, fn) => primary.push({label, fn}), set_indicator: (label, colour) => pills.push([label, colour])}};
  vm.runInNewContext(src, {frappe, format_currency: v => String(v), __: (t, a) => (a || []).reduce((x, v, i) => x.replace("{" + i + "}", v), t), flt: Number});
  handlers.refresh(frm);
  return {added, removed, dialogs, intros, primary, pills};
}
const base = {name: "HR-EAD-1", docstatus: 1, alvoraa_kind: "Advance", company: "C", employee: "E", employee_name: "Ramesh", paid_amount: 0,
  alvoraa_decided_on: "2026-12-09 10:00:00"};
(async () => {
  const wait = () => new Promise(r => setTimeout(r, 10));
  const labels = r => r.added.map(x => x.label).sort();
  let r = run(Object.assign({}, base, {alvoraa_not_accepted: 1, alvoraa_not_accepted_by: "u", alvoraa_not_accepted_on: "2026-12-10 18:05:00", alvoraa_not_accepted_note: "n"}));
  await wait();
  eq(r.removed.some(x => x[0] === "Payment"), true, "F6: the stock Payment button is removed on a not-accepted request");
  eq(r.removed.some(x => x[0] === "Deduction from Salary"), true, "F6: and the stock Deduction from Salary button");
  eq(labels(r), [], "F6: no HR button is added");
  r = run(Object.assign({}, base));        // approved, the employee has not answered
  await wait();
  eq(r.removed.some(x => x[0] === "Payment"), true, "9 Dec: before the employee accepts, the stock Payment button is removed");
  eq(r.removed.some(x => x[0] === "Deduction from Salary"), true, "9 Dec: and the stock Deduction from Salary button");
  eq(labels(r), [], "9 Dec: HR has no button at all while the employee has not answered");
  eq(r.intros[0], "Waiting for the employee to accept (by 2026-12-16).", "9 Dec: the form says who we are waiting for and until when (7 days from approval)");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1}));
  await wait();
  eq(r.removed.some(x => x[0] === "Payment"), false, "control: once accepted the Payment button stays");
  // ALV-626 changed this on purpose. It used to stay for an accepted ADVANCE. The server now refuses
  // the stock route for every request that carries a kind (one owner of the link between a request and
  // its deduction), so a button that is left on screen is a button that always fails. Create deduction
  // is the one way in. A request with no kind, made on Desk, still keeps it.
  eq(r.removed.some(x => x[0] === "Deduction from Salary"), true, "ALV-626: the stock Deduction from Salary button goes for an accepted advance too");
  eq(labels(r), ["Create deduction"], "control: an accepted advance gets Create deduction, and no HR button to mark it not accepted");
  r.added.find(x => x.label === "Create deduction").fn();
  eq(r.dialogs[0].fields[0].default, "2026-12", "ALV-644: for an advance the Create deduction pop-up opens on THIS month (15 Dec gives 2026-12)");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan"}));
  await wait();
  eq(labels(r), ["Create deduction"], "175: an accepted loan (no documents named) gets Create deduction; the accept makes the deduction itself");
  r.added.find(x => x.label === "Create deduction").fn();
  eq(r.dialogs[0].fields[0].default, "2027-01", "ALV-644: for a loan the pop-up still opens on next month (15 Dec gives 2027-01)");
  eq(r.removed.some(x => x[0] === "Payment"), false, "F4 control: a loan whose company names no documents keeps the Payment button");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan"}), "Two cheques");
  await wait();
  eq(r.removed.some(x => x[0] === "Payment"), true, "F4: an accepted loan, documents named, not received: the Payment button is removed");
  eq(r.primary.map(x => x.label), ["Documents received, start deduction"], "175: documents named, not received: one primary button that also starts the deduction");
  eq(labels(r), ["Create deduction"], "175: no separate Documents received button any more");
  eq(/Ticking Documents received also starts the deduction:/.test(r.intros[r.intros.length - 1]), true, "175: the bar says the tick also starts the deduction");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_docs_received: 1, alvoraa_deduction: "HR-ADS-1"}), "Two cheques");
  await wait(); await wait();
  eq(r.primary.map(x => x.label), ["Record payment"], "175: deduction made, no payment written down: the primary button is Record payment");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_docs_received: 1, alvoraa_deduction: "HR-ADS-1", alvoraa_paid_on: "2026-12-12", alvoraa_paid_by: "Cash"}), "Two cheques");
  await wait(); await wait();
  eq(r.added.some(x => x.label === "Change payment record"), true, "175: once paid is written down the button is Change payment record");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_docs_received: 1}), "Two cheques");
  await wait();
  eq(r.removed.some(x => x[0] === "Payment"), false, "F4: once the documents are received the Payment button stays");
  // Fix round 1 (test report D-2, D-3, D-5, D-7)
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_accepted_on: "2026-12-12 10:00:00"}), "", "SAL-SLP-0123");
  await wait(); await wait();
  const bar = r.intros[r.intros.length - 1];
  eq(bar.includes("A salary slip for Dec 2026 is already submitted (SAL-SLP-0123), and only HR can decide what to do."), true, "D-2 / AC-13: the bar names the slip: " + bar);
  eq(bar.includes("Use Create deduction. Nothing is deducted until you do."), true, "D-2: and ends with the agreed sentence");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_accepted_on: "2026-12-12 10:00:00"}));
  await wait(); await wait();
  eq(r.intros[r.intros.length - 1].includes("A salary slip"), false, "D-2 control: no slip found, the bar does not claim one");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_docs_received: 1, alvoraa_deduction: "HR-ADS-1", alvoraa_paid_on: "2026-12-12", alvoraa_paid_by: "Cash"}), "Two cheques");
  await wait(); await wait();
  eq(r.pills, [["Paid on 12 Dec 2026", "green"]], "D-5: a recorded payment gives the form its own Paid on pill");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_docs_received: 1, alvoraa_deduction: "HR-ADS-1"}), "Two cheques");
  await wait(); await wait();
  eq(r.pills, [], "D-5 control: nothing recorded, the stock pill is left alone");
  r.primary.find(x => x.label === "Record payment").fn();
  const dlg = r.dialogs[r.dialogs.length - 1];
  eq(dlg.fields[0].options.includes("on their card."), true, "D-3: the dialog says their card");
  eq(dlg.fields[0].options.includes("his card"), false, "D-3: and never his");
  eq(!!dlg.fields.find(f => f.fieldname === "paid_by").reqd, false, "D-7: Paid by is not marked required, so the server's own sentence shows");
  // Fix round 2 (review m3): a submitted Payment Entry sets Paid Amount; the bar must not ask HR to record a payment
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_docs_received: 1, alvoraa_deduction: "HR-ADS-1", paid_amount: 30000}), "Two cheques");
  await wait(); await wait();
  eq(r.primary.map(x => x.label), [], "m3: paid through a Payment Entry, so no Record payment button");
  eq(r.intros[r.intros.length - 1].includes("Paid through a Payment Entry."), true, "m3: and the bar says so plainly");
  eq(r.intros[r.intros.length - 1].includes("Payment not recorded yet"), false, "m3: never 'not recorded' for a paid request");
  console.log("### desk advance 095 test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
