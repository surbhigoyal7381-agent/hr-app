/* Slice 174 (old loans and advances): the employee's card for a loan or advance brought in from earlier records.

   Asserts what the card SAYS (prototype-v2): the chip, 'N of M paid', the balance, only the months still to come with no
   status words except 'Due this month', and the bottom note word for word. Run:
   node alvoraa_portal/tests/portal_advance_opening_174_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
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


const POLICY = {employee: true, loans_offered: true, reasons: ["Medical"], docs_line: "", max_months: 12, interest: 12, method: "Flat",
  cap_pct: 30, approvers: true, limit: 6000, no_salary: false, advance_closed: null, loan_closed: null, history: [],
  next_month: "January 2027", this_month: "December 2026", as_on: "2027-01-10"};
const LOAN = {name: "EA-1", kind: "Loan", reason: "Brought in from earlier records", date: "2026-08-01", asked: 55000, amount: 55000, months: 10,
  months_asked: 0, emi: 5500, rate: 0, method: null, status: "Repaying", decided_by: null, decided_on: "", note: "", na_by: null, na_on: "",
  lapsed: false, accepted_on: "", paid: false, answer_by: null, can_answer: false, owed: 27500, paid_months: 5, last_month: "2027-05-31",
  docs_held_since: null, docs_returned_on: null, deduct_from: "2027-01-01", opening: true, started: "2026-08-01", brought_on: "2026-12-11", paid_before: 5};
const ADVANCE = Object.assign({}, LOAN, {name: "EA-2", kind: "Advance", date: "2026-10-01", asked: 8000, amount: 8000, months: 4, emi: 2000, owed: 6000,
  paid_months: 1, last_month: "2027-03-31", started: "2026-10-01", paid_before: 1});

(async () => {
  await settle(400);
  const open = async (r, extra) => { PAGE = Object.assign({}, POLICY, extra || {}, {history: [r]});
    window.loadAdvReqPanel(); await settle(60); window.advOpen(r.name);
    return visibleText(doc.getElementById("adv-detail")).replace(/\s+/g, " "); };

  // the list row
  PAGE = Object.assign({}, POLICY, {history: [LOAN]});
  window.loadAdvReqPanel(); await settle(60);
  const meta = doc.querySelector("#adv-history .req-item .req-meta").textContent;
  has(meta, "Started before Alvora", "174: the list row says it started before Alvora");
  has(meta, "₹5,500 a month for 5 months", "176: the list row shows the monthly amount and the months LEFT (10 in the plan, 5 paid), as the slip and the deduction do");
  has(meta, "Still to pay back: ₹27,500", "174: the list row shows what is owed");
  PAGE = Object.assign({}, POLICY, {history: [Object.assign({}, LOAN, {paid_before: 9})]});
  window.loadAdvReqPanel(); await settle(60);
  const one = doc.querySelector("#adv-history .req-item .req-meta").textContent;
  has(one, "₹5,500 a month for 1 month", "R3: one month left reads 'for 1 month'");
  hasNot(one, "1 months", "R3: and never 1 months");
  PAGE = Object.assign({}, POLICY, {history: [LOAN]});
  window.loadAdvReqPanel(); await settle(60);

  // the loan card
  let t = await open(LOAN);
  has(t, "Started before Alvora", "174: the chip");
  has(t, "₹5,500 a month", "174: the big monthly amount");
  has(t, "5 of 10 paid.", "174: N of M paid");
  has(t, "Still to pay back: ₹27,500. As on", "174: still to pay back");
  has(t, "The last EMI is in May 2027.", "174: the last EMI month");
  has(t, "This loan started on", "174: the start line");
  has(t, "The 5 EMIs already paid are not listed below.", "174: the paid months are not listed");
  has(t, "Your EMI line on your salary slip is called \"Loan EMI\".", "174: the salary slip name");
  has(t, "Note: each month's EMI above is deducted from that month's salary.", "174: the bottom note, word for word");
  has(t, "If these figures do not match your slip or your own record, tell an HR Manager. You cannot change them yourself.", "174: the note's second sentence");
  const rows = Array.from(doc.querySelectorAll("#adv-detail table.adv-table tr")).slice(1).map(r => Array.from(r.children).map(c => c.textContent.trim()));
  eq(rows.length, 5, "174: only the 5 months still to come are listed");
  eq(rows.map(r => r[1]).join("|"), "₹5,500|₹5,500|₹5,500|₹5,500|₹5,500", "174: each row is the month and the amount");
  eq(rows.map(r => r[2]).join("|"), "Due this month||||", "174: the only words in the status column are 'Due this month' on the current month");
  hasNot(t, "Will be taken from your salary", "174: no 'Will be taken' words on an old loan");
  hasNot(t, "Taken from your salary", "174: no 'Taken from your salary' words on an old loan");
  for (const secret of ["signed", "scan", "importer", "batch", "Brought in from earlier records"])
    hasNot(t.toLowerCase(), secret.toLowerCase(), "174 PRIV-3: the card never shows '" + secret + "'");

  // the advance card
  t = await open(ADVANCE);
  has(t, "Started before Alvora", "174: advance chip");
  has(t, "1 of 4 paid.", "174: advance N of M paid");
  has(t, "Still to pay back: ₹6,000", "174: advance owed");
  has(t, "Note: each month's amount above is deducted from that month's salary.", "174: the advance's bottom note, word for word");
  has(t, "On your salary slip it shows as \"Advance Recovery\".", "174: advance slip name");
  eq(Array.from(doc.querySelectorAll("#adv-detail table.adv-table th")).map(c => c.textContent).join("|"), "Salary month|Taken|What happens", "174: advance table headings");

  // D6: an old loan with no month due leaves the empty "What happens" column out
  t = await open(LOAN, {as_on: "2027-09-10"});
  eq(Array.from(doc.querySelectorAll("#adv-detail table.adv-table th")).map(c => c.textContent).join("|"), "Salary month|EMI", "174 D6: no month due, so no 'What happens' column");
  eq(doc.querySelectorAll("#adv-detail table.adv-table tr")[1].children.length, 2, "174 D6: and no empty cell in the rows");

  // a fully paid old loan
  t = await open(Object.assign({}, LOAN, {status: "Fully paid", owed: 0, paid_months: 10}), {as_on: "2027-06-10"});
  has(t, "10 of 10 paid.", "174: a closed old loan");
  has(t, "Nothing more is taken from your salary.", "174: closed: nothing more is taken");
  hasNot(t, "You paid back", "174: closed old loan does not claim a total it never worked out");

  // a normal (new) loan is untouched by the change
  t = await open(Object.assign({}, LOAN, {opening: undefined, started: undefined, brought_on: undefined, paid_before: undefined, status: "Repaying",
    paid_months: 1, owed: 21200, months: 6, emi: 5300, deduct_from: "2027-01-01", date: "2026-12-08"}));
  hasNot(t, "Started before Alvora", "174 regression: a new loan has no old-loan chip");
  has(t, "Coming up", "174 regression (175: new words): a new loan keeps a status word on each coming month");

  console.log("### advance 174 opening card DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
