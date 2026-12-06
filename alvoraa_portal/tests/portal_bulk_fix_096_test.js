/* Slice 096: what the page SENDS and what it draws for a manager asking HR to fix a run of days, the same days
   for several people, and what the employee sees and may say. Pins the payload (the 28 Oct 2026 rule), the
   rules of the copy box, that nothing typed reaches browser storage, and the words that must never appear. */

const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok  = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const check = (c, m) => (c ? ok(m) : bad(m));

const calls = [];
let BULK_ROWS = [];
let SEND_ANSWER = null;
let REVIEW = [];
let PREPAY = { month: "2026-11-01", rows: [], manager_waiting: 0 };
const REASONS = ["Forgot to Punch In", "Forgot to Punch Out", "Missed Punch Both Ways", "Marked Absent by Mistake", "Work From Home",
                 "On Duty", "Field Work", "Training", "Other"].map(v => ({ value: v, help: "", becomes: v === "Work From Home" ? "Work From Home" : "Present" }));
const TEAM = { nobody: false, total: 1, start: 0, page_length: 50, counts: {}, people: [],
  rows: [{ employee: "E1", employee_name: "Ravi Kumar", date: "2026-11-12", status: "Absent", can_raise: true, flag: "absent" }] };

function reply(url, body) {
  const m = /(held_team|attendance_correction|punch_fix|hr_api|inbox_api)\.(\w+)/.exec(url) || [];
  calls.push({ fn: m[2] || "", body });
  if (m[2] === "bulk_days") return { nobody: false, from: "2026-11-12", to: "2026-11-16", total: BULK_ROWS.length, start: 0, page_length: 50,
    rows: BULK_ROWS, not_listed: 2, held_count: 3, first_held_day: "2026-11-13" };
  if (m[2] === "send_bulk") return SEND_ANSWER;
  if (m[2] === "to_review") return REVIEW;
  if (m[2] === "get_inbox") return { total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] };
  if (m[2] === "ask_hr") return { ok: true };
  if (m[2] === "team_days") return TEAM;
  if (m[2] === "reasons") return REASONS;
  if (m[2] === "before_payroll") return PREPAY;
  if (m[2] === "held_days") return { nobody: false, hold_on: true, day: "2026-11-13", days: [], total: 0, start: 0, page_length: 50, rows: [] };
  return [];
}
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "http://dtc.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => Promise.resolve({ ok: true, status: 200,
      json: () => Promise.resolve({ message: reply(String(url), opts && opts.body) }), text: () => Promise.resolve("") });
    w.frappe = { call: () => Promise.resolve({ message: [] }), csrf_token: "x", boot: { user: { full_name: "Mgr" } },
                 session: { user: "mgr@example.com" }, ui: {}, _messages: {} };
  },
});
const { window } = dom;
const doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const sent = fn => calls.filter(c => c.fn === fn);
const text = () => doc.getElementById("tr-body").textContent.replace(/\s+/g, " ");

(async function run() {
  await settle(80);
  for (const id of ["tr-bar", "tr-chips", "tr-body", "tr-pager", "ac-review-wrap", "ac-review"]) {
    const d = doc.createElement("div"); d.id = id; doc.body.appendChild(d);
  }
  window.acState.reasons = REASONS;
  const stored = () => { try { return window.localStorage.length + window.sessionStorage.length; } catch (e) { return 0; } };
  const body = n => JSON.parse(sent(n)[sent(n).length - 1].body);

  // ── US-1, AC-1 to AC-3, AC-5, AC-9: the Last day box on the Whole team form ───────────────
  const host = doc.createElement("div"); host.innerHTML = window.trAskForm({ employee: "E1", date: "2026-11-12" }); doc.body.appendChild(host);
  const last = doc.getElementById("tr-last");
  check(last && last.value === "2026-11-12" && last.min === "2026-11-12" && last.max === "2026-11-18", "AC-2: the Last day box starts on the first day and allows up to 7 days");
  check(/Up to 7 days/.test(host.textContent) && /First day: Thu 12 Nov 2026\. Leave the last day as it is to ask for one day only\./.test(host.textContent), "AC-1 and AC-12: the labels and the help carry the date in words");
  check(doc.getElementById("tr-reason").options.length === 10, "AC-3: one day offers the nine reasons of today");
  doc.getElementById("tr-reason").value = "Other";
  last.value = "2026-11-16"; last.dispatchEvent(new window.Event("change"));
  const six = [...doc.getElementById("tr-reason").options].map(o => o.value).filter(Boolean);
  check(six.join("|") === "Missed Punch Both Ways|Marked Absent by Mistake|Work From Home|On Duty|Field Work|Training", "AC-3: several days offers exactly the six reasons, in order");
  check(doc.getElementById("tr-reason").value === "", "AC-3: a reason picked before (Other) is cleared, not kept");
  check(/Covers 5 days, Thu 12 Nov 2026 to Mon 16 Nov 2026\./.test(doc.getElementById("tr-sev").textContent) && doc.getElementById("tr-send").textContent === "Send 5 days to HR", "AC-4 and AC-5: Covers N days, and the button says Send 5 days to HR");
  check(/HR decides once, for all 5 days\. Your name goes on the request\./.test(doc.getElementById("tr-one").textContent), "AC-6: five days read \"HR decides once, for all 5 days\"");
  last.value = "2026-11-12"; last.dispatchEvent(new window.Event("change"));
  check(/HR decides this\. Your name goes on the request, so they know you are standing behind it\./.test(doc.getElementById("tr-one").textContent), "AC-6: one day keeps the one-day sentence");
  last.value = "2026-11-16"; last.dispatchEvent(new window.Event("change"));
  last.value = "2026-11-20"; last.dispatchEvent(new window.Event("change"));
  const err = doc.getElementById("tr-last-err");
  check(!err.hidden && err.getAttribute("role") === "alert" && /7 days at most in one request\. The last day you can pick is Wed 18 Nov 2026\. For more days, send a second request\./.test(err.textContent), "AC-9: eight days gives the sentence, in an alert");
  last.value = "2026-11-10"; last.dispatchEvent(new window.Event("change"));
  check(/The last day cannot be before the first day\./.test(err.textContent), "AC-9: a last day before the first");
  // the payload
  last.value = "2026-11-16"; last.dispatchEvent(new window.Event("change"));
  doc.getElementById("tr-reason").value = "Marked Absent by Mistake";
  doc.getElementById("tr-explain").value = "Door reader was down";
  await window.trSubmit("E1", "2026-11-12"); await settle(30);
  let b = body("raise_for_report");
  check(b.employee === "E1" && b.from_date === "2026-11-12" && b.to_date === "2026-11-16" && b.reason === "Marked Absent by Mistake", "the POST carries the Last day as to_date");
  last.value = "2026-11-12"; last.dispatchEvent(new window.Event("change"));
  doc.getElementById("tr-reason").value = "Other";
  await window.trSubmit("E1", "2026-11-12"); await settle(30);
  b = body("raise_for_report");
  check(b.to_date === b.from_date, "AC-1: left alone, the Last day equals the first day");
  host.remove();
  // the month-page form, for a report's day only
  window.acState.data = { employee: "E1", is_self: false, days: [] };
  const af = doc.createElement("div"); af.innerHTML = window.acForm({ date: "2026-11-12" }); doc.body.appendChild(af);
  check(!!doc.getElementById("ac-last") && /Ask HR to fix this day/.test(af.textContent), "AC-1: the month page form has the Last day box beside the one-day button");
  check(/HR decides this\. Your name goes on the request, so they know you are standing behind it\./.test(doc.getElementById("ac-one").textContent), "AC-6: the month page says the one-day sentence");
  window.acState.data = { employee: "E1", is_self: false, days: [
    { date: "2026-11-12", attendance: "A1", status: "Absent" }, { date: "2026-11-13", attendance: "A2", status: "Absent" }, { date: "2026-11-14", attendance: "A3", status: "Absent" },
    { date: "2026-11-15", attendance: null, status: null, holiday: "Weekly off", weekly_off: true }, { date: "2026-11-16", attendance: "A4", status: "Absent" }] };
  doc.getElementById("ac-last").value = "2026-11-16"; doc.getElementById("ac-last").dispatchEvent(new window.Event("change"));
  check(/Covers 5 days, Thu 12 Nov 2026 to Mon 16 Nov 2026\. 4 Absent, 1 weekly off\./.test(doc.getElementById("ac-sev").textContent), "AC-4: the month page counts the Absent days and the weekly off");
  check(!doc.getElementById("ac-off").hidden && doc.getElementById("ac-off").textContent === "Sun 15 Nov is a weekly off. It is left as it is.", "AC-4: and names the weekly off");
  check(/HR decides once, for all 5 days\. Your name goes on the request\./.test(doc.getElementById("ac-one").textContent), "AC-6: the month page says the several-days sentence");
  af.remove();
  window.acState.data = { employee: "ME", is_self: true, days: [] };
  const sf = doc.createElement("div"); sf.innerHTML = window.acForm({ date: "2026-11-12" });
  check(!sf.querySelector("#ac-last"), "an employee's own form has no Last day box");

  // ── US-4, US-5: the several-people view ─────────────────────────────────────────────────
  BULK_ROWS = [
    { employee: "E1", employee_name: "Ravi Kumar", kind: "fix", dates: ["2026-11-12", "2026-11-13"], held_dates: [] },
    { employee: "E2", employee_name: "Meena Rao", kind: "fix", dates: ["2026-11-14"], held_dates: [] },
    { employee: "E3", employee_name: "Anita Verma", kind: "waiting", dates: ["2026-11-12"], held_dates: [], waiting_day: "2026-11-14" },
    { employee: "E4", employee_name: "Sonu Das", kind: "held", dates: ["2026-11-12"], held_dates: ["2026-11-13"] },
  ];
  window.bk.first = "2026-11-12"; window.bk.last = "2026-11-16";
  await window.trLoad(); await settle(60);
  check(!!doc.querySelector(".bk-open"), "AC-33: the button Fix for several people sits beside the chips");
  window.bkOpen(); await settle(80);
  check(sent("bulk_days").length >= 1 && body("bulk_days").from_date === "2026-11-12" && body("bulk_days").to_date === "2026-11-16", "the list is read for the two days");
  const boxes = [...doc.querySelectorAll('.bk-list input[type=checkbox]')];
  check(boxes.length === 2, "AC-34 and AC-42: only the two who can be fixed have a tick; a waiting and a held person have none");
  check(!/select all/i.test(text()) && ![...doc.querySelectorAll("#tr-body input[type=checkbox]")].some(c => /all/i.test(c.id || "")), "AC-34: there is no select-all control");
  check(/3 held days on these dates need a time\./.test(text()) && /Open Held view \(3\)/.test(text()) && /This screen is for Absent days only\./.test(text()), "AC-69 to AC-71: the Held pointer and its count");
  check(/Already waiting with HR for Sat 14 Nov 2026\./.test(text()) && /Held on Fri 13 Nov 2026: a punch is missing\./.test(text()), "AC-73: the waiting and held rows say why they have no tick");
  check(/2 people are not listed: they have nothing to fix on these days\./.test(text()), "AC-26: the line counts people and names nobody");
  // tick, copy rules (AC-37)
  boxes[0].checked = true; boxes[0].dispatchEvent(new window.Event("change")); await settle(10);
  check(!!doc.getElementById("bk-t-E1") && /Add a reason to include Ravi\./.test(text()) && !doc.getElementById("bk-go").disabled === false, "AC-35 and AC-38: a ticked person gets a box, and is not ready without words");
  doc.getElementById("bk-reason").value = "Marked Absent by Mistake"; doc.getElementById("bk-reason").dispatchEvent(new window.Event("change"));
  check(/The day would be marked Present\./.test(doc.getElementById("bk-rh").textContent), "the picked reason's own result: Marked Absent by Mistake becomes Present");
  doc.getElementById("bk-reason").value = "Work From Home"; doc.getElementById("bk-reason").dispatchEvent(new window.Event("change"));
  check(/The day would be marked Work From Home\./.test(doc.getElementById("bk-rh").textContent) && !/marked Present/.test(doc.getElementById("bk-rh").textContent), "the picked reason's own result: Work From Home is not said to become Present");
  doc.getElementById("bk-reason").value = "Marked Absent by Mistake"; doc.getElementById("bk-reason").dispatchEvent(new window.Event("change"));
  check(/Write a reason for each person you tick\. HR needs a reason on every request\. HR and the person can read it\. No health or family details\./.test(text()), "the screen tells the manager that HR and the person read each reason");
  const back = doc.querySelector("#tr-body .bk-link");
  check(back && /Back to the whole team/.test(back.textContent) && /trSet\(&quot;only&quot;,&quot;&quot;\)|trSet\("only",""\)/.test(back.getAttribute("onclick").replace(/&quot;/g, '"').replace(/"/g, "&quot;")), "a Back to the whole team link leads off the several-people view");
  doc.getElementById("bk-copy").checked = true; doc.getElementById("bk-copy").dispatchEvent(new window.Event("change")); await settle(10);
  const shared = doc.getElementById("bk-shared"); shared.value = "Reader was down"; shared.dispatchEvent(new window.Event("input"));
  check(doc.getElementById("bk-t-E1").value === "Reader was down", "AC-37a: typing in the shared box copies into every ticked box");
  check(/Every request keeps its own reason\. HR and the person can read it\. No health or family details\./.test(text()), "the shared box says every request keeps its own reason and who reads it");
  doc.getElementById("bk-t-E1").value = "Ravi was on site"; doc.getElementById("bk-t-E1").dispatchEvent(new window.Event("input"));
  const second = [...doc.querySelectorAll('.bk-list input[type=checkbox]')][1];
  second.checked = true; second.dispatchEvent(new window.Event("change")); await settle(10);
  check(doc.getElementById("bk-t-E2").value === "Reader was down" && doc.getElementById("bk-t-E1").value === "Ravi was on site", "AC-37b: a later tick gets the copy; a box with words is not overwritten");
  doc.getElementById("bk-copy").checked = false; doc.getElementById("bk-copy").dispatchEvent(new window.Event("change")); await settle(10);
  check(doc.getElementById("bk-t-E1").value === "Ravi was on site" && doc.getElementById("bk-t-E2").value === "Reader was down" && !doc.getElementById("bk-shared"), "AC-37d: unticking the copy wipes nothing");
  check(/2 people ready/.test(doc.getElementById("hdl-bar-host").textContent) && /Send 2 to HR/.test(doc.getElementById("bk-go").textContent), "AC-43: the bar counts the people ready");
  // confirm, then send (AC-44, AC-100)
  window.bkAsk();
  const dlg = doc.querySelector('#bk-confirm [role="dialog"]');
  check(dlg && dlg.getAttribute("aria-modal") === "true" && /Send 2 requests to HR\?/.test(dlg.textContent) && /Ravi Kumar:/.test(dlg.textContent) && /Meena Rao:/.test(dlg.textContent), "AC-44: the confirm names each person and their words");
  check(sent("send_bulk").length === 0, "AC-44: nothing is sent before the confirm");
  SEND_ANSWER = { sent: 1, not_sent: 1, results: [{ employee: "E1", ok: true, request: "R1" }, { employee: "E2", ok: false, sentence: "Not sent. Meena already has a request waiting with HR for Sat 14 Nov 2026." }] };
  await window.bkSend(); await settle(80);
  check(sent("send_bulk").length === 1, "AC-49: one POST for the two");
  const rows = JSON.parse(body("send_bulk").rows);
  check(rows.length === 2 && rows.every(r => Object.keys(r).sort().join() === "employee,explanation,from_date,reason,to_date"), "AC-100: a row carries exactly five keys");
  check(rows[0].explanation === "Ravi was on site" && rows[1].explanation === "Reader was down" && rows.every(r => r.reason === "Marked Absent by Mistake" && r.from_date === "2026-11-12" && r.to_date === "2026-11-16"), "AC-100: each row carries its own words and the shared days and reason");
  check(/Sent 1 of 2 to HR\. 1 not sent\. The reason is on each one below\./.test(text()), "AC-45: the amber banner counts what went and what did not");
  const goFirst = [...doc.querySelectorAll("#tr-body .bk-banner button")].filter(x => /Go to the first one/.test(x.textContent))[0];
  check(!!goFirst, "a part-refused send offers Go to the first one");
  goFirst.click();
  check(doc.activeElement === doc.getElementById("bk-t-E2"), "Go to the first one puts the cursor in the first refused person's box");
  check(!!doc.getElementById("bk-t-E2") && doc.getElementById("bk-t-E2").value === "Reader was down" && /Not sent\. Meena already has a request/.test(text()) && /Change the reason or untick, then send again\./.test(text()), "AC-46: a refused person stays ticked, keeps the words and gets the sentence");
  // AC-39: the rows leave in the order shown on the list, not in the order they were ticked
  window.bkTick("E2", true); window.bkType("E2", "second words"); window.bkTick("E1", true); window.bkType("E1", "first words");
  SEND_ANSWER = { sent: 2, not_sent: 0, results: [{ employee: "E1", ok: true, request: "R1" }, { employee: "E2", ok: true, request: "R2" }] };
  await window.bkSend(); await settle(80);
  check(JSON.parse(body("send_bulk").rows).map(r => r.employee).join() === "E1,E2", "AC-39: ticked E2 then E1, sent in the order shown (E1, E2)");
  check(![...doc.querySelectorAll("#tr-body .bk-banner button")].length, "a send where all went offers no Go to the first one");
  check(stored() === 0, "AC-40 and AC-101: nothing typed is in localStorage or sessionStorage");
  check(!/Confirm|Is it right|asked to confirm|reply here/i.test(text()), "AC-78: no sentence about the employee being asked to confirm");

  // ── US-9, US-13: the employee's block and the link ─────────────────────────────────────
  const card = { name: "R1", state: "waiting", from_date: "2026-11-12", to_date: "2026-11-16", days: 5, filed_by_name: "Sunita Rao", sent_on: "2026-11-17",
                 filer_reason: "Reader was down", becomes: "Present", hr_note: null, decided_on: null, changed_days: [], slip_month: null, can_ask_hr: true, asked: false };
  const em = doc.createElement("div"); em.innerHTML = window.bkMine(card); doc.body.appendChild(em);
  const a = em.querySelector("a.bk-link");
  check(a && a.textContent === "Anything not right? Tell your HR." && !em.querySelector("button"), "AC-109: a text link, not a button");
  check(/5 days/.test(em.textContent) && /Sunita Rao sent this on 17 Nov 2026\./.test(em.textContent) && /12 Nov 2026 to 16 Nov 2026/.test(em.textContent) && /Your manager asked HR to change your attendance/.test(em.textContent) && /If this is not right, tell HR now, before it is decided\./.test(em.textContent) && /Absent to Present/.test(em.textContent) && /You do not need to confirm it, and you will see the answer here\./.test(em.textContent), "AC-79: range, who sent it, what it becomes, and no Confirm");
  check(!/concern|One of|sent together|Is it right|reply here/i.test(em.textContent), "AC-80, AC-78: no batch size, no Confirm sentence, no \"concern\", no reply promise");
  window.bkAskOpen("R1");
  check(!!em.querySelector("#bk-ask-R1 button.btn-outline") && /Back/.test(em.querySelector("#bk-ask-R1").textContent), "the question box has a Back button");
  check(/What is not right\?/.test(em.textContent) && /Only HR will read this\./.test(em.textContent) && em.querySelector("textarea").maxLength === 500, "AC-110: one box, Required, the privacy line, 500 characters");
  await window.bkAskSend("R1"); await settle(10);
  check(sent("ask_hr").length === 0 && /Write what is not right/.test(em.textContent), "AC-110: an empty box sends nothing and says what to do");
  em.querySelector("textarea").value = "I was at work on 14 Nov";
  await window.bkAskSend("R1"); await settle(20);
  check(sent("ask_hr").length === 1 && body("ask_hr").name === "R1" && body("ask_hr").text === "I was at work on 14 Nov", "AC-111: the call carries the request and the words");
  check(/Sent to HR\. Your day stays as it is until HR decides\./.test(em.textContent) && !/reply/i.test(em.textContent) && stored() === 0, "AC-112: the confirmation drops \"and reply here\"; nothing stored");
  const asked = doc.createElement("div"); asked.innerHTML = window.bkMine(Object.assign({}, card, { name: "R2", can_ask_hr: false, asked: true }));
  check(!asked.querySelector("a") && /You have told HR\./.test(asked.textContent), "AC-113: after a query the link is gone");
  const declined = doc.createElement("div"); declined.innerHTML = window.bkMine(Object.assign({}, card, { name: "R3", state: "declined", can_ask_hr: false }));
  check(!declined.querySelector("a") && /HR did not approve this\./.test(declined.textContent), "AC-87: a declined request says so and offers no link");
  const done = doc.createElement("div");
  done.innerHTML = window.bkMine(Object.assign({}, card, { name: "R4", state: "approved", decided_on: "2026-11-17", changed_days: ["2026-11-12", "2026-11-13"], slip_month: "November", can_ask_hr: true }));
  check(/HR approved this on 17 Nov 2026\. What changed: Thu 12 Nov, Fri 13 Nov now show Present instead of Absent\./.test(done.textContent) && /Your salary slip for November counts them as worked\./.test(done.textContent), "AC-83 and AC-84: only the changed days, and the slip line when the server says so");
  const noslip = doc.createElement("div"); noslip.innerHTML = window.bkMine(Object.assign({}, card, { name: "R5", state: "approved", decided_on: "2026-11-17", changed_days: ["2026-11-12"], slip_month: null }));
  check(!/salary slip/i.test(noslip.textContent), "AC-85: no slip line when the server sends none");

  // ── US-10, AC-121: what HR sees ────────────────────────────────────────────────────────
  PREPAY = { month: "2026-11-01", rows: [], manager_waiting: 3 };
  await window.acPrepay(); await settle(20);
  const pre = doc.getElementById("ac-prepay");
  check(/3 requests filed by managers are still waiting for HR this month\./.test(pre.textContent) && /They do not stop payroll\./.test(pre.textContent), "AC-121: the count shows on the before-payroll card even when no change is unconfirmed");
  PREPAY = { month: "2026-11-01", rows: [], manager_waiting: 0 };
  await window.acPrepay(); await settle(20);
  check(pre.textContent.trim() === "", "AC-121: with nothing unconfirmed and nothing waiting the card stays hidden, as today");
  REVIEW = [{ name: "R1", employee: "E1", employee_name: "Ravi Kumar", reason: "Marked Absent by Mistake", from_date: "2026-11-12", to_date: "2026-11-16", state: "waiting",
              explanation: "Reader was down\n\nOne of 11 sent together.", query_in_todo: true, can_decide: true, punch_fix: false }];
  // Slice 099 (F3, on purpose): HR's fix rows moved from Attendance to the Approvals page.
  // What each row must say is unchanged, so the same checks now read that page.
  window.apGate({ total: 0, approvals_total: 0, has_employee: true, may_review: true, parts: [] });
  window.switchPanel("approvals", null); await settle(150);
  const hr = doc.getElementById("ap-body").textContent.replace(/\s+/g, " ");
  check(/5 days/.test(hr) && /One of 11 sent together\./.test(hr), "AC-91 and AC-92: HR's card shows the day count and the batch line");
  check(/Ravi Kumar sent HR a query about this request\. Read it in your To Do\./.test(hr) && !/I was at work/.test(hr), "v8: one line on HR's card, with no query words");
  REVIEW[0].query_in_todo = false;
  window.apLoad(); await settle(150);
  check(!/sent HR a query/.test(doc.getElementById("ap-body").textContent), "v8: no line when there is no query");
  check(![...doc.querySelectorAll("#ap-body button")].some(x => /approve all|decline all/i.test(x.textContent)), "AC-94: no control that decides several requests together");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
