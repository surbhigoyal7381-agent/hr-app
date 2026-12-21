/* Slice alv-punchfix-simplify, release 1: the employee's day panel and HR's card.

   Pins what the page SENDS (never only what it draws): exactly the four keys, the time as one 24-hour
   "HH:MM" on a held day or a JSON list of two on a short day, no punches to set aside, the reason as
   words. Pins the words under the pickers, that the old gap rows and the notice line are gone, and that
   the server's own refusal shows beside the button and keeps what was picked. */

const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const check = (c, m) => (c ? ok(m) : bad(m));

const calls = [];
let REFUSE = null;
const SHIFT = { start: "09:00", end: "18:00", expected: 9 };
const sc = (t, name) => ({ name, time: t, m: +t.slice(0, 2) * 60 + +t.slice(3), log_type: "", source: "Machine", added: false, aside: false, counted: true });
let SHEET = {};
let REVIEW = [];   // to_review answer (the Approvals page reads it)

function reply(url, body) {
  const m = /punch_fix\.(\w+)|attendance_correction\.(\w+)|inbox_api\.(\w+)/.exec(url) || [];
  const fn = m[1] || m[2] || m[3] || "";
  calls.push({ fn, body: body ? JSON.parse(body) : {} });
  if (fn === "day_sheet") return SHEET;
  if (fn === "to_review") return REVIEW;
  if (fn === "get_inbox") return { total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] };
  return {};
}

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://dtc.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => REFUSE && /punch_fix\.send/.test(String(url))
      ? (calls.push({ fn: "send", body: JSON.parse(opts.body) }), Promise.resolve({ ok: false, status: 417, json: () => Promise.resolve({ exc_type: "ValidationError",
          _server_messages: JSON.stringify([JSON.stringify({ message: REFUSE })]) }), text: () => Promise.resolve("") }))
      : Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message: reply(String(url), opts && opts.body) }),
          text: () => Promise.resolve("") });
    w.frappe = { call: () => Promise.resolve({ message: [] }), csrf_token: "x", boot: { user: { full_name: "Emp" } },
                 session: { user: "emp@example.com" }, ui: {}, _messages: {} };
  },
});
const { window } = dom;
const doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const sent = fn => calls.filter(c => c.fn === fn);
const text = () => doc.getElementById("pfx-2026-11-24").textContent.replace(/\s+/g, " ");
const pick = (key, v) => window.acPfPick(key, v);

async function open(sheet) {
  SHEET = sheet;
  let host = doc.getElementById("pfx-2026-11-24");
  if (!host) { host = doc.createElement("div"); host.id = "pfx-2026-11-24"; doc.body.appendChild(host); }
  window.acPfLoad("2026-11-24"); // a different object each time: the page keeps its own state per day
  await settle(30);
}
async function reset() { window.acPf = window.acPfNew(null); const h = doc.getElementById("pfx-2026-11-24"); if (h) h.remove(); }

(async function run() {
  await settle(80);
  window._features = { time_24h: true };   /* ALV-490 release 2: the default is 12-hour; these checks read 24-hour. 12-hour has its own tests in portal_punchfix_release2_test.js */

  // ── a held day with three scans: the missing one is from the middle ──────────────────────
  await open({ date: "2026-11-24", status: "Held", held: true, hours: 0, shift: SHIFT, short_day: false, blocked: null,
               punches: [sc("10:02", "a"), sc("13:05", "b"), sc("20:31", "c")] });
  let t = text();
  check(/One scan is missing\./.test(t) && /for example when you came back from lunch/.test(t), "held day: one scan is missing, with the lunch hint");
  check(doc.querySelectorAll("#pfx-2026-11-24 .pfx-big").length === 1 && /Add missing time/.test(t), "exactly one button: Add missing time");
  check(!/Add a missing punch here|Tap a gap|Set .* aside|Withdraw|Not about a punch|printed on/.test(t), "no gap rows, no tap-to-set-aside, no notice line");

  // ── slice 177: after a manager decline the same button says Raise again ───────────────────
  await reset();
  await open({ date: "2026-11-24", status: "Held", held: true, hours: 0, shift: SHIFT, short_day: false, blocked: null,
               punches: [sc("10:02", "a"), sc("13:05", "b"), sc("20:31", "c")],
               request: { name: "R1", state: "declined", level: { pill: "Not approved by your manager", line: "Reason: not on shift" } } });
  const dt = text(), big = doc.querySelectorAll("#pfx-2026-11-24 .pfx-big");
  check(big.length === 1 && big[0].textContent === "Raise again" && !/Add missing time/.test(dt), "177: a manager-declined punch fix offers one button, Raise again");
  await open({ date: "2026-11-24", status: "Held", held: true, hours: 0, shift: SHIFT, short_day: false, blocked: null,
               punches: [sc("10:02", "a"), sc("13:05", "b"), sc("20:31", "c")], request: { name: "R1", state: "declined", hr_note: "No" } });
  check(/Add missing time/.test(text()) && !/Raise again/.test(text()), "177: an unlevelled HR decline keeps Add missing time");
  await reset();
  await open({ date: "2026-11-24", status: "Held", held: true, hours: 0, shift: SHIFT, short_day: false, blocked: null,
               punches: [sc("10:02", "a"), sc("13:05", "b"), sc("20:31", "c")] });
  window.acPfStep("fix");
  check(doc.querySelectorAll("#pfx-2026-11-24 select").length === 2, "24-hour: two lists (hour, minute), no AM/PM");
  check(doc.querySelectorAll("#pfx-2026-11-24 select")[1].querySelectorAll("option").length === 13, "minutes in 5-minute steps (12 and the blank)");
  check(doc.getElementById("pfx-send").disabled, "Send is off with no time and no reason");
  pick("h", "14"); pick("m", "0");
  check(/You came back after a break at <?b?>?\s*14:00/.test(doc.getElementById("pfx-says").textContent.replace(/\s+/g, " ")) || /You came back after a break at 14:00\. It will be your IN\./.test(doc.getElementById("pfx-says").textContent),
        "words: You came back after a break at 14:00. It will be your IN.");
  check(/20:31 becomes your OUT\./.test(doc.getElementById("pfx-says").textContent) && /Your day: 10:02 to 13:05, 14:00 to 20:31/.test(doc.getElementById("pfx-says").textContent),
        "words: 20:31 becomes your OUT, and Your day: the two pairs");
  check(/was IN/.test(doc.getElementById("pfx-scans").textContent) === true, "the scan that changed says what the machine said (was ...)");
  check(doc.getElementById("pfx-send").disabled, "a good time is not enough: a reason is needed too");
  pick("m", "5");
  pick("h", "13"); pick("m", "5");
  check(/13:05 is your machine scan already\. Pick the time that is missing\./.test(doc.getElementById("pfx-says").textContent), "a time on a machine scan is refused in words");
  check(doc.getElementById("pfx-send").disabled, "and Send stays off");
  pick("h", "14"); pick("m", "0");
  window.acPfWhy("Forgot to scan");
  check(!doc.getElementById("pfx-send").disabled, "a valid time and a reason turn Send on");
  await window.acPfSend();
  await settle(30);
  const s1 = sent("send");
  check(s1.length === 1, "one send call");
  check(JSON.stringify(Object.keys(s1[0].body).sort()) === JSON.stringify(["date", "note", "set_aside", "time"]), "exactly four keys leave the page");
  check(s1[0].body.time === "14:00" && s1[0].body.set_aside === "[]" && s1[0].body.note === "Forgot to scan" && s1[0].body.date === "2026-11-24",
        "the time is one 24-hour string, nothing is set aside, the reason is the words");

  // ── morning IN missing: every scan flips ─────────────────────────────────────────────────
  await reset();
  await open({ date: "2026-11-24", status: "Held", held: true, hours: 0, shift: SHIFT, short_day: false, blocked: null,
               punches: [sc("13:05", "a"), sc("14:00", "b"), sc("20:31", "c")] });
  window.acPfStep("fix"); pick("h", "10"); pick("m", "0");
  const w2 = doc.getElementById("pfx-says").textContent;
  check(/You came at 10:00\. It will be your IN\./.test(w2) && /13:05 becomes your OUT\./.test(w2) && /14:00 becomes your IN\./.test(w2) && /20:31 becomes your OUT\./.test(w2),
        "morning IN: the new time is IN and each scan after it flips");
  check(/Your day: 10:00 to 13:05, 14:00 to 20:31/.test(w2), "morning IN: the day is the two pairs");

  // ── a short day: two questions, two times ────────────────────────────────────────────────
  await reset();
  await open({ date: "2026-11-24", status: "Half Day", held: false, hours: 3, shift: SHIFT, short_day: true, blocked: null,
               punches: [sc("10:00", "a"), sc("13:01", "b")] });
  t = text();
  check(/Your day is short: you worked 3h 1m\./.test(t) && /Add both times/.test(t), "short day: says how long was worked and asks for both times");
  window.acPfStep("fix");
  check(/When did you come back\?/.test(text()) && /When did you leave\?/.test(text()) && doc.querySelectorAll("#pfx-2026-11-24 select").length === 4, "short day: two questions, two pickers");
  pick("h", "14"); pick("m", "0"); pick("h2", "20"); pick("m2", "30");
  const w3 = doc.getElementById("pfx-says").textContent;
  check(/You came back after a break at 14:00\. It will be your IN\./.test(w3) && /You left at 20:30\. It will be your OUT\./.test(w3) && /Your day: 10:00 to 13:01, 14:00 to 20:30/.test(w3),
        "short day: both times in words, and the day's pairs");
  pick("h2", "14"); pick("m2", "0");
  check(/The two times are the same/.test(doc.getElementById("pfx-says").textContent) && doc.getElementById("pfx-send").disabled, "two times within 5 minutes of each other are refused");
  pick("h2", "20"); pick("m2", "30");
  window.acPfWhy("Other");
  check(doc.getElementById("pfx-send").disabled, "Other with no words is not a reason");
  window.acPfOtherText("Machine was dead at lunch");
  check(!doc.getElementById("pfx-send").disabled && /health or family/.test(text()), "Other with words turns Send on, and warns about health details");
  REFUSE = "Two times were already sent for this day. A day is fixed once. If it is still wrong, tell HR.";
  await window.acPfSend(); await settle(40);
  const s2 = sent("send");
  check(s2.length === 2 && s2[1].body.time === JSON.stringify(["14:00", "20:30"]) && s2[1].body.note === "Machine was dead at lunch",
        "short day sends time as the list [\"14:00\",\"20:30\"] and the typed reason");
  check(/Two times were already sent for this day/.test(doc.getElementById("pfx-refusal").textContent) && !doc.getElementById("pfx-refusal").hidden,
        "the server's own refusal shows beside the button");
  check(window.acPf.h === 14 && window.acPf.m2 === 30 && window.acPf.other === "Machine was dead at lunch" && !doc.getElementById("pfx-send").disabled,
        "what was picked and typed stays after a refusal, and Send is on again");
  REFUSE = null;

  // ── SEC-3: a 12-hour pick leaves the page as 24-hour ─────────────────────────────────────
  await reset();
  window._features = { time_24h: false };
  await open({ date: "2026-11-24", status: "Held", held: true, hours: 0, shift: { start: "00:00", end: "23:59", expected: 24 }, short_day: false, blocked: null,
               punches: [sc("09:00", "a")] });
  window.acPfStep("fix");
  check(doc.querySelectorAll("#pfx-2026-11-24 select").length === 3, "12-hour (release 2's setting): three lists with AM/PM");
  window.acPfWhy("Forgot to scan");
  const cases = [["12", "5", "AM", "00:05"], ["12", "5", "PM", "12:05"], ["8", "30", "PM", "20:30"]];
  for (const [h, m, ap, want] of cases) {
    pick("h", h); pick("m", m); pick("ap", ap);
    const before = sent("send").length;
    if (doc.getElementById("pfx-send").disabled) { bad("12-hour " + h + ":" + m + " " + ap + " could not be sent"); continue; }
    await window.acPfSend(); await settle(30);
    const got = sent("send").slice(before)[0];
    check(got && got.body.time === want, "12-hour " + h + ":" + (m.length < 2 ? "0" + m : m) + " " + ap + " is sent as " + want);
    await open(SHEET); window.acPfStep("fix"); window.acPfWhy("Forgot to scan");
  }
  window._features = { time_24h: true };

  // ── waiting, approved, correct day ───────────────────────────────────────────────────────
  await reset();
  await open({ date: "2026-11-24", status: "Half Day", held: false, hours: 3, shift: SHIFT, short_day: true, blocked: null,
               punches: [sc("10:00", "a"), sc("13:01", "b")],
               request: { name: "R1", state: "waiting", sent_at: "11:02", time: "14:00", log_type: "IN", time_2: "20:30", log_type_2: "OUT", note: "Machine was dead", was_filed: false } });
  t = text();
  check(/Waiting for HR/.test(t) && /Take it back/.test(t) && /Reason: Machine was dead/.test(t) && !/Add missing time/.test(t), "waiting: Waiting for HR, the reason, Take it back, no second Add button");
  check(/14:00/.test(t) && /20:30/.test(t) && /you asked for this/.test(t) && /Your day: 10:00 to 13:01, 14:00 to 20:30/.test(t), "waiting: both asked times shown, marked, and the day's pairs");
  await reset();
  await open({ date: "2026-11-24", status: "Present", held: false, hours: 7, shift: SHIFT, short_day: false, blocked: null,
               punches: [sc("10:00", "a"), sc("13:01", "b"), Object.assign(sc("14:00", "c"), { added: true }), Object.assign(sc("20:30", "d"), { added: true })],
               request: { name: "R1", state: "approved", time: "14:00", time_2: "20:30", note: "Machine was dead", was_filed: false } });
  t = text();
  check(/Paid/.test(t) && /14:00 and 20:30 added by HR from your request\./.test(t), "approved: Paid, and the two times added by HR from your request");
  await reset();
  await open({ date: "2026-11-24", status: "Present", held: false, hours: 9, shift: SHIFT, short_day: false, blocked: null,
               punches: [sc("09:00", "a"), sc("18:00", "b")] });
  check(/Nothing to do on this day\./.test(text()) && !doc.querySelector("#pfx-2026-11-24 .pfx-big"), "a correct day: Nothing to do, and no button");

  // ── the layout: the month as a table, a day in a panel on the right (prototype-v4) ──────────
  await reset();
  for (const id of ["ac-body", "ac-sub"]) { if (!doc.getElementById(id)) { const e = doc.createElement("div"); e.id = id; doc.body.appendChild(e); } }
  const day = (date, wd, extra) => Object.assign({ date, weekday: wd, state: "present", attendance: "A-" + date, status: "Present", shift: "S",
    in_time: "09:00", out_time: "18:00", hours: 9, expected_hours: 9, punches: [], request: null, own_window: "inside" }, extra);
  window.acState.data = { employee: "E1", employee_name: "Emp", is_self: true, can_request: true, year: 2026, month: 11, tolerance_mins: 15, hold_on: 1,
    days: [day("2026-11-19", "Thursday", { status: "Held", held: true, held_punches: 1, in_time: null, out_time: null, hours: 0, punches: [{ at: "09:33", log_type: "IN" }] }),
           day("2026-11-20", "Friday"),
           day("2026-11-24", "Tuesday", { status: "Half Day", in_time: "10:00", out_time: "13:01", hours: 3.02, short_day: true })],
    totals: { present: 1, hours_worked: 9, short_days: 1, missing_punches: 0, late_days: 0, leave: 0, held: 1 } };
  window.acState.open = null;
  window.acPaint();
  const body = doc.getElementById("ac-body");
  const headers = () => [...body.querySelectorAll(".aco-tbl th")].map(t => t.textContent).join("|");
  check(headers() === "Day|IN|OUT|Worked|Status", "no day open: a tenant with no pay rule set sees the month table as before: Day, IN, OUT, Worked, Status");
  /* slice 188: with a rule set the month carries `waivers`, and only then the table has a Marks column (as the approved prototype draws it) */
  window.acState.data.waivers = {days: {}, totals: {reds: 0, quarters: 0, greens: 0, waived_days: 0}, free_reds: 0, can_raise: false, as: null, approver: null};
  window.acPaint();
  check(headers() === "Day|IN|OUT|Worked|Marks|Status", "no day open: with a rule set the table has the Marks column: Day, IN, OUT, Worked, Marks, Status");
  delete window.acState.data.waivers;
  window.acPaint();
  check(!body.querySelector(".aco-panel") && !body.querySelector(".aco.open"), "no day open: no panel and no empty half (the table is the whole page)");
  const rows = [...body.querySelectorAll(".aco-tbl tbody tr")];
  check(rows.length === 3 && /19 Nov/.test(rows[2].textContent) === true && /24 Nov/.test(rows[0].textContent), "newest day first");
  check(rows[2].className.includes("held") && /missing/.test(rows[2].textContent) && /Held/.test(rows[2].textContent), "a held row is highlighted and says what is missing");
  check(/Short day/.test(rows[0].textContent) && /3h 01m/.test(rows[0].textContent), "a short-day row says Short day and the hours worked");
  check(/Paid/.test(rows[1].textContent) && !rows[1].className.includes("held"), "a correct day says Paid and is not highlighted");
  check(body.querySelectorAll(".aco-rows .aco-row").length === 3, "the phone's list has one row per day");
  check(!body.querySelector(".aco-top.has-open") && !!body.querySelector(".aco-top .ac-tiles"), "no day open: the banner and tiles show as before");
  check(/Held/.test(rows[2].querySelectorAll("td")[3].textContent) === false && rows[2].querySelectorAll("td")[3].textContent === "\u2013" && !/0h 00m/.test(rows[2].textContent),
        "a held day's Worked column is a dash, not 0h 00m");
  check([...body.querySelectorAll(".aco-rows .aco-row")].every(r => !/0h 00m/.test(r.textContent)), "and no 0h 00m on the phone list either");
  window.acOpenDay("2026-11-19"); await settle(40);
  check(!!body.querySelector(".aco-top.has-open"), "a day open: the banner and tiles are marked to hide on a phone");
  check(/\.aco-top\.has-open\{display:none\}/.test(require("fs").readFileSync(__dirname + "/../alvoraa_portal/public/css/ess/panels.css", "utf8").split("@media(max-width:899px)")[1] || ""),
        "and the phone rule that hides them is in the stylesheet, under 899px");
  check(!!body.querySelector(".aco.open .aco-panel") && !!body.querySelector(".aco-tbl") && /Close/.test(body.querySelector(".aco-panel").textContent) && !!body.querySelector(".aco-back"),
        "a day open: the panel is on the right beside the table, with Close and (phone) Back");
  check(body.querySelectorAll(".aco-tbl tr.sel").length === 1, "the open day's row is marked");
  window.acOpenDay(null);
  check(!body.querySelector(".aco-panel"), "Close brings the full-width table back");
  SHEET = { date: "2026-11-20", status: "Present", held: false, hours: 9, shift: SHIFT, short_day: false, blocked: null, punches: [sc("09:00", "a"), sc("18:00", "b")] };
  SHEET = { date: "2026-11-24", status: "Half Day", held: false, hours: 3.02, shift: SHIFT, short_day: true, blocked: null, punches: [sc("10:00", "a"), sc("13:01", "b")] };
  window.acOpenDay("2026-11-24"); await settle(60);
  const stxt = body.querySelector(".aco-panel").textContent.replace(/\s+/g, " ");
  check(!/Half Day/.test(stxt) && /Your day is short: you worked 3h 1m\. Your shift is 09:00 to 18:00\./.test(stxt) && /Did you come back after a break and leave without scanning\? Add both times\./.test(stxt),
        "a short day's panel has no Frappe status, and says: Your day is short, your shift, Add both times");
  window.acOpenDay(null);
  SHEET = { date: "2026-11-20", status: "Present", held: false, hours: 9, shift: SHIFT, short_day: false, blocked: null, punches: [sc("09:00", "a"), sc("18:00", "b")] };
  window.acOpenDay("2026-11-20"); await settle(60);
  const ptxt = body.querySelector(".aco-panel").textContent.replace(/\s+/g, " ");
  check(/Worked 9h 00m/.test(ptxt) && /shift 09:00 to 18:00/.test(ptxt) && /Nothing to do on this day\./.test(ptxt) && /Something wrong\? Tell HR/.test(ptxt) && !body.querySelector(".aco-panel .pfx-big"),
        "a correct day: both scans, worked, shift, Nothing to do, Something wrong? Tell HR, and no button");
  window.acState.open = null;

  // ── D-A: an odd number of scans is a missing scan, held or not ─────────────────────────────
  await reset();
  SHEET = { date: "2026-11-24", status: "Present", held: false, hours: 0, shift: SHIFT, short_day: false, blocked: null, punches: [sc("09:33", "a")] };
  window.acState.data.days.push(day("2026-11-25", "Wednesday", { missing_punch: true, in_time: "09:33", out_time: null, hours: 0, punches: [{ at: "09:33", log_type: "IN" }] }));
  window.acState.open = null; window.acPaint();
  const oddRow = [...doc.querySelectorAll("#ac-body .aco-tbl tbody tr")].filter(r => /25 Nov/.test(r.textContent))[0];
  check(oddRow && /Missing scan/.test(oddRow.textContent), "the month row of an odd, not-held day says Missing scan");
  window.acOpenDay("2026-11-25"); await settle(5);
  SHEET = Object.assign({}, SHEET, { date: "2026-11-25" }); window.acPf = window.acPfNew(null);
  const hostId = "pfx-2026-11-25"; await window.acPfLoad("2026-11-25"); await settle(40);
  const otxt = doc.getElementById(hostId).textContent.replace(/\s+/g, " ");
  check(/One scan is missing\./.test(otxt) && /Add missing time/.test(otxt) && !/Nothing to do on this day/.test(otxt),
        "an odd day that is not Held: One scan is missing, the button, and no false Nothing to do");
  window.acState.data.days.pop(); window.acState.open = null;

  // ── P3-B: a day the list calls Missing scan but the panel cannot fix keeps "Tell HR" ───────
  await reset();
  window.acState.data.days.push(day("2026-11-26", "Thursday", { missing_punch: true, in_time: "09:00", out_time: "18:00", hours: 9,
    punches: [{ at: "09:00", log_type: "IN" }, { at: "18:00", log_type: "IN" }] }));
  SHEET = { date: "2026-11-26", status: "Present", held: false, hours: 9, shift: SHIFT, short_day: false, blocked: null, punches: [sc("09:00", "a"), sc("18:00", "b")] };
  window.acState.open = null; window.acOpenDay("2026-11-26"); await settle(60);
  const ib = doc.querySelector(".aco-panel").textContent.replace(/\s+/g, " ");
  check(/Something wrong\? Tell HR/.test(ib) && !/Add missing time/.test(ib), "an In, In day with an even count: no button, but the person can still Tell HR");
  window.acState.data.days.pop(); window.acState.open = null;

  // ── ALV-648: a HELD day whose scans already pair ───────────────────────────────────────────
  // Deepak Dhillon, 28 Nov 2026 on ppj.dev: Held, but IN 10:21 and OUT 20:00 are both there, because
  // HR typed the OUT in later and nothing re-judged the day. The panel used to trust the Held label,
  // say "One scan is missing" and offer the button; the server then refused the send ("That would
  // leave a scan missing on this day") and there was no way out. It must now offer nothing and say why.
  await reset();
  await open({ date: "2026-11-24", status: "Held", held: true, hours: 0, shift: SHIFT, short_day: false, blocked: null,
               punches: [sc("10:21", "a"), sc("20:00", "b")] });
  let paired = text();
  check(!/Add missing time/.test(paired), "ALV-648 held day whose scans pair: no Add missing time button");
  check(!/One scan is missing/.test(paired), "ALV-648 held day whose scans pair: it never says one scan is missing");
  check(/already go in and out/.test(paired) && /Ask HR to look at it/.test(paired),
        "ALV-648 held day whose scans pair: it says the scans pair and to ask HR");
  check(!/Nothing to do on this day/.test(paired), "ALV-648 held day whose scans pair: not called a correct day either");

  // The same day with no scans left at all (HR set the only one aside): also nothing to add.
  await reset();
  await open({ date: "2026-11-24", status: "Held", held: true, hours: 0, shift: SHIFT, short_day: false, blocked: null, punches: [] });
  const none = text();
  check(!/Add missing time/.test(none) && /There are no scans on this day/.test(none),
        "ALV-648 held day with no scans: no button, and it says there are none");

  // The hold still works where it should: an ODD held day keeps the button and the old words.
  await reset();
  await open({ date: "2026-11-24", status: "Held", held: true, hours: 0, shift: SHIFT, short_day: false, blocked: null,
               punches: [sc("10:21", "a")] });
  const oddHeld = text();
  check(/One scan is missing/.test(oddHeld) && /Add missing time/.test(oddHeld) && !/Ask HR to look at it/.test(oddHeld),
        "ALV-648 an odd held day is untouched: one scan is missing, and the button");

  // ── the short-day line has no stray "3h ." ──────────────────────────────────────────────
  await reset();
  await open({ date: "2026-11-24", status: "Half Day", held: false, hours: 3, shift: SHIFT, short_day: true, blocked: null, punches: [sc("10:00", "a"), sc("13:00", "b")] });
  check(/you worked 3h\. Your shift/.test(text()) && !/3h \./.test(text()), "exactly 3 hours worked reads 3h., not 3h .");

  // ── HR's row on the Approvals page (slice 099, on purpose: the card moved) ─────────────────
  // The same facts, now one short line each on the row. Approve and Decline are the row's
  // buttons (prototype-v3), so "Say no" is "Decline"; every fact the old card checked is still checked.
  REVIEW = [{ name: "R9", employee: "E1", employee_name: "Ravi Kumar", from_date: "2026-11-24", to_date: "2026-11-24", reason: "Back in after a break",
    explanation: "Machine was dead", can_decide: true, punch_fix: true,
    card: { seen: "tok-123", blocked: null, own_day: false, kind: "Back in after a break",
      asks: [{ time: "14:00", log_type: "IN", label: "Back in after a break" }, { time: "20:30", log_type: "OUT", label: "Leaving" }],
      now: { status: "Half Day", hours: 3.02, shift: { start: "09:00", end: "18:00" },
             punches: [{ time: "10:00", m: 600, aside: false }, { time: "13:01", m: 781, aside: false }] },
      after: { status: "Present", hours: 9.52, still_held: false,
               punches: [{ time: "10:00", m: 600, added: false }, { time: "13:01", m: 781, added: false }, { time: "14:00", m: 840, added: true }, { time: "20:30", m: 1230, added: true }] } } }];
  window.apGate({ total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] });
  window.apLoad(); await settle(150);
  const hrRow = doc.querySelector('.ap-it[data-id="R9"]');
  const cd = hrRow.textContent.replace(/\s+/g, " ");
  check(/Asks to add 14:00 as IN, 20:30 as OUT/.test(cd) && /typed by the employee, not scanned/.test(cd), "HR row: Asks to add both, marked typed");
  check(/If approved: 10:00 to 13:01, 14:00 to 20:30/.test(cd), "HR row: the day becomes, as pairs");
  check(/Half Day \u00b7 3h 01m/.test(cd) && /Present \u00b7 9h 31m \u00b7 paid/.test(cd), "HR row: status and hours now, and if approved, from the server");
  check(/Now: 10:00, 13:01/.test(cd) && !!hrRow.querySelector('[data-ap="ok"]') && !!hrRow.querySelector('[data-ap="no"]'), "HR row: all machine scans, Approve and Decline");

  const before = calls.length;
  hrRow.querySelector('[data-ap="ok"]').dispatchEvent(new window.MouseEvent("click", { bubbles: true })); await settle(60);
  const dec = calls.slice(before).filter(c => c.fn === "decide")[0];
  check(dec && dec.body.name === "R9" && dec.body.approve === 1 && dec.body.seen === "tok-123", "HR's Approve sends the name, approve 1 and the card's seen token");

  console.log("### punch fix simplify DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.log(e && e.stack || e); process.exit(1); });
