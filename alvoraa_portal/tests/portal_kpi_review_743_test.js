/* ALV-743: a manager who opens a KPI update to approve it is not shown the
   owner's entry form. Driven in jsdom against the real page and the real
   portal.js; the server is a stub.

   What happened: Home and the Approvals page both opened the owner's "Log KPI
   Progress" form for a waiting KPI update. A manager filled in the value,
   pressed Save Progress and was told "You can only update your own KPIs."
   Approve and Reject were further down the same screen.

   Pins:
     - opened from Home's Pending card, the entry boxes and Save are hidden
     - the screen says whose KPI it is and which one
     - Approve is there, and pressing it sends approve_kpi_update, never
       log_kpi_progress
     - the owner's own form is unchanged, also straight after a review
     - the same holds when it is opened from the Approvals page

   Run: node alvoraa_portal/tests/portal_kpi_review_743_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want) ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));
const yes = (cond, m) => (cond ? ok(m) : bad(m));

const method = s => String(s).split(".").pop();
const BASE_ROUTES = {get_checkin_status: {ok: {no_employee: 1}}, get_portal_context: {ok: {}},
  get_employee_dashboard: {ok: {no_employee: true}}};
let ROUTES = Object.assign({}, BASE_ROUTES);
const CALLS = [];

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const name = method(url);
      CALLS.push({name, args: opts && opts.body ? JSON.parse(opts.body) : {}});
      const h = ROUTES[name] === undefined ? {ok: {}} : ROUTES[name];
      return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve({message: h.ok})});
    };
    const call = (o) => {
      const name = method(o.method);
      CALLS.push({name, args: o.args || {}});
      const h = ROUTES[name] === undefined ? {ok: {}} : ROUTES[name];
      setTimeout(() => { o.callback && o.callback({message: h.ok}); o.always && o.always({}); }, 0);
      return {status: 200};
    };
    w.frappe = {call, csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint: () => {}};
  },
});
const {window} = dom, doc = window.document;
/* jsdom has no scrollIntoView. The page scrolls to the waiting reading, so
   without this the history load would throw and draw "Could not load history". */
const scrolled = [];
window.Element.prototype.scrollIntoView = function () { scrolled.push(this.id); };
const settle = ms => new Promise(r => setTimeout(r, ms));
const $ = id => doc.getElementById(id);
const click = el => el.dispatchEvent(new window.MouseEvent("click", {bubbles: true}));
const callsTo = n => CALLS.filter(c => c.name === n);
const hidden = id => $(id).style.display === "none";

const HOSTILE = "<img src=x onerror=alert(1)>";
const part = (key, rows) => ({key, count: rows.length, rows});
const kpiRow = {name: "R1", kind: "kpi", document: "KPI-K1", employee_name: "Dinesh Pal " + HOSTILE,
  subject: "Sell 40 units", action: "goal_update", waiting_since: "2026-12-03 09:00:00"};
const waiting = [{name: "R1", log_date: "2026-12-03", logged_on: "2026-12-03 09:00:00", value: 4, note: "four sold",
  logged_by: "d@example.com", logged_by_name: "Dinesh Pal", evidence_file: "", evidence_missing: 1,
  approval_status: "Pending", can_action: true}];

(async () => {
  await settle(400);
  for (const fn of ["loadHome", "pfOpenLog", "pfOpenReview"]) {
    if (typeof window[fn] !== "function") { bad(fn + " is not on the page"); process.exit(1); }
  }
  for (const id of ["pf-log-entry", "pf-log-submit-btn", "pf-log-title", "pf-log-cancel-btn", "pf-log-value"]) {
    if (!$(id)) { bad("#" + id + " is not on the page"); process.exit(1); }
  }
  yes($("pf-log-entry").contains($("pf-log-value")) && $("pf-log-entry").contains($("pf-log-date")) &&
      $("pf-log-entry").contains($("pf-log-note")) && $("pf-log-entry").contains($("pf-log-file")),
      "the value, date, comment and evidence boxes are all inside the owner's block");
  yes(!$("pf-log-entry").contains($("pf-log-history")), "the update history is outside it");

  // ── a manager taps a waiting KPI update on Home ────────────────────────
  ROUTES = Object.assign({}, BASE_ROUTES, {
    get_inbox: {ok: {total: 1, approvals_total: 0, has_employee: true, parts: [part("leave_approvals", []),
      part("goal_updates", [kpiRow]), part("attendance_fixes", []), part("shift_requests", []),
      part("policies", []), part("my_requests", [])]}},
    notices_feed: {ok: {unread: 0, any: false, items: []}},
    get_kpi_update_log: {ok: waiting},
  });
  CALLS.length = 0;
  window.loadHome();
  await settle(150);
  const row = $("home-pending-body").querySelector(".hm-row");
  if (!row) { bad("Home drew no pending row"); process.exit(1); }
  click(row);
  await settle(150);

  yes($("pf-log-modal").classList.contains("open"), "the screen opens");
  yes(hidden("pf-log-entry"), "the owner's entry boxes are hidden from the approver");
  yes(hidden("pf-log-submit-btn"), "Save Progress is hidden from the approver");
  eq($("pf-log-title").textContent, "Review KPI update", "the title says what the approver is doing");
  eq($("pf-log-cancel-btn").textContent, "Close", "the other button says Close");
  yes($("pf-log-context").textContent.indexOf("Sell 40 units") !== -1, "it says which KPI");
  yes($("pf-log-context").textContent.indexOf("Dinesh Pal") !== -1, "and whose");
  yes(!$("pf-log-context").querySelector("img"), "a name is drawn as text, never as an element");
  eq(callsTo("get_kpi_update_log").map(c => c.args.kpi), ["KPI-K1"], "the history is asked for, for that KPI");
  eq(scrolled, ["upd-row-R1"], "the screen moves to the reading that is waiting");
  const approve = $("pf-log-history").querySelector(".upd-btn-approve");
  yes(!!approve && !!$("pf-log-history").querySelector(".upd-btn-reject"), "Approve and Reject are on the waiting reading");
  if (approve) {
    CALLS.length = 0;
    click(approve);
    await settle(100);
    eq(callsTo("approve_kpi_update").map(c => [c.args.kpi, c.args.row_name, c.args.action]),
       [["KPI-K1", "R1", "Approved"]], "Approve sends the approval for that reading");
  }
  eq(callsTo("log_kpi_progress").length, 0, "and nothing is ever sent as the owner's reading");

  // ── the owner's own form, straight after ───────────────────────────────
  window.pfOpenLog("KPI-MINE");
  await settle(50);
  yes(!hidden("pf-log-entry"), "the owner still gets the entry boxes");
  yes(!hidden("pf-log-submit-btn"), "and Save Progress");
  eq($("pf-log-title").textContent, "Log KPI Progress", "under the owner's title");
  eq($("pf-log-cancel-btn").textContent, "Cancel", "with Cancel");

  // ── the same reading, opened from the Approvals page ───────────────────
  /* A KPI row with no before/after figures (a cycle not scored by KRA) has
     one button there: Open. */
  window.pfCloseModal("pf-log-modal");
  ROUTES.get_inbox = {ok: {total: 1, approvals_total: 1, has_employee: true, may_review: false, corrections_hr_scope: false,
    parts: [{key: "goal_updates", count: 1, rows: [kpiRow], shown: 1, cap: 50, capped: false, route: "", label: ""}]}};
  window.switchPanel("approvals", null);
  await settle(400);
  const it = doc.querySelector('.ap-it[data-k="goal"]');
  const open = it && it.querySelector('[data-ap="open"]');
  if (!open) { bad("the Approvals page drew no Open button for the KPI update"); process.exit(1); }
  eq([...it.querySelectorAll(".ap-ax button")].map(b => b.textContent), ["Open"], "on the Approvals page the row's one button is Open");
  CALLS.length = 0;
  click(open);
  await settle(150);
  yes($("pf-log-modal").classList.contains("open"), "Open brings up the screen");
  yes(hidden("pf-log-entry") && hidden("pf-log-submit-btn"), "with no entry boxes and no Save Progress");
  eq($("pf-log-title").textContent, "Review KPI update", "under the review title");
  yes($("pf-log-context").textContent.indexOf("Sell 40 units") !== -1 && $("pf-log-context").textContent.indexOf("Dinesh Pal") !== -1,
      "saying which KPI and whose");
  yes(!!$("pf-log-history").querySelector(".upd-btn-approve"), "and Approve on the waiting reading");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
