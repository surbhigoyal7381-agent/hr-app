/* ALV-659: the employee's card for a loan whose monthly amount HR changed. It must say 2 of 10 paid, the new EMI, the new
   last month, list only the months from the change on, show the odd last month, and not explain the OLD working. Run:
   node alvoraa_portal/tests/portal_advance_change_659_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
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


const POLICY = {employee: true, loans_offered: true, reasons: ["Medical"], docs_line: "", max_months: 12, interest: 12, method: "Reducing balance",
  cap_pct: 30, approvers: true, limit: 6000, no_salary: false, advance_closed: null, loan_closed: null, history: [],
  next_month: "January 2027", this_month: "December 2026", as_on: "2026-12-10"};
/* Ravi: 30,000, 6 months, 2 paid, spread over 8 months at 2,588 from January. 7 months of 2,958 then 2,956 is the odd one. */
const LOAN = {name: "EA-1", kind: "Loan", reason: "Medical", date: "2026-09-01", asked: 30000, amount: 30000, months: 10,
  months_asked: 6, emi: 2588, rate: 12, method: "Reducing balance", status: "Repaying", decided_by: "Anil", decided_on: "2026-09-02", note: "", na_by: null, na_on: "",
  lapsed: false, accepted_on: "2026-09-03", paid: true, payout_state: "paid", paid_on: "2026-09-05", paid_by: "Cash", answer_by: null, can_answer: false,
  owed: 20704, paid_months: 2, last_month: "2027-08-31", docs_held_since: null, docs_returned_on: null, deduct_from: "2027-01-01",
  changed: true, changed_on: "2026-12-09", paid_before: 2, final_emi: 0};

(async () => {
  await settle(400);
  const open = async (r, extra) => { PAGE = Object.assign({}, POLICY, extra || {}, {history: [r]});
    window.loadAdvReqPanel(); await settle(60); window.advOpen(r.name);
    return visibleText(doc.getElementById("adv-detail")).replace(/\s+/g, " "); };

  PAGE = Object.assign({}, POLICY, {history: [LOAN]});
  window.loadAdvReqPanel(); await settle(60);
  const meta = doc.querySelector("#adv-history .req-item .req-meta").textContent;
  has(meta, "₹2,588 a month for 10 months", "659: the list row shows the new monthly amount and the months across both schedules");
  has(meta, "Still to pay back: ₹20,704", "659: the list row shows what is owed");

  let t = await open(LOAN);
  has(t, "₹2,588 a month", "659: the big monthly amount is the new one");
  has(t, "2 of 10 paid.", "659: 2 of 10 paid");
  has(t, "Still to pay back: ₹20,704. As on", "659: still to pay back");
  has(t, "The last EMI is in August 2027.", "659: the new last EMI month");
  has(t, "HR changed your monthly amount on", "659: the card says HR changed it");
  has(t, "The 2 EMIs already paid are not listed below.", "659: the paid months are not listed");
  let rows = Array.from(doc.querySelectorAll("#adv-detail table.adv-table tr")).slice(1).map(r => Array.from(r.children).map(c => c.textContent.trim()));
  eq(rows.length, 8, "659: only the 8 months of the new schedule are listed");
  eq(rows.map(r => r[1]).join("|"), Array(8).fill("₹2,588").join("|"), "659: each row is the new amount");
  hasNot(t, "Why ₹2,588?", "659: no 'Why' note that explains the OLD working");
  hasNot(t, "12% a year", "659: the old interest working is not shown for the new amount");
  has(t, "Note: each month's EMI above is deducted from that month's salary.", "659: the bottom note stays");

  // an odd last month
  t = await open(Object.assign({}, LOAN, {months: 9, paid_months: 2, emi: 2958, final_emi: 2956, owed: 20704, last_month: "2027-07-31"}));
  rows = Array.from(doc.querySelectorAll("#adv-detail table.adv-table tr")).slice(1).map(r => Array.from(r.children).map(c => c.textContent.trim()));
  eq(rows.length, 7, "659: an odd split lists 7 months");
  eq(rows[6][1], "₹2,956", "659: the last month shows its own amount");
  eq(rows[0][1], "₹2,958", "659: the first month shows the EMI");

  // a loan that was never changed is untouched
  t = await open(Object.assign({}, LOAN, {changed: undefined, changed_on: undefined, paid_before: undefined, final_emi: undefined,
    months: 6, emi: 5176, paid_months: 1, owed: 25880}));
  hasNot(t, "HR changed your monthly amount", "659 regression: a loan never changed has no change line");
  has(t, "Why ₹5,176?", "659 regression: a loan never changed keeps its 'Why' note");

  // an advance spread over months by HR
  t = await open(Object.assign({}, LOAN, {kind: "Advance", months: 3, emi: 1667, final_emi: 1666, paid_months: 0, paid_before: 0, owed: 5000, last_month: "2027-03-31"}));
  has(t, "0 of 3 paid.", "659: a spread advance reads like a loan card, months paid of months");
  hasNot(t, "taken in one go", "659: a spread advance no longer says 'in one go'");
  has(t, "HR changed your monthly amount on", "659: nothing was paid before, the change line still shows");
  hasNot(t, "EMIs already paid are not listed", "659: no '0 EMIs already paid' line when nothing was paid");

  console.log("### advance 659 changed-amount card DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
