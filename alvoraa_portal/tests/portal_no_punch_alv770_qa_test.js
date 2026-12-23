/* ALV-770 independent QA (test engineer): what the portal SENDS on a no-scan day in the 12-hour clock, on a double press,
   on an overnight shift whose window the server judges, and when the server refuses. Asserts the payload and the refusal. */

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

  // 1. the 12-hour clock: 9:05 AM and 6:00 PM leave as 24-hour times
  window._features = { time_24h: false };
  host("pfx-2026-12-11");
  SHEETS["2026-12-11"] = sheet({ date: "2026-12-11" });
  await window.acPfLoad("2026-12-11");
  window.acPfStep("fix");
  check(doc.querySelectorAll('select[aria-label="AM or PM"]').length === 2, "12-hour clock draws an AM/PM box for each of the two times");
  window.acPfPick("h", "9"); window.acPfPick("m", "5"); window.acPfPick("ap", "AM");
  window.acPfPick("h2", "6"); window.acPfPick("m2", "0"); window.acPfPick("ap2", "PM");
  window.acPfWhy("Forgot to scan");
  await window.acPfSend(); await settle(40);
  let s = sent("send").pop();
  check(s && s.body.time === JSON.stringify(["09:05", "18:00"]) && s.body.date === "2026-12-11", "12-hour picks 9:05 AM and 6:00 PM are sent as 24-hour [09:05, 18:00] (body: " + JSON.stringify(s && s.body) + ")");

  // 2. a double press sends once
  window._features = { time_24h: true };
  host("pfx-2026-12-12");
  SHEETS["2026-12-12"] = sheet({ date: "2026-12-12" });
  await window.acPfLoad("2026-12-12");
  window.acPfStep("fix");
  window.acPfPick("h", "9"); window.acPfPick("m", "0"); window.acPfPick("h2", "18"); window.acPfPick("m2", "0");
  window.acPfWhy("Forgot to scan");
  const before = sent("send").length;
  const a = window.acPfSend(), b = window.acPfSend();
  await Promise.all([a, b]); await settle(40);
  check(sent("send").length - before === 1, "pressing Send twice sends one request (sent " + (sent("send").length - before) + ")");

  // 3. one time only: Send stays off (the form never sends one time on a no-scan day)
  host("pfx-2026-12-13");
  SHEETS["2026-12-13"] = sheet({ date: "2026-12-13" });
  await window.acPfLoad("2026-12-13");
  window.acPfStep("fix"); window.acPfWhy("Forgot to scan");
  window.acPfPick("h", "9"); window.acPfPick("m", "0");
  check(doc.getElementById("pfx-send").disabled, "with only the first time picked, Send is off");
  const n0 = sent("send").length;
  await window.acPfSend();
  check(sent("send").length === n0, "Send pressed with one time sends nothing");

  // 4. overnight shift: the screen has no window to judge by (window null), so an out time after midnight is not refused on the screen
  host("pfx-2026-12-14");
  SHEETS["2026-12-14"] = sheet({ date: "2026-12-14", shift: { start: "22:00", end: "06:00", expected: 8 }, window: null });
  await window.acPfLoad("2026-12-14");
  window.acPfStep("fix"); window.acPfWhy("Forgot to scan");
  window.acPfPick("h", "22"); window.acPfPick("m", "5"); window.acPfPick("h2", "5"); window.acPfPick("m2", "55");
  const sendBtn = doc.getElementById("pfx-send");
  check(sendBtn && !sendBtn.disabled, "overnight 22:05 to 05:55 leaves Send on (the server judges the window) (says: " + flat(doc.getElementById("pfx-says") || { textContent: "" }) + ")");
  // KNOWN DEFECT (04-test-report.md, D4), recorded and not counted: the line under the pickers reads the two times in the order
  // picked, so an overnight 22:05 / 05:55 says "You came at 05:55 ... You left at 22:05". The server stores them right.
  const says4 = flat(doc.getElementById("pfx-says"));
  console.log("  KNOWN DEFECT (not counted)  overnight line " + (/came at 22:05/.test(says4) ? "is right" : "is wrong") + ": " + says4);
  await window.acPfSend(); await settle(40);
  s = sent("send").pop();
  check(s && s.body.time === JSON.stringify(["22:05", "05:55"]), "overnight times are sent as typed, in the order the person gave (body: " + JSON.stringify(s && s.body) + ")");

  // 5. the server refuses: its words sit beside the button, the picks stay, and nothing is drawn as sent
  host("pfx-2026-12-15");
  SHEETS["2026-12-15"] = sheet({ date: "2026-12-15" });
  await window.acPfLoad("2026-12-15");
  window.acPfStep("fix"); window.acPfWhy("Forgot to scan");
  window.acPfPick("h", "9"); window.acPfPick("m", "0"); window.acPfPick("h2", "18"); window.acPfPick("m2", "0");
  const realFetch = window.fetch;
  window.fetch = () => Promise.resolve({ ok: false, status: 417, json: () => Promise.resolve({ _server_messages: JSON.stringify([JSON.stringify({ message: "09:00 is outside the shift's punch window, which runs 05:00 to 22:00. Enter the time you really came in or left." })]), exc_type: "ValidationError" }), text: () => Promise.resolve("") });
  await window.acPfSend(); await settle(60);
  window.fetch = realFetch;
  const box = doc.getElementById("pfx-refusal");
  check(box && !box.hidden && /punch window/.test(box.textContent), "the server's refusal is shown beside the button (shown: " + (box && box.textContent) + ")");
  check(doc.getElementById("pfx-send") && !doc.getElementById("pfx-send").disabled, "after a refusal the picks stay and Send can be pressed again");

  console.log("### no-punch day QA DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
