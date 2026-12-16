/* Slice 095: the Desk form script for Employee Advance (employee_advance_loans.js), run against a stub form.
   What it proves: a request marked not accepted, or approved but not yet accepted by the employee, loses the stock
   Payment and Deduction from Salary buttons and gets no HR buttons; the Create deduction pop-up opens on THIS month for an advance, NEXT month for a loan (ALV-644).
   The server refuses all of these too (test_advance_na_095.py).
   Slice 176 (13 Dec 2026): nothing is deducted until HR records the payment with its proof (or confirms the signed slip of an old
   loan), so Create deduction and the "start the deduction" tick are gone from the first step. The month is the server's.
   ALV-626, 9 Dec 2026 (her decision D2): the stock Deduction from Salary button is now removed for an
   ACCEPTED advance as well, not only for a loan, because the server refuses that route for every request
   that carries a kind. The Payment control below is unchanged - that half still guards the accept rule.
   Run: node alvoraa_portal/tests/desk_advance_095_test.js */
const fs = require("fs"), path = require("path"), vm = require("vm");
const src = fs.readFileSync(path.join(__dirname, "..", "alvoraa_portal", "public", "js", "employee_advance_loans.js"), "utf8");
let pass = 0, fail = 0;
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want) ? (pass++, console.log("  PASS  " + m)) : (fail++, console.log("  FAIL  " + m + ": got " + JSON.stringify(got) + " want " + JSON.stringify(want))));

const calls = [], msgs = [];
function run(doc, docsPolicy, slip) {
  const lines = []; let handlers; const added = [], removed = [], dialogs = [], intros = [], primary = [], pills = [];
  const frappe = {
    ui: {form: {on: (dt, h) => { handlers = h; }}, Dialog: function (o) { dialogs.push(o); this.show = () => {}; this.hide = () => {};
      this.get_primary_btn = () => ({prop: () => ({text: () => {}}), text: () => {}});
      this.$wrapper = {find: () => ({html: t => { lines.push(t); }, text: () => {}, 0: null})}; }},
    user: {has_role: r => ["HR Manager", "Loan Approver"].includes(r), full_name: u => u},
    datetime: {get_today: () => "2026-12-15", add_months: (d, n) => "2027-01-15", add_days: (d, n) => "2026-12-16", str_to_user: d => d},
    utils: {escape_html: s => s}, model: {can_create: () => true},
    db: {get_value: (dt) => Promise.resolve({message: dt === "Salary Slip" ? (slip ? {name: slip} : null) : {alvoraa_accept_days: 7, alvoraa_loan_docs: docsPolicy || ""}})},
    call: (o) => { calls.push(o); }, msgprint: (m) => { msgs.push(m); }, show_alert: () => {},
  };
  const frm = {doc, is_new: () => false, dashboard: {set_headline: () => {}, add_comment: () => {}}, set_intro: t => intros.push(t),
    add_custom_button: (label, fn, group) => added.push({label, group, fn}), remove_custom_button: (label, group) => removed.push([label, group || null]),
    reload_doc: () => {}, page: {set_primary_action: (label, fn) => primary.push({label, fn}), set_indicator: (label, colour) => pills.push([label, colour])}};
  vm.runInNewContext(src, {frappe, format_currency: v => String(v), __: (t, a) => (a || []).reduce((x, v, i) => x.replace("{" + i + "}", v), t), flt: Number, cint: v => parseInt(v, 10) || 0});
  handlers.refresh(frm);
  return {added, removed, dialogs, intros, primary, pills, lines};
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
  eq(labels(r), [], "9 Dec: HR has no button at all while the employee has not answered");
  eq(r.intros[0], "Waiting for the employee to accept (by 2026-12-16).", "9 Dec: the form says who we are waiting for and until when (7 days from approval)");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_accepted_on: "2026-12-12 10:00:00"}));
  await wait(); await wait();
  eq(r.removed.some(x => x[0] === "Deduction from Salary"), true, "ALV-626: the stock Deduction from Salary button goes for an accepted advance");
  eq(r.primary.map(x => x.label), ["Record payment"], "176 AC-1: accepted and nothing paid: the one primary button is Record payment, and there is no Create deduction");
  eq(labels(r), [], "176: no other HR button yet");
  const bar = r.intros[r.intros.length - 1];
  eq(bar.includes("Deduction not started.") && bar.includes("It starts when you record the payment."), true, "176: the bar says the deduction has not started and what starts it: " + bar);
  r.primary[0].fn();
  const dlg = r.dialogs[r.dialogs.length - 1];
  eq(dlg.title, "Record payment", "176: the dialog is Record payment");
  eq(dlg.fields.map(f => f.fieldname).filter(Boolean), ["paid_on", "paid_by", "bank_ref", "receipt_held", "receipt_on"], "176: it asks for the date, how, and the bank reference or the cash receipt");
  eq(dlg.fields.find(f => f.fieldname === "bank_ref").depends_on.includes("Bank transfer"), true, "176: the bank reference shows only for a bank transfer");
  eq(dlg.fields.find(f => f.fieldname === "receipt_held").depends_on.includes("Cash"), true, "176: the receipt tick shows only for cash");
  eq(!!dlg.fields.find(f => f.fieldname === "paid_by").reqd, false, "D-7: Paid by is not marked required, so the server's own sentence shows");
  await wait(); await wait();
  eq(dlg.fields[0].options.includes("the salary it comes off is shown when you save"), true, "13 Dec: the dialog promises no month before the save, and says where the month will show");
  eq(JSON.stringify(dlg.fields).includes("2027"), false, "13 Dec: and names no month at all");
  // Fix round 1 (P2): a refusal shows the server's words only; "may have gone through" is for a request that got no answer
  const may = () => msgs.filter(m => String(m).includes("It may have gone through")).length;
  msgs.length = 0; calls.length = 0;
  dlg.primary_action({paid_on: "2026-12-12", paid_by: "Cash", receipt_held: 1, receipt_on: "2026-12-12"});
  calls[0].error({exc_type: "ValidationError", _server_messages: "[]"});        // Frappe passes the parsed refusal, which has no status
  eq(may(), 0, "P2: an ordinary refusal does not say it may have gone through");
  calls[0].error();                                                                // 401, 404 and the like call back with nothing
  eq(may(), 0, "P2: nor does a callback with no argument");
  calls[0].error({status: 417, responseText: "{}"});
  eq(may(), 0, "P2: nor does an xhr with a real status");
  calls[0].error({status: 0});
  eq(may(), 1, "P2: a request that got no answer at all (xhr status 0) does");
  calls.length = 0;
  dlg.primary_action({paid_on: "2026-12-12", paid_by: "Cash", receipt_held: 1, receipt_on: "2026-12-12"});
  eq([calls[0].method, calls[0].type, calls[0].args.paid_by, calls[0].args.receipt_held, calls[0].args.name],
     ["alvoraa_portal.hr_api.record_advance_payment", "POST", "Cash", 1, "HR-EAD-1"], "176: Save sends the English word and the receipt tick, and sends NO month");
  eq(Object.keys(calls[0].args).includes("month") || Object.keys(calls[0].args).includes("start"), false, "176 AC-82: no month and no go-on-anyway flag leave the browser");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_accepted_on: "2026-12-12 10:00:00"}));
  await wait(); await wait();
  eq(r.primary.map(x => x.label), ["Record payment"], "176: an accepted loan with no documents named gets Record payment");
  eq(r.removed.some(x => x[0] === "Payment"), false, "F4 control: a loan whose company names no documents keeps the Payment button");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_accepted_on: "2026-12-12 10:00:00"}), "Two cheques");
  await wait();
  eq(r.removed.some(x => x[0] === "Payment"), true, "F4: an accepted loan, documents named, not received: the Payment button is removed");
  eq(r.primary.map(x => x.label), ["Documents received"], "176: documents named, not received: the button is Documents received, and it does not start the deduction");
  eq(/This does not start the deduction/.test(r.intros[r.intros.length - 1]), true, "176: the bar says so");
  calls.length = 0;
  r.primary[0].fn();
  eq([calls[0].method, calls[0].args.received, "confirmed" in calls[0].args], ["alvoraa_portal.hr_api.set_advance_documents", 1, false], "176: the tick sends received only (no confirmed flag, nothing to start)");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_docs_received: 1, alvoraa_docs_received_on: "2026-12-12", alvoraa_accepted_on: "2026-12-12 10:00:00"}), "Two cheques");
  await wait(); await wait();
  eq(r.primary.map(x => x.label), ["Record payment"], "176: documents received, nothing paid: the next step is Record payment");
  eq(r.removed.some(x => x[0] === "Payment"), false, "F4: once the documents are received the Payment button stays");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_docs_received: 1, alvoraa_deduction: "HR-ADS-1", alvoraa_accepted_on: "2026-12-12 10:00:00"}), "Two cheques");
  await wait(); await wait();
  eq(r.primary.map(x => x.label), ["Record payment"], "176: a deduction from before this change and no payment on record: Record payment, in orange");
  eq(r.intros[r.intros.length - 1].includes("Payment not recorded yet"), true, "176: and the bar says it");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_docs_received: 1, alvoraa_deduction: "HR-ADS-1", alvoraa_paid_on: "2026-12-12", alvoraa_paid_by: "Cash", alvoraa_receipt_on: "2026-12-12"}), "Two cheques");
  await wait(); await wait();
  eq(r.added.some(x => x.label === "Change payment record"), true, "175: once paid is written down the button is Change payment record");
  eq(r.pills, [["Paid on 12 Dec 2026", "green"]], "D-5: a recorded payment gives the form its own Paid on pill");
  eq(r.intros[r.intros.length - 1].includes("Signed cash receipt held, dated 12 Dec 2026."), true, "176: the bar shows the proof that was recorded");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_docs_received: 1, alvoraa_deduction: "HR-ADS-1", alvoraa_paid_on: "2026-12-12", alvoraa_paid_by: "Bank transfer", alvoraa_pay_ref: "UTR123456"}), "Two cheques");
  await wait(); await wait();
  eq(r.intros[r.intros.length - 1].includes("Bank reference UTR123456."), true, "176: a bank payment shows its reference");
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_docs_received: 1, alvoraa_deduction: "HR-ADS-1"}), "Two cheques");
  await wait(); await wait();
  eq(r.pills, [], "D-5 control: nothing recorded, the stock pill is left alone");
  // a recorded payment whose deduction was cancelled: the one repair door
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_paid_on: "2026-12-12", alvoraa_paid_by: "Bank transfer", alvoraa_pay_ref: "UTR123456"}));
  await wait(); await wait();
  eq(r.primary.map(x => x.label), ["Create deduction"], "176: payment on record, no deduction: Create deduction is the repair button");
  calls.length = 0; r.primary[0].fn();
  eq([calls[0].method, Object.keys(calls[0].args)], ["alvoraa_portal.hr_api.create_advance_deduction", ["name"]], "176: it sends the name only, no month");
  // Fix round 2 (review m3): a submitted Payment Entry sets Paid Amount; the bar must not ask HR to record a payment
  r = run(Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_kind: "Loan", alvoraa_docs_received: 1, alvoraa_deduction: "HR-ADS-1", paid_amount: 30000}), "Two cheques");
  await wait(); await wait();
  eq(r.primary.map(x => x.label), [], "m3: paid through a Payment Entry, so no Record payment button");
  eq(r.intros[r.intros.length - 1].includes("Paid through a Payment Entry."), true, "m3: and the bar says so plainly");
  // An old loan on hold
  const open = Object.assign({}, base, {alvoraa_accepted: 1, alvoraa_opening: 1, alvoraa_open_state: "Live", alvoraa_open_signed: 0, alvoraa_kind: "Loan", alvoraa_emi: 2000});
  r = run(open);
  eq(r.primary.map(x => x.label), ["Confirm signed slip"], "176 AC-60: an old loan on hold: the primary button is Confirm signed slip");
  eq(labels(r), ["Print acknowledgment slip"], "176 AC-60: and Print acknowledgment slip");
  eq(r.intros[0].includes("On hold. Nothing is deducted until a signed acknowledgment slip is confirmed."), true, "176: the bar says it is on hold");
  eq(r.pills, [["On hold · Started before Alvora", "orange"]], "P3 AC-41: the chip says On hold · Started before Alvora, not the stock Unpaid");
  r.primary[0].fn();
  const cd = r.dialogs[r.dialogs.length - 1];
  eq(cd.fields.map(f => f.fieldname).filter(Boolean), ["signed_on", "how", "witness"], "176: the confirm dialog asks for the date, how it was signed and a witness");
  eq(cd.fields.some(f => f.options && f.options.includes("type='file'") && f.options.includes("application/pdf,image/jpeg,image/png")), true, "176: and a file chooser for a PDF, JPG or PNG, with a label");
  r = run(Object.assign({}, open, {alvoraa_open_signed: 1}));
  eq(r.pills, [], "P3 control: no hold, no own chip");
  eq(r.primary.map(x => x.label), [], "176 AC-61: a signed balance sheet means no hold: no confirm button");
  r = run(Object.assign({}, open, {alvoraa_slip_signed_on: "2026-12-12", alvoraa_deduction: "HR-ADS-1", alvoraa_slip_file: "abc"}));
  eq(labels(r), ["Change monthly amount", "Open signed slip"], "176: once confirmed, HR gets Open signed slip (and the usual Change monthly amount), no confirm button");
  r = run(Object.assign({}, open, {alvoraa_slip_signed_on: "2026-12-12", alvoraa_slip_confirmed_on: "2026-12-14", alvoraa_deduction: "HR-ADS-1", alvoraa_slip_file: "abc"}));
  eq(r.intros[0].includes("Signed slip confirmed on 14 Dec 2026.") && r.intros[0].includes("Signed on 12 Dec 2026."), true, "P3: after release the bar shows the slip was confirmed, and when: " + r.intros[0]);
  eq(r.pills, [["Repaying · Started before Alvora", "blue"]], "R2 m2: the hold chip is gone and a released loan says Repaying · Started before Alvora, not the stock Unpaid");
  r = run(Object.assign({}, open, {alvoraa_slip_signed_on: "2026-12-12", alvoraa_slip_confirmed_on: "2026-12-14", alvoraa_deduction: "HR-ADS-1", alvoraa_slip_file: "abc", alvoraa_months: 8, alvoraa_open_left: 6}));
  eq(r.intros[0].includes("2000 a month will come off Ramesh's salary, for 6 months.") && !r.intros[0].includes("8 months"), true, "R2 m2: the bar adds the monthly amount and the months: " + r.intros[0]);
  r = run(Object.assign({}, open, {alvoraa_slip_signed_on: "2026-12-12", alvoraa_slip_confirmed_on: "2026-12-14", alvoraa_deduction: "HR-ADS-1", alvoraa_slip_file: "abc", alvoraa_months: 8, alvoraa_open_left: 1}));
  eq(r.intros[0].includes("for 1 month.") && !r.intros[0].includes("1 months"), true, "R3: one month left reads 'for 1 month', not '1 months': " + r.intros[0]);
  r = run(Object.assign({}, open, {alvoraa_open_signed: 1, alvoraa_deduction: "HR-ADS-1"}));
  eq(r.pills, [["Repaying · Started before Alvora", "blue"]], "R2 m2: a signed-Yes old loan with its deduction running says Repaying too");
  console.log("### desk advance 095 test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
