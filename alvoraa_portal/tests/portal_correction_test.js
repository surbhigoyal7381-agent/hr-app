/* Which endpoint "Ask HR to fix this day" sends to.

   THE BUG THIS PINS, 18 Oct 2026. `can_request` was widened so the button
   appears on a DIRECT REPORT's day, and the handler was left calling
   `raise_correction` - the endpoint that raises for the CALLER and refuses to
   take anybody else's name, deliberately, so a field naming somebody else
   cannot rewrite their attendance. Pressing it returned 403, and the error was
   invisible behind a dialog, so it looked like a dead button.

   A manager's on-behalf request is `raise_for_report`: it checks the reporting
   line and stamps who vouched for the day.

   Nothing in the suite noticed. `test_browser_call_args_045` checks the shape
   of the arguments a call sends, not whether the right method was chosen for
   the situation - and the situation is the whole bug. */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
const PANELS_CSS = require("fs").readFileSync(
  require("path").join(__dirname, "..", "alvoraa_portal", "public", "css", "ess", "panels.css"), "utf8");
let pass = 0, fail = 0;
const ok  = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };

const ME = "HR-EMP-00003";
const REPORT = "HR-EMP-00005";

/* The people this caller may open - which is to say, exactly what the server
   would hand back. `whose_months_i_can_open` scopes to the caller's own
   reporting line, so these two are the whole universe for this manager. */
const SCOPED = [
  { name: REPORT, employee_name: "Neha Kumar", designation: "Executive",
    department: "Sales" },
  { name: "HR-EMP-00009", employee_name: "Vikas Rana", designation: "Fitter",
    department: "Plant" },
];
/* Matches "neh" and is NOT in the line. The server never returns it, so it
   must never appear on screen - which is only true while the SEARCH is the
   server's job. A picker that filtered a list in the browser would have to be
   handed a staff directory first, and this name is how we would find out. */
const OUTSIDER = "Nehal Verma";

const calls = [];
const REVIEW_ROWS = [];
let ATT_WINDOW = null;        // what get_requests_history says about the employee window
let LOSE_RAISE = false;       // the answer to raise_for_report never arrives (slice 085, AC-30)
let REFUSE_RAISE = null;      // a sentence the server refuses raise_for_report with
let REFUSE_REQUEST = null;    // a sentence the server refuses submit_attendance_request with
let REFUSE_DECIDE = null;     // ALV-434: {status, message} the server refuses decide with (message "" = none)
function reply(url, body) {
  const m = /attendance_correction\.(\w+)|hr_api\.(\w+)/.exec(url) || [];
  const fn = m[1] || m[2] || "";
  calls.push({ fn, body });
  if (fn === "get_requests_history")
    return Object.assign({ shift_requests: [], encashments: [], att_requests: [], advances: [] },
                         ATT_WINDOW ? { att_window: ATT_WINDOW } : {});
  if (fn === "reasons")
    return [{ value: "Marked Absent by Mistake", help: "The day shows as absent.",
              becomes: "Present" }];
  if (fn === "raise_correction" || fn === "raise_for_report")
    return { name: "ATT-REQ-0001" };
  if (fn === "get_portal_context")
    return { employee_id: ME, employee_name: "Rahul", is_manager: true,
             team: [], dashboard: {}, cycle: null };
  if (fn === "whose_months_i_can_open") {
    const term = String((JSON.parse(body || "{}") || {}).search || "").toLowerCase();
    return SCOPED.filter(p => !term
      || p.employee_name.toLowerCase().indexOf(term) >= 0
      || p.name.toLowerCase().indexOf(term) >= 0);
  }
  if (fn === "month") {
    const a = JSON.parse(body || "{}");
    const who = a.employee || ME;
    const hit = SCOPED.filter(p => p.name === who)[0];
    return { employee: who, employee_name: hit ? hit.employee_name : "Rahul Sharma",
             is_self: who === ME, can_request: who !== ME, can_review: false,
             can_request_from: null, can_request_basis: null,
             on_behalf_enabled: true, tolerance_mins: 15,
             year: a.year, month: a.month, days: [],
             totals: { present: 0, hours_worked: 0, short_days: 0,
                       missing_punches: 0, late_days: 0, leave: 0 } };
  }
  if (fn === "team_days") return { people: [], rows: [], total: 0 };
  if (fn === "to_review") return REVIEW_ROWS;
  if (fn === "get_inbox")  // 099: the Approvals page reads this and to_review
    return { total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] };
  if (fn === "get_available_features") return {};
  if (fn === "get_checkin_status")
    return { no_employee: 0, employee: { name: ME, employee_name: "Rahul Sharma",
             designation: "Regional Manager", department: "Sales" },
             checked_in: 0, last_action: null, todays_checkins: [] };
  return [];
}

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => LOSE_RAISE && /raise_for_report/.test(String(url))
      ? Promise.reject(new Error("net"))
      : REFUSE_DECIDE && /attendance_correction\.decide/.test(String(url))
      ? (calls.push({ fn: "decide", body: opts && opts.body }), Promise.resolve({ ok: false, status: REFUSE_DECIDE.status,
          json: () => Promise.resolve(REFUSE_DECIDE.message || REFUSE_DECIDE.entry
            ? { exc_type: "ValidationError",
                _server_messages: JSON.stringify([JSON.stringify(REFUSE_DECIDE.entry || { message: REFUSE_DECIDE.message })]) }
            : { exc_type: "PermissionError" }),
          text: () => Promise.resolve("") }))
      : REFUSE_RAISE && /raise_for_report/.test(String(url))
      ? Promise.resolve({ ok: false, status: 417,
          json: () => Promise.resolve({ exc_type: "ValidationError",
            _server_messages: JSON.stringify([JSON.stringify({ message: REFUSE_RAISE })]) }),
          text: () => Promise.resolve("") })
      : Promise.resolve({
      ok: true, status: 200,
      json: () => Promise.resolve({ message: reply(String(url), opts && opts.body) }),
      text: () => Promise.resolve(""),
    });
    const call = (o) => {
      const out = reply(String(o.method || ""), JSON.stringify(o.args || {}));
      if (REFUSE_REQUEST && /submit_attendance_request$/.test(String(o.method || ""))) {
        setTimeout(() => { o.callback && o.callback({
          exc: "frappe.exceptions.ValidationError", exc_type: "ValidationError",
          _server_messages: JSON.stringify([JSON.stringify({ message: REFUSE_REQUEST })]) }); }, 0);
        return Promise.resolve({});
      }
      setTimeout(() => { o.callback && o.callback({ message: out }); }, 0);
      return Promise.resolve({ message: out });
    };
    w.frappe = { call, csrf_token: "x", boot: {}, ui: {}, _messages: {} };
  },
});

const { window } = dom;
const doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));

/* The form reads its two fields straight from the DOM, so they have to exist
   for either branch to send anything at all. */
function putForm(reason) {
  const host = doc.createElement("div");
  host.innerHTML =
    '<select id="ac-reason"><option value="' + reason + '" selected>r</option></select>' +
    '<textarea id="ac-explain">Please regularise her attendance.</textarea>';
  doc.body.appendChild(host);
}

(async () => {
  await settle(400);

  if (typeof window.acSubmit !== "function") {
    bad("acSubmit is not reachable from the page");
    console.log(`### correction DOM test: ${pass} passed, ${fail} failed`);
    process.exit(1);
  }
  ok("acSubmit is reachable from the page");

  putForm("Marked Absent by Mistake");

  // ── Somebody else's month: the manager's endpoint ──────────────────
  window.acState.employee = REPORT;
  window.acState.data = { employee: REPORT, employee_name: "Neha Kumar",
                          is_self: false, can_request: true, days: [] };
  calls.length = 0;
  window.acSubmit("2026-10-14");
  await settle(250);

  const onBehalf = calls.find(c => c.fn === "raise_for_report");
  const wrongOne = calls.find(c => c.fn === "raise_correction");

  onBehalf ? ok("a report's day is sent to raise_for_report")
           : bad("raise_for_report was never called for a report's day");
  wrongOne ? bad("raise_correction was called for somebody else's day - "
                 + "that endpoint raises for the CALLER and returns 403")
           : ok("raise_correction is not used for somebody else's day");

  if (onBehalf) {
    const sent = JSON.parse(onBehalf.body || "{}");
    const args = sent.args || sent;
    (args.employee === REPORT)
      ? ok("the request names the employee it is for")
      : bad("employee not sent, or wrong: " + JSON.stringify(args));
    (args.from_date === "2026-10-14")
      ? ok("the request carries the day being corrected")
      : bad("from_date not sent, or wrong: " + JSON.stringify(args));
  }

  // ── My own month: the ordinary endpoint, unchanged ─────────────────
  // A person's own day goes to the ordinary endpoint, never the on-behalf one.
  putForm("Marked Absent by Mistake");
  window.acState.employee = null;
  window.acState.data = { employee: ME, employee_name: "Rahul Sharma",
                          is_self: true, can_request: true, days: [] };
  calls.length = 0;
  window.acSubmit("2026-10-14");
  await settle(250);

  calls.find(c => c.fn === "raise_correction")
    ? ok("my own day still goes to raise_correction")
    : bad("my own day no longer reaches raise_correction");
  calls.find(c => c.fn === "raise_for_report")
    ? bad("my own day was sent on-behalf, which names me as my own manager")
    : ok("my own day is not sent on-behalf");

  // ── ALV-432: a written reason when filing for somebody else ────────
  // ALV-418 made the server refuse raise_for_report without an explanation.
  // The form must say so and stop an empty one before sending; a person's
  // own request still goes with the list reason alone.
  const freshForm = (explanation) => {
    ["ac-reason", "ac-explain", "tr-reason", "tr-explain"].forEach(id => {
      let n; while ((n = doc.getElementById(id))) n.parentElement.remove();
    });
    const host = doc.createElement("div");
    host.innerHTML =
      '<select id="ac-reason"><option value="Marked Absent by Mistake" selected>r</option></select>' +
      '<textarea id="ac-explain"></textarea>';
    host.querySelector("#ac-explain").value = explanation;
    doc.body.appendChild(host);
  };
  const toastWords = () => [...doc.querySelectorAll("#toast-wrap .toast")].map(t => t.textContent).join(" | ");

  freshForm("   ");
  window.acState.employee = REPORT;
  window.acState.data = { employee: REPORT, employee_name: "Neha Kumar",
                          is_self: false, can_request: true, days: [] };
  calls.length = 0;
  window.acSubmit("2026-10-14");
  await settle(250);
  calls.some(c => c.fn === "raise_for_report")
    ? bad("ALV-432: a report's day with no written reason was sent anyway")
    : ok("ALV-432: a report's day with no written reason is not sent");
  /Write a reason so HR can decide/.test(toastWords())
    ? ok("ALV-432: the manager is told to write a reason")
    : bad("ALV-432: no 'Write a reason' message: " + toastWords());

  freshForm("");
  window.acState.employee = null;
  window.acState.data = { employee: ME, employee_name: "Rahul Sharma",
                          is_self: true, can_request: true, days: [] };
  calls.length = 0;
  window.acSubmit("2026-10-14");
  await settle(250);
  calls.some(c => c.fn === "raise_correction")
    ? ok("ALV-432: my own day with no written reason is still sent")
    : bad("ALV-432: my own day was stopped for having no written reason");

  if (typeof window.acForm === "function") {
    window.acState.data = { employee: REPORT, is_self: false, days: [] };
    const other = window.acForm({});
    window.acState.data = { employee: ME, is_self: true, days: [] };
    const mine = window.acForm({});
    /Reason <span class="pfx-req">Required<\/span>/.test(other) && /id="ac-explain" required/.test(other)
      ? ok("ALV-432: the form for a report's day marks the reason Required")
      : bad("ALV-432: the form for a report's day does not mark the reason Required");
    /Anything HR should know/.test(mine) && !/pfx-req/.test(mine)
      ? ok("ALV-432: my own form keeps the optional box")
      : bad("ALV-432: my own form changed");
  } else {
    bad("ALV-432: acForm is not reachable from the page");
  }

  if (typeof window.trSubmit === "function" && typeof window.trAskForm === "function") {
    /Reason <span class="pfx-req">Required<\/span>/.test(window.trAskForm({ employee: REPORT, date: "2026-10-14" }))
      ? ok("ALV-432: the team page's form marks the reason Required")
      : bad("ALV-432: the team page's form does not mark the reason Required");
    ["ac-reason", "ac-explain"].forEach(id => { const n = doc.getElementById(id); if (n) n.parentElement.remove(); });
    const host = doc.createElement("div");
    host.innerHTML = '<select id="tr-reason"><option value="Marked Absent by Mistake" selected>r</option></select>'
      + '<textarea id="tr-explain"></textarea>';
    doc.body.appendChild(host);
    calls.length = 0;
    await window.trSubmit(REPORT, "2026-10-14");
    await settle(250);
    calls.some(c => c.fn === "raise_for_report")
      ? bad("ALV-432: the team page sent a report's day with no written reason")
      : ok("ALV-432: the team page does not send a report's day with no written reason");
    doc.getElementById("tr-explain").value = "Forgot to scan out.";
    calls.length = 0;
    await window.trSubmit(REPORT, "2026-10-14");
    await settle(250);
    calls.some(c => c.fn === "raise_for_report")
      ? ok("ALV-432: with a written reason, the team page sends it")
      : bad("ALV-432: the team page did not send even with a reason");
    host.remove();
  } else {
    bad("ALV-432: trSubmit or trAskForm is not reachable from the page");
  }
  putForm("Marked Absent by Mistake");

  // ── One press, one request (18 Oct 2026) ───────────────────────────
  // The error log held two calls 35ms apart, and the second arrived with no
  // body at all - so a correct refusal reached the screen as a Python error
  // about missing arguments. Nothing in this file sent twice, but nothing
  // stopped a second press either. Now a press while one is in flight does
  // nothing.
  putForm("Marked Absent by Mistake");
  window.acState.employee = REPORT;
  window.acState.data = { employee: REPORT, employee_name: "Neha Kumar",
                          is_self: false, can_request: true, days: [] };
  calls.length = 0;
  window.acSubmit("2026-10-14");
  window.acSubmit("2026-10-14");
  await settle(250);
  const pressed = calls.filter(c => c.fn === "raise_for_report").length;
  pressed === 1 ? ok("two presses send one request")
                : bad("two presses sent " + pressed + " requests");

  // Nothing incomplete leaves the page: JSON.stringify drops an undefined
  // value silently, which is how a missing employee became an unhelpful
  // server error.
  putForm("Marked Absent by Mistake");
  window.acState.employee = null;
  window.acState.data = { employee: null, employee_name: "Neha Kumar",
                          is_self: false, can_request: true, days: [] };
  calls.length = 0;
  window.acSubmit("2026-10-14");
  await settle(250);
  /* Only correction calls count. The page's bell timers (the goals badge at
     1.5 s, and since slice 066 the grooming notices) fire on their own clock
     and used to land inside this window, failing the run at random. */
  const sent = calls.filter(c => c.fn);
  sent.length === 0
    ? ok("a request with nobody named is never sent")
    : bad("an incomplete request was sent: " + JSON.stringify(sent));

  // ── The form is offered exactly where the server would accept it ───
  // `can_request_from` is the oldest day a manager may file for. Blank now
  // means NO LIMIT, so it comes back as null far more often than it did -
  // and null must mean "offer every day", never "hide everything".
  const day = (date) => ({
    date: date, weekday: "Wed", status: "Present", hours: 8, expected_hours: 8,
    short_by: 0, late_by_mins: 0, grace_mins: 0, punches: [], attendance: "A1",
    missing_punch: false, request: null, holiday: null, leave_type: null,
    shift_starts: "09:00", shift_ends: "18:00", in_time: "09:00",
    out_time: "18:00", is_future: false,
  });
  const totals = { present: 1, hours_worked: 8, short_days: 0,
                   missing_punches: 0, late_days: 0, leave: 0 };
  const paint = (extra) => {
    window.acState.open = null;
    window.acState.employee = REPORT;
    window.acState.data = Object.assign(
      { employee: REPORT, employee_name: "Neha Kumar", is_self: false,
        can_request: true, tolerance_mins: 15, totals: totals,
        days: [day("2026-10-01"), day("2026-10-14")] }, extra);
    window.acToggle("2026-10-01");
    return (doc.getElementById("ac-body") || {}).innerHTML || "";
  };

  const noLimit = paint({ can_request_from: null, can_request_basis: null });
  /ac-form/.test(noLimit)
    ? ok("no limit offers the form on an old day")
    : bad("no limit hid the form - null must mean 'offer every day'");

  const bounded = paint({ can_request_from: "2026-10-10",
                          can_request_basis: "working days on this person's own holiday list" });
  !/ac-form/.test(bounded)
    ? ok("a day older than the window is not offered a form")
    : bad("the form was offered on a day the server would refuse");
  /10 Oct 2026/.test(bounded)
    ? ok("and the page says which day is the oldest they can ask about")
    : bad("the oldest day was not named: " + bounded.slice(0, 400));

  const switchedOff = paint({ can_request: false, can_request_from: null,
                              on_behalf_enabled: false });
  /does not let a manager/.test(switchedOff)
    ? ok("with the setting off the page says so, in plain words")
    : bad("the switched-off page did not explain itself");

  // ── A person's OWN day, under the employee window (slice 084) ──────
  // The server flags each of the person's own days. The sheet shows a sentence
  // instead of a form for a day it refuses, a strip and the form for the
  // joining day, and the form as always for any other day. Nobody reads the
  // manager's words about their own day.
  const paintOwn = (flag, extra) => {
    window.acState.open = null;
    window.acState.employee = null;
    window.acState.data = Object.assign(
      { employee: ME, employee_name: "Rahul Sharma", is_self: true,
        can_request: true, tolerance_mins: 15, totals: totals,
        can_request_from: "2026-10-12",
        can_request_basis: "working days on this person's own holiday list",
        joined_on: "2026-10-01",
        days: [Object.assign(day("2026-10-01"), flag ? { own_window: flag } : {})] },
      extra || {});
    window.acToggle("2026-10-01");
    return (doc.getElementById("ac-body") || {}).innerHTML || "";
  };
  const own = paintOwn("outside");
  (!/ac-form/.test(own) && !/Ask HR to fix this day/.test(own))
    ? ok("an own day the window refuses shows no form and no button")
    : bad("the form was offered on a day the server would refuse");
  (/Mon 12 Oct/.test(own) && /older than your organisation lets you raise yourself/.test(own)
   && /tell HR which day it was and why/.test(own))
    ? ok("it names the oldest day, in words, and HR's route")
    : bad("the own-day sentence is missing or wrong: " + own.slice(0, 500));
  (/The one exception is your joining day, Thu 1 Oct/.test(own))
    ? ok("and names the joining day as the one exception")
    : bad("the joining-day exception was not named");
  !/a manager can file within/.test(own)
    ? ok("an employee never reads the manager's sentence about their own day")
    : bad("the manager's wording reached an employee's own day");
  const joining = paintOwn("joining");
  (/ac-form/.test(joining) && /This is your joining day, so you can always ask about it/.test(joining))
    ? ok("the joining day gets its strip and the form")
    : bad("the joining day did not get the strip and the form");
  const open = paintOwn(null);
  (/ac-form/.test(open) && !/joining day/.test(open))
    ? ok("a day inside the window is drawn exactly as before")
    : bad("an open day changed");

  // ── The Attendance Request page (slice 084) ────────────────────────
  // The note under the title, the words under From, no `min`, Submit never
  // greyed, and a refusal beside the button with what was typed left alone.
  ATT_WINDOW = { from: "2026-10-12", basis: "working days on this person's own holiday list",
                 joined_on: "2026-10-01" };
  window.loadAttReqPanel();
  await settle(300);
  const note = (doc.getElementById("ar-window-note") || {}).textContent || "";
  (/You can ask about days from Mon 12 Oct onwards\./.test(note)
   && /Your joining day, Thu 1 Oct, is always allowed\./.test(note)
   && /tell HR which day and why/.test(note))
    ? ok("the page says the oldest day before anything is typed")
    : bad("the note under the title is missing or wrong: " + note);
  const from = doc.getElementById("ar-from-date"), to = doc.getElementById("ar-to-date");
  const inline = () => (doc.getElementById("ar-window-inline") || {}).textContent || "";
  const pick = (a, b) => {
    from.value = a; to.value = b;
    from.dispatchEvent(new window.Event("change", { bubbles: true }));
  };
  pick("2026-10-05", "2026-10-05");
  (/older than your organisation lets you raise yourself/.test(inline()) && /Mon 12 Oct/.test(inline()))
    ? ok("an old From says so under itself, in words")
    : bad("no inline sentence for an old From: " + inline());
  const submitNow = () => Array.from(doc.querySelectorAll("#panel-att-req .btn-primary"))
                               .filter(b => /submitAttendanceRequest/.test(b.getAttribute("onclick") || ""))[0];
  (submitNow() && !submitNow().disabled)
    ? ok("Submit is not greyed on a day the server will refuse")
    : bad("Submit was greyed on an old day");
  pick("2026-10-01", "2026-10-01");
  (inline() === "Your joining day: you can always ask about this day.")
    ? ok("the joining day alone is told it is allowed")
    : bad("joining day inline wrong: " + inline());
  pick("2026-10-01", "2026-10-14");
  (/can be asked about on its own: set To to the same day/.test(inline()))
    ? ok("the joining day with a longer range is told to set To to the same day")
    : bad("range inline wrong: " + inline());
  pick("2026-10-14", "2026-10-14");
  (inline() === "") ? ok("a day inside the window says nothing")
                    : bad("an open day was given a sentence: " + inline());
  (!from.hasAttribute("min") && !to.hasAttribute("min"))
    ? ok("neither date has a min, which would grey the one old day that is allowed")
    : bad("a date input carries a min");
  const submit = Array.from(doc.querySelectorAll("#panel-att-req .btn-primary"))
                      .filter(b => /submitAttendanceRequest/.test(b.getAttribute("onclick") || ""))[0];
  (submit && !submit.disabled) ? ok("Submit is never greyed")
                               : bad("Submit is missing or disabled");

  REFUSE_REQUEST = "This day is older than your organisation lets you raise yourself. The oldest day you can raise yourself is Mon 12 Oct.";
  pick("2026-10-05", "2026-10-05");
  doc.getElementById("ar-reason").innerHTML = '<option value="On Duty" selected>On Duty</option>';
  doc.getElementById("ar-explanation").value = "I was on a site visit.";
  calls.length = 0;
  window.submitAttendanceRequest();
  await settle(300);
  const refusal = doc.getElementById("ar-refusal");
  (calls.some(c => c.fn === "submit_attendance_request"))
    ? ok("Submit sends the request, whatever the page thinks of the date")
    : bad("Submit did not send: the server must be the one to refuse");
  (refusal && refusal.style.display !== "none" && refusal.getAttribute("role") === "alert"
   && /^Nothing was sent\. This day is older/.test(refusal.textContent)
   && /What you typed is still here\.$/.test(refusal.textContent))
    ? ok("the refusal is beside the button, says nothing was sent, and is an alert")
    : bad("the refusal box is missing or wrong: " + (refusal && refusal.textContent));
  (doc.getElementById("ar-explanation").value === "I was on a site visit." && from.value === "2026-10-05")
    ? ok("what was typed is left alone")
    : bad("the form lost what was typed");
  REFUSE_REQUEST = null;
  ATT_WINDOW = null;

  // ── Whose record: the person picker (19 Oct 2026) ──────────────────
  // Surbhi, on a 403-entry dropdown: "there should be a way to do a text
  // based search with the drop down". What is pinned here is the three things
  // that make it safe as well as usable - the search happens on the server,
  // "Whole team" survives, and the whole control works from the keyboard.
  const key = (k) => {
    const box = doc.getElementById("ac-pick-q");
    const ev = new window.KeyboardEvent("keydown", { key: k, bubbles: true,
                                                     cancelable: true });
    box.dispatchEvent(ev);
    return ev;
  };
  const rows = () => Array.from(doc.querySelectorAll("#ac-pick-list .ac-pick-o"))
                          .map(li => li.textContent);

  window.acState.people = null;        // as a fresh page would be
  window.acState.employee = null;
  window.acState.team = false;
  await window.acOpen();
  await settle(300);

  const box = doc.getElementById("ac-pick-q");
  box ? ok("the picker is a text box you can type in")
      : bad("there is no search box on the attendance bar");
  if (!box) {
    console.log(`### correction DOM test: ${pass} passed, ${fail} failed`);
    process.exit(1);
  }
  (box.getAttribute("role") === "combobox")
    ? ok("it tells a screen reader it is a combobox")
    : bad("the box has no combobox role");
  (doc.querySelector('label[for="ac-pick-q"]') !== null)
    ? ok("and it has a label")
    : bad("the search box has no label");

  // An empty box must not be an empty list: twelve reports should be there
  // without typing a letter. A click is what opens it - focus deliberately
  // does not, or choosing somebody would reopen the list it just closed.
  box.focus();
  box.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  const idle = rows();
  (idle.length === 2 + SCOPED.length)
    ? ok("an empty box lists everyone it can, with no typing")
    : bad("an empty box listed " + idle.length + " rows: " + JSON.stringify(idle));
  /Whole team/.test(idle[0] || "")
    ? ok('"Whole team" is the first entry')
    : bad('"Whole team" is not first: ' + JSON.stringify(idle));

  // Typing narrows it, and the narrowing is the SERVER's.
  calls.length = 0;
  box.value = "neh";
  window.acPickType("neh");
  await settle(420);
  const asked = calls.filter(c => c.fn === "whose_months_i_can_open");
  const sentTerm = asked.length
    ? (JSON.parse(asked[asked.length - 1].body || "{}").search || "") : "";
  (sentTerm === "neh")
    ? ok("the typed words are sent to whose_months_i_can_open")
    : bad("the search was not sent to the server: " + JSON.stringify(calls));
  const narrowed = rows();
  (narrowed.length === 1 && /Neha Kumar/.test(narrowed[0]))
    ? ok("typing narrows the list to the match")
    : bad("typing did not narrow the list: " + JSON.stringify(narrowed));
  !narrowed.some(t => t.indexOf(OUTSIDER) >= 0)
    ? ok("somebody outside the manager's line never appears")
    : bad("a name from outside the reporting line was shown: "
          + JSON.stringify(narrowed));
  /HR-EMP-00005/.test(narrowed[0] || "")
    ? ok("the row shows the employee ID as well as the name")
    : bad("the row does not show the employee ID: " + narrowed[0]);

  // Arrow keys, Enter, Escape - and the highlight a screen reader reads.
  const down = key("ArrowDown");
  down.defaultPrevented
    ? ok("ArrowDown moves the highlight instead of the cursor")
    : bad("ArrowDown was not handled");
  (box.getAttribute("aria-activedescendant") || "").indexOf("ac-pick-o") === 0
    ? ok("the highlighted row is named in aria-activedescendant")
    : bad("no aria-activedescendant: "
          + box.getAttribute("aria-activedescendant"));
  (doc.querySelectorAll('#ac-pick-list [aria-selected="true"]').length === 1)
    ? ok("exactly one row is marked selected")
    : bad("the selected row is not marked");

  calls.length = 0;
  const enter = key("Enter");
  await settle(300);
  enter.defaultPrevented
    ? ok("Enter takes the highlighted row")
    : bad("Enter was not handled");
  (window.acState.employee === REPORT)
    ? ok("and the page moves to that person's record")
    : bad("Enter did not open the person: " + window.acState.employee);
  (doc.getElementById("ac-pick-list").hidden === true)
    ? ok("the list closes once a choice is made")
    : bad("the list stayed open after a choice");
  (doc.activeElement && doc.activeElement.id === "ac-pick-q")
    ? ok("the keyboard stays in the search box after a choice")
    : bad("the keyboard was thrown out of the box: "
          + (doc.activeElement && doc.activeElement.id));

  window.acPickShow();
  const esc = key("Escape");
  (esc.defaultPrevented && doc.getElementById("ac-pick-list").hidden === true)
    ? ok("Escape closes the list")
    : bad("Escape did not close the list");

  // "Whole team" still switches to the cross-person list.
  window.acPickShow();
  window.acPickChoose(0);
  await settle(300);
  (window.acState.team === true)
    ? ok('"Whole team" still switches to the whole-team list')
    : bad('"Whole team" did not switch the page');
  (doc.getElementById("ac-team").style.display !== "none")
    ? ok("and the whole-team list is the thing on screen")
    : bad("the whole-team list is still hidden");

  // ── HR's review rows follow the server's can_decide (068) ─────────────
  // Slice 099: these rows moved from the Attendance page to the Approvals page,
  // so this section now opens that page. What each row must do is unchanged:
  // the server says who may decide today, and a button that will be refused is
  // not offered. Changed on purpose (099, F3).
  // DTC, 22 Oct 2026: Approve was offered on a request still inside the
  // manager's two working days, and the server refused it with a 403.
  const WAIT = "This is still with Vaneet Garg until 24-10-2026. You can decide it as HR from then.";
  REVIEW_ROWS.push(
    { name: "ATR-1", employee: REPORT, employee_name: "Neha Kumar", reason: "On Duty",
      from_date: "2026-10-20", to_date: "2026-10-20", can_decide: true, not_yet: null },
    { name: "ATR-2", employee: "HR-EMP-00009", employee_name: "Vikas Rana",
      reason: "On Duty", from_date: "2026-10-21", to_date: "2026-10-21",
      can_decide: false, not_yet: WAIT });
  // The page opens once the inbox answer has said this person may review.
  window.apGate({ total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] });
  window.switchPanel("approvals", null);
  await settle(400);
  const cards = [...doc.querySelectorAll("#ap-body .ap-it")];
  const decideIn = (el) => [...el.querySelectorAll('button[data-ap="ok"], button[data-ap="no"]')].length;
  (cards.length === 2) ? ok("both waiting requests are listed")
                       : bad("expected two review rows, got " + cards.length);
  (cards[0] && decideIn(cards[0]) === 2)
    ? ok("a request HR may decide today has Approve and Decline")
    : bad("the decidable row lost its buttons");
  (cards[1] && decideIn(cards[1]) === 0)
    ? ok("a request HR may not decide yet has no Approve or Decline")
    : bad("a button the server will refuse is still offered");
  (cards[1] && cards[1].textContent.indexOf("still with Vaneet Garg until 24-10-2026") >= 0)
    ? ok("and it says who has it and until when")
    : bad("the waiting row does not say why");
  (cards[1] && /See their month/.test(cards[1].textContent))
    ? ok("the waiting row can still open the month")
    : bad("the waiting row lost 'See their month'");

  // ── ALV-434: a refused approval is said on the row, and stays ──────
  // Grace, 22 Nov 2026: HR pressed Approve and "nothing happened" - the only
  // sign was a 3-second toast. The refusal now sits on the row as plain text.
  const approveOn = (card) => card.querySelector('button[data-ap="ok"]');
  REFUSE_DECIDE = { status: 417, message:
    "Workflow State transition not allowed from <strong>Draft</strong> to <strong>Approved</strong>" };
  let card0 = doc.querySelectorAll("#ap-body .ap-it")[0];
  let btn = card0 && approveOn(card0);
  if (!btn) { bad("ALV-434: no Approve button to press"); }
  else {
    btn.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
    await settle(300);
    const box = card0.querySelector(".ap-refused");
    (box && box.getAttribute("role") === "alert" && /transition not allowed from Draft to Approved/.test(box.textContent))
      ? ok("ALV-434: the server's refusal is written on the card")
      : bad("ALV-434: no refusal on the card: " + (box ? box.textContent : "none"));
    (box && !/<strong>/.test(box.textContent))
      ? ok("ALV-434: the refusal is plain text, not tags")
      : bad("ALV-434: the refusal shows raw tags");
  }
  REFUSE_DECIDE = { status: 403, message: "" };
  btn && btn.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  await settle(300);
  const box2 = card0 && card0.querySelector(".ap-refused");
  (box2 && /no reason came back\. Nothing was changed/.test(box2.textContent))
    ? ok("ALV-434: a refusal with no sentence still says what to do")
    : bad("ALV-434: a wordless refusal said: " + (box2 ? box2.textContent : "nothing"));
  (card0 && card0.querySelectorAll(".ap-refused").length === 1)
    ? ok("ALV-434: a second refusal replaces the first, not a pile")
    : bad("ALV-434: refusals pile up on the card");

  // ── A refusal that is a TABLE must read as words, never as CSV ─────
  // Surbhi, 26 Nov 2026: an On Duty request whose day was already Present was
  // refused by Frappe HR with a table (as_table), and the card showed
  // "Date,Reason,Action,17-11-2026,Attendance status unchanged,Skip". The
  // server's message is an ARRAY of rows; put into an Error it printed as commas.
  window.frappe = window.frappe || {};
  window.frappe.boot = { sysdefaults: { date_format: "dd-mm-yyyy" } };
  REFUSE_DECIDE = { status: 417, entry: {
    message: [["Date", "Reason", "Action"], ["17-11-2026", "Attendance status unchanged", "Skip"]],
    as_table: true, title: "No attendance records to create due to following reasons" } };
  btn && btn.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  await settle(300);
  const tbox = card0 && card0.querySelector(".ap-refused");
  const tlines = tbox ? tbox.textContent.split("\n") : [];
  (tbox && !/Date,Reason/.test(tbox.textContent) && tbox.textContent.indexOf(",") < 0)
    ? ok("table refusal: no run of commas on the card")
    : bad("table refusal printed as CSV: " + (tbox ? tbox.textContent : "no box"));
  (tlines[0] === "No attendance records to create due to following reasons:" && tlines[2] === "17 Nov 2026 — Attendance status unchanged — Skip")
    ? ok("table refusal: title, then one line per row, date as 17 Nov 2026")
    : bad("table refusal lines were: " + JSON.stringify(tlines));
  // The line breaks are kept by the stylesheet's rule for the refusal box (the
  // old card set it inline; the Approvals page uses a class).
  (/\.ap-refused\s*\{[^}]*white-space:\s*pre-line/.test(PANELS_CSS))
    ? ok("table refusal: the box keeps its line breaks")
    : bad("the refusal box does not keep line breaks");
  const tt = [...doc.querySelectorAll(".toast")].pop();
  (tt && /\bmulti\b/.test(tt.className) && !/Date,Reason/.test(tt.textContent))
    ? ok("table refusal: the toast is the same words, flagged multi-line")
    : bad("toast for a table refusal: " + (tt ? tt.className + " | " + tt.textContent : "none"));
  // A table cell is data: markup in it must stay text.
  REFUSE_DECIDE = { status: 417, entry: { message: [["<img src=x onerror=window.__pwn=1>", "ok"]], as_table: true } };
  btn && btn.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  await settle(300);
  const xbox = card0 && card0.querySelector(".ap-refused");
  (xbox && !xbox.querySelector("img") && !window.__pwn)
    ? ok("table refusal: a cell with markup stays text")
    : bad("markup in a table cell became markup");
  REFUSE_DECIDE = null;

  // ── The month reads newest first, and stops at today ───────────────
  //
  // Surbhi, 26 Oct 2026: "show the latest attendance on the top (i.e.
  // descending order), don't show the days yet to come." The server still
  // sends day 1 to the end of the month, because the six totals above the
  // table are counted over the whole month; the table is what changes.
  const dayOf = (n, future) => ({
    date: "2026-10-" + String(n).padStart(2, "0"),
    weekday: "Monday", state: future ? "future" : "present", future: !!future,
    status: future ? null : "Present", attendance: future ? null : "ATT-" + n,
    in_time: future ? null : "09:45", out_time: future ? null : "19:00",
    hours: future ? 0 : 9.25, expected_hours: 9, missing_punch: 0,
    is_late: 0, late_by_mins: 0, holiday: null, weekly_off: 0,
    leave_type: null, request: null, marks: null,
  });
  window.acState.open = null;
  window.acState.team = false;
  window.acState.data = {
    employee: ME, employee_name: "Rahul Sharma", is_self: true,
    year: 2026, month: 10, tolerance_mins: 15,
    days: [dayOf(24), dayOf(25), dayOf(26), dayOf(27, true), dayOf(28, true)],
    totals: { present: 3, hours_worked: 27.75, short_days: 0,
              missing_punches: 0, late_days: 0, leave: 0 },
  };
  window.acPaint();

  const dates = [...doc.querySelectorAll("#ac-body table.aco-tbl tbody tr, #ac-body table.ac-tbl tbody tr")]
    .map(tr => (tr.className || "") + "|" + tr.textContent)
    .map(t => (/\b(2[0-9]) Oct/.exec(t) || [])[1])
    .filter(Boolean);

  (dates[0] === "26")
    ? ok("the month opens on the latest day, not the first")
    : bad("the top row is " + dates[0] + " Oct, expected 26");
  (dates.join(",") === "26,25,24")
    ? ok("the days run newest first and stop at today")
    : bad("rows were " + dates.join(",") + ", expected 26,25,24");
  (doc.querySelector("#ac-body").textContent.indexOf("To come") < 0)
    ? ok("no day still to come is drawn")
    : bad("a future day is still on screen");

  // ── Held day, slice 085: the screen gaps ─────────────────────────────
  const toasts = () => [...doc.querySelectorAll("#toast-wrap .toast")].map(t => t.textContent);
  /* ALV-490 release 2: a manager's (or HR's) held day is sent from the same panel as the employee's, through
     raise_for_report. The lost-answer and refusal rules of slice 085 (AC-30) still hold. */
  const putPanel = async () => {
    window.acState.employee = "EMP-9";
    window.acState.data = { employee: "EMP-9", employee_name: "Sunita Devi", is_self: false, can_request: true, on_behalf_enabled: true,
      year: 2026, month: 10, tolerance_mins: 15, hold_on: 1,
      days: [{ date: "2026-10-14", weekday: "Wednesday", state: "past", attendance: "ATT-1", status: "Held", held: true, held_punches: 1,
               shift_starts: "09:00", shift_ends: "18:00", punches: [{ at: "09:00", log_type: "IN" }], request: null }],
      totals: { present: 0, hours_worked: 0, short_days: 0, missing_punches: 0, late_days: 0, leave: 0, held: 1 } };
    window.acState.open = "2026-10-14";
    window.acPaint();
    await settle(30);
    window.acPfStep("fix");
    window.acPfPick("h", "6"); window.acPfPick("m", "30"); window.acPfPick("ap", "PM");
    window.acPfWhy("Forgot to scan");
  };
  window.acState.employee = null;

  // AC-30, a lost answer: it may have gone through, so the server is asked first
  // and no second request is sent.
  await putPanel();
  LOSE_RAISE = true;
  calls.length = 0;
  doc.querySelector("#toast-wrap").innerHTML = "";
  window.acPfSend();
  await settle(300);
  LOSE_RAISE = false;
  toasts().some(t => /may have gone through/i.test(t))
    ? ok("a lost answer says it may have gone through")
    : bad("a lost answer did not say so: " + JSON.stringify(toasts()));
  calls.filter(c => c.fn === "month").length >= 1
    ? ok("a lost answer asks the server before offering a second send")
    : bad("the server was not asked after a lost answer");
  calls.filter(c => c.fn === "raise_for_report").length === 0
    ? ok("a lost answer is not sent twice")
    : bad("a lost answer was re-sent");

  // AC-30, a refusal: the server's own words, beside the button and in a message, and what was picked stays.
  await putPanel();
  REFUSE_RAISE = "You have used your 3 requests this month.";
  doc.querySelector("#toast-wrap").innerHTML = "";
  window.acPfSend();
  await settle(300);
  REFUSE_RAISE = null;
  toasts().some(t => /You have used your 3 requests this month\./.test(t)) && /You have used your 3 requests this month\./.test((doc.getElementById("pfx-refusal") || {}).textContent || "")
    ? ok("a refused send shows the server's words beside the button and in a message")
    : bad("a refused send said: " + JSON.stringify(toasts()));
  (window.acPf.h === 6 && window.acPf.why === "Forgot to scan" && !doc.getElementById("pfx-send").disabled)
    ? ok("and what was picked is still there, so it can be sent again")
    : bad("the picks were lost after a refusal");
  window.acState.employee = null;

  // ── ALV-648: a manager's view of a held day whose punches already pair ─────────────────────
  // Same fault as the employee's own panel, and the manager would be refused in the same way.
  // The sentence is third person here, because this is somebody else's day.
  window.acState.employee = "EMP-9";
  window.acState.data = { employee: "EMP-9", employee_name: "Sunita Devi", is_self: false, can_request: true, on_behalf_enabled: true,
    year: 2026, month: 10, tolerance_mins: 15, hold_on: 1,
    days: [{ date: "2026-10-14", weekday: "Wednesday", state: "past", attendance: "ATT-1", status: "Held", held: true, held_punches: 2,
             shift_starts: "09:00", shift_ends: "18:00",
             punches: [{ at: "09:00", log_type: "IN" }, { at: "18:00", log_type: "OUT" }], request: null }],
    totals: { present: 0, hours_worked: 0, short_days: 0, missing_punches: 0, late_days: 0, leave: 0, held: 1 } };
  window.acState.open = null;
  window.acPaint();
  await settle(10);
  window.acOpenDay("2026-10-14");
  await settle(60);
  /* acHeldForm draws into its own #pfx-<date> host (acPfPaint fills it a tick later), not .aco-panel. */
  const pairedEl = doc.getElementById("pfx-2026-10-14");
  (pairedEl && pairedEl.textContent.trim())
    ? ok("ALV-648: the manager's panel for that day is drawn and filled (so the checks below are real)")
    : bad("ALV-648: no panel was drawn, so nothing below was tested");
  const pairedPanel = (pairedEl || doc.body).textContent.replace(/\s+/g, " ");
  !/Add missing time/.test(pairedPanel)
    ? ok("ALV-648: a held day whose punches pair offers the manager no Add missing time button")
    : bad("ALV-648: the manager was still offered the button on a day the server would refuse");
  /Sunita’s scans on this day already go in and out/.test(pairedPanel) && /Ask HR to look at it/.test(pairedPanel)
    ? ok("ALV-648: and it says whose scans they are, in the third person")
    : bad("ALV-648: the manager's sentence was wrong: " + pairedPanel.slice(0, 300));
  /* The held card (acHeldBox) is its own box beside the panel, so it is read on its own. */
  const heldCard = doc.querySelector(".ac-heldbox");
  const heldText = (heldCard || doc.body).textContent.replace(/\s+/g, " ");
  heldCard ? ok("ALV-648: the held card is drawn (so the check below is real)")
           : bad("ALV-648: no held card was drawn, so the check below tested nothing");
  /no punch is missing/.test(heldText) && !/One punch is missing/.test(heldText)
    ? ok("ALV-648: the held card no longer claims a punch is missing when they pair")
    : bad("ALV-648: the held card still claims a punch is missing: " + heldText.slice(0, 300));
  // A viewer who cannot review is not offered the release, because the server would refuse them.
  !doc.getElementById("ac-held-release")
    ? ok("ALV-648: no Release button for somebody who cannot review")
    : bad("ALV-648: a non-reviewer was offered Release this day");
  window.acState.employee = null; window.acState.open = null;

  // ── ALV-648: the reviewer's Release button ────────────────────────────────────────────────
  window.acState.employee = "EMP-9";
  window.acState.data = { employee: "EMP-9", employee_name: "Sunita Devi", is_self: false, can_request: true,
    on_behalf_enabled: true, can_review: true,
    year: 2026, month: 10, tolerance_mins: 15, hold_on: 1,
    days: [{ date: "2026-10-14", weekday: "Wednesday", state: "past", attendance: "ATT-1", status: "Held", held: true, held_punches: 2,
             shift_starts: "09:00", shift_ends: "18:00",
             punches: [{ at: "09:00", log_type: "IN" }, { at: "18:00", log_type: "OUT" }], request: null }],
    totals: { present: 0, hours_worked: 0, short_days: 0, missing_punches: 0, late_days: 0, leave: 0, held: 1 } };
  window.acState.open = null; window.acPaint(); await settle(10);
  window.acOpenDay("2026-10-14"); await settle(60);
  const relBtn = doc.getElementById("ac-held-release");
  relBtn ? ok("ALV-648: a reviewer gets Release this day on a held day whose punches pair")
         : bad("ALV-648: the reviewer was given no way to release the day");
  /The hours are worked out from the punches above/.test((doc.querySelector(".ac-heldact") || {}).textContent || "")
    ? ok("ALV-648: and it says the hours come from the punches, not from anything typed")
    : bad("ALV-648: the note beside Release is missing");
  // It must never be offered on the reviewer's OWN day: the server refuses it (SEC-9).
  window.acState.data.is_self = true;
  window.acState.open = null; window.acPaint(); await settle(10);
  window.acOpenDay("2026-10-14"); await settle(60);
  !doc.getElementById("ac-held-release")
    ? ok("ALV-648: no Release button on your own day")
    : bad("ALV-648: Release this day was offered on the reviewer's own day");
  window.acState.employee = null; window.acState.open = null;

  // The row of a held day carries one tag, not a second "Sent to HR" one.
  window.acState.data = { employee: ME, employee_name: "Rahul Sharma", is_self: true,
    year: 2026, month: 10, tolerance_mins: 15, hold_on: 1,
    days: [{ date: "2026-10-14", weekday: "Wednesday", state: "past", attendance: "ATT-1", status: "Held", held: true,
             held_punches: 1, punches: [{ at: "09:00" }],
             request: { state: "waiting", creation: "2026-10-15 10:00:00" } }],
    totals: { present: 0, hours_worked: 0, short_days: 0, missing_punches: 0, late_days: 0,
              leave: 0, held: 1 } };
  window.acPaint();
  const rowText = doc.querySelector("#ac-body").textContent;
  /Held/.test(rowText) ? ok("the held day is drawn") : bad("the held day is not on screen");
  /* alv-punchfix-simplify: one status word per row - Waiting for HR replaces Held, it is not added to it. */
  doc.querySelectorAll("#ac-body .aco-tbl tbody tr")[0].querySelectorAll(".ac-tag").length === 1
    ? ok("no second Sent to HR tag on the row")
    : bad("the Sent to HR tag is still on the row");

  /* ── ALV-653: a clean month must not claim the person is PAID ──────────────────────────────
     THE BUG THIS PINS. The banner said "No held days. Every day this month is paid." The count
     behind it is the OPEN month's only (`attendance_correction._totals`), and the panel opens on the current
     month, so on 1 December the 92 DTC people with unfixed - and unpaid - November held days
     were told every day was paid. The sentence must describe the month on screen, never pay. */
  window.acState.employee = null; window.acState.open = null;
  window.acState.data = { employee: ME, employee_name: "Rahul Sharma", is_self: true,
    year: 2026, month: 12, tolerance_mins: 15, hold_on: 1, days: [],
    totals: { present: 0, hours_worked: 0, short_days: 0, missing_punches: 0, late_days: 0,
              leave: 0, held: 0 } };
  window.acPaint();
  const clean = (doc.querySelector(".ac-banner") || {}).textContent || "";
  /No held days in December 2026/.test(clean)
    ? ok("ALV-653: a clean month names the month on screen")
    : bad("ALV-653: the clean-month banner does not name the month: " + JSON.stringify(clean));
  !/paid/i.test(clean)
    ? ok("ALV-653: and it makes no claim about pay")
    : bad("ALV-653: the banner still claims the month is paid: " + JSON.stringify(clean));
  /* The warning case is untouched: a held day in the open month still says it is not paid,
     because there the statement is true and it is the whole point of the banner. */
  window.acState.data.totals.held = 2;
  window.acPaint();
  const warned = (doc.querySelector(".ac-banner") || {}).textContent || "";
  /2 days are Held/.test(warned) && /Not paid until fixed/.test(warned)
    ? ok("ALV-653: a held day in the open month still says it is not paid")
    : bad("ALV-653: the held-day warning changed: " + JSON.stringify(warned));

  console.log(`### correction DOM test: ${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})();
