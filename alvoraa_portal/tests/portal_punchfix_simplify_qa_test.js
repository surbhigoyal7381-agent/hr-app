/* Slice alv-punchfix-simplify, release 1: independent checks by the test engineer (not the builder).

   Pins what the page SENDS, in both clocks, for the five edge times of AC-10/AC-11 (12:05 AM, 12:05 PM,
   8:30 PM, 8:35 AM, 11:55 PM); the 5-minute rule at both edges (AC-13); the reason words (AC-17);
   that the drawn IN/OUT after Send is the server's answer (AC-19, SEC-2); Take it back (AC-20); that
   the notice line is never drawn in any state (AC-38, PRIV-1); and what is absent from a held day (AC-6).
   Usage: node portal_punchfix_simplify_qa_test.js */

const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const check = (c, m) => { if (c) { pass++; console.log("  PASS  " + m); } else { fail++; console.log("  FAIL  " + m); } };

const calls = [];
let SHEET = {};
const sc = (t, name, log_type) => ({ name, time: t, m: +t.slice(0, 2) * 60 + +t.slice(3), log_type: log_type || "", source: "Machine", added: false, aside: false, counted: true });
function reply(url, body) {
  const m = /punch_fix\.(\w+)|attendance_correction\.(\w+)/.exec(url) || [];
  const fn = m[1] || m[2] || "";
  calls.push({ fn, body: body ? JSON.parse(body) : {} });
  return fn === "day_sheet" ? SHEET : {};
}
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "http://dtc.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message: reply(String(url), opts && opts.body) }), text: () => Promise.resolve("") });
    w.frappe = { call: () => Promise.resolve({ message: [] }), csrf_token: "x", boot: { user: { full_name: "Emp" } }, session: { user: "emp@example.com" }, ui: {}, _messages: {} };
  },
});
const { window } = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const sent = fn => calls.filter(c => c.fn === fn);
const ID = "pfx-2026-11-24";
const text = () => doc.getElementById(ID).textContent.replace(/\s+/g, " ");
const pick = (k, v) => window.acPfPick(k, v);
async function open(sheet) {
  SHEET = sheet;
  let host = doc.getElementById(ID);
  if (!host) { host = doc.createElement("div"); host.id = ID; doc.body.appendChild(host); }
  window.acPfLoad("2026-11-24"); await settle(30);
}
async function reset() { window.acPf = window.acPfNew(null); const h = doc.getElementById(ID); if (h) h.remove(); }
const WIDE = { start: "00:00", end: "23:59", expected: 24 };
const held = (punches, extra) => Object.assign({ date: "2026-11-24", status: "Held", held: true, hours: 0, shift: WIDE, short_day: false, blocked: null, punches }, extra || {});

(async function run() {
  await settle(80);
  window._features = { time_24h: true };   /* ALV-490 release 2: the default is 12-hour; these checks read 24-hour. 12-hour has its own tests in portal_punchfix_release2_test.js */

  // AC-10 / AC-11: the payload for the five edge times, in 12-hour and in 24-hour
  const edge = [["12", "5", "AM", "00:05"], ["12", "5", "PM", "12:05"], ["8", "30", "PM", "20:30"], ["8", "35", "AM", "08:35"], ["11", "55", "PM", "23:55"]];
  for (const twelve of [true, false]) {
    await reset(); window._features = { time_24h: !twelve };
    await open(held([sc("10:00", "a", "IN")]));
    window.acPfStep("fix");
    const sel = doc.querySelectorAll("#" + ID + " select");
    if (twelve) check(sel.length === 3 && sel[0].querySelectorAll("option").length === 13 && /^AM|PM/.test(sel[2].textContent.trim()), "AC-9 12-hour: Hour 1 to 12, Minute, and an AM/PM list");
    else check(sel.length === 2 && sel[0].querySelectorAll("option").length === 25 && sel[0].querySelectorAll("option")[1].textContent === "00" && sel[0].querySelectorAll("option")[24].textContent === "23",
               "AC-9 24-hour: Hour runs 00 to 23, no AM/PM list");
    check([...sel[1].querySelectorAll("option")].slice(1).map(o => o.value).join() === "0,5,10,15,20,25,30,35,40,45,50,55", "AC-9: minutes are 00, 05 ... 55 and nothing else");
    window.acPfWhy("Forgot to scan");
    for (const [h, m, ap, want] of edge) {
      if (twelve) { pick("h", h); pick("m", m); pick("ap", ap); }
      else { const hh = want.slice(0, 2).replace(/^0/, ""); pick("h", hh === "" ? "0" : hh); pick("m", String(+want.slice(3))); }
      const b4 = sent("send").length;
      if (doc.getElementById("pfx-send").disabled) { check(false, (twelve ? "12h " : "24h ") + want + " could not be sent"); continue; }
      await window.acPfSend(); await settle(30);
      const got = sent("send").slice(b4)[0];
      check(!!got && got.body.time === want && JSON.stringify(Object.keys(got.body).sort()) === '["date","note","set_aside","time"]' && got.body.set_aside === "[]" && !("log_type" in got.body),
            (twelve ? "AC-10 12-hour " + h + ":" + (m.length < 2 ? "0" + m : m) + " " + ap : "AC-11 24-hour pick") + " sends exactly date,time,set_aside,note with time " + want);
      await open(SHEET); window.acPfStep("fix"); window.acPfWhy("Forgot to scan");
    }
  }
  window._features = { time_24h: true };

  // AC-13: the 5-minute rule at both edges
  const near = async (scan, h, m) => { await reset(); await open(held([sc(scan, "a", "IN")])); window.acPfStep("fix"); window.acPfWhy("Forgot to scan"); pick("h", h); pick("m", m); return doc.getElementById("pfx-send").disabled; };
  check(await near("09:33", "9", "30") === true, "AC-13 scan 09:33: 09:30 (3 min away) is refused");
  check(await near("09:33", "9", "35") === true, "AC-13 scan 09:33: 09:35 (2 min away) is refused");
  check(await near("09:30", "9", "25") === false, "AC-13 scan 09:30: 09:25 (exactly 5 min) is accepted");
  check(await near("09:30", "9", "35") === false, "AC-13 scan 09:30: 09:35 (exactly 5 min) is accepted");
  check(await near("09:30", "9", "30") === true && /09:30 is your machine scan already\. Pick the time that is missing\./.test(doc.getElementById("pfx-says").textContent), "AC-13 scan 09:30: 09:30 is refused in the words of the prototype");

  // AC-15 / AC-16 / AC-17: the reason
  await reset(); await open(held([sc("10:00", "a", "IN")])); window.acPfStep("fix");
  const t0 = text();
  check(/Forgot to scan/.test(t0) && /Machine not working/.test(t0) && /Other/.test(t0) && doc.querySelectorAll(".pfx-why button").length === 3, "AC-15 three reasons");
  window.acPfWhy("Other");
  check(/Do not write health or family details\. HR can ask you in person\./.test(text()) && doc.querySelectorAll('.pfx-why button[aria-pressed="true"]').length === 1, "AC-15/PRIV-2 Other opens the box with the hint, one choice on");
  // 177 (prototype S2): under a manager rule the same line says the manager can ask too
  window.acState.data = Object.assign({}, window.acState.data, { is_self: true, route_punch: { button: "Send to Dev", say: "Dev clears it first, then HR decides.", sent: "Sent." } });
  window.acPfStep("fix"); window.acPfWhy("Other");
  check(/Do not write health or family details\. Your manager and HR can ask you in person\./.test(text()), "177 item 6: under a manager rule the line says your manager and HR");
  window.acState.data.route_punch = null; window.acPfStep("fix"); window.acPfWhy("Other");
  check(/Do not write health or family details\. HR can ask you in person\./.test(text()), "177 item 6: with no manager rule the line says HR only");
  pick("h", "14"); pick("m", "0");
  check(doc.getElementById("pfx-send").disabled, "AC-16 Other with an empty box: Send is off");
  window.acPfOtherText("   "); check(doc.getElementById("pfx-send").disabled, "AC-16 Other with blank spaces: Send is off");
  check(/Nothing changes until HR says yes\./.test(text()), "AC-16 the promise line is there");
  window.acPfOtherText("  lost my phone "); await window.acPfSend(); await settle(30);
  check(sent("send").slice(-1)[0].body.note === "lost my phone", "AC-17 Other sends the trimmed text");
  await reset(); await open(held([sc("10:00", "a", "IN")])); window.acPfStep("fix"); pick("h", "14"); pick("m", "0");
  for (const w of ["Machine not working", "Forgot to scan"]) { window.acPfWhy(w); await window.acPfSend(); await settle(30); check(sent("send").slice(-1)[0].body.note === w, "AC-17 " + w + " sends its own words"); await open(SHEET); window.acPfStep("fix"); pick("h", "14"); pick("m", "0"); }

  // AC-5 / AC-6: the held day, what is there and what is not
  await reset(); await open(held([sc("09:33", "a", "IN")]));
  const root = doc.getElementById(ID), tt = text();
  check(root.querySelectorAll("button, a").length === 1 && /Add missing time/.test(tt), "AC-5 exactly one button on a held day");
  check(!root.querySelector('[role="dialog"]') && !(doc.getElementById("pfx-host") || doc.createElement("i")).querySelector('[role="dialog"]'), "AC-6 no dialog element in the day or in the pop-up host");
  check(!/Add a missing punch here|Not about a punch|Why this day|device|Grace|Expected|Tap a gap/i.test(tt) && !root.querySelector(".pfx-strip"), "AC-6 none of the removed strings or the timeline bar");
  check(![...root.querySelectorAll(".pfx-scan")].some(e => e.onclick || e.getAttribute("onclick") || e.tagName === "BUTTON"), "AC-6 a scan is not tappable");

  // AC-38 / PRIV-1: the notice line in every state
  const states = {
    held: held([sc("09:33", "a", "IN")]),
    waiting: held([sc("09:33", "a", "IN")], { request: { name: "R1", state: "waiting", sent_at: "11:02", time: "20:30", log_type: "OUT", note: "Machine was dead", was_filed: false } }),
    approved: held([sc("09:33", "a", "IN"), Object.assign(sc("20:30", "b", "OUT"), { added: true })], { status: "Present", held: false, hours: 11, request: { name: "R1", state: "approved", time: "20:30", note: "x", was_filed: false } }),
    declined: held([sc("09:33", "a", "IN")], { request: { name: "R1", state: "declined", hr_note: "Not on the roster", note: "x", was_filed: false } }),
  };
  for (const [k, s] of Object.entries(states)) {
    await reset(); await open(s);
    check(!/printed on|monthly notice|signed notice/i.test(text()), "AC-38 / PRIV-1 no notice line in the " + k + " state");
  }
  await reset(); await open(states.held); window.acPfStep("fix"); window.acPfWhy("Other");
  check(!/printed on|monthly notice/i.test(text()), "AC-38 / PRIV-1 no notice line while picking");

  // AC-19 / SEC-2: after Send the drawn kind is the server's. A night shift: the scan is 23:00 and the asked time 01:00 (after midnight).
  await reset();
  await open(held([sc("23:00", "a", "IN")], { shift: { start: "21:00", end: "06:00", expected: 9 },
    request: { name: "R1", state: "waiting", sent_at: "23:30", time: "01:00", log_type: "OUT", note: "x", was_filed: false } }));
  const rowFor = hhmm => [...doc.querySelectorAll("#" + ID + " .pfx-scan")].find(e => e.textContent.includes(hhmm));
  const r1 = rowFor("01:00");
  check(!!r1 && r1.querySelector("b").textContent === "OUT", "AC-19 the server says 01:00 is OUT (after midnight): the Waiting screen draws " + (r1 ? r1.querySelector("b").textContent : "no row"));

  // AC-20: Take it back calls withdraw for that request, and the sheet is read again
  await reset(); await open(states.waiting);
  const b4 = calls.length;
  const link = [...doc.querySelectorAll("#" + ID + " button")].find(b => /Take it back/.test(b.textContent));
  check(!!link, "AC-18 Waiting shows Take it back");
  if (link) { link.click(); await settle(60); }
  const w = calls.slice(b4).filter(c => c.fn === "withdraw");
  check(w.length === 1 && w[0].body.name === "R1" && calls.slice(b4).some(c => c.fn === "day_sheet"), "AC-20 Take it back calls withdraw once with the request name, then reloads the day");

  console.log("### punch fix simplify QA JS test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.log(e && e.stack || e); process.exit(1); });
