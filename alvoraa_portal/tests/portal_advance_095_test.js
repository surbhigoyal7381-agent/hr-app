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
  advance_closed: null, loan_closed: null, history: []};

(async () => {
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
  has(txt("adv-limit"), "Your limit this month: ₹6,000 (30% of your monthly pay). Type an amount.", "AC-18: the limit line");
  eq(shown("adv-reason"), true, "a list of reasons shows as a choice");
  eq(shown("adv-purpose"), false, "and the free text box is hidden");
  type("adv-amount", 5000);
  has(txt("adv-cost"), "You ask for ₹5,000. It is taken from your", "AC-18: cost line");
  has(txt("adv-cost"), "in one go. No interest.", "AC-18: no interest");
  type("adv-amount", 8000);
  has(txt("adv-amount-err"), "₹8,000 is over your limit of ₹6,000. Ask for ₹6,000 or less.", "AC-20: live refusal");
  has(txt("adv-privacy"), "Only Management and HR Managers can read this. Your manager and the store HR cannot.", "AC-25: the privacy line");

  // loan (AC-28, AC-34)
  window.advKind("Loan"); type("adv-amount", 30000); type("adv-months", 6);
  has(txt("adv-cost"), "If approved as asked: ₹5,300 a month for 6 months.", "AC-28: flat cost line");
  has(txt("adv-cost"), "You pay back ₹31,800 in all: ₹30,000 plus ₹1,800 interest (12% a year).", "AC-28: total and interest");
  has(txt("adv-docs"), "Before the money is paid, you give HR: Security cheques and signed bond.", "AC-32: documents line");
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

  // user text is text (SEC-12)
  PAGE = Object.assign({}, POLICY, {history: [{name: "X", kind: "Advance", reason: "<img src=x onerror=alert(1)>", date: "2026-12-01",
    amount: 1000, status: "Declined", decided_by: "Anil Mehta", note: "<b>no</b>", months: 0, emi: 0, owed: null}]});
  window.loadAdvReqPanel(); await settle(60);
  const hist = doc.getElementById("adv-history");
  eq(hist.querySelectorAll("img, b").length, 0, "SEC-12: a typed reason or note never becomes an element");
  has(hist.textContent, "<img src=x onerror=alert(1)>", "SEC-12: it shows as the text it is");

  console.log("### advance 095 DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
