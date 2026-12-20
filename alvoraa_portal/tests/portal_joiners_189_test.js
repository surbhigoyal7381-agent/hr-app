/* Slice 189: the New joiners card on Home, driven in jsdom against the real page and the real portal.js.
   The server is a stub. Pins: a due row has Joined and Not here yet; a "soon" row has no button; the
   Pending chip leaves the joiners out and the bell counts them; the Joined press shows Saving and cannot be
   pressed twice; the password is masked until shown; WhatsApp never carries the message in an address; the
   closing guard asks before a password nobody copied is thrown away; nothing a person wrote becomes an element.

   Run: node alvoraa_portal/tests/portal_joiners_189_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want) ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));
const yes = (cond, m) => (cond ? ok(m) : bad(m));

const method = s => String(s).split(".").pop();
/* What the page asks for as it starts, before any test has set a route. */
const BASE_ROUTES = {get_checkin_status: {ok: {no_employee: 1}}, get_portal_context: {ok: {}},
  get_employee_dashboard: {ok: {no_employee: true}}};
let ROUTES = Object.assign({}, BASE_ROUTES);
const CALLS = [];
const HOSTILE = "<img src=x onerror=alert(1)>";

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const name = method(url);
      CALLS.push({name, args: opts && opts.body ? JSON.parse(opts.body) : {}});
      const h = ROUTES[name] === undefined ? {ok: {}} : ROUTES[name];
      if (h === "drop") return Promise.reject(new TypeError("Failed to fetch"));
      const v = typeof h.ok === "function" ? h.ok(CALLS[CALLS.length - 1].args) : h.ok;
      return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve({message: v})});
    };
    /* api() goes through frappe.call: answer the callback with the route's value. */
    const call = (o) => {
      const name = method(o.method);
      CALLS.push({name, args: o.args || {}});
      const h = ROUTES[name] === undefined ? {ok: {}} : ROUTES[name];
      setTimeout(() => {
        if (h === "drop") { o.always && o.always({}); return; }
        o.callback && o.callback({message: h.ok});
        o.always && o.always({});
      }, 0);
      return {status: 200};
    };
    w.frappe = {call, csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint: () => {}};
  },
});
const {window} = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const $ = id => doc.getElementById(id);
const click = el => el.dispatchEvent(new window.MouseEvent("click", {bubbles: true}));
const callsTo = n => CALLS.filter(c => c.name === n);
const alerts = [];
window.alert = m => alerts.push(m);

/* ── fixtures ─────────────────────────────────────────────────────────── */
function iso(daysAgo) {
  const d = new Date(); d.setDate(d.getDate() - daysAgo);
  const p = n => String(n).padStart(2, "0");
  return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()) + " 09:00:00";
}
const part = (key, rows, count) => ({key, count: count === undefined ? rows.length : count, rows});
function inbox(parts) {
  const total = parts.reduce((n, p) => n + p.count, 0);
  return {total, approvals_total: 0, has_employee: true, parts};
}
const leaveRow = (name, who, ago) => ({name, employee_name: who, from_date: "2026-11-06", to_date: "2026-11-08",
  leave_type: "Casual Leave", total_days: 3, action: "leave", waiting_since: iso(ago)});
const goalRow = (name, who, ago, kind) => ({name, kind: kind || "goal", document: (kind === "kpi" ? "KPI-" : "GOAL-") + name,
  employee_name: who, subject: "Sell 40 units", action: "goal_update", waiting_since: iso(ago)});
const fixRow = (name, who, ago) => ({name, employee_name: who, from_date: "2026-10-21", to_date: "2026-10-21", action: "attendance_fix", waiting_since: iso(ago)});
const polRow = (name, title, ago) => ({name, title, version: 2, action: "policy", waiting_since: iso(ago)});
const noteRow = (name, text, read) => ({name, text, link: null, when: "2026-10-27 16:10:00", read: read ? 1 : 0});
const feed = (items, unread, any) => ({unread, any: any === undefined ? items.length > 0 : any, items});
/* Slice 083: one of the person's OWN open requests - waiting on somebody
   else, drawn on the card, counted by nothing. */
const myRow = (name, title, ago) => ({name, kind: "my_leave", title, from_date: "2026-11-20",
  to_date: "2026-11-21", state: "Open", says: "Waiting for your manager",
  action: "my_leave", waiting_since: iso(ago)});

async function loadHomeWith(routes) {
  ROUTES = Object.assign({}, BASE_ROUTES, routes);
  CALLS.length = 0;
  window.loadHome();
  await settle(120);
}
const rowsOf = id => [...$(id).querySelectorAll(".hm-row")];
const lines = b => b.querySelector(".hm-l1").textContent;


const due = {kind: "due", name: "JS-1", full_name: "Anil Kumar", designation: "Packer", branch: "Noida",
  agreed_joining_date: "2026-12-22", days: 0, form_sent: true};
const soon = {kind: "soon", name: "JS-2", full_name: "Pooja Singh", designation: "Cashier", branch: "Noida",
  agreed_joining_date: "2026-12-25", days: 3};
const task = {kind: "task", name: "JS-3", full_name: "Mohit Rana", designation: "Cashier", branch: "Ambala",
  joined_on: "2026-12-20", slip_warning: true};
const MSG = "Alvora\nHello Anil\nUsername\njoiner-abc@joiner.invalid\nPassword\nK7m-Q2xa\nOpen";
const joinersPart = (rows, count) => ({key: "joiners", count: count === undefined ? rows.filter(r => r.kind !== "soon").length : count, rows});

(async () => {
  await settle(400);
  window._roles = {};
  window.hmCloseSheet(true);
  const inboxWith = rows => ({total: 0, approvals_total: 0, has_employee: true, parts: [joinersPart(rows)]});

  await loadHomeWith({get_inbox: {ok: inboxWith([due, soon])}});
  const card = $("home-joiners-card");
  yes(card.style.display !== "none", "the New joiners card is drawn when a manager has a due row");
  const rows = [...card.querySelectorAll(".jn-row")];
  eq(rows.length, 2, "two rows: one due, one soon");
  eq([...rows[0].querySelectorAll("button")].map(b => b.textContent), ["Not here yet", "Joined"], "a due row has Not here yet and Joined");
  eq(rows[1].querySelectorAll("button").length, 0, "a Joining soon row has no button");
  eq($("home-joiners-chip").textContent, "1 to mark", "the card's own chip counts only what needs the manager");
  yes(!/Anil|Pooja/.test($("home-pending-body").textContent), "the joiners are not in the Pending card");
  yes(!/\d+ waiting/.test($("home-pending-chip").textContent), "the Pending chip does not count the joiners");

  // the bell counts the work
  yes(window.NT && window.NT.work === 1, "the bell counts the joiner row");

  // nothing a person wrote becomes an element
  await loadHomeWith({get_inbox: {ok: inboxWith([Object.assign({}, due, {full_name: HOSTILE})])}});
  eq(card.querySelectorAll("img").length, 0, "a hostile name is text, not an element");

  // a person with nothing to do sees no card
  await loadHomeWith({get_inbox: {ok: inboxWith([])}});
  eq(card.style.display, "none", "no card when nothing is joining");

  // HR rows
  await loadHomeWith({get_inbox: {ok: inboxWith([task])}});
  const t = card.querySelector(".jn-row");
  yes(/arrears/.test(t.textContent), "the payroll task carries the salary-slip warning");
  eq([...t.querySelectorAll("button")].map(b => b.textContent), ["Done"], "the payroll task has Done");

  // The two new HR-side kinds: a cancelled password has Open; an undone press is a plain line for payroll and Leadership
  await loadHomeWith({get_inbox: {ok: inboxWith([
    {kind: "cancelled", name: "JS-5", full_name: "Anil Kumar", designation: "Cashier", branch: "Ambala", when: "2026-12-20", by: "Pooja Rao"},
    {kind: "undone", name: "JS-6", full_name: "Mohit Rana", designation: "Cashier", branch: "Ambala", when: "2026-12-20"}], 1)}});
  const two = [...card.querySelectorAll(".jn-row")];
  eq(two.length, 2, "a cancelled password and an undone press each draw one line");
  yes(/password cancelled by the manager/.test(two[0].textContent) && two[0].querySelectorAll("button").length === 1, "the cancelled-password row has one button (Open)");
  yes(/Joined press was undone/.test(two[1].textContent) && two[1].querySelectorAll("button").length === 0, "the undone-press line has no button (counsel C8b, AC-123)");

  // Not here yet: a pick list of five, no text box (counsel C6, AC-109)
  await loadHomeWith({get_inbox: {ok: inboxWith([due])}});
  ROUTES.not_here_yet = {ok: {outcome: "told"}};
  click([...card.querySelectorAll("button")].find(b => b.textContent === "Not here yet"));
  const why = $("jn-why");
  eq(why.tagName, "SELECT", "the reason is a pick list");
  eq(doc.querySelectorAll("#hm-sheet textarea, #hm-sheet input[type=text]").length, 0, "there is no box to type a reason in");
  eq([...why.options].map(o => o.value).filter(Boolean), ["Running late", "Unreachable", "Asked to postpone", "Declined", "Other - call manager"], "exactly the five choices");
  why.value = "Declined";
  click($("jn-tell"));
  await settle(40);
  eq(callsTo("not_here_yet").map(c => c.args.reason), ["Declined"], "the choice is what is sent");
  window.hmCloseSheet(true);

  // the press
  await loadHomeWith({get_inbox: {ok: inboxWith([due])}});
  let resolveJoined;
  ROUTES.joined = {ok: () => ({outcome: "made", first_name: "Anil", message: MSG, files_not_copied: 0})};
  click([...card.querySelectorAll("button")].find(b => b.textContent === "Joined"));
  yes(/Anil Kumar started today/.test($("hm-sheet").textContent), "the confirmation names the person");
  yes(/Pressed by mistake/.test($("hm-sheet").textContent) === false, "the mistake link is on the sheets AFTER the press");
  const yesBtn = $("jn-yes");
  click(yesBtn); click(yesBtn);
  await settle(80);
  eq(callsTo("joined").length, 1, "two taps are one request");
  const sheet = $("hm-sheet").textContent;
  yes(/Sign-in message/.test(sheet), "the sign-in sheet opens");
  yes(!/K7m-Q2xa/.test($("jn-box").textContent), "the password is masked at first");
  yes(/Pressed by mistake\? Tell HR/.test(sheet), "the sheet offers Pressed by mistake? Tell HR");
  yes(/Forward once and delete\. Do not sign in as this employee\./.test(sheet), "the sheet says: forward once and delete, do not sign in as this employee (counsel C1, AC-93)");
  yes(/72 hours/.test(sheet) && /6 hours/.test(sheet) && /Cancel password now/.test(sheet), "the sheet names both deadlines and offers Cancel password now (counsel C2, AC-98)");
  click([...doc.querySelectorAll("[data-hm=jn-show]")][0]);
  yes(/K7m-Q2xa/.test($("jn-box").textContent), "Show the password shows it");

  // closing before sending or copying asks first
  click([...doc.querySelectorAll("[data-hm=jn-done-close]")][0]);
  yes(/not sent or copied/.test($("hm-sheet").textContent), "closing a message nobody sent asks first");
  click([...doc.querySelectorAll("[data-hm=jn-goback]")][0]);

  // WhatsApp: never the message in an address
  const opened = [];
  window.open = u => opened.push(u);
  window.navigator.clipboard = {writeText: () => Promise.resolve()};
  click([...doc.querySelectorAll("[data-hm=jn-wa]")][0]);
  await settle(20);
  yes(opened.length === 1 && !/text=|K7m/.test(opened[0]), "WhatsApp opens with no message in the address");

  // Cancel password now: one request, and the password is gone from the page
  ROUTES.cancel_password_now = {ok: {outcome: "cancelled", lead: "The old password is cancelled.", detail: "We found no sign-in with it before you pressed this."}};
  click($("jn-wrong")); click($("jn-wrong"));
  await settle(60);
  eq(callsTo("cancel_password_now").length, 1, "Cancel password now is one request");
  yes(/Password cancelled/.test($("hm-sheet").textContent) && !/K7m-Q2xa/.test($("hm-sheet").textContent), "the sheet says it is cancelled and holds no password");
  await loadHomeWith({get_inbox: {ok: inboxWith([due])}});
  ROUTES.joined = {ok: () => ({outcome: "made", first_name: "Anil", message: MSG, files_not_copied: 0})};
  click([...card.querySelectorAll("button")].find(b => b.textContent === "Joined"));
  click($("jn-yes"));
  await settle(80);

  // the mistake link calls the server once
  ROUTES.tell_hr_mistake = {ok: {outcome: "told"}};
  click($("jn-mistake")); click($("jn-mistake"));
  await settle(40);
  eq(callsTo("tell_hr_mistake").length, 1, "Pressed by mistake? Tell HR is one request");

  // an error says what to do and keeps the words the server gave
  window.hmCloseSheet(true);
  await loadHomeWith({get_inbox: {ok: inboxWith([due])}});
  ROUTES.joined = "drop";
  click([...card.querySelectorAll("button")].find(b => b.textContent === "Joined"));
  click($("jn-yes"));
  await settle(80);
  yes(/Could not save/.test($("hm-sheet").textContent), "a failed press says Could not save");

  // ── step 4 (test engineer): the journeys of prototype v3 the block above does not walk ──────────
  window.hmCloseSheet(true);

  // Joining soon: grey, no button, not counted; a late row is "was due on", still counted, and has no red class
  const lateRow = Object.assign({}, due, {name: "JS-7", days: -2, agreed_joining_date: "2026-12-20", full_name: "Ravi Mehta"});
  await loadHomeWith({get_inbox: {ok: inboxWith([lateRow, soon])}});
  const lr = [...card.querySelectorAll(".jn-row")];
  yes(/Ravi Mehta was due on 20 Dec/.test(lr[0].textContent), "a late row reads: was due on 20 Dec");
  yes(!/error|danger|red/.test(lr[0].className + lr[0].querySelector(".hm-l1").className), "a late row is not drawn as an error");
  yes(/joins 25 Dec \(in 3 days\)/.test(lr[1].textContent), "a Joining soon row says when, in days");

  // six due rows: five drawn, "Showing 5 of 6", See all 6 opens the rest in a sheet
  const six = [1, 2, 3, 4, 5, 6].map(n => Object.assign({}, due, {name: "JS-A" + n, full_name: "Person " + n}));
  await loadHomeWith({get_inbox: {ok: inboxWith(six)}});
  eq(card.querySelectorAll(".jn-row").length, 5, "five rows are drawn");
  yes(/Showing 5 of 6/.test($("home-joiners-foot").textContent), "the footer says Showing 5 of 6");
  click([...doc.querySelectorAll("[data-hm=jn-all]")][0]);
  eq($("hm-sheet").querySelectorAll(".jn-row").length, 6, "See all 6 lists all six");
  window.hmCloseSheet(true);

  // the manager already told HR: only Joined is left
  await loadHomeWith({get_inbox: {ok: inboxWith([Object.assign({}, due, {kind: "told", not_here_on: "2026-12-23"})])}});
  eq([...card.querySelectorAll(".jn-row button")].map(b => b.textContent), ["Joined"], "after Not here yet only Joined is left");

  // arrival only: the sheet says it is noted, no sign-in message, and still offers the mistake link
  await loadHomeWith({get_inbox: {ok: inboxWith([Object.assign({}, due, {form_sent: false})])}});
  ROUTES.joined = {ok: () => ({outcome: "arrived", first_name: "Anil"})};
  click([...card.querySelectorAll("button")].find(b => b.textContent === "Joined"));
  yes(/has not sent their details yet/.test($("hm-sheet").textContent), "the confirmation warns the form is not sent");
  click($("jn-yes"));
  await settle(80);
  yes(/We noted that Anil Kumar started today/.test($("hm-sheet").textContent) && !$("jn-box"), "arrival only: noted, no sign-in message");
  yes(!!$("jn-mistake"), "arrival only: the mistake link is offered");
  window.hmCloseSheet(true);

  // second press: who and when, never a password
  await loadHomeWith({get_inbox: {ok: inboxWith([due])}});
  ROUTES.joined = {ok: () => ({outcome: "already", who: "Sakshi Verma", on: "2026-12-22", at: "9:12 am"})};
  click([...card.querySelectorAll("button")].find(b => b.textContent === "Joined"));
  click($("jn-yes"));
  await settle(80);
  yes(/Sakshi Verma marked Anil Kumar as joined on 22 Dec at 9:12 am\. Nothing new was made\./.test($("hm-sheet").textContent), "the second press names who and when");
  yes(!$("jn-box"), "and shows no password");
  window.hmCloseSheet(true);

  // payroll Done: one request naming the row; HR rows: a mistake row and a not-here row each have Open
  await loadHomeWith({get_inbox: {ok: inboxWith([task])}});
  ROUTES.payroll_done = {ok: {outcome: "done"}};
  click([...card.querySelectorAll("button")].find(b => b.textContent === "Done"));
  await settle(40);
  eq(callsTo("payroll_done").map(c => c.args.submission), ["JS-3"], "Done sends the row's reference and nothing else");
  await loadHomeWith({get_inbox: {ok: inboxWith([
    {kind: "mistake", name: "JS-8", full_name: "Anil Kumar", by: "Sakshi Verma", when: "2026-12-22"},
    {kind: "not_here", name: "JS-9", full_name: "Mohit Rana", by: "Sakshi Verma", when: "2026-12-23", reason: "Running late"}], 2)}});
  const hrrows = [...card.querySelectorAll(".jn-row")];
  yes(/pressed Joined by mistake\?/.test(hrrows[0].textContent) && /Nothing was undone/.test(hrrows[0].textContent) && hrrows[0].querySelectorAll("button").length === 1, "HR's mistake row says nothing was undone and has Open");
  yes(/manager says not here yet/.test(hrrows[1].textContent) && /Running late/.test(hrrows[1].textContent), "HR's not-here row shows the chosen reason");

  // Leadership: one line, not a task; the sheet shows name, job, branch and day only
  await loadHomeWith({get_inbox: {ok: inboxWith([{kind: "lead", count: 3, branches: [{branch: "Noida", n: 2}, {branch: "Ambala", n: 1}],
    people: [{full_name: "Mohit Rana", designation: "Cashier", branch: "Ambala", agreed_joining_date: "2026-12-18"}]}], 0)}});
  yes(/3 joined this week/.test(card.textContent) && /Noida 2, Ambala 1/.test(card.textContent), "Leadership sees the weekly line");
  click([...doc.querySelectorAll("[data-hm=jn-lead]")][0]);
  yes(/Joined this week/.test($("hm-sheet").textContent) && /Mohit Rana/.test($("hm-sheet").textContent) && /Cashier \u00b7 Ambala \u00b7 18 Dec/.test($("hm-sheet").textContent), "See who opens name, job, branch and day");
  window.hmCloseSheet(true);

  // the joiner's welcome card: names the manager and HR, Hide calls the server once; no card, no welcome
  const welcome = {kind: "welcome", full_name: "Anil", by: "Sakshi Verma", help_by: "Meera Nair", phone: "98xxxxxx12"};
  await loadHomeWith({get_inbox: {ok: inboxWith([welcome], 0)}});
  const wc = $("home-welcome-card");
  yes(wc.style.display !== "none" && /Welcome, Anil/.test(wc.textContent), "the joiner sees Welcome, Anil");
  yes(/Your manager is Sakshi Verma/.test(wc.textContent) && /Need help\? HR: Meera Nair, 98xxxxxx12/.test(wc.textContent), "it names the manager and HR");
  yes(/Shows for 7 days\. After Hide it does not come back\./.test(wc.textContent), "it says how long it shows");
  yes(card.style.display === "none", "a welcome alone draws no New joiners card");
  ROUTES.hide_welcome = {ok: {hidden: true}};
  click(wc.querySelector("[data-hm=jn-hide]"));
  await settle(40);
  eq(callsTo("hide_welcome").length, 1, "Hide is one request");
  await loadHomeWith({get_inbox: {ok: inboxWith([], 0)}});
  eq(wc.style.display, "none", "with no welcome row there is no card");
  await loadHomeWith({get_inbox: {ok: inboxWith([Object.assign({}, welcome, {help_by: null, phone: null})], 0)}});
  yes(!/Need help/.test($("home-welcome-card").textContent), "a tenant with no HR contact gets no help line");

  console.log("\n### Joiners 189 DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
