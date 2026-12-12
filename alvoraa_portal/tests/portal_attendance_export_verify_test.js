/* Attendance export (folder 100-attendance-report-export-and-filters), step 4: what the Download button SENDS.

   The engineer's file checks the body only for the default filters. A key typed wrongly for one filter
   (`dept`, `chip`, a missing `group`) would pass every check there and hand HR a file for the wrong days,
   so this one sets every filter the page can set, reads the body of the `team_days` call the screen made
   for that state, presses the button, and requires the export's body to carry the same filters, with no
   page, no start and no depth (a file is the whole set, not the 50 on screen). */

const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok  = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const check = (c, m) => (c ? ok(m) : bad(m));

const HEADER = "Record ID,Employee number,Name,Company,Branch,Department,Date,Status,Shift,First in,Last out,Hours,Punches,Counted,Late in,Left early,Needs a look";  // ALV-649 added "Counted"
const calls = [];
const TEAM = { nobody: false, total: 1243, start: 0, page_length: 50, counts: {}, everybody: true,
  people: [{ name: "E1", employee_name: "Ravi Kumar", branch: "Store One", department: "Sales" },
           { name: "E2", employee_name: "Meena Rao", branch: "Store Two", department: "Stockroom" }],
  rows: [{ employee: "E1", employee_name: "Ravi Kumar", date: "2026-11-12", status: "Present", flag: "ok", punches: 2 }],
  can_export: true, export_blocked: false, branches_limited_to: null };
const csv = "﻿" + HEADER + "\r\n" + "E1,,Ravi,Co,Store,Sales,2026-11-16,Present,,09:07,18:02,8.9,2,2,No,No,\r\n";
const answer = message => ({ ok: true, status: 200, json: () => Promise.resolve({ message }) });

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "http://dtc.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const m = /(attendance_correction|attendance_export|held_team|punch_fix|hr_api|inbox_api)\.(\w+)/.exec(String(url)) || [];
      const body = opts && opts.body ? JSON.parse(opts.body) : null;
      calls.push({ fn: m[2] || "", body, method: opts && opts.method });
      if (m[2] === "export_team_days_csv") return Promise.resolve(answer({ csv, rows: 1, filename: "attendance_x.csv" }));
      let message = [];
      if (m[2] === "team_days") message = TEAM;
      else if (m[2] === "held_days") message = { nobody: false, hold_on: false, day: "2026-11-13", days: [], total: 0, start: 0, page_length: 50, rows: [] };
      else if (m[2] === "get_inbox") message = { total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] };
      return Promise.resolve(answer(message));
    };
    w.frappe = { call: () => Promise.resolve({ message: [] }), csrf_token: "x", boot: { user: { full_name: "HR" } },
                 session: { user: "hr@example.com" }, ui: {}, _messages: {} };
  },
});
const { window } = dom;
const doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const lastOf = fn => calls.filter(c => c.fn === fn).slice(-1)[0];
const button = () => doc.querySelector("#tr-dl-slot button");

(async function run() {
  await settle(80);
  for (const id of ["tr-bar", "tr-chips", "tr-body", "tr-pager", "ac-review-wrap", "ac-review"]) {
    if (!doc.getElementById(id)) { const d = doc.createElement("div"); d.id = id; doc.body.appendChild(d); }
  }
  doc.getElementById("panel-att-record").classList.add("active");
  doc.getElementById("ac-team").style.display = "";
  window.acState.reasons = [];
  window.mpfSaveDoc = () => {};
  window.Blob = class { constructor(parts) { this.parts = parts; } };

  const base = { from: "2026-11-16", to: "2026-11-30", employee: "", only: "", depth: "direct", department: "",
                 branch: "", group: "person", start: 0 };
  const scenes = [
    ["nothing chosen", {}],
    ["one person", { employee: "E1" }],
    ["one department", { department: "Sales" }],
    ["one branch", { branch: "Store One" }],
    ["Group by date", { group: "date" }],
    ["another period", { from: "2026-09-01", to: "2026-11-30" }],
    ["chip No clock-out", { only: "no_clock_out" }],
    ["chip Absent: check-out not counted", { only: "absent_not_counted" }],
    ["chip Absent: too few hours", { only: "absent_short" }],
    ["chip Absent", { only: "absent" }],
    ["chip Short hours", { only: "short" }],
    ["page 3 of the pager", { start: 100 }],
    ["depth all", { depth: "all" }],
    ["everything at once", { employee: "E1", department: "Sales", branch: "Store One", only: "short", group: "date",
                              from: "2026-10-01", to: "2026-10-31", start: 50 }],
  ];
  for (const [name, state] of scenes) {
    Object.assign(window.trState, base, state);
    await window.trLoad(); await settle(30);
    const screenBody = lastOf("team_days").body;
    const b = button();
    if (!b) { bad(name + ": no button to press"); continue; }
    const before = calls.filter(c => c.fn === "export_team_days_csv").length;
    b.click(); await settle(40);
    const sentCalls = calls.filter(c => c.fn === "export_team_days_csv");
    if (sentCalls.length !== before + 1) { bad(name + ": the press sent " + (sentCalls.length - before) + " requests"); continue; }
    const body = sentCalls[sentCalls.length - 1].body;
    const same = ["from_date", "to_date", "employee", "only", "department", "branch"]
      .every(k => body[k] === screenBody[k]);
    check(same && body.group === (state.group || "person"),
      name + ": the file asks for the same days as the screen (" + JSON.stringify(body) + ")");
    check(!("start" in body) && !("page_length" in body) && !("limit" in body) && !("depth" in body),
      name + ": no page, start, limit or depth in the file's request");
    check(sentCalls[sentCalls.length - 1].method === "POST", name + ": POST");
  }

  // The two other views of the same page are not this list: no button, and nothing can be sent.
  for (const only of ["held", "bulk"]) {
    Object.assign(window.trState, base, { only });
    await window.trLoad(); await settle(30);
    const before = calls.filter(c => c.fn === "export_team_days_csv").length;
    check(!button(), "the " + only + " view has no Download button");
    if (typeof window.trDlGo === "function") { window.trDlGo(); await settle(30); }
    // trDlGo is reachable from the console; whatever it sends must never be a chip the server refuses.
    const after = calls.filter(c => c.fn === "export_team_days_csv");
    const leaked = after.slice(before).map(c => c.body.only).filter(o => o === "held" || o === "bulk");
    check(leaked.length === 0, only + ": the console cannot make the page ask for a chip the server refuses");
  }

  // ── ALV-649: this suite's own fixture must be a file the page would ACCEPT ──────────
  // It was not. The header gained "Counted" and this fixture kept the old sixteen names,
  // so every Download scene above ran against a file `trDlOk` refuses - and the suite
  // still reported every test passing, because it only ever asserts on the request that
  // went out, never that the answer was taken. A fixture writing a shape the app rejects
  // is a test that cannot fail. This check holds the fixture to the page's own copy.
  check(window.TR_DL_HEADER === HEADER,
    "649: the fixture header is the page's own TR_DL_HEADER, so it cannot go stale quietly");
  check(csv.indexOf(HEADER) === 1, "649: the fixture file really starts with that header, after the BOM");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
