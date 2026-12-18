/* ALV-490 release 2, the parts that are not the manager's list (that is portal_held_team_086_test.js):
   the 12/24-hour switch and the whole-portal time helper (AC-27 to AC-33), the manager's month panel (AC-49),
   and the five reported issues, ALV-507 to ALV-511. Every check reads what the page DRAWS or SENDS. */

const { JSDOM } = require("jsdom");
const fs = require("fs");
const path = require("path");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const check = (c, m) => (c ? ok(m) : bad(m));

const calls = [];
const SHIFT = { start: "09:00", end: "18:00", expected: 9 };
const sc = (t, name) => ({ name, time: t, m: +t.slice(0, 2) * 60 + +t.slice(3), log_type: "", source: "Machine", added: false, aside: false, counted: true });
let FEATURES = {};
let SHEETS = {};          // date -> day_sheet answer
let LATE = {};            // date -> milliseconds the answer is held back
let REVIEW = [];          // to_review answer

function reply(url, body) {
  const m = /punch_fix\.(\w+)|attendance_correction\.(\w+)|hr_api\.(\w+)|inbox_api\.(\w+)/.exec(url) || [];
  const fn = m[1] || m[2] || m[3] || m[4] || "";
  const b = body ? JSON.parse(body) : {};
  calls.push({ fn, body: b });
  if (fn === "day_sheet") return SHEETS[b.date] || {};
  if (fn === "get_available_features") return FEATURES;
  if (fn === "to_review") return REVIEW;
  if (fn === "get_inbox") return { total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] };
  if (fn === "before_payroll") return { rows: [{ name: "R7", employee_name: "Sunita Devi", date: "2026-11-23", what: "x", filer: "Anil", filed_by: "manager", instead: { time: "18:00" } }] };
  if (fn === "decide") return { day_status: "Present" };
  return {};
}

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://dtc.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const b = opts && opts.body ? JSON.parse(opts.body) : {};
      const wait = /day_sheet/.test(String(url)) ? (LATE[b.date] || 0) : 0;
      const answer = { ok: true, status: 200, json: () => Promise.resolve({ message: reply(String(url), opts && opts.body) }), text: () => Promise.resolve("") };
      return wait ? new Promise(r => setTimeout(() => r(answer), wait)) : Promise.resolve(answer);
    };
    w.frappe = { call: o => { if (/get_available_features/.test(String(o.method))) setTimeout(() => o.callback({ message: reply(String(o.method), "{}") }), 0); return {}; }, csrf_token: "x", boot: { user: { full_name: "Emp" } },
                 session: { user: "emp@example.com" }, ui: {}, _messages: {} };
  },
});
const { window } = dom;
const doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const sent = fn => calls.filter(c => c.fn === fn);
const host = id => { let h = doc.getElementById(id); if (!h) { h = doc.createElement("div"); h.id = id; doc.body.appendChild(h); } return h; };
const flat = el => el.textContent.replace(/\s+/g, " ").trim();

(async function run() {
  await settle(80);

  // ── AC-27: unset means 12-hour ──────────────────────────────────────────────────────────
  window._features = {};
  check(window.ptFmt(13 * 60 + 5) === "1:05 PM" && window.ptFmt(0) === "12:00 AM" && window.ptFmt(12 * 60) === "12:00 PM",
        "AC-27: with no setting a time reads 1:05 PM, 12:00 AM, 12:00 PM");
  window._features = { time_24h: false };
  check(window.ptFmt(13 * 60 + 5) === "1:05 PM", "AC-27: the flag false is 12-hour");
  window._features = { time_24h: true };
  check(window.ptFmt(13 * 60 + 5) === "13:05" && window.ptFmt(9 * 60 + 3) === "09:03", "AC-27/28: the flag true is 24-hour, 13:05 and 09:03");
  window._features = undefined;
  check(window.ptFmt(13 * 60 + 5) === "1:05 PM", "AC-27: a features reply that never came leaves 12-hour, and nothing throws");

  // ── AC-32: one helper; every site goes through it ───────────────────────────────────────
  const dir = path.join(__dirname, "..", "alvoraa_portal", "public", "js", "ess");
  const hits = fs.readdirSync(dir).filter(f => /\.js$/.test(f)).filter(f => /toLocaleTimeString/.test(fs.readFileSync(path.join(dir, f), "utf8")));
  check(hits.length === 0, "AC-32: no file in public/js/ess formats a clock time with toLocaleTimeString (found in: " + (hits.join(", ") || "none") + ")");
  const at = new Date(2026, 10, 30, 13, 5, 9);
  window._features = { time_24h: false };
  check(window.ptClock(at) === "1:05 PM" && window.ptClock(at, true) === "1:05:09 PM" && window.ptStamp("2026-09-24 09:24:31") === "9:24 AM" && window.ptStamp("14:00") === "2:00 PM",
        "AC-32: ptClock and ptStamp read 12-hour (a Date, the Home clock with seconds, a server stamp, a plain HH:MM)");
  window._features = { time_24h: true };
  check(window.ptClock(at) === "13:05" && window.ptClock(at, true) === "13:05:09" && window.ptStamp("2026-09-24 09:24:31") === "09:24" && window.ptStamp("14:00") === "14:00",
        "AC-32: the same four in 24-hour");
  window._features = { time_24h: false };
  check(window.ptStamp("none") === "none" && window.ptClock("not a date") === "", "a value that is not a time is left alone, never NaN");
  /* the call sites that were moved, each driven for real */
  host("ci-dot"); host("ci-status-txt"); host("ci-last-time"); host("ci-btn");
  window.updateCheckinUI(true, { time: "2026-11-30T13:05:00" });
  check(doc.getElementById("ci-last-time").textContent === "Since 1:05 PM", "site: Home check-in line, 12-hour");
  window.updateCheckinUI(false, { time: "2026-11-30T18:30:00" });
  check(doc.getElementById("ci-last-time").textContent === "At 6:30 PM", "site: Home 'checked out at', 12-hour");
  check(/9:24 AM|9:24/.test(window.drWhen("2026-11-30 09:24:11")) && /9:24 AM/.test(window.drWhen("2026-11-30 09:24:11")), "site: the data-review 'when'");
  check(/, 1:05 PM$/.test(window.pfFmtDate("2026-11-30T13:05:00")), "site: the notification date-time");

  window._features = { time_24h: false };
  const stripCap = (window.pfStrip({ start: "09:00", end: "18:00" }, [], null).match(/pfx-strip-cap[^>]*>(.*)$/) || [])[1] || "";
  check(/9:00 AM/.test(stripCap) && /6:00 PM/.test(stripCap) && !/09:00|18:00/.test(stripCap), "site: the shift line under the strip reads 9:00 AM and 6:00 PM");
  window._features = { time_24h: true };
  check(/09:00/.test((window.pfStrip({ start: "09:00", end: "18:00" }, [], null).match(/pfx-strip-cap[^>]*>(.*)$/) || [])[1] || ""), "site: and 09:00 in 24-hour");

  // ── AC-31: the features reply lands after the page drew ─────────────────────────────────
  window._features = { time_24h: false };
  window.updateCheckinUI(true, { time: "2026-11-30T13:05:00" });
  check(doc.getElementById("ci-last-time").textContent === "Since 1:05 PM", "before the reply: Home drew 12-hour");
  FEATURES = { time_24h: true };
  window.loadAvailableFeatures();
  await settle(60);
  check(window._features.time_24h === true && doc.getElementById("ci-last-time").textContent === "Since 13:05",
        "AC-31: when the reply says 24-hour the Home line redraws, no reload");
  FEATURES = {}; window._features = {};

  // ── the Org Settings switch sends the right key and value (AC-28) ───────────────────────
  check(/id="org-time-24h"/.test(html), "the Organisation Settings page has the 24-hour switch");
  const box = doc.createElement("input"); box.type = "checkbox"; box.checked = true;
  window.orgSaveTime24(box); await settle(40);
  const sv = sent("set_org_setting").filter(c => c.body.key === "alvoraa_time_24h");
  check(sv.length === 1 && sv[0].body.value === "1" && window._features.time_24h === true, "ticking it sends alvoraa_time_24h = 1 and the page follows at once");
  box.checked = false; window.orgSaveTime24(box); await settle(40);
  check(sent("set_org_setting").filter(c => c.body.key === "alvoraa_time_24h").pop().body.value === "0" && window._features.time_24h === false, "unticking sends 0");
  window._features = {};

  // ── AC-30: the employee panel in the 12-hour default ────────────────────────────────────
  host("pfx-2026-11-24");
  SHEETS["2026-11-24"] = { date: "2026-11-24", status: "Held", held: true, hours: 0, shift: SHIFT, short_day: false, blocked: null,
                           punches: [sc("10:02", "a"), sc("13:05", "b"), sc("20:31", "c")] };
  await window.acPfLoad("2026-11-24");
  window.acPfStep("fix"); window.acPfPick("h", "2"); window.acPfPick("m", "0"); window.acPfPick("ap", "PM");
  const w = doc.getElementById("pfx-says").textContent.replace(/\s+/g, " ");
  check(/You came back after a break at 2:00 PM\. It will be your IN\./.test(w) && /8:31 PM becomes your OUT\./.test(w) && /Your day: 10:02 AM to 1:05 PM, 2:00 PM to 8:31 PM/.test(w),
        "AC-30: the day panel's words in 12-hour: 2:00 PM, 8:31 PM, the pairs");
  check(/10:02 AM/.test(doc.getElementById("pfx-scans").textContent) && /2:00 PM/.test(doc.getElementById("pfx-scans").textContent), "AC-30: the scan list in 12-hour");

  // ── ALV-511: an answer that arrives late must not paint another day's panel ───────────────
  host("pfx-2026-11-25"); host("pfx-2026-11-26");
  window.acPf = window.acPfNew(null);
  SHEETS["2026-11-25"] = { date: "2026-11-25", status: "Held", held: true, hours: 0, shift: SHIFT, short_day: false, blocked: null,
                           punches: [sc("09:00", "a")],
                           request: { name: "R25", state: "waiting", sent_at: "11:02", time: "18:00", log_type: "OUT", note: "Forgot", was_filed: false } };
  SHEETS["2026-11-26"] = { date: "2026-11-26", status: "Present", held: false, hours: 9, shift: SHIFT, short_day: false, blocked: null,
                           punches: [sc("09:00", "a"), sc("18:00", "b")] };
  LATE["2026-11-25"] = 120;     // the request's day answers slowly; the next day answers at once
  const slow = window.acPfLoad("2026-11-25");
  const quick = window.acPfLoad("2026-11-26");
  await Promise.all([slow, quick]); await settle(200);
  check(/Nothing to do on this day/.test(flat(doc.getElementById("pfx-2026-11-26"))) && !/Waiting for HR/.test(flat(doc.getElementById("pfx-2026-11-26"))),
        "ALV-511: the day opened last shows its own sheet, not the slow day's request");
  LATE = {};
  window.acPf = window.acPfNew(null);
  await window.acPfLoad("2026-11-25");
  check(/Waiting for HR/.test(flat(doc.getElementById("pfx-2026-11-25"))), "ALV-511 control: a day with a request shows Waiting for HR when it is the one open");

  // ── ALV-507: the open day named in full, and the row marked ─────────────────────────────
  ["ac-body", "ac-sub", "ac-bar"].forEach(host);
  const day = (date, wd, extra) => Object.assign({ date, weekday: wd, state: "present", attendance: "A-" + date, status: "Present", shift: "S",
    in_time: "09:00", out_time: "18:00", hours: 9, expected_hours: 9, punches: [], request: null, own_window: "inside" }, extra);
  window.acState.data = { employee: "E1", employee_name: "Emp", is_self: true, can_request: true, year: 2026, month: 11, tolerance_mins: 15, hold_on: 1,
    days: [day("2026-11-23", "Monday"), day("2026-11-24", "Tuesday")], totals: { present: 2, hours_worked: 18, short_days: 0, missing_punches: 0, late_days: 0, leave: 0, held: 0 } };
  window.acState.open = null; window.acState.last = null;
  window.acPaint();
  window.acOpenDay("2026-11-24");
  const panel = doc.querySelector(".aco-panel");
  check(!!panel && /Tuesday 24 November 2026/.test(panel.querySelector("h2").textContent), "ALV-507: the panel names the day in full: Tuesday 24 November 2026");
  const selRow = doc.querySelector(".aco-tbl tbody tr.sel");
  check(!!selRow && /24 Nov/.test(selRow.textContent) && selRow.getAttribute("aria-current") === "true" && doc.querySelectorAll(".aco-tbl tbody tr.sel").length === 1,
        "ALV-507: exactly the open day's row is marked, and says so to a screen reader (aria-current)");
  window.acOpenDay(null);
  check(doc.querySelectorAll(".aco-rows .aco-row.sel").length === 1 && /24 Nov/.test(doc.querySelector(".aco-rows .aco-row.sel").textContent),
        "ALV-507: on a phone, after Back the day just left is still marked in the list");
  window.acOpenDay("2026-11-23");
  check(/Monday 23 November 2026/.test(doc.querySelector(".aco-panel h2").textContent) && doc.querySelectorAll(".aco-tbl tbody tr.sel").length === 1 && /23 Nov/.test(doc.querySelector(".aco-tbl tbody tr.sel").textContent),
        "ALV-507: opening another day moves the mark and the date");
  const css = fs.readFileSync(path.join(dir, "..", "..", "css", "ess", "panels.css"), "utf8");
  check(/\.aco-tbl tr\.sel td/.test(css) && /\.aco-row\.sel/.test(css), "ALV-507: the stylesheet draws a mark for the open row on desktop and on the phone list");

  // ── ALV-508: a leave request that is still open ─────────────────────────────────────────
  const open = window.leaveStatusBadge("Open", 0);
  check(/Waiting for HR/.test(open) && /class="ac-tag wait"/.test(open), "ALV-508: an open leave request says Waiting for HR in the same pill as an attendance request");
  check(/Waiting for Priya Nair/.test(window.leaveStatusBadge("Open", 0, "Priya Nair")) && !/Waiting for HR/.test(window.leaveStatusBadge("Open", 0, "Priya Nair")),
        "ALV-508: when the server names a manager as the approver the pill names them, because HR is not the one to answer");
  check(/Approved/.test(window.leaveStatusBadge("Approved", 1)) && !/Waiting/.test(window.leaveStatusBadge("Approved", 1)) && !/Waiting/.test(window.leaveStatusBadge("Rejected", 1)) && !/Waiting/.test(window.leaveStatusBadge("Open", 2)),
        "ALV-508: it goes the moment the request is answered or cancelled");

  // ── ALV-509: the day first on each card in Waiting for you ──────────────────────────────
  REVIEW = [{ name: "R9", employee: "E9", employee_name: "Sunita Devi", from_date: "2026-11-23", to_date: "2026-11-23", reason: "Missed Punch", explanation: "Forgot", can_decide: true, punch_fix: true,
    card: { now: { status: "Held", hours: 0, punches: [{ time: "09:33", ticked: false }], shift: SHIFT }, after: { status: "Present", hours: 8, punches: [{ time: "09:33", m: 573 }, { time: "18:00", m: 1080 }] },
            asks: [{ time: "18:00", log_type: "OUT" }], seen: "x" } }];
  window.apGate({ total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] });
  window.apLoad(); await settle(150);
  const c1 = doc.querySelector('.ap-it[data-id="R9"]');
  // Slice 099 (on purpose; the person-first order is Surbhi's call, see the notes): the punch fix is a row.
  check(/^Sunita Devi · Missed Punch · Monday 23 November 2026$/.test(c1.querySelector(".ap-l1").textContent.trim()) && c1.querySelector(".ap-l2").firstElementChild.className === "ap-dl2" && /^Monday 23 November 2026/.test(c1.querySelector(".ap-l2").textContent.trim()),
        "ALV-509: the attendance fix row says the day in full on its first line, and a phone's second line starts with the day");
  check(!c1.querySelector(".pfx-hrh span"), "ALV-509: the small date on the far right is gone");
  host("ac-review-wrap"); host("ac-review");
  REVIEW = [{ name: "R10", employee: "E10", employee_name: "Mohit Jain", reason: "Missed Punch", from_date: "2026-11-24", to_date: "2026-11-24", explanation: "x", can_decide: true }];
  // Slice 099 (F3, on purpose): the ordinary request is a row on the Approvals page now.
  // The prototype puts the person first and the day beside the reason (and on its own
  // line on a phone), so "starts with the day" becomes "the day is on the row, in full".
  window.apGate({ total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] });
  window.switchPanel("approvals", null); await settle(150);
  const o = doc.getElementById("ap-body");
  // The old rule "the day is the first thing on the card" cannot hold on a row: the approved
  // prototype puts the person first (Surbhi to confirm). What still holds, exactly: the day is
  // in full on the first line right after the person and reason, and on a phone the second
  // line STARTS with the day.
  const it0 = o.querySelector(".ap-it");
  check(/^Mohit Jain · Missed Punch · Tuesday 24 November 2026$/.test(it0.querySelector(".ap-l1").textContent.trim()),
        "ALV-509: the ordinary request row says the day in full on its first line, after the person and reason");
  check(it0.querySelector(".ap-l2").firstElementChild.className === "ap-dl2" && /^Tuesday 24 November 2026/.test(it0.querySelector(".ap-l2").textContent.trim()),
        "ALV-509: on a phone the second line starts with the day");
  REVIEW = [{ name: "R11", employee: "E10", employee_name: "Mohit Jain", reason: "Other", from_date: "2026-11-24", to_date: "2026-11-26", explanation: "x", can_decide: true }];
  window.apLoad(); await settle(150);
  check(/Tue 24 Nov to Thu 26 Nov/.test(doc.querySelector("#ap-body .ap-it").textContent), "ALV-509: a request over several days says from and to");

  // ── ALV-510: See their month scrolls up to the month ────────────────────────────────────
  let scrolled = null;
  const bar = doc.getElementById("ac-bar");
  bar.scrollIntoView = opts => { scrolled = opts; };
  await window.acPick("E10"); await settle(30);
  check(scrolled && scrolled.behavior === "smooth" && scrolled.block === "start", "ALV-510: See their month scrolls to the top of the month, smoothly");
  scrolled = null;
  window.matchMedia = q => ({ matches: /prefers-reduced-motion/.test(q), addListener() {}, removeListener() {} });
  await window.acPick("E10"); await settle(30);
  check(scrolled && scrolled.behavior === "auto", "ALV-510: with reduced motion asked for, it jumps and does not animate");
  delete window.matchMedia;

  // ── AC-49: a manager opens a report's month and taps a held day ─────────────────────────
  window._features = {};
  window.acState.employee = "E2"; window.acState.team = false;
  window.acState.data = { employee: "E2", employee_name: "Sunita Devi", is_self: false, can_request: true, on_behalf_enabled: true, year: 2026, month: 11, tolerance_mins: 15, hold_on: 1,
    days: [day("2026-11-18", "Wednesday", { status: "Held", held: true, held_punches: 1, in_time: "09:33", out_time: null, hours: 0, shift_starts: "09:00", shift_ends: "18:00",
                                          punches: [{ at: "09:33", log_type: "IN" }] })],
    totals: { present: 0, hours_worked: 0, short_days: 0, missing_punches: 0, late_days: 0, leave: 0, held: 1 } };
  window.acState.open = "2026-11-18";
  window.acPaint(); await settle(30);
  const mp = doc.getElementById("pfx-2026-11-18");
  check(!!mp && /Add missing time/.test(flat(mp)) && !doc.querySelector('.ac-detail input[type="time"]') && !doc.getElementById("ac-missing-log"),
        "AC-49: the manager's held day shows the same Add missing time button; no time box and no In/Out list");
  window.acPfStep("fix"); window.acPfPick("h", "8"); window.acPfPick("m", "30"); window.acPfPick("ap", "PM");
  check(/Sunita left at 8:30 PM\. It will be Sunita’s OUT\./.test(doc.getElementById("pfx-says").textContent), "AC-49: the words are third person");
  check(doc.getElementById("pfx-send").textContent === "Send to HR for Sunita" && doc.getElementById("pfx-send").disabled, "AC-49: the button reads Send to HR for Sunita, and waits for a reason");
  window.acPfWhy("Machine not working");
  await window.acPfSend(); await settle(40);
  const rf = sent("raise_for_report");
  check(rf.length === 1 && Object.keys(rf[0].body).sort().join() === "employee,explanation,from_date,missing_log,missing_time"
        && rf[0].body.missing_time === "20:30" && rf[0].body.missing_log === "OUT" && rf[0].body.employee === "E2" && rf[0].body.from_date === "2026-11-18" && rf[0].body.explanation === "Machine not working",
        "AC-49: the call is raise_for_report with the day, 20:30, OUT, the reason and the person");

  // ── fix round 2: every remaining raw time follows the setting (the four sites of round 1, plus two more) ──
  const ZONES = [[false, "6:00 PM", "2:00 PM", "9:24 AM", "30 Nov, 1:05 pm", /18:00/],
                 [true, "18:00", "14:00", "09:24", "30 Nov, 13:05", /\b6:00 PM/]];
  for (const [h24, six, two, nine, when, rawOrNot] of ZONES) {
    window._features = { time_24h: h24 };
    const mode = h24 ? "24-hour" : "12-hour";
    // site 1: HR's before-payroll list, "sent their own time"
    ["ac-review-wrap", "ac-review"].forEach(host);
    await window.acPrepay();
    check(new RegExp("sent their own time, " + six).test(flat(doc.getElementById("ac-prepay"))), "round 1 site, " + mode + ": the before-payroll line says their own time, " + six);
    // sites 2 and 3: the released-day box
    const rel = x => flat((() => { const d = doc.createElement("div"); d.innerHTML = window.acHeldBox(x, { is_self: true }); return d; })());
    check(new RegExp("from the machine at " + two + ",").test(rel({ held: false, status: "Present", released: { how: "Machine punch", time: "14:00" } })), "round 1 site, " + mode + ": released by a machine punch at " + two);
    check(new RegExp("HR approved the time " + two + "\\.").test(rel({ held: false, status: "Present", released: { how: "HR", time: "14:00" } })), "round 1 site, " + mode + ": HR approved the time " + two);
    // site 4: the team row
    // Slice 180: the clock-in line now sits on the person's own grooming card (it used to be a row on Whole team).
    const gm = doc.createElement("div");
    gm.innerHTML = window.gcView({ emp: "E8", name: "Sunita Devi", month: null, lost: false, flash: "", locked: false,
      today: { show: true, day: "Mon 30 Nov", not_in: [],
               rows: [{ employee: "E8", employee_name: "Sunita Devi", first: "Sunita", in_at: "2026-11-30 09:24:11", half_day: 0,
                        can_mark: true, why_not: null, why_code: null, has_login: true, needs_told_tick: false }] } }).a;
    check(new RegExp("Clocked in " + nine).test(flat(gm)), "round 1 site, " + mode + ": the grooming card says Clocked in " + nine);
    // round 2 site 1: notification times
    check(window.hmWhen("2026-11-30 13:05:00") === when, "round 2 site, " + mode + ": a notification time reads " + when + " (got " + window.hmWhen("2026-11-30 13:05:00") + ")");
    // round 2 site 2: HR's approve message
    // The approve toast, now from the Approvals row (slice 099: the card moved).
    const approveRow = async (rowObj) => {
      REVIEW = [rowObj];
      window.apGate({ total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] });
      window.apLoad(); await settle(120);
      doc.querySelector("#toast-wrap") && (doc.querySelector("#toast-wrap").innerHTML = "");
      doc.querySelector('.ap-it[data-id="' + rowObj.name + '"] [data-ap="ok"]').dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
      await settle(80);
      return [...doc.querySelectorAll("#toast-wrap .toast")].map(x => x.textContent).join(" | ");
    };
    const toasts = await approveRow({ name: "R8", employee: "E8", employee_name: "Sunita Devi", from_date: "2026-11-23", to_date: "2026-11-23", reason: "Missed Punch", explanation: "x", can_decide: true, punch_fix: true,
      card: { now: { status: "Held", hours: 0, punches: [{ time: "09:33" }], shift: SHIFT }, after: { status: "Present", hours: 8, punches: [] }, asks: [{ time: "18:00", log_type: "OUT" }], seen: "s" } });
    check(new RegExp(six + " was added").test(toasts), "round 2 site, " + mode + ": HR's Approved message says " + six + " was added (got: " + toasts + ")");
    const toasts2 = await approveRow({ name: "R9", employee: "E8", employee_name: "Sunita Devi", from_date: "2026-11-23", to_date: "2026-11-23", reason: "Missed Punch", explanation: "x", can_decide: true, punch_fix: true,
      card: { now: { status: "Held", hours: 0, punches: [{ time: "18:00", aside: true, ticked: true }], shift: SHIFT }, after: { status: "Present", hours: 8, punches: [] }, asks: [], seen: "s" } });
    check(new RegExp(six + " was set aside").test(toasts2), "round 2 site, " + mode + ": HR's Approved message says " + six + " was set aside (got: " + toasts2 + ")");
  }
  window._features = {};

  // ── fix round 2 (P4): a late setting must not turn a picked "1 PM" into 01:00 ──────────
  window.acPf = window.acPfNew(null);
  host("pfx-2026-11-27");
  SHEETS["2026-11-27"] = { date: "2026-11-27", status: "Held", held: true, hours: 0, shift: SHIFT, short_day: false, blocked: null, punches: [sc("09:00", "a")] };
  window._features = {};                       // the setting has not arrived: 12-hour lists are drawn
  await window.acPfLoad("2026-11-27"); window.acPfStep("fix");
  window.acPfPick("h", "1"); window.acPfPick("m", "0"); window.acPfPick("ap", "PM");
  window._features = { time_24h: true };       // ... and now the reply lands saying 24-hour
  window.acPfPick("m", "5");                   // picking again after the late reply
  check(window.ptChosen("") === 13 * 60 + 5, "P4: 1 PM picked before the setting arrived is still 13:05 after it arrives (got " + window.ptChosen("") + ")");
  window.acPfWhy("Forgot to scan");
  await window.acPfSend(); await settle(40);
  const late = sent("send").slice(-1)[0];
  check(late && late.body.time === "13:05", "P4: and it is SENT as 13:05, not 01:05 (sent " + (late && late.body.time) + ")");
  window._features = {};

  // ── PRIV-1: the manager's "printed on the monthly notice" line only where the company's notice switch is on ──
  for (const on of [false, true]) {
    window.acState.employee = "E2"; window.acState.team = false;
    window.acState.data = { employee: "E2", employee_name: "Sunita Devi", is_self: false, can_request: true, on_behalf_enabled: true, notice_on: on, year: 2026, month: 11, tolerance_mins: 15, hold_on: 1,
      days: [day("2026-11-18", "Wednesday", { status: "Held", held: true, held_punches: 1, in_time: "09:33", out_time: null, hours: 0, shift_starts: "09:00", shift_ends: "18:00", punches: [{ at: "09:33", log_type: "IN" }] })],
      totals: { present: 0, hours_worked: 0, short_days: 0, missing_punches: 0, late_days: 0, leave: 0, held: 1 } };
    window.acState.open = "2026-11-18"; window.acPaint(); await settle(30);
    window.acPfStep("fix"); window.acPfWhy("Other");
    const said = /printed on the employee's monthly notice/.test(flat(doc.getElementById("pfx-2026-11-18")));
    check(said === on, "PRIV-1: the month panel " + (on ? "says" : "does not say") + " 'printed on the monthly notice' when the notice switch is " + (on ? "on" : "off"));
  }

  console.log("### punch fix release 2 DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
