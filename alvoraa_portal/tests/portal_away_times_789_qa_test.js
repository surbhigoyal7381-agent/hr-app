/* ALV-789 (slice 207), independent QA round, written by the test engineer and not the author of the form.
   Asserts what the page SENDS (the exact keys, per reason, per door), the 12-hour and 24-hour clocks, what a changed
   reason does to times already picked, a double press, a name that carries markup, and the words of the design table
   compared in full, not by pattern. */

const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const check = (c, m) => { c ? pass++ : fail++; console.log((c ? "  PASS  " : "  FAIL  ") + m); };

const calls = [];
let REFUSE = null, HOLD = 0;
const REASONS = ["Marked Absent by Mistake", "Work From Home", "On Duty", "Field Work", "Training", "Other"].map(v =>
  ({ value: v, help: "Help for " + v + ".", becomes: v === "Work From Home" ? "Work From Home" : "Present" }));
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
    w.fetch = (url, opts) => REFUSE
      ? Promise.resolve({ ok: false, status: 417, json: () => Promise.resolve({ exc_type: "ValidationError",
          _server_messages: JSON.stringify([JSON.stringify({ message: REFUSE })]) }), text: () => Promise.resolve("") })
      : new Promise(r => setTimeout(() => r({ ok: true, status: 200, json: () => Promise.resolve({ message: reply(String(url), opts && opts.body) }), text: () => Promise.resolve("") }), HOLD));
    w.frappe = { call: () => Promise.resolve({ message: [] }), csrf_token: "x", boot: { user: { full_name: "Meera Rao" } },
                 session: { user: "meera@example.com" }, ui: {}, _messages: {} };
  },
});
const { window } = dom;
const doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const byId = (root, id) => [...root.querySelectorAll("*")].find(e => e.id === id) || null;
const txt = el => (el ? el.textContent.replace(/\s+/g, " ").trim() : "");
const sent = fn => calls.filter(x => x.fn === fn).map(c => { const b = JSON.parse(c.body || "{}"); return b.args || b; });
const count = fn => calls.filter(x => x.fn === fn).length;
const DAY = { date: "2026-12-11", status: "Absent", attendance: "ATT-1", shift: "G", shift_starts: "09:00", shift_ends: "18:00", punches: [], leave_type: null };
const waitFor = async (fn, n) => { for (let i = 0; i < 80 && count(fn) <= n; i++) await settle(25); await settle(30); };
const keys = o => Object.keys(o).sort().join(",");

function open(self, day, name) {
  window.acState.reasons = REASONS;
  window.acState.employee = "E1";
  window.acState.data = self
    ? { employee: "E1", employee_name: name || "Meera Rao", is_self: true, can_request: true, days: [] }
    : { employee: "E1", employee_name: name || "Meera Rao", is_self: false, can_request: true, days: [], needs_tick: false, asker_name: "Arjun Nair" };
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

(async function run() {
  await settle(100);
  if (!doc.getElementById("toast-wrap")) { const t = doc.createElement("div"); t.id = "toast-wrap"; doc.body.appendChild(t); }
  window._features = { time_24h: false };

  // 1. the employee's payload, one by one, exact keys
  for (const r of ["On Duty", "Work From Home", "Field Work", "Training"]) {
    const host = open(true, DAY); choose(host, r); pick(9, 40, "AM", 6, 15, "PM");
    byId(host, "ac-explain").value = "Why " + r;
    const n = count("raise_correction");
    window.acSubmit("2026-12-11"); await waitFor("raise_correction", n);
    const b = sent("raise_correction")[n];
    check(b && keys(b) === "explanation,file_id,from_date,missing_time,missing_time_2,reason" && b.reason === r && b.missing_time === "09:40" && b.missing_time_2 === "18:15",
          "own payload for " + r + ": exactly reason, explanation, from_date, file_id, two times (" + (b && keys(b)) + ")");
  }

  // 2. the manager's payload, one by one
  for (const r of ["On Duty", "Work From Home", "Field Work", "Training"]) {
    const host = open(false, DAY); choose(host, r); pick(9, 40, "AM", 6, 15, "PM");
    byId(host, "ac-explain").value = "Why " + r;
    const n = count("raise_for_report");
    window.acSubmit("2026-12-11"); await waitFor("raise_for_report", n);
    const b = sent("raise_for_report")[n];
    check(b && keys(b) === "employee,explanation,from_date,missing_time,missing_time_2,reason,to_date" && b.employee === "E1" && b.to_date === b.from_date && b.reason === r,
          "manager payload for " + r + " (" + (b && keys(b)) + ")");
  }

  // 3. the clocks: 12 AM / 12 PM edges, and the 24-hour setting
  let host = open(true, DAY); choose(host, "On Duty"); pick(12, 5, "PM", 12, 55, "PM"); byId(host, "ac-explain").value = "x";
  let n = count("raise_correction"); window.acSubmit("2026-12-11"); await waitFor("raise_correction", n);
  let b = sent("raise_correction")[n];
  check(b && b.missing_time === "12:05" && b.missing_time_2 === "12:55", "12:05 PM and 12:55 PM go as 12:05 and 12:55 (" + JSON.stringify(b && [b.missing_time, b.missing_time_2]) + ")");
  host = open(true, DAY); choose(host, "On Duty"); pick(12, 5, "AM", 12, 55, "AM"); byId(host, "ac-explain").value = "x";
  n = count("raise_correction"); window.acSubmit("2026-12-11"); await waitFor("raise_correction", n);
  b = sent("raise_correction")[n];
  check(b && b.missing_time === "00:05" && b.missing_time_2 === "00:55", "12:05 AM and 12:55 AM go as 00:05 and 00:55 (" + JSON.stringify(b && [b.missing_time, b.missing_time_2]) + ")");
  window._features = { time_24h: true };
  host = open(true, DAY); choose(host, "On Duty");
  check(byId(host, "ac-times").querySelectorAll("select[aria-label='AM or PM']").length === 0 && byId(host, "ac-times").querySelectorAll("select[aria-label='Hour']")[0].options.length === 25,
        "24-hour setting: no AM / PM list, hours 0 to 23");
  window.acAtPick("h", "9"); window.acAtPick("m", "40"); window.acAtPick("h2", "18"); window.acAtPick("m2", "15"); byId(host, "ac-explain").value = "x";
  n = count("raise_correction"); window.acSubmit("2026-12-11"); await waitFor("raise_correction", n);
  b = sent("raise_correction")[n];
  check(b && b.missing_time === "09:40" && b.missing_time_2 === "18:15", "24-hour setting: 9 and 18 go as 09:40 and 18:15");
  window._features = { time_24h: false };

  // 4. times picked, then the reason is changed to one that is not the four: no boxes, no times sent
  host = open(true, DAY); choose(host, "On Duty"); pick(9, 40, "AM", 6, 15, "PM"); choose(host, "Other");
  check(!byId(host, "ac-times").children.length, "changing to Other removes the boxes");
  byId(host, "ac-explain").value = "x"; n = count("raise_correction"); window.acSubmit("2026-12-11"); await waitFor("raise_correction", n);
  b = sent("raise_correction")[n];
  check(b && b.reason === "Other" && !("missing_time" in b) && !("missing_time_2" in b), "and a stale pick is not sent with Other (" + JSON.stringify(b) + ")");
  choose(host, ""); check(!byId(host, "ac-times").children.length, "back to 'Choose a reason' hides the boxes");

  // 5. a double press sends once
  HOLD = 200;
  host = open(true, DAY); choose(host, "Training"); pick(9, 40, "AM", 6, 15, "PM"); byId(host, "ac-explain").value = "x";
  n = count("raise_correction"); window.acSubmit("2026-12-11"); window.acSubmit("2026-12-11"); await settle(500);
  check(count("raise_correction") - n === 1, "two quick presses make one call (" + (count("raise_correction") - n) + ")");
  HOLD = 0;

  // 6. which days get boxes at all
  const none = (d, why) => { const h = open(true, d); choose(h, "On Duty"); check(!byId(h, "ac-times").children.length, "no boxes: " + why); };
  none(Object.assign({}, DAY, { status: "Present" }), "day already Present");
  none(Object.assign({}, DAY, { status: "Held" }), "day Held");
  none(Object.assign({}, DAY, { leave_type: "Casual Leave" }), "day on leave");
  none(Object.assign({}, DAY, { attendance: null }), "day not marked yet");
  none(Object.assign({}, DAY, { punches: [{ at: "09:00", log_type: "IN" }] }), "day with one scan");
  const h2 = open(true, Object.assign({}, DAY, { punches: [{ at: "09:00", log_type: "IN", set_aside: true }] })); choose(h2, "On Duty");
  check(byId(h2, "ac-times").querySelectorAll(".pfx-pick").length === 2, "a scan set aside does not count: boxes shown (the server counts the same way)");

  // 7. D3 (fixed): no reason written, times chosen, own request -> stopped on the page, in the server's sentence, nothing sent
  host = open(true, DAY); choose(host, "On Duty"); pick(9, 40, "AM", 6, 15, "PM"); byId(host, "ac-explain").value = "   ";
  n = count("raise_correction"); window.acSubmit("2026-12-11"); await settle(200);
  const rf = byId(host, "ac-refusal");
  check(count("raise_correction") === n, "D3: an own timed request with no words sends nothing");
  check(txt(rf) === "Say why, so HR can decide. A reason is needed on every request." && rf.style.display !== "none" && doc.activeElement === rf, "D3: the server's sentence beside the button, focus on it (said: " + txt(rf) + ")");
  check(!byId(host, "ac-send").disabled, "D3: Send is not greyed");
  byId(host, "ac-explain").value = "Client visit"; n = count("raise_correction"); window.acSubmit("2026-12-11"); await waitFor("raise_correction", n);
  check(count("raise_correction") === n + 1, "D3 control: the same form with words goes");
  // the manager's own form: an empty reason was already stopped (existing toast), no times sent
  host = open(false, DAY); choose(host, "On Duty"); pick(9, 40, "AM", 6, 15, "PM"); byId(host, "ac-explain").value = "";
  const k0 = count("raise_for_report"); window.acSubmit("2026-12-11"); await settle(200);
  check(count("raise_for_report") === k0, "manager with no reason: nothing sent (existing rule)");

  // 8. a name that carries markup must not be written into the page as markup
  window._features = { time_24h: false };
  host = open(false, DAY, "<img/src=x/onerror=window.__owned=1> Rao"); choose(host, "On Duty");
  pick(6, 15, "PM", 9, 40, "AM");
  check(!window.__owned && !byId(host, "ac-at-says").querySelector("img"), "markup in the person's name does not become an element in the order-of-times line");
  window.acAtPick("h2", "6"); window.acAtPick("m2", "15"); window.acAtPick("ap2", "PM"); window.acAtPick("h", "6"); window.acAtPick("m", "15"); window.acAtPick("ap", "PM");
  check(!byId(host, "ac-at-says").querySelector("img"), "nor in the same-times line");
  choose(host, "Field Work");   // switching reason redraws the boxes with the red line already in them
  check(!byId(host, "ac-at-says").querySelector("img"), "nor when the boxes are redrawn with a red line in them");
  window.acAtPick("h", "9"); window.acAtPick("m", "40"); window.acAtPick("ap", "AM");
  check(!byId(host, "ac-at-says").querySelector("img"), "nor in the green line");

  // 8b. decision 3: nothing is pre-filled
  host = open(true, DAY); choose(host, "On Duty");
  const sels = [...byId(host, "ac-times").querySelectorAll("select")];
  check(sels.length === 6 && sels.filter(x => x.getAttribute("aria-label") !== "AM or PM").every(x => x.value === ""), "decision 3: the four hour and minute lists start empty (" + sels.map(x => x.value).join(",") + ")");

  // 9. every sentence of the design table, compared in full
  host = open(true, DAY); choose(host, "On Duty");
  const T = byId(host, "ac-times");
  const lines = [...T.querySelectorAll("p")].map(txt);
  check(JSON.stringify(lines) === JSON.stringify(["When did you come in?Required", "When did you leave?Required", "HR sees these as times you typed, not scans."]) ||
        JSON.stringify(lines) === JSON.stringify(["When did you come in? Required", "When did you leave? Required", "HR sees these as times you typed, not scans."]), "W1 W2 W3 W4 exact (" + JSON.stringify(lines) + ")");
  host = open(false, DAY); choose(host, "On Duty");
  const L = [...byId(host, "ac-times").querySelectorAll("p")].map(txt).map(s => s.replace("Required", " Required").replace(/\s+/g, " ").trim());
  check(JSON.stringify(L) === JSON.stringify(["When did Meera come in? Required", "When did Meera leave? Required", "HR sees these as times you typed for Meera, not scans."]), "W5 W6 W7 exact (" + JSON.stringify(L) + ")");
  const last = byId(host, "ac-last"); last.value = "2026-12-12"; window.bkLast("ac", "2026-12-11");
  check(byId(host, "ac-times").innerHTML.replace(/<br\s*\/?>/g, "|").replace(/<[^>]+>/g, "") === "No times for several days. They may stay held.|For hours, send one day at a time.", "W13 W14 exact");

  // 10. a manager's several days with Work From Home etc. goes with no times, and keys are the old ones
  for (const r of ["Work From Home", "Field Work", "Training"]) {
    const h = open(false, DAY); choose(h, r); const l = byId(h, "ac-last"); l.value = "2026-12-14"; window.bkLast("ac", "2026-12-11");
    byId(h, "ac-explain").value = "week"; const k = count("raise_for_report"); window.acSubmit("2026-12-11"); await waitFor("raise_for_report", k);
    const body = sent("raise_for_report")[k];
    check(body && keys(body) === "employee,explanation,from_date,reason,to_date" && body.to_date === "2026-12-14", "several days " + r + ": the old five keys and the range (" + (body && keys(body)) + ")");
  }

  // 11. round 3, owner decision "ask for proof if either switch is on": the page says what the server says.
  //     (fix, away) are the two figures month() gives the page. away is true when EITHER switch is on, so (T,F) never happens.
  const proofSays = h => txt(byId(h, "ac-refusal"));
  for (const [fix, away, timedAsked] of [[false, false, false], [false, true, true], [true, true, true]]) {
    const h = open(true, DAY); choose(h, "On Duty"); pick(9, 40, "AM", 6, 15, "PM");
    byId(h, "ac-explain").value = "Client visit";
    window.acState.data.proof_fix = fix; window.acState.data.proof_away = away;
    const n = count("raise_correction");
    window.acSubmit("2026-12-11"); await waitFor("raise_correction", timedAsked ? n + 5 : n);
    if (timedAsked) check(count("raise_correction") === n && /needs proof/.test(proofSays(h)), "proof, timed, ordinary=" + fix + " either=" + away + ": nothing sent, said first (" + proofSays(h) + ")");
    else check(count("raise_correction") === n + 1, "proof, timed, neither switch: the request goes");
  }
  // a request with no times on the same company follows the ordinary figure alone (a day with a scan has no boxes)
  const DAY_SCAN = Object.assign({}, DAY, { punches: [{ time: "09:00", log_type: "IN" }] });
  for (const [fix, away, asked] of [[false, true, false], [true, true, true]]) {
    const h = open(true, DAY_SCAN); choose(h, "On Duty");
    byId(h, "ac-explain").value = "Client visit";
    window.acState.data.proof_fix = fix; window.acState.data.proof_away = away;
    const n = count("raise_correction");
    window.acSubmit("2026-12-11"); await waitFor("raise_correction", asked ? n + 5 : n);
    check(asked ? (count("raise_correction") === n && /needs proof/.test(proofSays(h))) : count("raise_correction") === n + 1,
          "proof, no times, ordinary=" + fix + " held-day only=" + (away && !fix) + ": " + (asked ? "asked" : "not asked (the ordinary switch alone decides)"));
  }
  // a manager is never asked, whatever the figures say
  { const h = open(false, DAY); choose(h, "On Duty"); pick(9, 40, "AM", 6, 15, "PM"); byId(h, "ac-explain").value = "x";
    window.acState.data.proof_fix = true; window.acState.data.proof_away = true;
    const n = count("raise_for_report"); window.acSubmit("2026-12-11"); await waitFor("raise_for_report", n);
    check(count("raise_for_report") === n + 1, "proof: a manager's timed request is not stopped by the company's proof figures"); }

  // 12. round 4, owner decision 25 Dec 2026: the four reasons cannot be started for today. What the page OFFERS and what it SENDS.
  const FOUR = ["Work From Home", "On Duty", "Field Work", "Training"], TODAY_SAYS = "These reasons can be sent from tomorrow, with both times.";
  const offered = h => [...byId(h, "ac-reason").options].map(o => o.value).filter(Boolean);
  for (const self of [true, false]) {
    const who = self ? "own" : "manager";
    let h = open(self, Object.assign({}, DAY, { today: true }));
    check(FOUR.every(r => !offered(h).includes(r)) && offered(h).includes("Other"), "T-page " + who + " today: the four are not offered, the rest are (" + offered(h).join(", ") + ")");
    check(txt(byId(h, "ac-today")) === TODAY_SAYS && !byId(h, "ac-today").hidden, "T-page " + who + " today: the sentence is shown before anything is filled");
    byId(h, "ac-reason").value = "On Duty";   // forced, as a script or a stale form might
    check(byId(h, "ac-reason").value === "", "T-page " + who + " today: the select cannot be set to an away reason");
    byId(h, "ac-explain").value = "x";
    const k = count(self ? "raise_correction" : "raise_for_report");
    window.acSubmit("2026-12-11"); await settle(150);
    check(count(self ? "raise_correction" : "raise_for_report") === k, "T-page " + who + " today: pressing Send with no reason sends nothing");
    byId(h, "ac-reason").value = "Other"; byId(h, "ac-explain").value = "Mispunch";
    window.acSubmit("2026-12-11"); await waitFor(self ? "raise_correction" : "raise_for_report", k);
    const body = sent(self ? "raise_correction" : "raise_for_report")[k];
    check(body && body.reason === "Other" && !("missing_time" in body) && !("missing_time_2" in body), "T-page " + who + " today: another reason still goes, with no away keys (" + JSON.stringify(body) + ")");
    h = open(self, DAY);
    check(FOUR.every(r => offered(h).includes(r)) && byId(h, "ac-today").hidden, "T-page " + who + " another day: all four offered, sentence hidden");
  }
  // a manager's range that starts yesterday and ends today, then moves back to yesterday only
  { const days = [Object.assign({}, DAY, { date: "2026-12-10" }), Object.assign({}, DAY, { date: "2026-12-11", today: true })];
    const h = open(false, days[0], { days }); window.acState.data.days = days; window.acState.data.employee = "E1";
    window.acAT = window.acAtNew(days[0]);
    const last = byId(h, "ac-last"); last.value = "2026-12-11"; window.bkLast("ac", "2026-12-10");
    check(FOUR.every(r => !offered(h).includes(r)) && !byId(h, "ac-today").hidden, "T-page manager range ending today: the four are left out");
    last.value = "2026-12-10"; window.bkLast("ac", "2026-12-10");
    check(FOUR.every(r => offered(h).includes(r)) && byId(h, "ac-today").hidden, "T-page manager range ending yesterday: back again"); }

  console.log("### away times QA DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
