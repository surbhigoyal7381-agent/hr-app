/* Slice 095 (advances and loans): the employee's request page.

   The pin test for the slice's screen. What it asserts is what the page SENDS and what it
   SAYS, not how it looks: the payload of Send, the approved cost line, the closed-choice
   words from the server, and that a reason somebody typed is text and never markup.

   The cost formula is the browser's copy of advance_loans.emi_for. The same seven cases are
   in test_advance_rules_095.py (TestTheWorkingOutFunctions.VECTORS); if one changes, change both.

   Run: node alvoraa_portal/tests/portal_advance_095_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (got === want ? ok(m) : bad(m + ": got <" + got + "> want <" + want + ">"));
const has = (text, want, m) => (String(text).indexOf(want) >= 0 ? ok(m) : bad(m + ": missing <" + want + "> in <" + String(text).slice(0, 240) + ">"));
const hasNot = (text, want, m) => (String(text).indexOf(want) < 0 ? ok(m) : bad(m + ": should not show <" + want + ">"));

let PAGE = {};
const sent = [];
const method = s => String(s).split(".").pop();
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    const answer = (fn) => fn === "get_advance_page" ? {message: PAGE}
      : fn === "submit_advance_request" ? {message: {name: "HR-EAD-1"}}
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
const txt = id => (doc.getElementById(id) || {}).textContent || "";
const shown = id => (doc.getElementById(id) || {style: {display: "none"}}).style.display !== "none";
/* What a person can read: hidden parts do not count. */
const visibleText = (el) => el.nodeType === 3 ? el.textContent
  : (el.style && el.style.display === "none") ? "" : Array.from(el.childNodes).map(visibleText).join(" ");
const type = (id, v) => { const el = doc.getElementById(id); el.value = String(v); window.advLive(); };

const POLICY = {employee: true, loans_offered: true, reasons: ["Medical", "Accident"], docs_line: "Security cheques and signed bond",
  max_months: 12, interest: 12, method: "Flat", cap_pct: 30, approvers: true, limit: 6000, no_salary: false,
  advance_closed: null, loan_closed: null, history: [], next_month: "January 2027", this_month: "December 2026", next_month_on: "2027-01-01", this_month_on: "2026-12-01"};

(async () => {
  const NEXT = "January 2027";   // the label the SERVER sends (page().next_month), not the phone's clock
  const THIS = "December 2026";  // ALV-644: an advance comes off THIS month (page().this_month); a loan keeps NEXT
  await settle(400);
  if (typeof window.advEmi !== "function") { bad("advEmi is not on the page"); process.exit(1); }

  // the formula, the same seven cases as the server's test
  [[30000, 6, 12, "Flat", 5300], [30000, 6, 12, "Reducing balance", 5176], [25000, 6, 12, "Flat", 4417],
   [25000, 6, 12, "Reducing balance", 4314], [30000, 8, 12, "Flat", 4050], [30000, 6, 0, "Flat", 5000],
   [30000, 6, 0, "Reducing balance", 5000]].forEach(c =>
    eq(window.advEmi(c[0], c[1], c[2], c[3]), c[4], "EMI " + c.slice(0, 4).join("/") + " = " + c[4]));

  // a company with no loans: the word Loan is nowhere (AC-26)
  PAGE = Object.assign({}, POLICY, {loans_offered: false, max_months: 0});
  window.loadAdvReqPanel(); await settle(60);
  eq(txt("adv-title"), "Request Advance", "AC-26: title is Request Advance");
  eq(shown("adv-kind-wrap"), false, "AC-26: no Advance or Loan choice");
  hasNot(visibleText(doc.getElementById("panel-adv-req")), "Loan", "AC-26: the word Loan appears nowhere on the page");

  // advance, with the company's reason list and the person's own limit (AC-18, AC-20)
  PAGE = Object.assign({}, POLICY);
  window.loadAdvReqPanel(); await settle(60);
  eq(txt("adv-title"), "Request an advance or a loan", "title when loans are offered");
  // v8 piece 1: the start screen shows the two cards and no form until one is picked
  eq(shown("adv-kind-wrap"), true, "v8: the two cards show");
  eq(shown("adv-form-card"), false, "v8: no form before a card is picked");
  eq(doc.querySelector("#adv-opt-Advance input").checked || doc.querySelector("#adv-opt-Loan input").checked, false, "v8: no card is ticked at the start");
  window.advKind("Advance");
  eq(shown("adv-form-card"), true, "v8: the form opens when a card is picked");
  eq(doc.getElementById("adv-kind-wrap").contains(doc.getElementById("adv-form-card")), false, "v8 piece 3: the form sits in its own card, not inside the cards' card");
  eq(txt("adv-card-title"), "Your advance", "v8 piece 3: the heading 'Your advance' is on the form card");
  const btns = Array.from(doc.querySelectorAll("#adv-form-body .form-actions button")).map(b => b.textContent);
  eq(btns.join("|"), "Cancel|Send to Management", "v8 piece 2: Cancel, then Send to Management");
  doc.querySelector("#adv-form-body .form-actions button").click();
  eq(shown("adv-form-card"), false, "v8: Cancel puts the person back at the two cards");
  window.advKind("Advance");
  has(txt("adv-limit"), "Your limit this month: ₹6,000 (30% of your monthly pay). Type an amount.", "AC-18: the limit line");
  eq(shown("adv-reason"), true, "a list of reasons shows as a choice");
  eq(shown("adv-purpose"), false, "and the free text box is hidden");
  type("adv-amount", 5000);
  has(txt("adv-cost"), "You ask for ₹5,000. It is taken in one go from your first salary after it is paid to you. Your organisation decides when it pays.", "176 (13 Dec): the advance cost line promises no month");
  has(txt("adv-cost"), "No interest.", "AC-18: no interest");
  type("adv-amount", 8000);
  has(txt("adv-amount-err"), "₹8,000 is over your limit of ₹6,000. Ask for ₹6,000 or less.", "AC-20: live refusal");
  has(txt("adv-privacy"), "Only Management and HR Managers can read this. Your manager and the store HR cannot.", "AC-25: the privacy line");

  // loan (AC-28, AC-34)
  window.advKind("Loan"); type("adv-amount", 30000); type("adv-months", 6);
  has(txt("adv-cost"), "If approved as asked: ₹5,300 a month for 6 months.", "AC-28: flat cost line");
  has(txt("adv-cost"), "You pay back ₹31,800 in all: ₹30,000 plus ₹1,800 interest (12% a year).", "AC-28: total and interest");
  has(txt("adv-cost"), "The first one comes off your first salary after the loan is paid to you. Your organisation decides when it pays.", "176 (13 Dec): the loan cost line promises no month");
  has(txt("adv-docs"), "Before the money is paid, you give HR: security cheques and signed bond. They are returned when the loan is fully paid.", "AC-32: documents line, lower case as the spec says");
  PAGE = Object.assign({}, POLICY, {method: "Reducing balance"});
  window.loadAdvReqPanel(); await settle(60); window.advKind("Loan"); type("adv-amount", 30000); type("adv-months", 6);
  has(txt("adv-cost"), "₹5,176 a month", "AC-28: reducing EMI");
  has(txt("adv-cost"), "₹31,056 in all: ₹30,000 plus ₹1,056 interest", "AC-28: reducing total");
  PAGE = Object.assign({}, POLICY, {interest: 0});
  window.loadAdvReqPanel(); await settle(60); window.advKind("Loan"); type("adv-amount", 30000); type("adv-months", 6);
  has(txt("adv-cost"), "₹5,000 a month", "AC-34: no interest EMI");
  has(txt("adv-cost"), "There is no interest.", "AC-34: says there is no interest");
  hasNot(txt("adv-cost"), "0% a year", "AC-34: never prints 0% a year");
  type("adv-months", 13);
  has(txt("adv-amount-err"), "Loans run for 2 to 12 months. Choose a number from 2 to 12.", "AC-30: months out of range");

  // what Send posts (SEC-6: a POST, with the kind, reason, amount and months)
  PAGE = Object.assign({}, POLICY, {interest: 12});
  window.loadAdvReqPanel(); await settle(60); window.advKind("Loan");
  doc.getElementById("adv-reason").value = "Medical"; type("adv-amount", 30000); type("adv-months", 6);
  sent.length = 0; window.submitAdvanceRequest(); await settle(60);
  const call = sent.find(s => s.fn === "submit_advance_request");
  eq(call && call.method, "POST", "SEC-6: Send is a POST");
  eq(JSON.stringify(call && call.body), JSON.stringify({kind: "Loan", reason: "Medical", amount: 30000, months: 6}), "Send posts kind, reason, amount, months and nothing else");

  // a closed choice, in the server's own words, with Send off (AC-22, AC-23, AC-17)
  PAGE = Object.assign({}, POLICY, {advance_closed: "Not available this month. You asked for an advance on 3 Dec 2026. The company allows 1 a month. You can ask again from 1 Jan 2027.", loans_offered: false});
  window.loadAdvReqPanel(); await settle(60);
  has(txt("adv-closed"), "Not available this month. You asked for an advance on 3 Dec 2026.", "AC-22: closed card");
  eq(doc.getElementById("adv-submit-btn").disabled, true, "AC-22: Send is off");
  PAGE = Object.assign({}, POLICY, {approvers: false});
  window.loadAdvReqPanel(); await settle(60);
  has(txt("adv-closed"), "has not named anyone to approve advances and loans", "AC-17: nobody to approve");
  eq(doc.getElementById("adv-submit-btn").disabled, true, "AC-17: Send is off");

  // ── prototype v8: the start screen ──
  PAGE = Object.assign({}, POLICY);
  window.loadAdvReqPanel(); await settle(60);
  eq(doc.getElementById("adv-submit-btn").textContent, "Send to Management", "v8: the button says Send to Management");
  has(txt("adv-opt-Advance-text"), "Up to ₹6,000 a month. Taken in one go from your first salary after it is paid to you. Your organisation decides when it pays. No interest.", "176 (13 Dec): the Advance card promises no month");
  hasNot(txt("adv-opt-Advance-text"), "next month's salary", "ALV-644: no 'next month's salary' left on the Advance card");
  has(txt("adv-opt-Loan-text"), "Pay it back over 2 to 12 months. 12% a year interest. You give security documents first.", "v8: the Loan card");
  eq(doc.getElementById("adv-opt-Advance").classList.contains("off"), false, "v8: an open card is not dashed");
  window.advKind("Loan"); type("adv-amount", 30000); type("adv-months", 6);
  has(txt("adv-working-summary"), "How is ₹5,300 worked out?", "AC-29: the working line, closed");
  has(txt("adv-working-text"), "12% a year on ₹30,000 for 6 months is ₹1,800. (₹30,000 + ₹1,800) ÷ 6 = ₹5,300 a month.", "AC-29: flat working");
  PAGE = Object.assign({}, POLICY, {method: "Reducing balance"});
  window.loadAdvReqPanel(); await settle(60); window.advKind("Loan"); type("adv-amount", 30000); type("adv-months", 6);
  has(txt("adv-working-text"), "Interest is charged each month on what you still owe, at 12% a year. That gives ₹5,176 a month, rounded to whole rupees. In all you pay back ₹31,056, which is ₹30,000 plus ₹1,056 interest.", "AC-29: reducing working");

  // a closed card: dashed, "Not available", the reason, and the buttons v8 draws
  const USED = "Not available this month. You asked for an advance on 3 Dec 2026. The company allows 1 a month. You can ask again from 1 Jan 2027.";
  PAGE = Object.assign({}, POLICY, {advance_closed: USED});
  window.loadAdvReqPanel(); await settle(60);
  eq(doc.getElementById("adv-opt-Advance").classList.contains("off"), true, "v8: the closed Advance card is dashed");
  has(txt("adv-opt-Advance-off"), "Not available", "v8: the dashed card says Not available");
  has(txt("adv-opt-Advance-off"), USED, "AC-22: and says why");
  eq(doc.querySelector("#adv-opt-Advance input").disabled, true, "v8: a closed card cannot be picked");
  const LOANROW = {name: "L1", kind: "Loan", reason: "Medical", date: "2026-12-08", asked: 30000, amount: 30000, months: 6, months_asked: 6, emi: 5300,
    rate: 12, method: "Flat", status: "Waiting for approval", decided_by: null, decided_on: "", note: "", owed: 31800, paid_months: 0,
    docs_held_since: null, docs_returned_on: null, deduct_from: null};
  PAGE = Object.assign({}, POLICY, {loan_closed: "Not available: you already have an open loan. The company allows 1 at a time. You still owe ₹21,200.", history: [LOANROW]});
  window.loadAdvReqPanel(); await settle(60);
  const see = Array.from(doc.querySelectorAll("#adv-opt-Loan-off button")).find(b => b.textContent === "See your loan");
  eq(!!see, true, "v8: See your loan is on the closed Loan card");
  see.click();
  has(visibleText(doc.getElementById("adv-detail")), "If approved as asked: ₹5,300 a month for 6 months. You pay back ₹31,800 in all.", "AC-35: See your loan opens the request");
  PAGE = Object.assign({}, POLICY, {no_salary: true, limit: null});
  window.loadAdvReqPanel(); await settle(60);
  has(txt("adv-opt-Advance-off"), "We cannot work out your limit yet.", "e_nosal: the words");
  eq(shown("adv-copy-wrap"), true, "e_nosal: Copy a message for an HR Manager shows");
  has(txt("adv-copy-btn"), "Copy a message for an HR Manager", "e_nosal: the button words");
  Object.defineProperty(window.navigator, "clipboard", {value: {writeText: () => Promise.resolve()}, configurable: true});
  doc.getElementById("adv-copy-btn").click(); await settle(30);
  has(txt("adv-copied"), "Copied. Send it to an HR Manager: \"My advance limit cannot be worked out. Please add my salary details.\"", "e_nosal: the copied message");
  PAGE = Object.assign({}, POLICY, {approvers: false});
  window.loadAdvReqPanel(); await settle(60);
  eq(shown("adv-copy-wrap"), true, "e_noappr: Copy a message for an HR Manager shows");
  eq(shown("adv-form-body"), false, "e_noappr: no form, as drawn");

  // ── prototype v8: the request's own screens (AC-35 to AC-40, AC-143) ──
  const row = (o) => Object.assign({}, LOANROW, o);
  const open = async (r, extra) => { PAGE = Object.assign({}, POLICY, {as_on: "2027-03-10", history: [r]}, extra || {});
    window.loadAdvReqPanel(); await settle(60);
    window.advOpen(r.name);
    return visibleText(doc.getElementById("adv-detail")).replace(/\s+/g, " "); };
  // v8 piece 7: a list row has no reason after the amount; Open on every row (Surbhi, 8 Dec)
  PAGE = Object.assign({}, POLICY, {history: [LOANROW, Object.assign({}, LOANROW, {name: "L2", status: "Declined"})]});
  window.loadAdvReqPanel(); await settle(60);
  const rows = Array.from(doc.querySelectorAll("#adv-history .req-item"));
  has(rows[0].querySelector(".req-title").textContent, "Loan ₹30,000", "v8 piece 7: row title");
  hasNot(rows[0].querySelector(".req-title").textContent, "Medical", "v8 piece 7: no ' - Medical' after the amount");
  eq(rows[0].querySelectorAll("button").length, 1, "round 3: the waiting row has Open");
  eq(rows[1].querySelectorAll("button").length, 1, "round 3: a declined row has Open too, so the approved and deducted screens can be reached");
  const approved = Object.assign({}, LOANROW, {name: "L3", status: "Approved"});
  PAGE = Object.assign({}, POLICY, {history: [approved]});
  window.loadAdvReqPanel(); await settle(60);
  doc.querySelector("#adv-history .req-item button").click();
  has(visibleText(doc.getElementById("adv-detail")), "Your request", "round 3: Open on an approved row reaches its own screen (AC-37)");
  let t = await open(row({}));
  has(txt("adv-detail"), "Your request", "v8 piece 4: the 'Your request' title bar shows");
  eq(shown("adv-head"), false, "v8 piece 4: the page heading is gone on a request's screen");
  has(t, "Loan ₹30,000 Waiting for approval", "AC-35: title and chip");
  has(t, "You asked on", "AC-35: the asked line");
  has(t, "Sent to Management on", "AC-35: step 1");
  has(t, "You will see the answer on this page.", "AC-35: the closing line");
  has(t, "Then HR will pay you.", "8 Dec: the loan waiting screen says HR will pay you");
  hasNot(t, "bank transfer", "8 Dec: no bank transfer promise on the waiting screen");
  eq(shown("adv-main"), false, "the request opens on its own screen");
  doc.querySelector("#adv-detail button").click();
  eq(shown("adv-main"), true, "Back returns to the list");
  t = await open(row({status: "Declined", decided_by: "Anil Mehta", decided_on: "2026-12-09 10:00:00", note: "Please ask for ₹6,000 or less"}));
  has(t, "You asked for ₹30,000", "AC-36: asked"); has(t, "Anil Mehta declined it on", "AC-36: who");
  has(t, "Note from Anil Mehta: \"Please ask for ₹6,000 or less\"", "AC-36: the note");
  has(t, "Nothing will be taken from your salary. You can ask again whenever you want.", "AC-36: nothing taken");
  has(t, "Ask again", "AC-36: Ask again");
  t = await open(row({status: "Approved", decided_by: "Anil Mehta", decided_on: "2026-12-09 10:00:00", amount: 25000, emi: 4417}));
  has(t, "You asked for ₹30,000. Anil Mehta approved ₹25,000.", "AC-37: lower amount");
  has(t, "That makes your EMI ₹4,417 a month for 6 months. You pay back ₹26,502 in all.", "AC-37: EMI and total");
  hasNot(t, "tell an HR Manager before the money is paid", "10 Dec review P3-3: the old way out is gone, the button is the way out");
  has(t, "Next: give HR your security cheques and signed bond. HR pays you after that.", "AC-37: next step");
  hasNot(t, "bank transfer", "8 Dec: no bank transfer promise on an approved loan");
  hasNot(t, "Not accepting this", "no button unless the server says the request can still be marked");
  has(t, "Your plan: ₹4,417 a month for 6 months, starting the month after HR records your payment.", "176: the plan is stated, and no month is promised");
  t = await open(row({status: "Approved", decided_by: "Anil Mehta", decided_on: "2026-12-09 10:00:00", months: 8, emi: 4050}));
  has(t, "You asked for 6 months. Anil Mehta approved 8 months.", "AC-37: other months");
  has(t, "₹4,050 a month for 8 months", "AC-37: new EMI");
  t = await open(row({kind: "Advance", status: "Approved", decided_by: "Anil Mehta", decided_on: "2026-12-09 10:00:00", asked: 5000, amount: 4000, months: 0, months_asked: 0, emi: 0}));
  has(t, "You asked for ₹5,000. Anil Mehta approved ₹4,000.", "AC-143: lower advance");
  hasNot(t, "taken in one go from this month's salary", "176 (replaces ALV-644 for an accepted advance): no month is promised before HR records the payment");
  has(t, "Nothing is taken from your salary until HR records that you were paid.", "176: and the card says nothing is taken yet");
  has(t, "HR will pay you ₹4,000.", "8 Dec: approved advance says HR will pay you"); hasNot(t, "bank transfer", "8 Dec: no bank transfer promise on an approved advance");
  has(t, "On your salary slip it shows as \"Advance Recovery\".", "AC-143: slip name");
  t = await open(row({kind: "Advance", status: "Deducted", decided_by: "Anil Mehta", decided_on: "2026-12-08 10:00:00", asked: 5000, amount: 5000, months: 0, months_asked: 0, emi: 0, deduct_from: "2026-12-01"}));
  has(t, "Advance ₹5,000 Deducted", "AC-143: deducted chip");
  has(t, "₹5,000 is taken in one go from your Dec 2026 salary.", "AC-143: the month");
  t = await open(row({status: "Repaying", decided_by: "Anil Mehta", decided_on: "2026-12-09 10:00:00", paid_months: 2, owed: 21200, deduct_from: "2027-01-01", docs_held_since: "2026-12-10"}));
  has(t, "₹5,300 a month", "AC-38: the big figure");
  has(t, "2 of 6 paid. Still to pay back: ₹21,200. As on", "AC-38: paid and owed");
  has(t, "Jan 2027 ₹5,300 Done", "AC-38: a paid month");
  has(t, "Mar 2027 ₹5,300 Due this month", "AC-38: this month");
  has(t, "Apr 2027 ₹5,300 Coming up", "AC-38: a later month");
  has(t, "A month counts as paid when it is over.", "AC-38: the rule line");
  has(t, "Why ₹5,300?", "AC-38: the working");
  has(t, "In all you pay back ₹31,800. On your salary slip it shows as \"Loan EMI\".", "v8 piece 6: In all you pay back"); has(t, "held by HR since", "AC-38: documents held");
  eq(doc.querySelectorAll("#adv-detail .adv-table tr").length, 7, "AC-38: a header and six months");
  t = await open(row({status: "Fully paid", decided_by: "Anil Mehta", decided_on: "2026-12-09 10:00:00", paid_months: 6, owed: 0, deduct_from: "2027-01-01"}));
  has(t, "6 of 6 paid. You paid back ₹31,800 in all. Nothing more is taken from your salary.", "AC-39: fully paid");
  hasNot(t, "have been returned", "AC-39: no returned line before HR ticks it");
  t = await open(row({status: "Fully paid", paid_months: 6, owed: 0, deduct_from: "2027-01-01", docs_returned_on: "2027-07-02"}));
  has(t, "Your security cheques and signed bond have been returned", "AC-39: returned line after the tick");
  t = await open(row({status: "Repaying", rate: 12, method: "Flat", paid_months: 0, deduct_from: "2027-01-01"}));
  has(t, "12% a year on ₹30,000 for 6 months is ₹1,800", "AC-40: the working is the one stored at approval");

  // 9 Dec: the date math across a year end (December gives January of the next year)
  const RealDate = window.Date;
  window.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(2026, 11, 15); } };
  eq(window.advMonthName(window.advNextMonth()), "January 2027", "9 Dec: next month after December 2026 is January 2027");
  window.Date = RealDate;

  // 10 Dec review P4: the month comes from the server's label, not the phone's clock
  PAGE = Object.assign({}, POLICY, {next_month: "March 2031", this_month: "February 2031"});
  window.loadAdvReqPanel(); await settle(60); window.advKind("Advance");
  hasNot(txt("adv-opt-Advance-text"), "February 2031", "176 (13 Dec): an advance card names no month, whatever the server label says");
  window.advKind("Loan"); type("adv-amount", 30000); type("adv-months", 6);
  hasNot(txt("adv-cost"), "March 2031", "176 (13 Dec): a loan cost line names no month, whatever the server label says");
  PAGE = Object.assign({}, POLICY);

  // 9 Dec: every approval waits for the employee: Accept, or Not accepting this
  const WAIT = {status: "Needs your answer", can_answer: true, answer_by: "2026-12-16", decided_by: "Anil Mehta", decided_on: "2026-12-09 10:00:00"};
  t = await open(row(WAIT));
  has(t, "Loan ₹30,000 Needs your answer", "9 Dec: the chip says it needs the employee's answer");
  has(t, "Next: accept this loan, or choose Not accepting this.", "9 Dec: the next step");
  has(t, "After you accept, HR collects your documents and pays you.", "9 Dec: what follows");
  has(t, "Answer by 16 Dec 2026. If you do not answer by then, this request is closed as not accepted and nothing is paid.", "9 Dec: the last day, and what happens after it");
  const btns2 = Array.from(doc.querySelectorAll("#adv-detail .acts button")).map(b => b.textContent);
  eq(btns2.join("|"), "Not accepting this|Accept", "9 Dec: Not accepting this (outline) then Accept (primary), right-aligned");
  eq(doc.querySelector("#adv-detail .acts").style.justifyContent, "flex-end", "9 Dec: the buttons are right-aligned");
  t = await open(row(Object.assign({}, WAIT, {can_answer: false})));
  hasNot(t, "Accept", "9 Dec: no Accept once the time is over");
  has(t, "The time to answer ended on 16 Dec 2026.", "9 Dec: it says so");
  t = await open(row({status: "Approved", accepted_on: "2026-12-10 09:30:00", decided_by: "Anil Mehta", decided_on: "2026-12-09 10:00:00"}));
  has(t, "You accepted on 10 Dec 2026.", "9 Dec: an accepted request says when");
  hasNot(t, "Not accepting this", "9 Dec: and offers no more choice");
  hasNot(t, "closed: this was paid", "9 Dec: the old paid line is gone");
  t = await open(row({status: "Waiting for approval"}));
  hasNot(t, "Accept", "9 Dec: nothing to accept while waiting for the approver");
  await open(row(Object.assign({}, WAIT, {name: "L8"})));
  Array.from(doc.querySelectorAll("#adv-detail button")).find(b => b.textContent === "Accept").click();
  has(doc.body.textContent, "Accept this loan?", "9 Dec: the accept sheet title");
  has(doc.getElementById("hm-sheet").textContent, "HR will then collect your documents and pay you.", "9 Dec: the accept sheet words");
  sent.length = 0;
  doc.getElementById("adv-ac-go").click(); await settle(60);
  const accall = sent.find(x => x.fn === "accept_my_advance");
  eq(accall && accall.method, "POST", "9 Dec: Accept is a POST");
  eq(JSON.stringify(accall && accall.body), JSON.stringify({name: "L8"}), "9 Dec: it posts the request name and nothing else");
  eq(!!doc.getElementById("hm-sheet"), false, "9 Dec: the sheet closes when it worked");
  await open(row(Object.assign({}, WAIT, {name: "A8", kind: "Advance", months: 0, months_asked: 0, emi: 0})));
  Array.from(doc.querySelectorAll("#adv-detail button")).find(b => b.textContent === "Accept").click();
  has(doc.body.textContent, "Accept this advance?", "9 Dec: the advance sheet title");
  has(doc.getElementById("hm-sheet").textContent, "HR will then pay you.", "9 Dec: the advance sheet words");
  doc.getElementById("adv-ac-back").click();
  eq(!!doc.getElementById("hm-sheet"), false, "9 Dec: Go back closes it and sends nothing more");

  // "Not accepting this" (prototype v8 na_emp, e_na)
  await open(row(Object.assign({}, WAIT, {name: "L9"})));
  Array.from(doc.querySelectorAll("#adv-detail button")).find(b => b.textContent === "Not accepting this").click();
  has(doc.body.textContent, "Not accepting this loan?", "NA: the sheet title");
  has(doc.body.textContent, "Nothing will be paid or taken from your salary.", "NA: the sheet says nothing is paid");
  has(doc.getElementById("hm-sheet").textContent, "Say why, in a few words. For example: the amount is lower than I need.", "NA: the help line");
  sent.length = 0;
  doc.getElementById("adv-na-go").click(); await settle(30);
  has(txt("adv-na-err"), "Write a note. Management and HR will read it.", "NA: an empty note is stopped on the screen");
  eq(sent.filter(x => x.fn === "mark_my_advance_not_accepted").length, 0, "NA: and nothing is sent");
  doc.getElementById("adv-na-note").value = "  The amount is lower than I need.  ";
  doc.getElementById("adv-na-go").click(); await settle(60);
  const nacall = sent.find(x => x.fn === "mark_my_advance_not_accepted");
  eq(nacall && nacall.method, "POST", "NA: it is a POST");
  eq(JSON.stringify(nacall && nacall.body), JSON.stringify({name: "L9", note: "The amount is lower than I need."}), "NA: it posts the request name and the trimmed note and nothing else");
  eq(!!doc.getElementById("hm-sheet"), false, "NA: the sheet closes when it worked");
  t = await open(row({status: "Not accepted", na_by: "Ramesh Kumar", lapsed: false, na_on: "2026-12-09 18:05:00", note: "The amount is lower than I need."}));
  has(t, "Loan ₹30,000 Not accepted", "NA: the title and the chip");
  has(t, "You marked this as not accepted on 9 Dec 2026, 6:05 PM.", "NA: who and when");
  has(t, "Your note: \"The amount is lower than I need.\"", "NA: the note");
  has(t, "Nothing will be paid or taken from your salary. You can ask again.", "NA: nothing is taken");
  has(t, "This does not count as an advance this month or as an open loan.", "NA: it does not count");
  has(t, "Ask again", "NA: Ask again");
  t = await open(row({status: "Not accepted", lapsed: true, na_by: null, answer_by: "2026-12-16", na_on: "2026-12-17 02:00:00", note: ""}));
  has(t, "You did not answer by 16 Dec 2026, so this request was not accepted.", "9 Dec: a lapsed request says why");
  has(t, "Nothing will be paid or taken from your salary. You can ask again.", "9 Dec: and that nothing is taken");
  hasNot(t, "Your note", "9 Dec: no note on a lapse");

  // user text is text (SEC-12)
  PAGE = Object.assign({}, POLICY, {history: [{name: "X", kind: "Advance", reason: "<img src=x onerror=alert(1)>", date: "2026-12-01",
    amount: 1000, status: "Declined", decided_by: "Anil Mehta", note: "<b>no</b>", months: 0, emi: 0, owed: null}]});
  window.loadAdvReqPanel(); await settle(60);
  const hist = doc.getElementById("adv-history");
  eq(hist.querySelectorAll("img, b").length, 0, "SEC-12: a typed reason or note never becomes an element");
  has(hist.textContent, "<b>no</b>", "SEC-12: the note shows as the text it is");

  console.log("### advance 095 DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
