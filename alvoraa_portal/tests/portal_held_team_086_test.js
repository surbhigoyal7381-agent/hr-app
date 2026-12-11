/* Slice 086 and ALV-490 release 2: the Held view on the Whole team page, driven the way a manager drives it.

   Release 2 (AC-40 to AC-49): one "Add missing time" button per row, the picker in a panel, the system says IN or
   OUT in third-person words, three quick reasons, "Ready", the bar, the confirm sheet and partial results kept.

   Pins what the page SENDS (the 28 Oct 2026 rule): exactly five keys per row, the kind
   the page worked out, the reason as typed, and nothing when a guard stops it. Also pins
   that a day with no reason is not sent, that a refusal keeps what was typed, and that
   nothing typed is written to browser storage (PRIV-4). */

const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok  = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const check = (c, m) => (c ? ok(m) : bad(m));

const calls = [];
let SEND_ANSWER = null;       // what send_held answers
let EMPTY = false;            // held_days answers "nothing is held" (after the last day was sent)
const SHIFT = { start: "09:00", end: "18:00" };
const ROWS = [
  { employee: "HR-EMP-00011", employee_name: "Sunita Devi", date: "2026-11-20", shift: SHIFT,
    punches: [{ time: "09:33", m: 573, source: "Machine" }], single_is_out: false, notice_on: true },
  { employee: "HR-EMP-00012", employee_name: "Mohit Jain", date: "2026-11-20", shift: SHIFT,
    punches: [{ time: "09:00", m: 540, source: "Machine" }, { time: "13:00", m: 780, source: "Machine" },
              { time: "14:00", m: 840, source: "Machine" }], single_is_out: false },
];

function reply(url, body) {
  const m = /held_team\.(\w+)/.exec(url) || [];
  calls.push({ fn: m[1] || "", body });
  if (m[1] === "held_days" && EMPTY)
    return { nobody: false, hold_on: true, day: "2026-11-20", days: [{ date: "2026-11-19", count: 1 }],
             total: 0, start: 0, page_length: 50, rows: [], from: "2026-08-21", to: "2026-11-21" };
  if (m[1] === "held_days")
    return { nobody: false, hold_on: true, day: "2026-11-20", days: [{ date: "2026-11-20", count: 2 }],
             total: 2, start: 0, page_length: 50, rows: ROWS };
  if (m[1] === "send_held") return SEND_ANSWER;
  return [];
}

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://dtc.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => Promise.resolve({ ok: true, status: 200,
      json: () => Promise.resolve({ message: reply(String(url), opts && opts.body) }),
      text: () => Promise.resolve("") });
    w.frappe = { call: () => Promise.resolve({ message: [] }), csrf_token: "x", boot: { user: { full_name: "Mgr" } },
                 session: { user: "mgr@example.com" }, ui: {}, _messages: {} };
  },
});
const { window } = dom;
const doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const sent = fn => calls.filter(c => c.fn === fn);
const K1 = "HR-EMP-00011|2026-11-20", K2 = "HR-EMP-00012|2026-11-20";
const says = () => doc.getElementById("pfx-says").textContent.replace(/\s+/g, " ").trim();
const pickTime = (k, h, m, ap) => { window.hdlPick(k, "h", String(h)); window.hdlPick(k, "m", String(m)); if (ap) window.hdlPick(k, "ap", ap); };

(async function run() {
  await settle(60);
  for (const id of ["tr-bar", "tr-chips", "tr-body", "tr-pager"]) {
    const d = doc.createElement("div"); d.id = id; doc.body.appendChild(d);
  }
  window.trSet("only", "held");
  await settle(40);

  // ── AC-40: the list ─────────────────────────────────────────────────────────────────────
  check(sent("held_days").length === 1, "opening the Held view asks the server once for the list");
  check(doc.querySelectorAll(".hdl-tbl tbody tr").length === 2 && doc.querySelectorAll(".hdl-prow").length === 2, "one table row and one phone row per held day");
  check(doc.querySelectorAll(".hdl-tbl button.hdl-add").length === 2 && doc.querySelectorAll(".hdl-prow button.hdl-add").length === 2
        && [...doc.querySelectorAll("button.hdl-add")].every(b => b.textContent === "Add missing time"),
        "AC-40: exactly one button per row (table and phone), and it says Add missing time");
  check([...doc.querySelectorAll(".hdl-tbl th")].map(h => h.textContent).join("|") === "Person|Day|Scan|Missing|", "prototype M1: the table's columns are Person, Day, Scan, Missing");
  check(doc.querySelectorAll(".hdl-tbl tbody tr.held").length === 2 && !doc.querySelector(".hdl-tbl .pfx-strip, .hdl-prow .pfx-strip") && !doc.querySelector(".hdl-punches"),
        "prototype M1: unfilled rows are amber; no timeline strip and no punches line");
  check(/Sunita Devi/.test(doc.querySelector(".hdl-prow").textContent) && /20 Nov/.test(doc.querySelector(".hdl-prow").textContent) && /IN 9:33 AM only/.test(doc.querySelector(".hdl-prow").textContent.replace(/\s+/g, " ")),
        "prototype M1: the phone row says the name, the day and 'IN 9:33 AM only'");
  const tbl0 = [...doc.querySelectorAll(".hdl-tbl tbody tr")].map(r => r.textContent.replace(/\s+/g, " "));
  check(/Fri 20 Nov/.test(tbl0[0]) && /IN 9:33 AM/.test(tbl0[0]) && /OUT missing/.test(tbl0[0]) && /IN 9:00 AM, OUT 1:00 PM, IN 2:00 PM/.test(tbl0[1]) && /1 missing/.test(tbl0[1]),
        "prototype M1: Day, Scan and Missing read 'Fri 20 Nov', 'IN 9:33 AM', 'OUT missing'");
  check(!/held days need a time from you|pay for the day is on hold/.test(doc.getElementById("tr-body").textContent) && /2 held days in your team/.test(doc.getElementById("tr-body").textContent),
        "prototype M1: one line, '2 held days in your team', and no help paragraph");
  check(!doc.getElementById("hdl-bar-host"), "no send bar until a day is ready");
  const text0 = [...doc.querySelectorAll(".hdl-tbl tbody tr")].map(r => r.textContent).join(" ").replace(/\s+/g, " ");
  check(!doc.querySelector('.hdl-row input[type="time"]') && !/Show the punches and tap the gap|What time did|Where is the missing punch|Add a missing punch here/.test(text0)
        && !doc.querySelector('#tr-body [role="dialog"]') && !doc.querySelector(".hdl-row .pfx-lnk"),
        "AC-40: no time box, no Change, no gap block, no gap sheet, no 'What time did ...'");
  check(/9:33 AM/.test(text0) && !/Shift 9:00 AM/.test(text0), "AC-43: in 12-hour mode the scans read 9:33 AM, and no shift line");

  // ── n1: a lone scan the machine marked OUT is drawn as OUT, and the arrival is what is missing ──
  const lone = { employee: "HR-EMP-00013", employee_name: "Anita Rao", date: "2026-11-20", shift: SHIFT, punches: [{ time: "18:00", m: 1080, source: "Machine" }], single_is_out: true };
  const loneRow = doc.createElement("table"); loneRow.innerHTML = "<tbody>" + window.hdlRow(lone) + "</tbody>";
  const loneText = loneRow.textContent.replace(/\s+/g, " ");
  check(/OUT 6:00 PM/.test(loneText) && !/IN 6:00 PM/.test(loneText) && /IN missing/.test(loneText), "n1: a lone OUT scan reads 'OUT 6:00 PM' with 'IN missing' (not 'IN 6:00 PM')");
  const lonePhone = doc.createElement("div"); lonePhone.innerHTML = window.hdlPhoneRow(lone);
  check(/OUT 6:00 PM only/.test(lonePhone.textContent.replace(/\s+/g, " ")), "n1: and the phone row says 'OUT 6:00 PM only'");

  // ── ALV-648: a held row whose scans already pair ──────────────────────────────────────────
  // The list is chosen on the Held label alone (held_team.held_days), so a day whose scans have
  // since paired up still appears - a punch typed in later, or a machine punch after midnight that
  // belongs to this shift day. Nothing the manager sends can be accepted: the server keeps the scan
  // count even, so one more time makes it odd and is refused. The row must offer no button.
  const paired = { employee: "HR-EMP-00014", employee_name: "Deepak Dhillon", date: "2026-11-20", shift: SHIFT,
    punches: [{ time: "10:21", m: 621, source: "Machine" }, { time: "20:00", m: 1200, source: "Machine" }], single_is_out: false };
  const pairRow = doc.createElement("table"); pairRow.innerHTML = "<tbody>" + window.hdlRow(paired) + "</tbody>";
  const pairText = pairRow.textContent.replace(/\s+/g, " ");
  check(!pairRow.querySelector("button.hdl-add"), "ALV-648: a held row whose scans pair has no Add missing time button");
  check(/Scans already pair/.test(pairText) && /needs HR/.test(pairText) && !/1 missing/.test(pairText),
        "ALV-648: it says the scans already pair and it needs HR, not '1 missing'");
  const pairPhone = doc.createElement("div"); pairPhone.innerHTML = window.hdlPhoneRow(paired);
  check(!pairPhone.querySelector("button.hdl-add") && /Scans already pair/.test(pairPhone.textContent.replace(/\s+/g, " ")),
        "ALV-648: the phone row says the same and has no button either");
  // The guard: an odd row is untouched and keeps its button.
  const oddRow = doc.createElement("table"); oddRow.innerHTML = "<tbody>" + window.hdlRow(ROWS[1]) + "</tbody>";
  check(!!oddRow.querySelector("button.hdl-add") && !/Scans already pair/.test(oddRow.textContent),
        "ALV-648: a row with three scans still gets the button");

  // ── AC-42: the words ────────────────────────────────────────────────────────────────────
  window.hdlOpen(K1);
  check(!!doc.querySelector(".hdl-panel") && doc.querySelectorAll(".hdl-panel select").length === 3, "the panel opens with Hour, Minute and AM/PM lists");
  pickTime(K1, 8, 30, "PM");
  check(says() === "Sunita left at 8:30 PM. It will be Sunita\u2019s OUT.", "AC-42: 8:30 PM says Sunita left and it will be Sunita's OUT: " + says());
  pickTime(K1, 8, 35, "AM");
  check(says() === "Sunita came at 8:35 AM. It will be Sunita\u2019s IN, and 9:33 AM becomes the OUT.", "AC-42: 8:35 AM is the IN and 9:33 AM becomes the OUT: " + says());
  pickTime(K1, 9, 35, "AM");
  check(/9:33 AM is Sunita\u2019s machine scan already\. Pick the time that is missing\./.test(says()) && doc.getElementById("pfx-says").getAttribute("role") === "alert",
        "AC-42: a time within 5 minutes of a scan is refused in words");
  check(doc.getElementById("hdl-fill").disabled, "and Done stays off");
  pickTime(K1, 8, 30, "PM");
  check(doc.getElementById("hdl-fill").disabled, "a good time alone is not enough: Done needs a reason (AC-45)");

  // ── AC-44, AC-45: reasons, Ready ────────────────────────────────────────────────────────
  const why = [...doc.querySelectorAll(".hdl-panel .pfx-why button")].map(b => b.textContent);
  check(why.join("|") === "Forgot to scan|Machine not working|Other", "AC-44: the three quick reasons");
  window.hdlWhy(K1, "Other");
  check(doc.getElementById("hdl-oth").getAttribute("maxlength") === "500" && /printed on the employee's monthly notice/.test(doc.querySelector(".hdl-panel").textContent) && !/can read this/.test(doc.querySelector(".hdl-panel").textContent),
        "AC-44: Other opens a 500-character box; the notice line shows (switch on) and the help line the prototype lacks does not");
  check(doc.getElementById("hdl-fill").disabled, "Other with no words is not a reason");
  window.hdlOther(K1, "Reader was dead");
  check(!doc.getElementById("hdl-fill").disabled, "a time and a reason turn Done on");
  check(!doc.getElementById("hdl-bar-host"), "nothing is ready until Done");
  window.hdlFill(K1);
  const r1 = doc.getElementById("hdl-row-" + K1).textContent.replace(/\s+/g, " ");
  check(/Ready/.test(r1) && /OUT 8:30 PM/.test(r1) && /Reader was dead/.test(r1), "AC-45: the row says Ready and shows what will be sent");
  check(!doc.querySelector(".hdl-panel"), "Done closes the panel");
  const bar = doc.getElementById("hdl-send");
  check(/^1 ready/.test(doc.getElementById("hdl-bar-host").textContent.trim()) && !/Each person is told/.test(doc.getElementById("hdl-bar-host").textContent), "prototype M3: the bar says '1 ready' and nothing more");
  check(!!bar && /Send 1 to HR/.test(bar.textContent), "AC-46: time and reason make the day ready: Send 1 to HR");
  check(doc.getElementById("hdl-bar-host").parentNode === doc.body, "the send bar lives on <body>, not in a panel");
  check(sent("send_held").length === 0, "filling a row sends nothing");

  // ── AC-42, Mohit: 3 scans ───────────────────────────────────────────────────────────────
  window.hdlOpen(K2); pickTime(K2, 5, 30, "PM");
  window.hdlWhy(K2, "Other");
  check(!/printed on the employee's monthly notice/.test(doc.querySelector(".hdl-panel").textContent), "PRIV-1: a row whose company has the notice switch off does not say the reason is printed on the notice");
  window.hdlWhy(K2, "Forgot to scan");
  check(/Mohit left at 5:30 PM\. It will be Mohit\u2019s OUT\./.test(says()), "AC-42: Mohit, 5:30 PM, is the OUT");
  check(/5:30 PM/.test(doc.getElementById("pfx-scans").textContent) && /adding this/.test(doc.getElementById("pfx-scans").textContent), "AC-14 style: the new time shows in the scan list");
  window.hdlWhy(K2, "Machine not working"); window.hdlFill(K2);
  check(/Send 2 to HR/.test(doc.getElementById("hdl-send").textContent), "two ready rows: Send 2 to HR");
  window.hdlOpen(K2);
  check(doc.querySelectorAll(".hdl-panel select")[0].value === "5", "Change opens the panel with the picked time put back");
  window.hdlShut();

  // ── AC-46, AC-41: confirm sheet and the payload ─────────────────────────────────────────
  window.hdlAsk();
  const sheet = doc.getElementById("pfx-sheet").textContent.replace(/\s+/g, " ");
  check(/Send 2 days to HR\?/.test(sheet) && /Sunita Devi/.test(sheet) && /OUT 8:30 PM/.test(sheet) && /Reader was dead/.test(sheet) && /Mohit Jain/.test(sheet) && /OUT 5:30 PM/.test(sheet),
        "AC-46: the confirm sheet lists each person, day, time and reason");
  check(/Sunita Devi, Fri 20 Nov: OUT 8:30 PM/.test(sheet) && /Nothing changes until HR says yes\./.test(sheet) && !/Your name goes on each request/.test(sheet)
        && [...doc.querySelectorAll("#pfx-sheet .pfx-acts button")].map(b => b.textContent).join("|") === "Back|Send 2 to HR",
        "prototype M3: the confirm sheet reads 'Name, Day: OUT time', 'Nothing changes until HR says yes.', and the buttons Back and Send 2 to HR");
  window.hdlClose();
  check(sent("send_held").length === 0, "Go back sends nothing");

  /* AC-47: one row is refused, the other goes. */
  SEND_ANSWER = { sent: 1, not_sent: 1, results: [
    { employee: "HR-EMP-00011", date: "2026-11-20", ok: false, sentence: "Not sent. This day is no longer held." },
    { employee: "HR-EMP-00012", date: "2026-11-20", ok: true, request: "ATT-REQ-2" }] };
  window.hdlAsk();
  doc.getElementById("hdl-go").click();
  await settle(60);
  check(sent("send_held").length === 1, "AC-46: one POST for the two rows");
  const rows = JSON.parse(JSON.parse(sent("send_held")[0].body).rows);
  check(rows.length === 2 && rows.every(r => Object.keys(r).sort().join() === "date,employee,in_or_out,reason,time"), "AC-41: a row carries exactly five keys");
  const sun = rows.filter(r => r.employee === "HR-EMP-00011")[0], moh = rows.filter(r => r.employee === "HR-EMP-00012")[0];
  check(sun.time === "20:30" && sun.in_or_out === "OUT" && sun.reason === "Reader was dead", "AC-41: 8:30 PM goes as 20:30, OUT, with the reason typed");
  check(moh.time === "17:30" && moh.in_or_out === "OUT" && moh.reason === "Machine not working", "AC-41: Mohit goes as 17:30, OUT, with the quick reason as words");
  check(/Not sent\. This day is no longer held\./.test(doc.body.textContent) && /Go to the first one/.test(doc.body.textContent),
        "AC-47: the refused row shows the server's sentence, and the banner offers Go to the first one");
  check(doc.getElementById("hdl-row-" + K1) && /OUT 8:30 PM/.test(doc.getElementById("hdl-row-" + K1).textContent), "AC-47: the refused row keeps what was filled");
  check(!doc.getElementById("hdl-row-" + K2) || !/Ready/.test(doc.getElementById("hdl-row-" + K2).textContent), "AC-47: the row that went is cleared");

  let stored = 0;
  try { stored = window.localStorage.length + window.sessionStorage.length; } catch (e) { stored = 0; }
  check(stored === 0, "nothing typed is written to browser storage");

  /* Sent: the answer clears the day's typing. */
  SEND_ANSWER = { sent: 1, not_sent: 0, results: [{ employee: "HR-EMP-00011", date: "2026-11-20", ok: true, request: "ATT-REQ-1" }] };
  window.hdlAsk();
  doc.getElementById("hdl-go").click();
  await settle(60);
  check(sent("send_held").length === 2 && /1 of 1 sent to HR/.test(doc.body.textContent), "an accepted send says so");
  check(sent("held_days").length >= 3, "after a send the list is asked for again, not guessed");

  // ── 12:05 AM / 12:05 PM and 24-hour (AC-41) ─────────────────────────────────────────────
  window.hdlOpen(K1); pickTime(K1, 12, 5, "AM"); window.hdlWhy(K1, "Forgot to scan"); window.hdlFill(K1);
  window.hdlOpen(K2); pickTime(K2, 12, 5, "PM"); window.hdlWhy(K2, "Forgot to scan"); window.hdlFill(K2);
  SEND_ANSWER = { sent: 2, not_sent: 0, results: [] };
  window.hdlAsk(); doc.getElementById("hdl-go").click(); await settle(60);
  const r12 = JSON.parse(JSON.parse(sent("send_held")[2].body).rows);
  check(r12.filter(r => r.employee === "HR-EMP-00011")[0].time === "00:05" && r12.filter(r => r.employee === "HR-EMP-00012")[0].time === "12:05",
        "AC-41: 12:05 AM sends 00:05 and 12:05 PM sends 12:05");
  window._features = { time_24h: true };
  window.hdlLoad(); await settle(40);
  window.hdlOpen(K1);
  check(doc.querySelectorAll(".hdl-panel select").length === 2 && doc.querySelectorAll(".hdl-panel select")[0].querySelectorAll("option").length === 25,
        "24-hour mode: Hour 0 to 23 and Minute, no AM/PM");
  pickTime(K1, 20, 30);
  check(/Sunita left at 20:30\. It will be Sunita\u2019s OUT\./.test(says()), "24-hour mode: the words read 20:30");
  check(/IN 09:33/.test(doc.getElementById("hdl-row-" + K1).textContent), "AC-43: in 24-hour mode the scans read 09:33");
  window.hdlWhy(K1, "Forgot to scan"); window.hdlFill(K1);
  SEND_ANSWER = { sent: 1, not_sent: 0, results: [] };
  window.hdlAsk(); doc.getElementById("hdl-go").click(); await settle(60);
  check(JSON.parse(JSON.parse(sent("send_held")[3].body).rows)[0].time === "20:30", "24-hour mode: 20:30 is sent as 20:30");
  window._features = { time_24h: false };

  /* The last held days are gone: no stale Show box, and the empty state of prototype-v2 is drawn. */
  EMPTY = true;
  await window.hdlLoad();
  await settle(40);
  const barText = doc.getElementById("tr-bar").textContent;
  check(!/\(2\)/.test(barText) && /All days in this period \([^)]+ to [^)]+\)/.test(barText),
        "the Show box is redrawn from the new answer, with the dates of the period");
  check(/Nothing is held on/.test(doc.body.textContent) && /When somebody forgets to punch, the day shows up here\./.test(doc.body.textContent),
        "the empty state says what it is, in prototype-v2's words");
  const go = [...doc.querySelectorAll(".hdl-empty-go button")].map(b => b.textContent);
  check(go.length === 2 && /^Show 19 Nov/.test(go[0]) && go[1] === "See everything", "Show {day} and See everything");
  check(!doc.querySelector(".hdl-line") && !doc.getElementById("hdl-bar-host"), "no count line and no send bar when nothing is held");

  console.log("### 086 held view DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
