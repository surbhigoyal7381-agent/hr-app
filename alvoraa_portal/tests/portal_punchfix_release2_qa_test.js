/* ALV-490 release 2, QA: every place a time is drawn or sent that the engineer's file did not drive. */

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


const RAW24 = /\b([01]\d|2[0-3]):[0-5]\d\b/;
(async function run() {
  await settle(80);
  const rawIn = el => (flat(el).match(/\b([01]\d|2[0-3]):[0-5]\d\b/g) || []).join(",");

  // ── AC-30 / AC-32: the surfaces the engineer's file did not draw, in the 12-hour default ─────────────
  const filed = (extra) => Object.assign({ name: "R1", filed_by: "HR", filed_by_name: "HR", item: { kind: "add", time: "18:00", label: "Leaving", time_2: null },
    can_confirm: true, can_not_right: true, confirm_state: null, approved: false, needs_confirm: true, filer_reason: "Machine was down" }, extra || {});
  window._features = {};
  let c = doc.createElement("div"); c.innerHTML = window.pfxConfirmBlock(filed(), "pf");
  check(/6:00 PM/.test(flat(c)) && rawIn(c) === "",
        "AC-30: the Confirm block names the added punch in 12-hour (6:00 PM), no 18:00 anywhere (drew: " + flat(c).slice(0, 120) + ")");
  const sentLine = c.querySelector(".pfx-sub:nth-of-type(1)");
  c.innerHTML = window.pfxConfirmBlock(filed({ item: { kind: "add", time: "13:30", label: "Back in after a break", time_2: "17:30", label_2: "Leaving" } }), "pf");
  check(/1:30 PM/.test(flat(c)) && /5:30 PM/.test(flat(c)) && rawIn(c) === "", "AC-30: the Confirm block with two times, both in 12-hour (drew: " + flat(c).slice(0, 160) + ")");
  c.innerHTML = window.pfxConfirmBlock(filed({ item: { kind: "aside", time: "09:33" } }), "pf");
  check(/9:33 AM/.test(flat(c)) && rawIn(c) === "", "AC-30: a set-aside line reads 9:33 AM (drew: " + flat(c).slice(0, 120) + ")");
  c.innerHTML = window.pfxConfirmBlock(filed({ confirm_state: "confirmed", confirmed_at: "14:20" }), "pf");
  check(rawIn(c) === "" && /2:20 PM/.test(flat(c)), "AC-30: 'You confirmed this at' reads 2:20 PM (drew: " + flat(c).slice(0, 120) + ")");
  c.innerHTML = window.pfxConfirmBlock(filed(), "pf");
  const ph = (c.querySelector("textarea") || {}).placeholder || "";
  check(!RAW24.test(ph), "AC-30: the example in the Not right box is not a 24-hour time (placeholder: " + ph + ")");
  window._features = { time_24h: true };
  c.innerHTML = window.pfxConfirmBlock(filed(), "pf");
  check(/18:00/.test(flat(c)), "control: in 24-hour the same block says 18:00");

  // ── the fit refusal that the Not-right box shows ───────────────────────────────────────────────
  window._features = {};
  const fit = window.pfFit({ prev: 13 * 60, next: null }, "12:30");
  check(/[AP]M/.test(fit), "AC-30: a refusal about a time reads in 12-hour (drew: " + fit + ")");

  // ── HR's row (ALV-509 shape; the card moved to the Approvals page, slice 099) in the 12-hour default ──
  REVIEW = [{ name: "R9", employee: "E9", employee_name: "Sunita Devi", from_date: "2026-11-23", to_date: "2026-11-23", reason: "Missed Punch", explanation: "Forgot", can_decide: true, punch_fix: true,
    card: { now: { status: "Held", hours: 0, punches: [{ time: "09:33", ticked: false }], shift: SHIFT }, after: { status: "Present", hours: 8, punches: [{ time: "09:33", m: 573 }, { time: "18:00", m: 1080 }] },
            asks: [{ time: "18:00", log_type: "OUT" }], seen: "x" } }];
  window.apGate({ total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] });
  window.apLoad(); await settle(150);
  const hc = doc.querySelector('.ap-it[data-id="R9"]');
  check(/6:00 PM/.test(flat(hc)) && /9:33 AM/.test(flat(hc)) && rawIn(hc) === "", "AC-30: HR's row reads 9:33 AM and 6:00 PM, no 24-hour time (raw found: " + (rawIn(hc) || "none") + ")");

  // ── SEC-3: what is SENT is 24-hour, whatever the display, on the employee's own panel ─────────────
  window._features = {};
  host("pfx-2026-11-24");
  SHEETS["2026-11-24"] = { date: "2026-11-24", status: "Held", held: true, hours: 0, shift: SHIFT, short_day: false, blocked: null, punches: [sc("09:33", "a")] };
  await window.acPfLoad("2026-11-24");
  window.acPfStep("fix"); window.acPfPick("h", "12"); window.acPfPick("m", "5"); window.acPfPick("ap", "AM");
  window.acPfWhy("Forgot to scan");
  await window.acPfSend(); await settle(40);
  const s1 = sent("send").pop();
  check(s1 && s1.body.time === "00:05" && s1.body.date === "2026-11-24" && s1.body.note === "Forgot to scan" && Object.keys(s1.body).sort().join() === "date,note,set_aside,time" && s1.body.set_aside === "[]",
        "SEC-3 / D-B: the employee's call is punch_fix.send with 12:05 AM as 00:05, one time, no punch set aside (body: " + JSON.stringify(s1 && s1.body) + ")");

  console.log("### punch fix release 2 QA DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
