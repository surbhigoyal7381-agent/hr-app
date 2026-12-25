/* ALV-789 (slice 207): On Duty, Work From Home, Field Work and Training take the two times of the day, on a one-day
   no-scan Absent day. Asserts what is SENT (the reason and both times, never In or Out) and the refusal beside the
   button (words, focus, no toast), not only what is drawn. Sentences are the design's (01b-ux-design.md). */

const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const check = (c, m) => { c ? pass++ : fail++; console.log((c ? "  PASS  " : "  FAIL  ") + m); };

const calls = [];
let REFUSE = null;
let NETFAIL = false;
const REASONS = [
  { value: "Marked Absent by Mistake", help: "The day shows as absent but you worked it.", becomes: "Present" },
  { value: "Work From Home", help: "You worked, from somewhere that is not the office.", becomes: "Work From Home" },
  { value: "On Duty", help: "Official work away from your usual place of work.", becomes: "Present" },
  { value: "Field Work", help: "Client visit, site visit or delivery.", becomes: "Present" },
  { value: "Training", help: "A course, workshop or certification.", becomes: "Present" },
  { value: "Other", help: "Anything else.", becomes: "Present" }];
function reply(url, body) {
  const m = /(held_team|attendance_correction|punch_fix|hr_api|inbox_api)\.(\w+)/.exec(url) || [];
  calls.push({ fn: m[2] || "", body });
  if (m[2] === "reasons") return REASONS;
  if (m[2] === "raise_for_report" || m[2] === "raise_correction") return { name: "REQ-1" };
  if (m[2] === "get_inbox") return { total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] };
  return [];
}
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "http://dtc.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => NETFAIL && /raise_correction/.test(String(url)) ? Promise.reject(new TypeError("Failed to fetch")) : REFUSE
      ? Promise.resolve({ ok: false, status: 417, json: () => Promise.resolve({ exc_type: "ValidationError",
          _server_messages: JSON.stringify([JSON.stringify({ message: REFUSE })]) }), text: () => Promise.resolve("") })
      : Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message: reply(String(url), opts && opts.body) }), text: () => Promise.resolve("") });
    w.frappe = { call: () => Promise.resolve({ message: [] }), csrf_token: "x", boot: { user: { full_name: "Meera Rao" } },
                 session: { user: "meera@example.com" }, ui: {}, _messages: {} };
  },
});
const { window } = dom;
const doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const byId = (root, id) => [...root.querySelectorAll("*")].find(e => e.id === id) || null;
const txt = el => (el ? el.textContent.replace(/\s+/g, " ").trim() : "");
const toasts = () => [...doc.querySelectorAll("#toast-wrap .toast")].map(t => t.textContent);
const sentBody = fn => { const c = calls.filter(x => x.fn === fn).pop(); if (!c) return null; const b = JSON.parse(c.body || "{}"); return b.args || b; };
const count = fn => calls.filter(x => x.fn === fn).length;
const DAY = { date: "2026-12-11", status: "Absent", attendance: "ATT-1", shift: "G", shift_starts: "09:00", shift_ends: "18:00", punches: [], leave_type: null };

function open(self, day, extra) {
  window.acState.reasons = REASONS;
  window.acState.employee = "E1";
  window.acState.data = self
    ? { employee: "E1", employee_name: "Meera Rao", is_self: true, can_request: true, days: [] }
    : { employee: "E1", employee_name: "Meera Rao", is_self: false, can_request: true, days: [], needs_tick: false, asker_name: "Arjun Nair" };
  if (extra) Object.assign(window.acState.data, extra);
  window.acPf = window.acPfNew(day.date);
  const host = doc.createElement("div"); host.className = "ac-host";
  host.innerHTML = window.acForm(day);
  doc.querySelectorAll(".ac-host").forEach(h => h.remove());
  doc.body.appendChild(host);
  return host;
}
function choose(host, reason) { const s = byId(host, "ac-reason"); s.value = reason; window.acReasonHelp(); }
function pick(h, m, ap, h2, m2, ap2) {
  window.acAtPick("h", String(h)); window.acAtPick("m", String(m)); window.acAtPick("ap", ap);
  window.acAtPick("h2", String(h2)); window.acAtPick("m2", String(m2)); window.acAtPick("ap2", ap2);
}
const FIX = "Sent to HR.";

(async function run() {
  await settle(100);
  if (!doc.getElementById("toast-wrap")) { const t = doc.createElement("div"); t.id = "toast-wrap"; doc.body.appendChild(t); }
  window._features = { time_24h: false };

  // ── the employee, no-scan one-day request ───────────────────────────────────────────────
  let host = open(true, DAY);
  check(!byId(host, "ac-times").children.length, "S1: no reason chosen, no boxes");
  choose(host, "Other");
  check(!byId(host, "ac-times").children.length, "a reason that is not one of the four, no boxes");
  for (const r of ["On Duty", "Work From Home", "Field Work", "Training"]) {
    choose(host, r);
    check(byId(host, "ac-times").querySelectorAll(".pfx-pick").length === 2, "S2: " + r + " draws two time pickers");
  }
  let t = txt(byId(host, "ac-times"));
  check(/When did you come in\?\s*Required/.test(t) && /When did you leave\?\s*Required/.test(t), "W1 W2 W3: the two questions, each tagged Required");
  check(/HR sees these as times you typed, not scans\./.test(t), "W4: the line under the boxes");
  choose(host, "Work From Home");
  check(/The day would be marked Work From Home\./.test(txt(byId(host, "ac-reason-help"))), "point 3: a Work From Home request says the day would be marked Work From Home");
  choose(host, "On Duty");
  check(/The day would be marked Present\./.test(txt(byId(host, "ac-reason-help"))), "control: On Duty says Present");

  // S3, S5: pick times, switch reason, the picks stay and the green line says what will be recorded
  pick(9, 40, "AM", 6, 15, "PM");
  check(/You came at 9:40 AM\. It will be your IN\. You left at 6:15 PM\. It will be your OUT\./.test(txt(byId(host, "ac-at-says"))), "S5/W16: the green line");
  choose(host, "Field Work");
  check(/You came at 9:40 AM/.test(txt(byId(host, "ac-at-says"))), "S3: switching among the four keeps the picked times");

  // payload: reason and both times, 24-hour, never In or Out, no last day for the person's own request
  byId(host, "ac-explain").value = "Client visit, Noida";
  window.acSubmit("2026-12-11"); await settle(250);
  const b = sentBody("raise_correction");
  check(b && b.reason === "Field Work" && b.missing_time === "09:40" && b.missing_time_2 === "18:15" && b.from_date === "2026-12-11"
        && b.explanation === "Client visit, Noida" && !("missing_log" in b) && !("to_date" in b),
        "the call carries the reason and both times, never In or Out (body: " + JSON.stringify(b) + ")");
  check(toasts().some(x => x === FIX), "after a good send the existing toast says Sent to HR.");

  // S6: one time missing -> words beside the button, focus moves, nothing sent, no toast
  host = open(true, DAY); choose(host, "On Duty");
  window.acAtPick("h", "9"); window.acAtPick("m", "40");
  const before = count("raise_correction");
  byId(host, "ac-explain").value = "x";
  window.acSubmit("2026-12-11"); await settle(120);
  let ref = byId(host, "ac-refusal");
  check(count("raise_correction") === before, "S6: nothing is sent when a time is missing");
  check(txt(ref) === "Add when you came in and when you left." && ref.style.display !== "none", "S6/W8: the sentence is beside the button (said: " + txt(ref) + ")");
  check(doc.activeElement === ref, "S6: focus moved to the sentence");
  check(!toasts().some(x => /Add when/.test(x)), "S6: no toast carries the message");
  check(!byId(host, "ac-send").disabled, "Send is never greyed");

  // D3 (tester): the box looks optional but the server wants words with a timed request. Said first, nothing sent.
  host = open(true, DAY); choose(host, "On Duty");
  pick(9, 40, "AM", 6, 15, "PM");
  byId(host, "ac-explain").value = "  ";
  window.acSubmit("2026-12-11"); await settle(120);
  check(count("raise_correction") === before, "D3: nothing is sent when the reason is empty");
  check(txt(byId(host, "ac-refusal")) === "Say why, so HR can decide. A reason is needed on every request."
        && doc.activeElement === byId(host, "ac-refusal") && !byId(host, "ac-send").disabled, "D3: the server's sentence beside the button, focus there, Send not greyed");

  // R3 (reviewer): a lost connection on a timed request must still say something (the product's usual words).
  host = open(true, DAY); choose(host, "On Duty");
  pick(9, 40, "AM", 6, 15, "PM");
  byId(host, "ac-explain").value = "Client visit";
  NETFAIL = true; const toastsBefore = toasts().length;
  window.acSubmit("2026-12-11"); await settle(250);
  NETFAIL = false;
  check(toasts().length > toastsBefore && toasts().slice(toastsBefore).some(x => /reach|connection|Could not/i.test(x)),
        "R3: a lost connection with times says so in a message (said: " + JSON.stringify(toasts().slice(toastsBefore)) + ")");

  // R5 (reviewer): under the Manager only rule a timed request goes to the manager AND HR: say that, not "nothing changes until <manager> says yes".
  const RT = { say: "Nothing changes until Asha Verma says yes.", button: "Send to Asha Verma", sent: "Sent. It is with Asha Verma." };
  const RTP = { say: "Asha Verma clears it first, then HR decides. Nothing changes until HR says yes.", button: "Send to Asha Verma", sent: "Sent. It is with Asha Verma." };
  host = open(true, DAY, { route: RT, route_punch: RTP });
  check(txt(byId(host, "ac-route")) === RT.say, "R5: with no boxes the grey line is the no-time route");
  choose(host, "On Duty");
  check(txt(byId(host, "ac-route")) === RTP.say, "R5: with the boxes the grey line is the typed-time route (said: " + txt(byId(host, "ac-route")) + ")");
  choose(host, "Other");
  check(txt(byId(host, "ac-route")) === RT.say, "R5: and it goes back when the boxes go");

  // S7: left before came in, said live and on Send
  host = open(true, DAY); choose(host, "On Duty");
  pick(6, 15, "PM", 9, 40, "AM");
  check(/You left before you came in\. Check the two times\./.test(txt(byId(host, "ac-at-says"))) && byId(host, "ac-at-says").className.indexOf("bad") >= 0, "S7/W10: out before in is said live");
  byId(host, "ac-explain").value = "x";
  window.acSubmit("2026-12-11"); await settle(120);
  check(count("raise_correction") === before && txt(byId(host, "ac-refusal")) === "You left before you came in. Check the two times.", "S7: and on Send, nothing sent");

  // S8: same two times; outside the shift's window (employee only, from the server's day sheet)
  host = open(true, DAY); choose(host, "On Duty");
  pick(9, 40, "AM", 9, 40, "AM");
  check(/The two times are the same\. Pick when you came in, and when you left\./.test(txt(byId(host, "ac-at-says"))), "S8/W17: same two times");
  window.acPf = { date: "2026-12-11", data: { no_punch: true, window: { from: 300, to: 1320 } } };
  pick(4, 0, "AM", 6, 15, "PM");
  check(/4:00 AM is outside the shift.s punch window, which runs 5:00 AM to 10:00 PM\. Enter the time you really came in or left\./.test(txt(byId(host, "ac-at-says"))), "S8/W18: outside the window");

  // the day sheet says it is not a no-scan day: the boxes go
  window.acPf = { date: "2026-12-11", data: { no_punch: false } };
  window.acReasonHelp();
  check(!byId(host, "ac-times").children.length, "the server's day sheet outranks the guess: no_punch false, no boxes");

  // R2 (reviewer): a day HR marked by hand, or a final slip, is "blocked". The server still takes a no-time request
  // there and refuses times, so no boxes: the person must still be able to ask, with no times.
  host = open(true, DAY); choose(host, "On Duty");
  window.acPf = { date: "2026-12-11", data: { no_punch: true, blocked: "hand", blocked_text: "HR marked this day by hand." } };
  window.acReasonHelp();
  check(!byId(host, "ac-times").children.length, "R2: a blocked day shows no time boxes");
  byId(host, "ac-explain").value = "Client visit";
  const beforeR2 = count("raise_correction");
  window.acSubmit("2026-12-11"); await settle(200);
  const r2 = sentBody("raise_correction");
  check(count("raise_correction") === beforeR2 + 1 && r2.reason === "On Duty" && !("missing_time" in r2) && !("missing_time_2" in r2),
        "R2: and the no-time request still goes, with no times (body: " + JSON.stringify(r2) + ")");

  // S9: night shift
  const NIGHT = Object.assign({}, DAY, { shift_starts: "22:00", shift_ends: "06:00" });
  host = open(true, NIGHT); choose(host, "Field Work");
  window.acPf = { date: "2026-12-11", data: { no_punch: true, window: { from: 1200, to: 1920 } } };
  pick(10, 5, "PM", 5, 55, "AM");
  check(/5:55 AM is on the next day\./.test(txt(byId(host, "ac-at-says"))) && byId(host, "ac-at-says").className.indexOf("bad") < 0, "S9/W12: 5:55 AM after a 10:05 PM start is accepted and said to be the next day");
  byId(host, "ac-explain").value = "Night delivery";
  window.acSubmit("2026-12-11"); await settle(250);
  const nb = sentBody("raise_correction");
  check(nb && nb.missing_time === "22:05" && nb.missing_time_2 === "05:55", "night shift: the typed order is sent as typed (" + JSON.stringify(nb && [nb.missing_time, nb.missing_time_2]) + ")");

  // S11: a day with scans: the full list, no boxes
  const SCANNED = Object.assign({}, DAY, { status: "Present", punches: [{ at: "09:00", log_type: "IN" }, { at: "17:30", log_type: "OUT" }] });
  host = open(true, SCANNED); choose(host, "On Duty");
  check(!byId(host, "ac-times").children.length, "S11: a day with scans shows no boxes");
  // and not for a person with no shift
  host = open(true, Object.assign({}, DAY, { shift: null, shift_starts: null, shift_ends: null })); choose(host, "On Duty");
  check(!byId(host, "ac-times").children.length, "S16: no shift, no boxes");

  // server refusal with times: shown beside the button, no toast
  host = open(true, DAY); choose(host, "On Duty"); pick(9, 40, "AM", 6, 15, "PM"); byId(host, "ac-explain").value = "x";
  REFUSE = "4:00 AM is outside the shift's punch window, which runs 5:00 AM to 10:00 PM. Enter the time you really came in or left.";
  window.acSubmit("2026-12-11"); await settle(250);
  REFUSE = null;
  check(/outside the shift's punch window/.test(txt(byId(host, "ac-refusal"))) && !toasts().some(x => /outside the shift/.test(x)), "a server refusal with times stays beside the button and makes no toast");

  // ── the manager for a direct report ──────────────────────────────────────────────────────
  host = open(false, DAY); choose(host, "On Duty");
  t = txt(byId(host, "ac-times"));
  check(/When did Meera come in\?\s*Required/.test(t) && /When did Meera leave\?\s*Required/.test(t) && /HR sees these as times you typed for Meera, not scans\./.test(t), "S12/W5 W6 W7: the manager's questions name the person");
  window.acAtPick("h", "9"); window.acAtPick("m", "40");
  byId(host, "ac-explain").value = "She told me by phone";
  window.acSubmit("2026-12-11"); await settle(120);
  check(txt(byId(host, "ac-refusal")) === "Add when Meera came in and when Meera left.", "W9: the manager's missing-time sentence");

  pick(6, 15, "PM", 9, 40, "AM");
  check(/Meera left before coming in\. Check the two times\./.test(txt(byId(host, "ac-at-says"))), "W11: the manager's out-before-in sentence");
  pick(9, 40, "AM", 6, 15, "PM");
  check(/Meera came at 9:40 AM\. It will be Meera.s IN\. Meera left at 6:15 PM\. It will be Meera.s OUT\./.test(txt(byId(host, "ac-at-says"))), "the manager's green line is third person");
  window.acSubmit("2026-12-11"); await settle(250);
  const mb = sentBody("raise_for_report");
  check(mb && mb.employee === "E1" && mb.reason === "On Duty" && mb.missing_time === "09:40" && mb.missing_time_2 === "18:15" && mb.to_date === "2026-12-11"
        && !("missing_log" in mb), "the manager's call carries the report, the reason, the one day and both times (body: " + JSON.stringify(mb) + ")");

  // S13: Last day moved on -> the boxes go, the note comes, and no times are sent
  host = open(false, DAY); choose(host, "On Duty");
  pick(9, 40, "AM", 6, 15, "PM");
  const last = byId(host, "ac-last"); last.value = "2026-12-13"; window.bkLast("ac", "2026-12-11");
  check(byId(host, "ac-times").querySelectorAll(".pfx-pick").length === 0
        && byId(host, "ac-times").innerHTML.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim() === "No times for several days. They may stay held. For hours, send one day at a time.", "S13/W13 W14: several days show the note and no boxes (said: " + txt(byId(host, "ac-times")) + ")");
  choose(host, "On Duty");
  byId(host, "ac-explain").value = "Client visits all week";
  window.acSubmit("2026-12-11"); await settle(250);
  const sb = sentBody("raise_for_report");
  check(sb && sb.to_date === "2026-12-13" && !("missing_time" in sb) && !("missing_time_2" in sb), "several days: the request goes with no times (body: " + JSON.stringify(sb) + ")");
  last.value = "2026-12-11"; window.bkLast("ac", "2026-12-11"); choose(host, "On Duty");
  check(byId(host, "ac-times").querySelectorAll(".pfx-pick").length === 2, "moving the last day back brings the boxes back");

  // ── HR's card: the reason in the first line, the typed times in the facts (no code change) ─
  const card = window.apRowHtml("att", { employee_name: "Meera Rao", reason: "On Duty", from_date: "2026-12-11", to_date: "2026-12-11", punch_fix: true,
    explanation: "Client visit, Noida", card: { now: { punches: [], status: "Absent", hours: 0 }, asks: [{ time: "09:40", log_type: "IN" }, { time: "18:15", log_type: "OUT" }],
      after: { status: "Present", hours: 8.6, punches: [{ time: "09:40", m: 580 }, { time: "18:15", m: 1095 }] } } });
  const cd = doc.createElement("div"); cd.innerHTML = card;
  check(/Meera Rao · On Duty/.test(txt(cd)) && /Asks to add 9:40 AM as IN, 6:15 PM as OUT/.test(txt(cd)) && /typed by the employee, not scanned/.test(txt(cd)), "HR's card shows the reason and the typed times (drew: " + txt(cd).slice(0, 200) + ")");

  // F1 (owner, 24 Dec 2026): a timed request asks for proof when EITHER proof switch is on (the page says it as the server does).
  host = open(true, DAY); choose(host, "On Duty");
  pick(9, 40, "AM", 6, 15, "PM");
  byId(host, "ac-explain").value = "Client visit";
  window.acState.data.proof_fix = false; window.acState.data.proof_away = true;
  const beforeProof = count("raise_correction");
  window.acSubmit("2026-12-11"); await settle(120);
  check(count("raise_correction") === beforeProof && /Your company needs proof for this fix\./.test(txt(byId(host, "ac-refusal"))),
        "F1: with the held-day switch on and no file, a timed request is said to need proof and nothing is sent (said: " + txt(byId(host, "ac-refusal")) + ")");
  window.acState.data.proof_away = false;
  window.acSubmit("2026-12-11"); await settle(250);
  check(count("raise_correction") === beforeProof + 1, "F1 control: with neither switch on the same request is sent");

  // N1 (architect, 24 Dec): the file box says what Send will say. Only the held-day switch on: required while the boxes show.
  host = open(true, DAY);
  window.acState.data.proof_fix = false; window.acState.data.proof_away = true;
  if (byId(host, "ac-file")) window.evInit("ac-file", "dayfix", {required: false});   /* what the page's own render does with proof_fix */
  choose(host, "On Duty");
  check(/Required/.test(txt(byId(host, "ac-file"))) && !/Attaching one is your choice/.test(txt(byId(host, "ac-file"))),
        "N1: with the time boxes showing and only the held-day switch on, the file box says proof is required (said: " + txt(byId(host, "ac-file")).slice(0, 120) + ")");
  choose(host, "Other");
  check(/Attaching one is your choice/.test(txt(byId(host, "ac-file"))), "N1 control: with no time boxes the box follows the ordinary switch (optional)");

  // N2 (architect, 24 Dec): after "Say why" the next send that loses the connection shows the lost-connection message, not the old line.
  host = open(true, DAY); choose(host, "On Duty");
  pick(9, 40, "AM", 6, 15, "PM");
  byId(host, "ac-explain").value = "";
  window.acSubmit("2026-12-11"); await settle(120);
  check(/Say why/.test(txt(byId(host, "ac-refusal"))), "N2 set-up: the old red line is there");
  byId(host, "ac-explain").value = "Client visit";
  doc.querySelectorAll("#toast-wrap .toast").forEach(t => t.remove());
  NETFAIL = true; const toastsN2 = 0;
  window.acSubmit("2026-12-11"); await settle(250);
  NETFAIL = false;
  check(!/Say why/.test(txt(byId(host, "ac-refusal"))) && toasts().slice(toastsN2).some(x => /reach|connection|Could not/i.test(x)),
        "N2: the old line is gone and the lost-connection message shows (line: " + JSON.stringify(txt(byId(host, "ac-refusal"))) + ", toasts: " + JSON.stringify(toasts().slice(toastsN2)) + ")");

  // Owner, 25 Dec 2026: none of the four reasons can be started for today. The page stops it up front.
  const AWAY4 = ["Work From Home", "On Duty", "Field Work", "Training"], TODAY_LINE = "Today is not marked yet. Send this tomorrow, with both times.";
  const offered = h => [...byId(h, "ac-reason").options].map(o => o.value);
  for (const self of [true, false]) {
    const who = self ? "employee" : "manager";
    host = open(self, Object.assign({}, DAY, { today: true }));
    check(AWAY4.every(r => !offered(host).includes(r)) && offered(host).includes("Other"),
          "TODAY (" + who + "): the four reasons are not offered and the others still are (offered: " + offered(host).join(", ") + ")");
    check(txt(byId(host, "ac-today")) === TODAY_LINE && !byId(host, "ac-today").hidden, "TODAY (" + who + "): the line is visible straight away, before anything is filled");
    host = open(self, DAY);
    check(AWAY4.every(r => offered(host).includes(r)) && byId(host, "ac-today").hidden, "TODAY control (" + who + "): another day offers the four and hides the line");
  }
  // a manager's several days that end today
  host = open(false, DAY, { days: [Object.assign({}, DAY, { date: "2026-12-12" }), Object.assign({}, DAY, { date: "2026-12-13", today: true })] });
  byId(host, "ac-last").value = "2026-12-13"; window.bkLast("ac", "2026-12-11");
  check(AWAY4.every(r => !offered(host).includes(r)) && !byId(host, "ac-today").hidden, "TODAY (range): a range that ends today leaves the four out and shows the line");
  byId(host, "ac-last").value = "2026-12-12"; window.bkLast("ac", "2026-12-11");
  check(AWAY4.every(r => offered(host).includes(r)) && byId(host, "ac-today").hidden, "TODAY (range) control: a range that ends before today offers them again");

  // T1(a): the side-menu Attendance Request page, from the browser's own clock (it has no server date)
  const arOffered = () => [...byId(doc, "ar-reason").options].filter(o => !o.hidden && !o.disabled).map(o => o.value);
  window.loadAttReqPanel();
  const arSet = (f, t) => { byId(doc, "ar-from-date").value = f; byId(doc, "ar-to-date").value = t; byId(doc, "ar-to-date").onchange(); };
  const arToday = window.localToday();
  arSet(arToday, arToday);
  check(AWAY4.every(r => !arOffered().includes(r)) && arOffered().includes("Other") && arOffered().includes("Outdoor Work"),
        "TODAY (Attendance Request page): dates that include today leave the four out and keep the rest (offered: " + arOffered().join(", ") + ")");
  check(txt(byId(doc, "ar-today")) === TODAY_LINE && !byId(doc, "ar-today").hidden, "TODAY (Attendance Request page): the line is visible straight away");
  arSet("2020-01-01", arToday);
  check(AWAY4.every(r => !arOffered().includes(r)) && !byId(doc, "ar-today").hidden, "TODAY (Attendance Request page): a range that ends today is the same");
  arSet("2020-01-01", "2020-01-02");
  check(AWAY4.every(r => arOffered().includes(r)) && byId(doc, "ar-today").hidden, "TODAY control (Attendance Request page): other days offer the four and hide the line");
  byId(doc, "ar-reason").value = "On Duty"; arSet(arToday, arToday);
  check(byId(doc, "ar-reason").value === "", "TODAY (Attendance Request page): a chosen away reason is cleared when the dates move onto today");

  // T1(b): the several-people form
  const bkHost = doc.createElement("div"); bkHost.id = "tr-body"; doc.body.appendChild(bkHost);
  window.acState.reasons = REASONS;
  const bkOffered = () => [...byId(doc, "bk-reason").options].map(o => o.value);
  const bkToday = window.bkIso(new Date());
  window.bk.first = window.bk.last = bkToday; window.bk.reason = "On Duty"; window.bk.data = { rows: [], total: 0 };
  window.bkRender();
  check(AWAY4.every(r => !bkOffered().includes(r)) && bkOffered().includes("Marked Absent by Mistake"),
        "TODAY (several people): a range that ends today leaves the four out and keeps the rest (offered: " + bkOffered().join(", ") + ")");
  check(txt(byId(doc, "bk-today")) === TODAY_LINE && !byId(doc, "bk-today").hidden && window.bk.reason === "", "TODAY (several people): the line shows at once and a chosen away reason is cleared");
  window.bk.first = window.bk.last = "2020-01-01"; window.bkRender();
  check(AWAY4.every(r => bkOffered().includes(r)) && byId(doc, "bk-today").hidden, "TODAY control (several people): other days offer the four and hide the line");

  console.log("### away times DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
