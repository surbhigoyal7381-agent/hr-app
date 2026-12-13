/* Slice 175 (one-click loan payout): the employee's card in each state it can be in, and the Accept sheet.

   Asserts what the card SAYS (prototype-v2, AC-42 to AC-48) from the same JSON shape page() sends: the chip, the line,
   the amber bar, the month table words, the bottom note word for word, and that "Repaying" is never a chip while the
   payment is still waiting (AC-48). The Accept sheet names the first month (AC-47). Run:
   node alvoraa_portal/tests/portal_advance_payout_175_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (got === want ? ok(m) : bad(m + ": got <" + got + "> want <" + want + ">"));
const has = (text, want, m) => (String(text).indexOf(want) >= 0 ? ok(m) : bad(m + ": missing <" + want + "> in <" + String(text).slice(0, 400) + ">"));
const hasNot = (text, want, m) => (String(text).indexOf(want) < 0 ? ok(m) : bad(m + ": should not show <" + want + ">"));

let PAGE = {};
const sent = [];
const method = s => String(s).split(".").pop();
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    const answer = (fn) => fn === "get_advance_page" ? {message: PAGE}
      : fn === "accept_my_advance" ? {message: {name: "HR-ADV-1", status: "Accepted"}}
      : fn === "get_portal_context" ? {message: {employee_id: "E1", employee_name: "Rahul Kumar", dashboard: {}, cycle: null}}
      : fn === "get_checkin_status" ? {message: {no_employee: 1}} : {message: []};
    w.fetch = (url, opts) => {
      const fn = method(url);
      sent.push({fn, method: opts && opts.method, body: opts && opts.body ? JSON.parse(opts.body) : null});
      return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve(answer(fn)), text: () => Promise.resolve("")});
    };
    w.frappe = {csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint: () => {},
      call: (o) => { const fn = method(o.method); sent.push({fn, body: o.args});
        const xhr = {status: 200}; setTimeout(() => { o.always && o.always({}); o.callback && o.callback(answer(fn)); }, 0); return xhr; }};
  },
});
const {window} = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const visibleText = (el) => el.nodeType === 3 ? el.textContent
  : (el.style && el.style.display === "none") ? "" : Array.from(el.childNodes).map(visibleText).join(" ");

const POLICY = {employee: true, loans_offered: true, reasons: ["Medical"], docs_line: "2 cancelled cheques", max_months: 12, interest: 12,
  method: "Flat", cap_pct: 30, approvers: true, limit: 6000, no_salary: false, advance_closed: null, loan_closed: null, history: [],
  next_month: "February 2027", this_month: "January 2027", next_month_on: "2027-02-01", this_month_on: "2027-01-01", as_on: "2027-01-18"};
const BASE = {name: "HR-ADV-1", kind: "Loan", reason: "Medical", date: "2027-01-02", asked: 30000, amount: 30000, months: 6, months_asked: 6,
  emi: 5300, rate: 12, method: "Flat", decided_by: "Sakshi Verma", decided_on: "2027-01-05 10:00:00", note: "", na_by: null, na_on: "",
  lapsed: false, accepted_on: "2027-01-08 09:30:00", paid: false, answer_by: "2027-01-12", can_answer: false, owed: 31800, paid_months: 0,
  last_month: "2027-07-31", docs_held_since: null, docs_returned_on: null, deduct_from: null, payout_state: "none", paid_on: null, paid_by: null};
const LOAN_WAITING_DOCS = Object.assign({}, BASE, {status: "Approved"});
// Slice 176: waiting for payment means NOTHING is deducted: status Approved and no deduction date.
const LOAN_WAITING_PAY = Object.assign({}, BASE, {status: "Approved", docs_held_since: "2027-01-14", deduct_from: null, payout_state: "waiting_payment"});
const LOAN_PAID = Object.assign({}, BASE, {status: "Repaying", docs_held_since: "2027-01-14", deduct_from: "2027-02-01", payout_state: "paid", paid_on: "2027-01-15", paid_by: "Cash", paid_months: 1, owed: 26500});
const ADV_WAITING = Object.assign({}, BASE, {name: "HR-ADV-2", kind: "Advance", asked: 10000, amount: 10000, months: 0, months_asked: 0, emi: 10000,
  status: "Approved", deduct_from: null, accepted_on: "2027-01-08 09:00:00", payout_state: "waiting_payment", owed: 10000, last_month: null});
const ADV_PAID = Object.assign({}, ADV_WAITING, {status: "Deducted", deduct_from: "2027-01-01", last_month: "2027-01-31", payout_state: "paid", paid_on: "2027-01-09", paid_by: "Cash"});

(async () => {
  await settle(400);
  const open = async (r, extra) => { PAGE = Object.assign({}, POLICY, extra || {}, {history: [r]});
    window.loadAdvReqPanel(); await settle(60); window.advOpen(r.name);
    return visibleText(doc.getElementById("adv-detail")).replace(/\s+/g, " "); };
  const chip = () => (doc.querySelector("#adv-detail h3 .badge") || {}).textContent;
  const listChip = () => (doc.querySelector("#adv-history .req-item .badge") || {}).textContent;
  const col = (n) => Array.from(doc.querySelectorAll("#adv-detail table.adv-table tr")).slice(1).map(r => r.children[n].textContent.trim());

  // AC-42: accepted, documents not in, no deduction
  let t = await open(LOAN_WAITING_DOCS);
  eq(chip(), "Waiting", "AC-42: chip is Waiting");
  has(t, "Approved by Sakshi Verma on 5 Jan 2027. You accepted on 8 Jan 2027.", "AC-42: who approved and when you accepted");
  has(t, "Next: give HR your 2 cancelled cheques. HR pays you after that.", "AC-42: the next step");
  has(t, "Nothing is taken from your salary until HR records that you were paid. Your plan: ₹5,300 a month for 6 months. It is taken from your salary, starting with your next salary after it is paid to you.", "176: the card promises no month, only the plan");
  hasNot(t, "Feb 2027", "176: no salary month is named before the payment");
  hasNot(t, "Repaying", "AC-42: not Repaying");
  hasNot(t, "Waiting for payment", "AC-42: not Waiting for payment yet");

  // AC-43 (176 meaning): loan accepted, documents held, payment not written down, NOTHING deducted
  t = await open(LOAN_WAITING_PAY);
  eq(chip(), "Waiting for payment", "AC-43: chip is Waiting for payment");
  eq(listChip(), "Waiting for payment", "AC-43: the list row says it too");
  has(t, "HR has your documents (14 Jan 2027).", "AC-43: when HR got the documents");
  has(t, "Nothing is taken from your salary until HR records that you were paid. Your plan: ₹5,300 a month for 6 months. It is taken from your salary, starting with your next salary after it is paid to you.", "176 AC-43: the first line says nothing is taken, and the plan");
  has(t, "HR has not recorded your payment of ₹30,000 yet. If you have already been paid, tell HR.", "AC-43: the amber bar");
  eq(Array.from(doc.querySelectorAll("#adv-detail .callout")).filter(c => /HR has not recorded your payment/.test(c.textContent)).length, 1, "AC-43: the amber bar is one callout box");
  eq(doc.querySelectorAll("#adv-detail table.adv-table").length, 0, "176 AC-43: no month table before a payment is recorded (it would promise dates)");
  hasNot(chip() + " " + listChip(), "Repaying", "AC-48: never Repaying as a chip while waiting for payment");
  hasNot(t, "Still to pay back", "AC-43: no 'still to pay back' line before the payment");
  eq(doc.querySelectorAll("#adv-detail .adv-prog").length, 0, "AC-43: no progress bar before the payment");
  hasNot(t, "Will be taken from your salary", "AC-46: the old phrase is gone");
  hasNot(t, "Taken from your salary", "AC-46: the old past phrase is gone");

  // AC-44: loan, paid
  t = await open(LOAN_PAID);
  eq(chip(), "Paid on 15 Jan 2027 · Repaying", "AC-44: chip is Paid on {date} · Repaying");
  has(t, "₹30,000 was paid to you on 15 Jan 2027, by cash.", "AC-44: the paid line, by cash");
  has(t, "1 of 6 paid.", "AC-44: N of M paid");
  has(t, "Still to pay back: ₹26,500. As on 18 Jan 2027.", "AC-44: what is still owed");
  has(t, "The date and way of payment are written down by HR. If they are wrong, tell HR.", "AC-44: the note about who wrote it down");
  hasNot(t, "HR has not recorded your payment", "AC-44: the amber bar is gone");
  t = await open(Object.assign({}, LOAN_PAID, {paid_by: "Bank transfer"}));
  has(t, "₹30,000 was paid to you on 15 Jan 2027, by bank transfer.", "AC-44: by bank transfer");
  t = await open(Object.assign({}, LOAN_PAID, {paid_by: null}));
  has(t, "₹30,000 was paid to you on 15 Jan 2027.", "AC-44: a payment entry with no mode still reads well");
  hasNot(t, "by null", "AC-44: no 'null' on the screen");

  // AC-45: advance
  t = await open(ADV_WAITING);
  eq(chip(), "Waiting for payment", "AC-45: advance chip is Waiting for payment");
  has(t, "You accepted on 8 Jan 2027.", "AC-45: when you accepted");
  has(t, "Nothing is taken from your salary until HR records that you were paid.", "176 AC-45: nothing is taken until HR records the payment");
  has(t, "HR has not recorded your payment of ₹10,000 yet. If you have already been paid, tell HR.", "AC-45: the amber bar");
  t = await open(ADV_PAID);
  eq(chip(), "Paid on 9 Jan 2027 · Deducted", "AC-45: advance chip is Paid on {date} · Deducted");
  has(t, "₹10,000 was paid to you on 9 Jan 2027, by cash.", "AC-45: the advance paid line");
  hasNot(t, "HR has not recorded", "AC-45: no amber bar once paid");

  // AC-48: a closed loan with no payment ever written down shows no waiting words
  t = await open(Object.assign({}, LOAN_WAITING_PAY, {status: "Fully paid", payout_state: "none", paid_months: 6, owed: 0}), {as_on: "2027-09-10"});
  eq(chip(), "Fully paid", "AC-48: a closed loan keeps its chip");
  hasNot(t, "Waiting for payment", "AC-48: a closed loan is never 'waiting for payment'");
  hasNot(t, "HR has not recorded", "AC-48: and shows no amber bar");
  hasNot(t, "was paid to you", "AC-48: and no payment line");
  // an old row with no payout keys at all (a cached page from before this slice) draws as before
  const old = Object.assign({}, LOAN_PAID); delete old.payout_state; delete old.paid_on; delete old.paid_by;
  t = await open(old);
  eq(chip(), "Repaying", "an answer with no payout keys falls back to the old chip");

  // Slice 176: an old loan on hold, then released
  const OLD_HOLD = Object.assign({}, BASE, {name: "OB-1", status: "On hold", opening: true, on_hold: true, slip_confirmed_on: null, started: "2026-06-01", brought_on: "2027-01-10",
    paid_before: 6, months: 12, emi: 3000, owed: 18000, paid_months: 6, deduct_from: null, last_month: null, accepted_on: "", payout_state: "none"});
  t = await open(OLD_HOLD);
  eq(chip(), "On hold", "176 AC-60: the chip says On hold");
  eq(listChip(), "On hold", "176 AC-60: and so does the list row");
  has(t, "Your balance is ₹18,000. ₹3,000 a month was planned. Nothing is being deducted from your salary yet.", "176: the balance line, word for word");
  has(t, "HR will give you a slip to check and sign first. Nothing is taken from your pay until you have checked and signed. You do not need to do anything on this phone.", "176: the bar");
  eq(doc.querySelectorAll("#adv-detail table.adv-table").length, 0, "176: no month table while on hold");
  eq(doc.querySelectorAll("#adv-detail button").length, 1, "176: only the Back button, nothing to press on the phone");
  const OLD_LIVE = Object.assign({}, OLD_HOLD, {status: "Repaying", on_hold: false, slip_confirmed_on: "2027-01-14", deduct_from: "2027-02-01", last_month: "2027-07-31"});
  t = await open(OLD_LIVE);
  has(t, "HR confirmed your signed slip on 14 Jan 2027. ₹3,000 a month will come off your salary, from Feb 2027, for 6 months.", "176: the released line");
  hasNot(t, "Nothing is being deducted", "176: the hold words are gone once released");

  // AC-47: the Accept sheet names the first month
  const sheet = (r, extra) => { PAGE = Object.assign({}, POLICY, extra || {}, {history: [r]}); window.loadAdvReqPanel();
    return settle(60).then(() => { window.advAcceptSheet(r); return (doc.getElementById("hm-sheet") || {textContent: ""}).textContent.replace(/\s+/g, " "); }); };
  t = await sheet(Object.assign({}, BASE, {status: "Needs your answer", accepted_on: "", can_answer: true}));
  has(t, "Accept this loan?", "AC-47: the loan sheet title");
  has(t, "HR will then collect your documents and pay you.", "AC-47: the old sentence is still there");
  has(t, "Nothing is taken from your salary until HR records that you were paid. HR will then tell you the salary month it comes off.", "176 AC-47: the loan sheet promises no month");
  has(t, "Accept does not start any deduction. It tells HR you want the money.", "176 AC-47: and says Accept starts nothing");
  hasNot(t, "starts with the February 2027 salary", "176 AC-47: the old first-month promise is gone");
  t = await sheet(Object.assign({}, ADV_WAITING, {status: "Needs your answer", accepted_on: "", can_answer: true}));
  has(t, "HR will then tell you the salary month it comes off.", "176 AC-47: the advance sheet promises no month");
  hasNot(t, "taken from the January 2027 salary", "176 AC-47: the old this-month promise is gone");
  hasNot(t, "EMI", "AC-47: no EMI word on an advance sheet");
  doc.getElementById("adv-ac-go").click(); await settle(60);
  eq(JSON.stringify(sent.filter(s => s.fn === "accept_my_advance").pop().body), JSON.stringify({name: "HR-ADV-2"}), "AC-14: Accept sends the name and nothing else");

  // AC-46: the phrase is in no string of the page source
  hasNot(html, "Will be taken from your salary", "AC-46: the page source no longer holds 'Will be taken from your salary'");

  // Fix round 2, review m2: an accepted advance with no deduction promises no month
  t = await open(Object.assign({}, ADV_WAITING, {status: "Approved", payout_state: "none", deduct_from: null}));
  has(t, "HR will pay you ₹10,000.", "m2: an accepted advance with no deduction says HR will pay");
  hasNot(t, "is then taken in one go from this month's salary", "m2: and promises no month");
  // Fix round 1, D-4: months are short, and a range across a year end keeps both years.
  eq(window.advRange("2027-02-01", "2027-07-31"), "Feb to Jul 2027", "D-4: a range in one year says the year once");
  eq(window.advRange("2026-11-01", "2027-04-30"), "Nov 2026 to Apr 2027", "D-4: a range over a year end says both years");
  console.log("### advance 175 payout card DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
