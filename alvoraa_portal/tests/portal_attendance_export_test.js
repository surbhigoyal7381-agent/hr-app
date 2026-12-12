/* Attendance export (folder 100-attendance-report-export-and-filters): the Download button on the Attendance
   team page, what it sends, what it checks before it saves, and ALV-619, the Branch and Department boxes that
   used to vanish once a choice narrowed the list.

   Named "attendance export", not "slice 100": the employee-documents slice owns that prefix.

   It asserts the REQUEST and the SAVED FILE, not the HTML it draws. The 15-second wait is proved with a fake
   clock over a stubbed endpoint, counting the POSTs. */

const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok  = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const check = (c, m) => (c ? ok(m) : bad(m));

const HEADER = "Record ID,Employee number,Name,Company,Branch,Department,Date,Status,Shift,First in,Last out,Hours,Punches,Counted,Late in,Left early,Needs a look";  // ALV-649 added "Counted"
const OLD_HEADER = HEADER.replace("Employee number,", "").replace("Record ID,", "Employee ID,");
const csvOf = (rows, header = HEADER) => "\ufeff" + [header].concat(Array.from({ length: rows }, (_, i) =>
  "E" + i + ",,Ravi,Co,Store,Sales,2026-11-16,Present,,09:07,18:02,8.9,2,2,No,No,")).join("\r\n") + "\r\n";

const calls = [];
let TEAM = null, EXPORT = null;
const PEOPLE = [
  { name: "E1", employee_name: "Ravi Kumar", branch: "Store One", department: "Sales" },
  { name: "E2", employee_name: "Meena Rao", branch: "Store Two", department: "Stockroom" },
];
const team = (over) => Object.assign({ nobody: false, total: 1243, start: 0, page_length: 50, counts: {}, everybody: true,
  people: PEOPLE, everyone: PEOPLE.map(p => ({ name: p.name, employee_name: p.employee_name })), departments: ["Sales", "Stockroom"], branches: ["Store One", "Store Two"], rows: [{ employee: "E1", employee_name: "Ravi Kumar", date: "2026-11-12", status: "Present", flag: "ok", punches: 2 }],
  can_export: true, export_blocked: false, branches_limited_to: null }, over || {});
const refusal = (status, exc, message) => ({ ok: false, status, json: () => Promise.resolve({ exc_type: exc,
  _server_messages: JSON.stringify([JSON.stringify({ message })]) }) });
const good = (rows, name) => ({ ok: true, status: 200, json: () => Promise.resolve({ message: { csv: csvOf(rows), rows, filename: name || "attendance_x.csv" } }) });
const answer = message => ({ ok: true, status: 200, json: () => Promise.resolve({ message }) });

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "http://dtc.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const m = /(attendance_correction|attendance_export|held_team|punch_fix|hr_api|inbox_api)\.(\w+)/.exec(String(url)) || [];
      const body = opts && opts.body ? JSON.parse(opts.body) : null;
      calls.push({ fn: m[2] || "", body, method: opts && opts.method });
      if (m[2] === "export_team_days_csv") return EXPORT(body);
      let message = [];
      if (m[2] === "team_days") message = typeof TEAM === "function" ? TEAM(body) : TEAM;
      else if (m[2] === "reasons") message = [];
      else if (m[2] === "held_days") message = { nobody: false, hold_on: false, day: "2026-11-13", days: [], total: 0, start: 0, page_length: 50, rows: [] };
      else if (m[2] === "get_inbox") message = { total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] };
      if (message instanceof Error) return Promise.resolve(refusal(417, "ValidationError", message.message));
      return Promise.resolve(answer(message));
    };
    w.frappe = { call: () => Promise.resolve({ message: [] }), csrf_token: "x", boot: { user: { full_name: "HR" } },
                 session: { user: "hr@example.com" }, ui: {}, _messages: {} };
  },
});
const { window } = dom;
const doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const sent = () => calls.filter(c => c.fn === "export_team_days_csv");
const slot = () => doc.getElementById("tr-dl-slot");
const slotText = () => (slot() ? slot().textContent.replace(/\s+/g, " ").trim() : "");
const live = () => (doc.getElementById("tr-dl-live") ? doc.getElementById("tr-dl-live").textContent.replace(/\s+/g, " ").trim() : "");
const line = () => (doc.getElementById("tr-dl-line") ? doc.getElementById("tr-dl-line").textContent.replace(/\s+/g, " ").trim() : "");
const button = () => doc.querySelector("#tr-dl-slot button");
const saved = [];
const blobs = [];

async function load(data, state) {
  TEAM = data;
  Object.assign(window.trState, { from: "2026-11-16", to: "2026-11-30", employee: "", only: "", depth: "direct",
    department: "", branch: "", group: "person", start: 0 }, state || {});
  await window.trLoad(); await settle(30);
}

(async function run() {
  await settle(80);
  for (const id of ["tr-bar", "tr-chips", "tr-body", "tr-pager", "ac-review-wrap", "ac-review"]) {
    if (!doc.getElementById(id)) { const d = doc.createElement("div"); d.id = id; doc.body.appendChild(d); }
  }
  // The real page already holds the team's elements. The panel is shown, as it is when Whole team is chosen.
  const panelEl = doc.getElementById("panel-att-record");
  panelEl.classList.add("active");
  doc.getElementById("ac-team").style.display = "";
  window.acState.reasons = [];
  window.mpfSaveDoc = (blob, name) => saved.push({ blob, name });
  window.Blob = class { constructor(parts, opts) { this.parts = parts; this.opts = opts; blobs.push(this); } };

  // ── US-6: the button and its words ─────────────────────────────────────────────────────
  await load(team());
  const b = button();
  check(b && /^Download 1,243 days$/.test(b.textContent.trim()) && b.classList.contains("btn") && b.classList.contains("btn-outline") && b.classList.contains("btn-sm"),
    "AC-45: a btn btn-outline btn-sm reading \"Download 1,243 days\" (Indian thousands comma)");
  check(!!b.querySelector("svg[aria-hidden=true]") && b.type === "button", "AC-45: a real button with an aria-hidden icon");
  check(doc.getElementById("tr-chips").contains(slot()) && slot().classList.contains("tr-dl-slot"), "AC-45: the slot is in the chips row");
  await load(team({ total: 1 }));
  check(/^Download 1 day$/.test(button().textContent.trim()), "AC-45: one day reads \"Download 1 day\"");

  await load(team({ can_export: false }));
  check(slotText() === "" && line() === "" && live() === "" && !button(), "AC-47: a caller who may not download is drawn nothing: no button, no sentence, no note");
  await load(team({ can_export: false, export_blocked: true }));
  check(slotText() === "Downloading is not available for a login that is not limited to a company. Ask your administrator." && !button() && line() === "",
    "AC-47 and AC-82: a login not limited to a company gets the approved sentence in the button's place, and no honesty line");
  await load(team({ can_export: false, export_blocked: true, total: 0, rows: [] }));
  check(/Downloading is not available/.test(slotText()), "AC-82: the sentence is drawn even when there are 0 days");

  await load(team({ total: 0, rows: [] }));
  check(slotText() === "No days to download for these filters." && !button(), "AC-49: 0 days gives the plain sentence and no button");

  await load(team());
  window.trSet("only", "held"); await settle(20);
  check(!button() && slotText() === "", "AC-48: no button on the Held view");
  window.trState.only = "bulk"; window.trChips();
  check(!button() && slotText() === "", "AC-48: no button on the several-people view");
  window.trState.only = ""; window.trChips();

  // the slot is empty while a load is out, and after the page's own refusal
  let release; TEAM = () => new Promise(r => { release = r; });
  const loading = window.trLoad(); await settle(10);
  check(slotText() === "" && !button() && line() === "", "AC-48: the slot is cleared while a load is out, so a stale count cannot be pressed");
  release(answer(team())); TEAM = team(); await loading; await settle(20);
  TEAM = () => new Error("Please choose a period of three months or less.");
  await window.trLoad(); await settle(20);
  check(/Please choose a period of three months or less\./.test(doc.getElementById("tr-body").textContent) && slotText() === "" && !button(),
    "AC-48: the page's own refusal leaves no button");

  // m2: a download already running when the page's own refusal lands must not bring the button back
  await load(team());
  let endExport; EXPORT = () => new Promise(r => { endExport = r; });
  button().click(); await settle(20);
  TEAM = () => new Error("Please choose a period of three months or less.");
  await window.trLoad(); await settle(20);
  endExport(good(1243, "attendance_running.csv")); await settle(40);
  check(/Please choose a period of three months or less\./.test(doc.getElementById("tr-body").textContent) && !button(),
    "AC-48 (m2): the file lands after the page's refusal and no Download button is drawn beside it");
  TEAM = team();
  saved.length = 0; blobs.length = 0;   // the later AC-52 check counts files from zero

  // ── AC-50: the honesty line ───────────────────────────────────────────────────────────
  await load(team());
  check(line().startsWith("Active employees only: people who have left are not in the file, so payroll may count more · 16 Nov – 30 Nov 2026 · sorted by person, then date · downloads are logged"),
    "AC-50: the line names the period, the sort and that downloads are logged, defaults not repeated");
  check(/\u201cLate in\u201d and \u201cLeft early\u201d each allow grace minutes, set separately\. \u201cLeft early\u201d is only marked on shifts set up to track it \u2014 where it is not, the column is left empty\./.test(line()),
    "D-2: the approved sentence about Late in and Left early");
  check(/Branch is each person's branch today/.test(line()), "AC-50: the branch sentence");
  // ALV-649: the slice exists because HR met a number they could not explain. Printing a
  // second number without saying what it means moves the same question one column along.
  check(/“Punches” is every scan the machine saved\. “Counted” is how many of them count: a reader often reads one card twice, and scans a moment apart count as one\. An odd “Counted” is why a day is held\./.test(line()),
    "649: the line says what Punches and Counted each mean, and why an odd Counted holds a day");
  await load(team({ branches_limited_to: ["Store One", "Store Two"] }), { branch: "Store One", only: "short", group: "date", employee: "E1" });
  check(/Your branches only \(Store One, Store Two\)/.test(line()) && /Ravi Kumar/.test(line()) && /Store One/.test(line()) && /Short hours/.test(line()) && /sorted by date, then person/.test(line()),
    "AC-50: a limited caller, a person, a branch, a chip and the date sort are all said");

  // ── AC-51, AC-52: working, then done ──────────────────────────────────────────────────
  await load(team());
  let finish; EXPORT = () => new Promise(r => { finish = r; });
  const before = sent().length;
  button().click(); await settle(20);
  const wb = button();
  check(wb && wb.disabled && wb.getAttribute("aria-busy") === "true" && /^Preparing 1,243 days\u2026$/.test(wb.textContent.trim()),
    "AC-51: the button stays, is disabled, aria-busy, and says Preparing 1,243 days");
  check(/Preparing your file\. It is built fresh from what you chose, so it holds the latest punches\. Large periods take longer\. You can keep working\./.test(live()) && doc.getElementById("tr-dl-live").getAttribute("aria-live") === "polite",
    "AC-51: the polite live region says what is happening");
  wb.click(); window.trDlGo(); await settle(20);
  check(sent().length === before + 1, "AC-51 and AC-58: a second press, click or keyboard, sends nothing");
  const body = sent()[sent().length - 1].body;
  check(body.from_date === "2026-11-16" && body.to_date === "2026-11-30" && body.group === "person" && body.employee === null && body.only === null && sent()[sent().length - 1].method === "POST",
    "the POST carries the screen's filters and group, in the body, never a URL");
  finish(good(1243, "attendance_2026-11-16_to_2026-11-30_1500.csv")); await settle(30);
  check(saved.length === 1 && saved[0].name === "attendance_2026-11-16_to_2026-11-30_1500.csv" && blobs[0].parts[0].charAt(0) === "\ufeff",
    "AC-52 and AC-41: the reply's text is saved once, under the server's name, starting with one BOM (the page adds none)");
  check(/Downloaded: 1,243 days/.test(live()) && /attendance_2026-11-16_to_2026-11-30_1500\.csv/.test(live()) && /Share it only with people who need it\./.test(live()),
    "AC-52: Done names the number from the reply, the file and the care sentence");
  check(button() && !button().disabled && /Download 1,243 days/.test(button().textContent), "AC-52: the button is back at rest");

  // ── AC-54: a filter changed while it works ────────────────────────────────────────────
  await load(team());
  EXPORT = () => new Promise(r => { finish = r; });
  button().click(); await settle(20);
  const asked = sent()[sent().length - 1].body.branch;
  TEAM = team({ total: 7 }); window.trSet("branch", "Store Two"); await settle(40);
  finish(good(1243, "attendance_old_filters.csv")); await settle(30);
  check(asked === null && saved[saved.length - 1].name === "attendance_old_filters.csv" && /attendance_old_filters\.csv/.test(live()),
    "AC-54: the file and the Done line are those of the filters at the click, and the name makes a mismatch visible");

  // ── AC-56: leaving the panel while it works ───────────────────────────────────────────
  const panel = panelEl;
  await load(team());
  EXPORT = () => new Promise(r => { finish = r; });
  const savedBefore = saved.length;
  button().click(); await settle(20);
  panel.classList.remove("active");
  finish(good(1243, "attendance_left.csv")); await settle(30);
  check(saved.length === savedBefore + 1 && saved[saved.length - 1].name === "attendance_left.csv" && !/Downloaded/.test(live()),
    "AC-56: the file is saved, and the Done line is not drawn on a panel that is not on screen");
  panel.classList.add("active");

  // ── AC-53, AC-55: failures keep the filters and save nothing ─────────────────────────
  const failures = [
    ["a 502 page", () => Promise.resolve({ ok: false, status: 502, json: () => Promise.reject(new Error("html")) })],
    ["a dropped connection", () => Promise.reject(new TypeError("Failed to fetch"))],
  ];
  for (const [label, handler] of failures) {
    await load(team()); EXPORT = handler;
    const n = saved.length;
    button().click(); await settle(40);
    const alert = doc.querySelector("#tr-dl-live [role=alert]");
    check(saved.length === n && alert && /The file could not be made\. Nothing was downloaded\./.test(alert.textContent) && /Check your connection and try again\. If it keeps failing, tell your administrator the time \d\d:\d\d\./.test(alert.textContent)
      && /^\s*\u2715/.test(alert.textContent) && !/Downloaded/.test(live()) && /Try again/.test(alert.textContent) && window.trState.from === "2026-11-16" && !!button() && !button().disabled,
      "AC-53 and AC-59: " + label + " shows the connection advice, saves nothing, keeps the filters and brings the button back");
  }
  await load(team()); EXPORT = () => Promise.resolve(refusal(403, "PermissionError", "You cannot download the attendance list. If you think you should be able to, ask your administrator."));
  button().click(); await settle(40);
  let alertEl = doc.querySelector("#tr-dl-live [role=alert]");
  check(alertEl && /You cannot download the attendance list\./.test(alertEl.textContent) && !/Check your connection/.test(alertEl.textContent) && !/Try again/.test(alertEl.textContent),
    "AC-53: a refusal shows the server's own words and no Try again for a PermissionError");
  EXPORT = () => Promise.resolve(refusal(429, "TooManyRequestsError", "You have made 10 downloads in the last 10 minutes. Please wait a few minutes and try again. Your filters are kept."));
  await load(team()); button().click(); await settle(40);
  alertEl = doc.querySelector("#tr-dl-live [role=alert]");
  check(alertEl && alertEl.textContent.replace(/^\s*\u2715\s*/, "").startsWith("You have made 10 downloads in the last 10 minutes. Please wait a few minutes and try again. Your filters are kept.") && !/Check your connection/.test(alertEl.textContent),
    "AC-55: the rate-limit sentence is the server's, with no minute count promised");
  check(alertEl && !/Try again/.test(alertEl.textContent) && !alertEl.querySelector("button"),
    "AC-55 (changed 9 Dec): the rate-limit refusal has no Try again button, because pressing it would be refused again");
  // the feature itself is not turned off: the next load brings the ordinary button back and it works
  const nSaved = saved.length;
  EXPORT = () => Promise.resolve(good(1243, "attendance_after_window.csv"));
  await load(team());
  check(!!button() && !button().disabled && !doc.querySelector("#tr-dl-live [role=alert]"),
    "AC-55: after the refusal the ordinary Download button is back on the next load");
  button().click(); await settle(40);
  check(saved.length === nSaved + 1 && saved[saved.length - 1].name === "attendance_after_window.csv",
    "AC-55: and pressing it works once the window has closed");

  // ── AC-60: a cut reply never looks like success ──────────────────────────────────────
  const cuts = [
    ["undefined (what a swallowed parse failure gives)", answer(undefined)],
    ["an empty object", answer({})],
    ["an empty csv", answer({ csv: "", rows: 1, filename: "a.csv" })],
    ["no BOM", answer({ csv: csvOf(2).slice(1), rows: 2, filename: "a.csv" })],
    ["a first character that is not the BOM", answer({ csv: "X" + csvOf(2).slice(1), rows: 2, filename: "a.csv" })],
    ["no header line", answer({ csv: "\ufeff" + "E1,,Ravi\r\nE2,,Meena\r\n", rows: 1, filename: "a.csv" })],
    ["the old 15-name header (a client and server that drifted)", answer({ csv: csvOf(2, OLD_HEADER), rows: 2, filename: "a.csv" })],
    ["one data line short of rows", answer({ csv: csvOf(2), rows: 3, filename: "a.csv" })],
    ["rows that is not a whole number", answer({ csv: csvOf(2), rows: "2", filename: "a.csv" })],
    ["no file name", answer({ csv: csvOf(2), rows: 2 })],
  ];
  for (const [label, reply] of cuts) {
    await load(team()); EXPORT = () => Promise.resolve(reply);
    const n = saved.length;
    button().click(); await settle(40);
    check(saved.length === n && !!doc.querySelector("#tr-dl-live [role=alert]") && !/Downloaded/.test(live()), "AC-60: " + label + " shows Failed and saves nothing");
  }
  await load(team()); EXPORT = () => Promise.resolve(good(2));
  const n60 = saved.length; button().click(); await settle(40);
  check(saved.length === n60 + 1 && /Downloaded: 2 days/.test(live()), "AC-60 control: a good reply in the same test saves");

  // ── AC-57: 25 seconds is not a failure ───────────────────────────────────────────────
  await load(team());
  let now = 0, timers = [], seq = 0;
  const realSet = window.setTimeout, realClear = window.clearTimeout;
  window.setTimeout = (fn, ms) => { timers.push({ id: ++seq, at: now + (ms || 0), fn }); return seq; };
  window.clearTimeout = id => { timers = timers.filter(t => t.id !== id); };
  const advance = async ms => {
    const target = now + ms;
    for (;;) {
      const next = timers.filter(t => t.at <= target).sort((a, c) => a.at - c.at)[0];
      if (!next) break;
      now = next.at; timers = timers.filter(t => t !== next); next.fn(); await settle(0);
    }
    now = target; await settle(5);
  };
  EXPORT = () => new Promise(r => { finish = r; });
  const posts = sent().length, n57 = saved.length;
  button().click(); await settle(10);
  const states = [];
  for (const t of [16, 20, 24]) {
    await advance(t * 1000 - now);
    states.push(button() && button().disabled && button().getAttribute("aria-busy") === "true" && !doc.querySelector("#tr-dl-live [role=alert]") && saved.length === n57);
  }
  check(states.every(Boolean), "AC-57: at 16 s, 20 s and 24 s the control is still Working, disabled, with no failure line");
  await advance(1000); finish(good(1243, "attendance_slow.csv")); await settle(30);
  check(saved.length === n57 + 1 && saved[saved.length - 1].name === "attendance_slow.csv" && /Downloaded: 1,243 days/.test(live()), "AC-57: at 25 s the file is saved and Done is shown");
  check(sent().length === posts + 1, "AC-57: exactly one POST was sent");
  window.setTimeout = realSet; window.clearTimeout = realClear;

  // ── AC-74: group headings say what they count ───────────────────────────────────────
  const heads = () => [...doc.querySelectorAll("#tr-body .tr-group-n")].map(e => e.textContent);
  const manyRows = [{ employee: "E1", employee_name: "Ravi Kumar", date: "2026-11-12", status: "Present", flag: "ok", punches: 2 },
                    { employee: "E1", employee_name: "Ravi Kumar", date: "2026-11-13", status: "Present", flag: "ok", punches: 2 }];
  await load(team({ total: 120, rows: manyRows }));
  check(heads().join() === "2 days on this page", "AC-74: with more days than fit, the heading says \"2 days on this page\"");
  await load(team({ total: 120, rows: manyRows.slice(0, 1) }));
  check(heads().join() === "1 day on this page", "AC-74: one day reads \"1 day on this page\"");
  await load(team({ total: 120, rows: manyRows }), { group: "date" });
  check(heads().join() === "1 person on this page,1 person on this page", "AC-74: grouped by date it counts people on this page");
  await load(team({ total: 2, rows: manyRows }));
  check(heads().join() === "2 days", "AC-74: everything on one page reads as before, \"2 days\"");

  // ── ALV-619: the Branch and Department boxes ─────────────────────────────────────────
  const narrowed = body => team({ people: PEOPLE.filter(p => (!body.branch || p.branch === body.branch) && (!body.department || p.department === body.department)) });
  const select = label => [...doc.querySelectorAll("#tr-bar .tr-f")].filter(f => f.querySelector("span").textContent === label).map(f => f.querySelector("select"))[0];
  await load(narrowed, {});
  check(!!select("Branch") && !!select("Department"), "both boxes are drawn when there are two values");
  await window.trSet("branch", "Store One"); await settle(40);
  const br = select("Branch");
  check(!!br && br.value === "Store One" && br.options[0].value === "" && br.options[0].textContent === "All" && br.options.length === 3,
    "AC-63: after choosing a branch the box is STILL drawn, shows it selected, the first option is All and the other branch is still offered (slice 102: 3 options, was 2 while the list shrank)");
  check(/Store One/.test(line()), "AC-63: the honesty line names the branch");
  await window.trSet("branch", ""); await settle(40);
  check(select("Branch").options.length === 3 && select("Branch").value === "" && window.trState.branch === "", "AC-64: All clears it, the page reloads unfiltered and the box lists every branch again");
  await window.trSet("department", "Sales"); await settle(40);
  check(!!select("Department") && select("Department").value === "Sales" && select("Department").options[0].textContent === "All", "AC-65: Department behaves the same");
  await window.trSet("branch", "Store One"); await settle(40);
  check(select("Branch").value === "Store One" && select("Department").value === "Sales", "AC-68: both chosen, both drawn");
  await window.trSet("department", ""); await settle(40);
  check(window.trState.department === "" && select("Branch").value === "Store One", "AC-68: each can be cleared on its own");
  window.trBar();
  check(select("Branch").value === "Store One", "AC-67: a stale choice is still drawn when the panel is opened again");
  window.trState.branch = ""; window.trState.department = "";
  await load(team({ people: [PEOPLE[0]], departments: ["Sales"], branches: ["Store One"], branches_limited_to: ["Store One"] }));
  check(!select("Branch") && !select("Department"), "AC-66: one branch, one department and nothing chosen draws no box");

  // ── Slice 102: choosing one filter must not take the choices away from the other ─────
  // The server's reply narrows `people` to the chosen branch (one department in it) but still lists the caller's
  // whole scope in `departments` and `branches`. The boxes are drawn from the lists, not from `people`.
  window.trState.branch = ""; window.trState.department = "";
  await load(narrowed, {});
  await window.trSet("branch", "Store One"); await settle(40);
  check(!!select("Department") && select("Department").options.length === 3,
    "102: a branch that holds one department still draws the Department box, with every department in it");
  check(select("Branch").options.length === 3 && select("Branch").value === "Store One",
    "102: and the Branch box keeps every branch, so it can be changed as well as cleared");
  window.trState.branch = ""; window.trState.department = "";
  // The Person box: choosing someone leaves the others in the list, so you can switch without clearing first.
  await load(team({ people: [PEOPLE[0]] }), {});
  await window.trSet("employee", "E1"); await settle(40);
  check(select("Person").options.length === 3 && select("Person").value === "E1",
    "102: with a person chosen the Person box still lists everyone, and shows the chosen one");
  window.trState.employee = "";
  await load(team({ everyone: null }), {});
  check(select("Person").options.length === 3, "102: with no filter the server leaves `everyone` out and the Person box is drawn from people");

  // ── Slice 102: HR's Held chip ────────────────────────────────────────────────────────
  const chips = () => [...doc.querySelectorAll("#tr-chips .tr-chip")].map(c => c.textContent.replace(/\s+/g, " ").trim());
  const heldChip = () => [...doc.querySelectorAll("#tr-chips .tr-chip")].filter(c => /^Held/.test(c.textContent.trim()))[0];
  await load(team({ counts: { held: 4, ok: 9 } }), {});
  check(chips().some(t => t === "Held 4"), "102: HR sees the Held chip with its count");
  await load(team({ counts: { held: 4 }, can_export: false }), {});
  check(!heldChip(), "102: a caller the server does not let download gets no Held chip");
  await load(team({ counts: { ok: 9 } }), {});
  check(!heldChip(), "102: no held days, no chip");
  await load(team({ counts: { held: 4 } }), {});
  const callsBefore = calls.length;
  window.trSet("only", "heldall"); await settle(40);
  const heldAsk = calls.slice(callsBefore).filter(c => c.fn === "team_days");
  check(heldAsk.length === 1 && heldAsk[0].body.only === "held", "102: choosing the chip asks the server for only=held");
  check(!!heldChip() && /\bon\b/.test(heldChip().className), "102: the chip shows as chosen");
  check(window.trState.only === "heldall", "102: HR's chip is its own state, not the manager's \"held\" list");
  check(!!button(), "102: the Download button stays with the Held chip chosen");
  EXPORT = () => Promise.resolve(good(4));
  const heldDlBefore = sent().length;
  window.trDlGo(); await settle(60);
  check(sent().length === heldDlBefore + 1 && sent()[sent().length - 1].body.only === "held", "102: Download sends only=held");
  check(/Held/.test(line()), "102: the honesty line says Held");
  window.trState.only = "";

  // ── ALV-649: the scans saved, and the scans counted ─────────────────────────────────
  // A reader often reads one card twice. Saying only "4 punches" beside a held day sent
  // the team hunting a fault that was not there, so the row says both numbers - but only
  // where they differ, or every ordinary day gains noise.
  const subs = () => [...doc.querySelectorAll(".tr-day-sub")].map(s => s.textContent.replace(/\s+/g, " ").trim());
  const oneRow = extra => team({ rows: [Object.assign(
    { employee: "E1", employee_name: "Ravi Kumar", date: "2026-11-12", status: "Held", flag: "no_clock_out", punches: 2 }, extra)] });

  await load(oneRow({ punches: 4, counted: 3 }), {});
  check(subs().length === 1, "649 guard: exactly one day row is drawn, so the checks below read a real row");
  check(subs()[0].includes("4 scans · 3 counted"),
    "649: a double-read day says how many scans were saved and how many count");
  check(!/4 punches/.test(subs()[0]), "649: it no longer says \"4 punches\" alone on a double-read day");

  await load(oneRow({ punches: 2, counted: 2 }), {});
  check(subs()[0].includes("2 punches") && !/counted/.test(subs()[0]),
    "649: an ordinary day reads exactly as it did before - no second number");

  await load(oneRow({ punches: 1, counted: 1 }), {});
  check(subs()[0].includes("1 punch") && !/1 punches|counted/.test(subs()[0]),
    "649: one scan still reads \"1 punch\", singular");

  await load(oneRow({ punches: 4 }), {});
  check(subs()[0].includes("4 punches") && !/counted/.test(subs()[0]),
    "649: a row from a server that does not send `counted` falls back, it does not print \"undefined\"");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
