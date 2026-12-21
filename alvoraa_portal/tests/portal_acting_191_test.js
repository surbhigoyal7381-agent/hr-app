/* Slice 191 (ALV-745): the line and the box a manager meets when asking HR to fix a report's day.
   Pins what is DRAWN (the line, the box, the refusal) and what is SENT (told_in_person), on the day form and
   on the Whole team row form; that the box is never pre-ticked; that the buttons are on the right on the
   manager forms only; that the several-days toast keeps today's words; and the words that must never appear. */

const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok  = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const check = (c, m) => (c ? ok(m) : bad(m));

const calls = [];
let REFUSE = null;
const REASONS = [{ value: "On Duty", help: "", becomes: "Present" }];
function reply(url, body) {
  const m = /(held_team|attendance_correction|punch_fix|hr_api|inbox_api)\.(\w+)/.exec(url) || [];
  calls.push({ fn: m[2] || "", body });
  if (m[2] === "reasons") return REASONS;
  if (m[2] === "raise_for_report") return { name: "REQ-1" };
  if (m[2] === "team_days") return { nobody: false, total: 0, start: 0, page_length: 50, counts: {}, people: [], rows: [], asker_name: "Meena Sharma" };
  if (m[2] === "get_inbox") return { total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] };
  return [];
}
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "http://dtc.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => REFUSE && /raise_for_report/.test(String(url))
      ? (calls.push({ fn: "raise_for_report", body: opts && opts.body }), Promise.resolve({ ok: false, status: 417, json: () => Promise.resolve({ exc_type: "ValidationError",
          _server_messages: JSON.stringify([JSON.stringify({ message: REFUSE })]) }), text: () => Promise.resolve("") }))
      : Promise.resolve({ ok: true, status: 200,
          json: () => Promise.resolve({ message: reply(String(url), opts && opts.body) }), text: () => Promise.resolve("") });
    w.frappe = { call: () => Promise.resolve({ message: [] }), csrf_token: "x", boot: { user: { full_name: "Meena" } },
                 session: { user: "meena@example.com" }, ui: {}, _messages: {} };
  },
});
const { window } = dom;
const doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
/* jsdom answers some #id lookups on a fresh form with null; walking the tree does not. */
const byId = (root, id) => [...root.querySelectorAll("*")].find(e => e.id === id) || null;
const txt = el => (el ? el.textContent.replace(/\s+/g, " ").trim() : "");
const toasts = () => [...doc.querySelectorAll("#toast-wrap .toast")].map(t => t.textContent);
const lastRaise = () => { const c = calls.filter(x => x.fn === "raise_for_report").pop(); const b = JSON.parse(c.body || "{}"); return b.args || b; };
const S3 = "Ravi has no login, so HR cannot show them this request. Tell Ravi in person, then tick the box. Nothing was sent.";

function openAc(needs) {
  window.acState.reasons = REASONS;
  window.acState.employee = "E1";
  window.acState.data = { employee: "E1", employee_name: "Ravi Kumar", is_self: false, can_request: true, days: [],
                          needs_tick: needs, asker_name: "Meena Sharma" };
  const host = doc.createElement("div"); host.className = "ac-host";
  host.innerHTML = window.acForm({ date: "2026-12-14" });
  doc.querySelectorAll(".ac-host").forEach(h => h.remove());
  doc.body.appendChild(host);
  return host;
}

(async function run() {
  await settle(100);
  if (!doc.getElementById("toast-wrap")) { const t = doc.createElement("div"); t.id = "toast-wrap"; doc.body.appendChild(t); }

  // ── the day form, report with no login ───────────────────────────────────────────────────
  let host = openAc(true);
  check(txt(host.querySelector("#ac-one")) === "You are asking HR to count Ravi's 14 Dec. HR decides. Your name, Meena Sharma, is on this.",
        "S1: the line names the person, the day and the manager");
  check(!/HR decides this\. Your name goes on the request/.test(txt(host)), "the old help sentence is replaced, not kept beside it");
  const box = host.querySelector("#ac-told");
  check(box && box.type === "checkbox" && box.checked === false, "the box is there and is not ticked");
  check(!!host.querySelector('label[for="ac-told"]') && /I told Ravi in person\./.test(txt(host.querySelector('label[for="ac-told"]'))), "the box has a visible label: I told Ravi in person.");
  check(/Required/.test(txt(host.querySelector('label[for="ac-told"]'))), "Required is said in words");
  check(/Ravi has no login, so the portal cannot show them this request\./.test(txt(host)), "S2b: the help under the box says why");
  box.checked = true;
  host = openAc(true);
  check(host.querySelector("#ac-told").checked === false, "AC-15: opened again, the box is not ticked (never pre-ticked)");

  // ── a report with a login: the line only ─────────────────────────────────────────────────
  host = openAc(false);
  check(!host.querySelector("#ac-told") && /Your name, Meena Sharma, is on this\./.test(txt(host)), "S1 only, no box, for a report with a login");

  // ── buttons ───────────────────────────────────────────────────────────────────────────────
  check(host.querySelector(".ac-acts").classList.contains("ac-acts-r"), "the manager form's buttons are right-aligned");
  window.acState.data.is_self = true;
  const own = doc.createElement("div"); own.innerHTML = window.acForm({ date: "2026-12-14" });
  check(!own.querySelector(".ac-acts").classList.contains("ac-acts-r"), "the employee's own form is not moved");
  check(byId(own, "ac-refusal").classList.contains("ac-err") && !byId(own, "ac-refusal").classList.contains("ac-help"), "the employee's own refusal is red too (.ac-err), by her decision of 21 Dec");
  window.acState.data.is_self = false;

  // ── what is sent, and the refusal ────────────────────────────────────────────────────────
  host = openAc(true);
  doc.getElementById("ac-reason").value = "On Duty"; doc.getElementById("ac-explain").value = "Worked at the other site";
  REFUSE = S3;
  window.acSubmit("2026-12-14"); await settle(250);
  check(!("told_in_person" in lastRaise()), "unticked: told_in_person is not sent at all");
  const ref = doc.getElementById("ac-refusal");
  check(txt(ref) === S3 && ref.style.display !== "none", "S3 shows inside the form, once (no doubled 'Nothing was sent.')");
  check(ref.getAttribute("role") === "alert", "the refusal is an alert");
  check(doc.getElementById("ac-explain").value === "Worked at the other site", "what was typed is still there");
  REFUSE = null;
  doc.getElementById("ac-told").checked = true;
  window.acSubmit("2026-12-14"); await settle(250);
  check(lastRaise().told_in_person === 1, "ticked: told_in_person 1 is sent");
  check(toasts().some(t => t === "Sent to HR. HR decides. It is recorded that you told Ravi in person."), "S5: the success toast");

  // ── the Whole team row form ──────────────────────────────────────────────────────────────
  window.trState.data = { asker_name: "Meena Sharma", rows: [] };
  const row = { employee: "E1", employee_name: "Ravi Kumar", date: "2026-12-14", can_raise: true, needs_tick: true };
  const th = doc.createElement("div"); th.innerHTML = window.trAskForm(row); doc.body.appendChild(th);
  check(txt(th.querySelector("#tr-one")) === "You are asking HR to count Ravi's 14 Dec. HR decides. Your name, Meena Sharma, is on this.", "row form: the same line");
  check(th.querySelector("#tr-told") && th.querySelector("#tr-told").checked === false, "row form: the box, unticked");
  check(!!th.querySelector("#tr-refusal") && th.querySelector("#tr-refusal").getAttribute("role") === "alert", "row form: a place for the refusal");
  check(th.querySelector(".ac-acts").classList.contains("ac-acts-r"), "row form: buttons on the right");
  doc.getElementById("tr-reason").value = "On Duty"; doc.getElementById("tr-explain").value = "Worked elsewhere";
  REFUSE = S3;
  window.trSubmit("E1", "2026-12-14"); await settle(250);
  check(txt(doc.getElementById("tr-refusal")) === S3, "row form: the refusal stays inside the form");
  check(toasts().filter(t => t === S3).length >= 1, "row form: and is also a toast");
  check(doc.getElementById("tr-explain").value === "Worked elsewhere", "row form: typed text stays");
  REFUSE = null;
  doc.getElementById("tr-told").checked = true;
  window.trSubmit("E1", "2026-12-14"); await settle(250);
  check(lastRaise().told_in_person === 1, "row form: the tick is sent");

  // several days: the line reads for a run, the toast keeps today's words
  th.remove();
  const th2 = doc.createElement("div"); th2.innerHTML = window.trAskForm(row); doc.body.appendChild(th2);
  const last = doc.getElementById("tr-last");
  last.value = "2026-12-16"; last.dispatchEvent(new window.Event("change"));
  check(/You are asking HR to count Ravi's 3 days, 14 Dec to 16 Dec\. HR decides once, for all 3 days\. Your name, Meena Sharma, is on this\./.test(txt(doc.getElementById("tr-one"))), "S1m: the line for a run of days");
  doc.getElementById("tr-reason").value = "On Duty"; doc.getElementById("tr-explain").value = "x";
  doc.getElementById("tr-told").checked = true;
  window.trSubmit("E1", "2026-12-14"); await settle(250);
  check(toasts().includes("Sent to HR. 3 days, one request. HR will decide once."), "several days: the toast keeps today's words");

  // ── the missing-scan form (acHeldForm): the same line and box above "Send to HR for Ravi" ─────────────
  const day = (date, wd, extra) => Object.assign({ date, weekday: wd, state: "present", attendance: "A-" + date, status: "Present", shift: "S",
    in_time: "09:00", out_time: "18:00", hours: 9, expected_hours: 9, punches: [], request: null, own_window: "inside" }, extra);
  window._features = {};
  window.acState.employee = "E1"; window.acState.team = false;
  window.acState.data = { employee: "E1", employee_name: "Ravi Kumar", is_self: false, can_request: true, on_behalf_enabled: true,
    year: 2026, month: 12, tolerance_mins: 15, hold_on: 1, needs_tick: true, asker_name: "Meena Sharma",
    days: [day("2026-12-14", "Monday", { status: "Held", held: true, held_punches: 1, in_time: "09:33", out_time: null, hours: 0,
                                          shift_starts: "09:00", shift_ends: "18:00", punches: [{ at: "09:33", log_type: "IN" }] })],
    totals: { present: 0, hours_worked: 0, short_days: 0, missing_punches: 0, late_days: 0, leave: 0, held: 1 } };
  window.acState.open = "2026-12-14";
  window.acPaint(); await settle(30);
  window.acPfStep("fix"); window.acPfPick("h", "8"); window.acPfPick("m", "30"); window.acPfPick("ap", "PM");
  check(txt(doc.getElementById("pfx-one")) === "You are asking HR to count Ravi's 14 Dec. HR decides. Your name, Meena Sharma, is on this.", "missing-scan form: the same line");
  const pt = doc.getElementById("pfx-told");
  check(pt && pt.checked === false, "missing-scan form: the box, unticked");
  check(!!doc.getElementById("pfx-refusal") && doc.getElementById("pfx-refusal").getAttribute("role") === "alert", "missing-scan form: the refusal box is there");
  const pr = doc.getElementById("pfx-refusal"); pr.textContent = S3; pr.hidden = false;
  pt.checked = true; pt.dispatchEvent(new window.Event("change"));
  check(pr.hidden === true && pr.textContent === "", "missing-scan form: ticking clears the tell-them refusal");
  check(window.acPf.told === true, "missing-scan form: and the tick is still remembered");
  pr.textContent = "Wait for the picture to finish sending, then press Send again."; pr.hidden = false;
  pt.checked = false; pt.dispatchEvent(new window.Event("change")); pt.checked = true; pt.dispatchEvent(new window.Event("change"));
  check(pr.hidden === false && pr.textContent.startsWith("Wait for"), "missing-scan form: a refusal about something else stays");
  pr.textContent = ""; pr.hidden = true;
  window.acPfPick("m", "35");
  check(doc.getElementById("pfx-told") && doc.getElementById("pfx-told").checked === true, "missing-scan form: a tick survives a redraw of the panel");
  check(!!doc.querySelector("#pfx-one") && doc.querySelector("#pfx-one").classList.contains("ac-you"), "missing-scan form: the line is .ac-you");

  // D1 (fix round 1): the manager's button is a normal one on the right (prototype v2 screen C), and the toast says what the other two forms say
  check(!!doc.querySelector("#pfx-send") && doc.querySelector("#pfx-send").parentNode.classList.contains("ac-acts-r") && !doc.querySelector("#pfx-send").classList.contains("pfx-big"),
        "missing-scan form: the button is on the right, not full width");
  window.acPfWhy("Forgot to scan");
  doc.getElementById("toast-wrap").innerHTML = "";   // earlier forms toasted the same words
  window.acPfSend(); await settle(250);
  check(lastRaise().told_in_person === 1, "missing-scan form: the tick is sent");
  check(toasts().includes("Sent to HR. HR decides. It is recorded that you told Ravi in person."), "missing-scan form: S5 toast, no login");
  window.acState.employee = "E1"; window.acState.team = false;
  window.acState.data = { employee: "E1", employee_name: "Ravi Kumar", is_self: false, can_request: true, on_behalf_enabled: true,
    year: 2026, month: 12, tolerance_mins: 15, hold_on: 1, needs_tick: false, asker_name: "Meena Sharma",
    days: [day("2026-12-14", "Monday", { status: "Held", held: true, held_punches: 1, in_time: "09:33", out_time: null, hours: 0,
                                          shift_starts: "09:00", shift_ends: "18:00", punches: [{ at: "09:33", log_type: "IN" }] })],
    totals: { present: 0, hours_worked: 0, short_days: 0, missing_punches: 0, late_days: 0, leave: 0, held: 1 } };
  window.acState.open = "2026-12-14"; window.acPaint(); await settle(30);
  window.acPfStep("fix"); window.acPfPick("h", "8"); window.acPfPick("m", "30"); window.acPfPick("ap", "PM"); window.acPfWhy("Forgot to scan");
  check(!doc.getElementById("pfx-told"), "missing-scan form: no box for a report with a login");
  doc.getElementById("toast-wrap").innerHTML = "";
  window.acPfSend(); await settle(250);
  check(toasts().includes("Sent to HR. HR decides."), "missing-scan form: the toast for a report with a login is exactly Sent to HR. HR decides.");

  // D2: what HR reads in the queue (apRowHtml, the "att" row)
  const hrRow = a => { const d = doc.createElement("div");
    d.innerHTML = window.apRowHtml("att", { name: "R1", employee_name: "Ravi Kumar", reason: "On Duty", from_date: "2026-12-14", to_date: "2026-12-14", card: {}, acting: a });
    return txt(d); };
  const told = hrRow({ by: "Meena Sharma", told: "Told in person" });
  check(told.includes("Raised by: Meena Sharma (their manager)"), "HR queue: Raised by line");
  check(told.includes("Told in person: Yes · Meena Sharma says they told Ravi in person (a claim, not a check)"), "HR queue: Told in person, a claim");
  const hrLines = a => { const d = doc.createElement("div");
    d.innerHTML = window.apRowHtml("att", { name: "R1", employee_name: "Ravi Kumar", reason: "On Duty", from_date: "2026-12-14", to_date: "2026-12-14", card: {}, acting: a });
    return [...d.querySelectorAll(".ap-l2")].map(e => txt(e)); };
  check(hrLines({ by: "Meena Sharma", told: "Not needed" }).includes("Told in person: Not needed · Ravi has a login"), "HR queue: the Not needed line is exactly this, nothing after 'has a login'");
  const ownRow = hrRow(undefined);
  check(!ownRow.includes("Raised by") && !ownRow.includes("Told in person"), "HR queue: an own request shows neither line");

  // Fix round 2 (architect M1, m1): the drawn look, checked on classes and on the style rules, not only the words
  const css = require("fs").readFileSync(require("path").join(__dirname, "..", "alvoraa_portal", "public", "css", "ess", "panels.css"), "utf8");
  const rule = sel => { const m = new RegExp("(?:^|\\n)" + sel.replace(/\./g, "\\.") + "\\{([^}]*)\\}").exec(css); return m ? m[1] : ""; };
  check(/background:var\(--primary-lt\)/.test(rule(".ac-you")) && /color:var\(--text\)/.test(rule(".ac-you")), "the line is a tinted block in full text colour (.ac-you)");
  check(/color:var\(--red\)/.test(rule(".ac-err")) && /font-weight:600/.test(rule(".ac-err")) && /background:var\(--red-lt\)/.test(rule(".ac-err")), "the refusal is a red, bold, tinted block (.ac-err)");
  check(/font-weight:600/.test(rule(".ac-told-row")), "the tick label is bold");
  const dh = openAc(true);
  check(dh.querySelector("#ac-one").classList.contains("ac-you"), "day form: the line is .ac-you, not help text");
  const btnTexts = [...dh.querySelectorAll(".ac-acts button")].map(b => b.textContent);
  // U1 (PM review): ticking takes away the tell-them refusal and only that one
  const dr = byId(dh, "ac-refusal"), dtick = byId(dh, "ac-told");
  dr.textContent = S3; dr.style.display = "";
  dtick.checked = true; dtick.dispatchEvent(new window.Event("change"));
  check(dr.style.display === "none" && dr.textContent === "", "day form: ticking clears the tell-them refusal");
  dr.textContent = "Your company needs proof for this fix."; dr.style.display = "";
  dtick.checked = false; dtick.dispatchEvent(new window.Event("change")); dtick.checked = true; dtick.dispatchEvent(new window.Event("change"));
  check(dr.style.display === "" && dr.textContent.startsWith("Your company"), "day form: a refusal about something else stays");
  // the day form's line turns into the several-days sentence when the last day moves
  const dl = byId(dh, "ac-last"); dl.value = "2026-12-16"; dl.dispatchEvent(new window.Event("change"));
  check(/You are asking HR to count Ravi's 3 days, 14 Dec to 16 Dec\. HR decides once, for all 3 days\. Your name, Meena Sharma, is on this\./.test(txt(byId(dh, "ac-one"))), "day form: the line changes to the several-days sentence");
  dr.textContent = ""; dr.style.display = "none";
  check(byId(dh, "ac-refusal").classList.contains("ac-err"), "day form (manager): the refusal is .ac-err");
  check(/max-width:420px/.test(rule(".ac-acts.ac-acts-r")), "the manager's buttons stay within 420 px (R3)");
  check(/--checkbox-size:24px/.test(rule(".ac-told-row input")) && /background-repeat:no-repeat/.test(rule(".ac-told-row input")) && /padding:0/.test(rule(".ac-told-row input")), "the tick box is 24 px with one tick that does not repeat (R2)");
  check(btnTexts[0] === "Cancel" && btnTexts[btnTexts.length - 1] === "Ask HR to fix this day", "day form: Cancel on the left, the main button on the right");
  const th3 = doc.createElement("div"); th3.innerHTML = window.trAskForm(row); doc.body.appendChild(th3);
  check(byId(th3, "tr-one").classList.contains("ac-you"), "row form: the line is .ac-you");
  check(byId(th3, "tr-refusal").classList.contains("ac-err") && !byId(th3, "tr-refusal").classList.contains("ac-help"), "row form: the refusal is .ac-err");
  // N2: a refusal that is showing goes away when the next press fails a browser-side check
  th3.remove(); th2.remove();
  const th4 = doc.createElement("div"); th4.innerHTML = window.trAskForm(row); doc.body.appendChild(th4);
  const tb4 = byId(th4, "tr-refusal"); tb4.textContent = S3; tb4.style.display = "";
  doc.getElementById("tr-reason").value = "";
  window.trSubmit("E1", "2026-12-14"); await settle(50);
  check(tb4.textContent === "" && tb4.style.display === "none", "row form: an old refusal is cleared when a later check fails");
  const t4 = byId(th4, "tr-told"); tb4.textContent = S3; tb4.style.display = "";
  t4.checked = true; t4.dispatchEvent(new window.Event("change"));
  check(tb4.style.display === "none" && tb4.textContent === "", "row form: ticking clears the tell-them refusal");
  tb4.textContent = "Write a reason so HR can decide."; tb4.style.display = "";
  t4.checked = false; t4.dispatchEvent(new window.Event("change")); t4.checked = true; t4.dispatchEvent(new window.Event("change"));
  check(tb4.style.display === "" && tb4.textContent.startsWith("Write a reason"), "row form: a refusal about something else stays");
  th4.remove();

  // ── words that must never appear ─────────────────────────────────────────────────────────
  const all = [txt(host), txt(th2), toasts().join(" ")].join(" ").toLowerCase();
  check(!/consent|agreed|confirmed by employee|illiterate|uneducated/.test(all), "AC-30: no banned word on screen");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
