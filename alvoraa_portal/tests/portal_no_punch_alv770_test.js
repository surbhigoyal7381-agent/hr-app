/* ALV-770: a day with no scan takes two times from the person, and what leaves the page is the day, the two times
   (24-hour, as a JSON list), no punch set aside and the reason. Asserts what is SENT, not only what is drawn. */

const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const check = (c, m) => { c ? pass++ : fail++; console.log((c ? "  PASS  " : "  FAIL  ") + m); };

const calls = [];
const SHIFT = { start: "09:00", end: "18:00", expected: 9 };
let SHEETS = {};

function reply(url, body) {
  const m = /punch_fix\.(\w+)|attendance_correction\.(\w+)|hr_api\.(\w+)|inbox_api\.(\w+)/.exec(url) || [];
  const fn = m[1] || m[2] || m[3] || m[4] || "";
  const b = body ? JSON.parse(body) : {};
  calls.push({ fn, body: b });
  if (fn === "day_sheet") return SHEETS[b.date] || {};
  if (fn === "get_inbox") return { total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] };
  return {};
}

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "http://dtc.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message: reply(String(url), opts && opts.body) }), text: () => Promise.resolve("") });
    w.frappe = { call: o => { if (/get_available_features/.test(String(o.method))) setTimeout(() => o.callback({ message: {} }), 0); return {}; }, csrf_token: "x",
                 boot: { user: { full_name: "Emp" } }, session: { user: "emp@example.com" }, ui: {}, _messages: {} };
  },
});
const { window } = dom;
const doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const sent = fn => calls.filter(c => c.fn === fn);
const host = id => { let h = doc.getElementById(id); if (!h) { h = doc.createElement("div"); h.id = id; doc.body.appendChild(h); } return h; };
const flat = el => el.textContent.replace(/\s+/g, " ").trim();
const sheet = extra => Object.assign({ status: "Absent", held: false, hours: 0, shift: SHIFT, short_day: false, no_punch: true, blocked: null, punches: [] }, extra);

(async function run() {
  await settle(80);
  window._features = { time_24h: true };

  // a no-punch day: the button, then two questions, then one send carrying both times
  host("pfx-2026-12-11");
  SHEETS["2026-12-11"] = sheet({ date: "2026-12-11" });
  await window.acPfLoad("2026-12-11");
  let el = doc.getElementById("pfx-2026-12-11");
  check(/Add missing time/.test(flat(el)) && !/Nothing to do/.test(flat(el)), "a day with no scan offers Add missing time (drew: " + flat(el).slice(0, 140) + ")");
  window.acPfStep("fix");
  el = doc.getElementById("pfx-2026-12-11");
  check(/When did you come in\?/.test(flat(el)) && /When did you leave\?/.test(flat(el)) && el.querySelectorAll(".pfx-pick").length === 2,
        "it asks 'When did you come in?' and 'When did you leave?' with two pickers (drew: " + flat(el).slice(0, 200) + ")");
  window.acPfPick("h", "9"); window.acPfPick("m", "5"); window.acPfPick("h2", "18"); window.acPfPick("m2", "0");
  window.acPfWhy("Forgot to scan");
  await window.acPfSend(); await settle(40);
  const s = sent("send").pop();
  check(s && s.body.date === "2026-12-11" && s.body.time === JSON.stringify(["09:05", "18:00"]) && s.body.set_aside === "[]" && s.body.note === "Forgot to scan"
        && Object.keys(s.body).sort().join() === "date,note,set_aside,time",
        "the send carries the day, both times as a 24-hour list, no punch set aside and the reason (body: " + JSON.stringify(s && s.body) + ")");

  // control: the same day with a scan on it and no_punch false offers no button, so the new branch is the only reason for the one above
  host("pfx-2026-12-12");
  SHEETS["2026-12-12"] = sheet({ date: "2026-12-12", status: "Present", no_punch: false, hours: 8, punches: [
    { name: "a", time: "09:00", m: 540, log_type: "IN", source: "Machine", added: false, aside: false, counted: true },
    { name: "b", time: "18:00", m: 1080, log_type: "OUT", source: "Machine", added: false, aside: false, counted: true }] });
  await window.acPfLoad("2026-12-12");
  check(!/Add missing time/.test(flat(doc.getElementById("pfx-2026-12-12"))), "control: a full day with scans offers no Add missing time");

  console.log("### no-punch day DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
