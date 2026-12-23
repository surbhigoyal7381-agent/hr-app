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

  // a day with a request on it (the server sends no_punch false): the status line stays, no Add missing time
  host("pfx-2026-12-13");
  SHEETS["2026-12-13"] = sheet({ date: "2026-12-13", status: "Work From Home", no_punch: false });
  await window.acPfLoad("2026-12-13");
  const wf = flat(doc.getElementById("pfx-2026-12-13"));
  check(!/Add missing time|Did you work/.test(wf) && /Work From Home/.test(wf), "a day with an approved request shows its status, not the offer (drew: " + wf.slice(0, 120) + ")");

  // the Tell HR list on a no-scan Absent day offers only work away from the office; a locked day keeps the whole list
  const reasonBox = () => { let s = doc.getElementById("ac-reason"); if (s) s.remove(); s = doc.createElement("select"); s.id = "ac-reason";
    ["", "Forgot to Punch In", "Missed Punch Both Ways", "Work From Home", "On Duty", "Field Work", "Training", "Other"].forEach(v => { const o = doc.createElement("option"); o.value = v; s.appendChild(o); }); doc.body.appendChild(s); return s; };
  reasonBox();
  host("pfx-2026-12-14");
  SHEETS["2026-12-14"] = sheet({ date: "2026-12-14" });
  await window.acPfLoad("2026-12-14");
  check(Array.from(doc.getElementById("ac-reason").options).map(o => o.value).join() === ",Work From Home,On Duty,Field Work,Training", "the reason list keeps only work away on a no-scan Absent day");
  reasonBox();
  host("pfx-2026-12-15");
  SHEETS["2026-12-15"] = sheet({ date: "2026-12-15", blocked: "hand", blocked_text: "HR marked this day by hand." });
  await window.acPfLoad("2026-12-15");
  check(doc.getElementById("ac-reason").options.length === 8, "a locked day keeps the whole list, it is the only way to ask");

  // two times and the shift's punch window (08:00 to 19:00): a time just outside is said before the send, just inside is not
  host("pfx-2026-12-16");
  SHEETS["2026-12-16"] = sheet({ date: "2026-12-16", window: { from: 480, to: 1140 } });
  await window.acPfLoad("2026-12-16");
  window.acPfStep("fix"); window.acPfWhy("Forgot to scan");
  window.acPfPick("h", "7"); window.acPfPick("m", "55"); window.acPfPick("h2", "18"); window.acPfPick("m2", "0");
  let says = flat(doc.getElementById("pfx-says"));
  check(/07:55 is outside the shift.s punch window, which runs 08:00 to 19:00/.test(says) && doc.getElementById("pfx-send").disabled, "07:55 is refused on the screen with the window in words, Send is off (said: " + says + ")");
  window.acPfPick("h", "8"); window.acPfPick("m", "0"); window.acPfPick("h2", "19"); window.acPfPick("m2", "5");
  says = flat(doc.getElementById("pfx-says"));
  check(/19:05 is outside/.test(says) && doc.getElementById("pfx-send").disabled, "19:05 is refused too (said: " + says + ")");
  window.acPfPick("h2", "19"); window.acPfPick("m2", "0");
  check(!doc.getElementById("pfx-send").disabled, "08:00 and 19:00, the two edges, are inside and Send is on");

  // HR sent both times for a no-scan day: Not right asks for both corrected times and sends both (owner, 23 Dec)
  host("pfx-2026-12-17");
  SHEETS["2026-12-17"] = sheet({ date: "2026-12-17", request: { name: "REQ-HR-1", state: "waiting", was_filed: true, filed_by: "HR", can_not_right: true,
    can_confirm: true, needs_confirm: 1, item: { kind: "add", label: "Arrival", time: "09:00", time_2: "18:00", label_2: "Leaving" } } });
  await window.acPfLoad("2026-12-17");
  window.acPfNotRight("REQ-HR-1");
  check(!!doc.getElementById("pfx-nr-time-REQ-HR-1") && !!doc.getElementById("pfx-nr-time2-REQ-HR-1"), "Not right on a two-time request draws two time boxes");
  doc.getElementById("pfx-nr-time-REQ-HR-1").value = "09:30";
  doc.getElementById("pfx-nr-text-REQ-HR-1").value = "I came later";
  await window.acPfConfirm("REQ-HR-1", 0, "pf");
  check(sent("confirm").length === 0 && /Enter both times/.test(flat(doc.getElementById("pfx-nr-terr-REQ-HR-1").parentNode)), "one corrected time is refused on the screen and nothing is sent");
  doc.getElementById("pfx-nr-time2-REQ-HR-1").value = "17:45";
  await window.acPfConfirm("REQ-HR-1", 0, "pf"); await settle(40);
  const c = sent("confirm").pop();
  check(c && c.body.name === "REQ-HR-1" && c.body.ok === 0 && c.body.time === "09:30" && c.body.time2 === "17:45" && c.body.reason === "I came later"
        && Object.keys(c.body).sort().join() === "name,ok,reason,time,time2", "both corrected times are sent (body: " + JSON.stringify(c && c.body) + ")");

  // round 5: a night shift 22:00 to 06:00 (window 20:00 to 08:00 the next day): 21:45 is the same evening, not after midnight
  host("pfx-2026-12-18");
  SHEETS["2026-12-18"] = sheet({ date: "2026-12-18", shift: { start: "22:00", end: "06:00", expected: 8 }, window: { from: 1200, to: 1920 } });
  await window.acPfLoad("2026-12-18");
  window.acPfStep("fix"); window.acPfWhy("Forgot to scan");
  window.acPfPick("h", "21"); window.acPfPick("m", "45"); window.acPfPick("h2", "5"); window.acPfPick("m2", "55");
  says = flat(doc.getElementById("pfx-says"));
  check(!/outside the shift/.test(says) && !doc.getElementById("pfx-send").disabled, "a night shift's early arrival 21:45 is inside the window and Send is on (said: " + says + ")");

  console.log("### no-punch day DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
