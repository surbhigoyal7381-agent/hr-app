/* Slice 194 (ALV-750): the Absent without leave card on Home, driven in jsdom against the real page and the real
   portal.js. The server is a stub. Pins: the card sits directly above Pending for you; rows and headings say what
   the records say; "See all" appears only above 3 and opens a sheet that pages by 25; a manager with nobody sees
   nothing and HR sees "No one ... Checked up to"; a failed, incomplete or slow answer is an error card with one Try
   again and never "No one"; a refusal draws nothing; an employee, a CXO and a plain login make no call; a name
   with markup is text; nothing goes in browser storage; the card is emptied when the page is hidden; the own line's
   three wordings; a tap on a name opens that person's month; the phone hero's Today control.

   Run: node alvoraa_portal/tests/portal_absent_194_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want) ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));
const yes = (cond, m) => (cond ? ok(m) : bad(m));

const method = s => String(s).split(".").pop();
const BASE = {get_checkin_status: {ok: {no_employee: 1}}, get_portal_context: {ok: {}}, get_employee_dashboard: {ok: {no_employee: true}}};
let ROUTES = Object.assign({}, BASE);
const CALLS = [];
const HOSTILE = "<img src=x onerror=alert(1)>";

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const name = method(url);
      const args = opts && opts.body ? JSON.parse(opts.body) : {};
      CALLS.push({name, args, method: opts && opts.method});
      const h = ROUTES[name] === undefined ? {ok: {}} : ROUTES[name];
      if (h === "drop") return Promise.reject(new TypeError("Failed to fetch"));
      if (h === "hang") return new Promise(() => {});
      if (h.status) return Promise.resolve({ok: false, status: h.status, json: () => Promise.resolve({exc_type: h.exc || "ValidationError"})});
      const v = typeof h.ok === "function" ? h.ok(args) : h.ok;
      return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve({message: v})});
    };
    const call = (o) => {
      const name = method(o.method);
      CALLS.push({name, args: o.args || {}});
      const h = ROUTES[name] === undefined ? {ok: {}} : ROUTES[name];
      setTimeout(() => { if (h !== "drop" && h.ok !== undefined) o.callback && o.callback({message: typeof h.ok === "function" ? h.ok(o.args) : h.ok}); }, 0);
      return {status: 200};
    };
    w.frappe = {call, csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint: () => {}};
  },
});
const {window} = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const $ = id => doc.getElementById(id);
const click = el => el.dispatchEvent(new window.MouseEvent("click", {bubbles: true}));
const asks = () => CALLS.filter(c => c.name === "absent_without_leave");
window.alert = () => {};

const row = (id, name, days, extra) => Object.assign({employee: id, employee_name: name, days}, extra || {});
const rowA = (id, name, days, first, last, extra) => row(id, name, days, Object.assign({first, last}, extra || {}));
const list = (rows, total) => ({total: total === undefined ? rows.length : total, rows, error: false});
const answer = (a, b, upTo) => ({checked_up_to: upTo || "2026-12-15", a, b});
const anil = rowA("E1", "Anil Kumar", 7, "2026-12-08", "2026-12-15");
const suresh = row("E2", "Suresh Patel", 8);

async function home(roles, routes) {
  ROUTES = Object.assign({}, BASE, routes || {});
  CALLS.length = 0;
  window._roles = Object.assign({known: true}, roles);
  window.loadHome();
  await settle(150);
}
const text = id => $(id).textContent.replace(/\s+/g, " ").trim();
const shown = id => $(id) && $(id).style.display !== "none";

(async () => {
  await settle(400);
  window.hmCloseSheet(true);

  /* ── a manager with one person on each list ── */
  await home({is_manager: true}, {absent_without_leave: {ok: answer(list([anil]), list([suresh]))}});
  yes(shown("home-absent-card"), "the card is drawn for a manager with names");
  yes(!!($("home-absent-card").compareDocumentPosition($("home-pending-card")) & 4), "the card sits before Pending for you");
  yes($("home-absent-own").nextElementSibling === $("home-pending-card"), "and nothing but the own line stands between them");
  const t = text("home-absent-card");
  yes(/Absent without leave/.test(t), "title");
  yes(/Up to Tue 15 Dec\. Your direct reports\. No leave application on record\./.test(t), "meta line for a manager");
  yes(/7 or more working days in a row · 1 person/.test(t), "list A heading and count");
  yes(/7 or more working days this month · 1 person/.test(t), "list B heading and count");
  yes(/Anil Kumar7 working days · 8 to 15 Dec/.test(t), "row A: name, days and the dates");
  yes(/Suresh Patel8 working days this month/.test(t), "row B");
  yes(!/See all/.test(t), "no See all with 3 or fewer");
  eq(asks().length, 1, "one call for the card");
  eq(asks()[0].args, {}, "the call carries no scope");
  eq(asks()[0].method, "POST", "and is a POST");
  yes(!/AWOL|absconding|unauthori/i.test(t), "no loaded words");

  /* ── 5 on A: three rows and See all 5 ── */
  const five = [1, 2, 3, 4, 5].map(i => rowA("F" + i, "Person " + i, 12 - i, "2026-12-01", "2026-12-15"));
  await home({is_manager: true}, {absent_without_leave: {ok: answer(list(five.slice(0, 3), 5), list([]))}});
  eq($("home-absent-card").querySelectorAll(".aw-col")[0].querySelectorAll(".hm-row").length, 3, "three rows on Home");
  yes(/See all 5/.test(text("home-absent-card")), "See all 5");
  yes(/No one/.test(text("home-absent-card")), "an empty list says No one");

  /* ── the sheet ── */
  const page = n => Array.from({length: n}, (_, i) => rowA("G" + i, "Name " + i, 10, "2026-12-01", "2026-12-15"));
  const SHEET = {absent_without_leave: {ok: a => a.which === "a" ? answer(list(page(25).slice(a.start || 0), 49), list([])) : answer(list([]), list([]))}};
  await home({is_manager: true}, {absent_without_leave: {ok: a => a.which ? (a.which === "a" ? answer(list(page(25), 49), list([])) : answer(list([]), list([]))) : answer(list(page(3), 49), list([]))}});
  const seeAll = $("home-absent-card").querySelector('[data-hm="aw-all"]');
  seeAll.focus(); click(seeAll);
  await settle(120);
  const sheet = $("hm-sheet");
  yes(sheet && /Absent without leave/.test(sheet.querySelector("h2").textContent), "the sheet is titled Absent without leave");
  eq(sheet.querySelectorAll(".hm-row").length, 25, "25 rows after the first page");
  yes(/Showing 25 of 49/.test(sheet.textContent) && /Show 25 more \(24 left\)/.test(sheet.textContent), "Showing 25 of 49 and Show 25 more (24 left)");
  yes(asks().some(c => c.args.which === "a" && c.args.start === 0), "the sheet asked for list A from 0");
  doc.dispatchEvent(new window.KeyboardEvent("keydown", {key: "Escape", bubbles: true}));
  yes(!$("hm-sheet"), "Escape closes the sheet");

  /* ── How counted ── */
  click($("home-absent-card").querySelector('[data-hm="aw-how"]'));
  const how = $("hm-sheet");
  yes(how && /How this is counted/.test(how.textContent), "How counted opens its sheet");
  eq(how.querySelectorAll(".hm-sh-p p").length, 8, "eight lines");
  yes(/leave application counts as applied even while it waits/.test(how.textContent), "a waiting application counts");
  window.hmCloseSheet(true);

  /* ── a manager with nobody: nothing drawn ── */
  await home({is_manager: true}, {absent_without_leave: {ok: answer(list([]), list([]))}});
  yes(!shown("home-absent-card") && $("home-absent-card").innerHTML === "", "a manager with nobody sees nothing");

  /* ── HR: store on the row; and "No one ... Checked up to" ── */
  await home({is_hr: true}, {absent_without_leave: {ok: answer(list([rowA("H1", "Hira", 9, "2026-12-05", "2026-12-15", {branch: "Noida store"})]), list([]))}});
  yes(/Hira9 working days · 5 to 15 Dec · Noida store/.test(text("home-absent-card")), "HR rows show the store");
  await home({is_hr: true}, {absent_without_leave: {ok: answer(list([]), list([]))}});
  eq(text("home-absent-card").replace(/^.*?(No one has)/, "$1"),
     "No one has been absent 7 or more working days without a leave application. Checked up to Tue 15 Dec.", "HR with nobody is told, with the date");

  /* ── early in the month ── */
  await home({is_hr: true}, {absent_without_leave: {ok: answer(list([rowA("H1", "Hira", 9, "2026-12-26", "2027-01-03")]), list([]), "2027-01-03")}});
  yes(/No one yet in January\. This list starts again on 1 January, so it is short early in the month\./.test(text("home-absent-card")), "early-month wording");

  /* ── failures ── */
  await home({is_manager: true}, {absent_without_leave: {status: 500}});
  yes(/Could not check who is absent just now\. This is not an all-clear\./.test(text("home-absent-card")), "a 500 draws the error card");
  yes(!/No one/.test(text("home-absent-card")), "never No one after a failure");
  await home({is_hr: true}, {absent_without_leave: {ok: {}}});
  yes(/Could not check/.test(text("home-absent-card")) && !/No one/.test(text("home-absent-card")), "an incomplete answer is an error card, not No one");
  await home({is_manager: true}, {absent_without_leave: "drop"});
  yes(/Could not check/.test(text("home-absent-card")), "a lost connection draws the error card");
  const before = asks().length;
  ROUTES.absent_without_leave = {ok: answer(list([anil]), list([]))};
  const retry = $("home-absent-card").querySelector('[data-hm="aw-retry"]');
  for (let i = 0; i < 5; i++) click(retry);
  await settle(150);
  eq(asks().length - before, 1, "Try again pressed five times sends one request");
  yes(/Anil Kumar/.test(text("home-absent-card")), "and the card draws once it works");
  /* a request that never answers: the error card at 10 s (the page's own 15 s limit is later) */
  window.dispatchEvent(new window.Event("pagehide"));   /* no earlier answer on screen, so the loading row shows */
  await home({is_manager: true}, {absent_without_leave: "hang"});
  yes(/Checking who is absent/.test(text("home-absent-card")), "while waiting: the slim loading row");
  await settle(10300);
  yes(/Could not check who is absent just now/.test(text("home-absent-card")), "after 10 seconds: the error card");
  await home({is_manager: true}, {absent_without_leave: {status: 403, exc: "PermissionError"}});
  yes(!shown("home-absent-card") && $("home-absent-card").innerHTML === "", "a refusal draws nothing");
  yes(!/Could not check/.test(text("home-absent-card")), "and no error card");

  /* ── who makes the call ── */
  for (const [label, roles] of [["a plain employee", {}], ["a CXO", {is_manager: true, is_hr: true, is_system_manager: true}], ["roles not known yet", {known: false, is_manager: true}]]) {
    await home(roles, {absent_without_leave: {ok: answer(list([anil]), list([]))}});
    eq(asks().length, 0, label + " makes no call");
    yes(!shown("home-absent-card"), label + " sees no card");
  }

  /* ── markup is text, and nothing is stored ── */
  await home({is_manager: true}, {absent_without_leave: {ok: answer(list([rowA("X1", HOSTILE, 7, "2026-12-08", "2026-12-15")]), list([]))}});
  eq($("home-absent-card").querySelectorAll("img").length, 0, "a name with markup is not an element");
  yes($("home-absent-card").textContent.indexOf(HOSTILE) >= 0, "it is drawn as text");
  const src = fs.readFileSync(path.join(__dirname, "..", "alvoraa_portal", "public", "js", "ess", "portal.js"), "utf8");
  const block = src.slice(src.indexOf("var AW_API"), src.indexOf("function loadHome()"));
  yes(block.length > 3000 && !/localStorage|sessionStorage|document\.cookie/.test(block), "the Absent without leave code touches no browser storage");
  yes(!/innerHTML\s*[+]?=[^;]*\.employee_name/.test(block), "no name goes into innerHTML except through esc()");

  /* ── pagehide empties it ── */
  await home({is_manager: true}, {absent_without_leave: {ok: answer(list([anil]), list([]))}});
  yes(/Anil/.test(text("home-absent-card")), "a name is showing");
  window.dispatchEvent(new window.Event("pagehide"));
  yes($("home-absent-card").innerHTML === "" && !shown("home-absent-card"), "pagehide empties the card");

  /* ── Back after logout (AC-52, the part a desktop test can reach): a page restored from memory is emptied and the
        server is asked again; the server now refuses, so no name comes back ── */
  await home({is_manager: true}, {absent_without_leave: {ok: answer(list([anil]), list([]))}});
  yes(/Anil/.test(text("home-absent-card")), "a name is showing again");
  const asked = asks().length;
  ROUTES.absent_without_leave = {status: 403, exc: "PermissionError"};
  const restored = new window.Event("pageshow"); restored.persisted = true;
  window.dispatchEvent(restored);
  await settle(150);
  eq(asks().length - asked, 1, "a restored page asks the server again");
  yes(!/Anil/.test(doc.body.textContent) && !shown("home-absent-card"), "and the refusal leaves no name on the page");
  const plain = new window.Event("pageshow"); plain.persisted = false;
  window.dispatchEvent(plain);
  await settle(100);
  eq(asks().length - asked, 1, "a normal page show asks nothing more");

  /* ── a tap on a name opens that person's month ── */
  await home({is_manager: true}, {absent_without_leave: {ok: answer(list([anil]), list([]))}});
  let went = null;
  window.switchPanel = function (n) { went = n; };
  click($("home-absent-card").querySelector('[data-hm="aw-open"]'));
  eq(went, "att-record", "the tap opens the attendance record");
  eq(window.acState.employee, "E1", "for that person");

  /* ── the person's own line ── */
  const own = line => { window.awOwn(line); return $("home-absent-own"); };
  let el = own({kind: "a", days: 7, first: "2026-12-08", last: "2026-12-15", can_apply: true});
  eq(el.querySelector("p").textContent, "You were marked absent 7 working days (8 to 15 Dec). No leave application on record. If you were on leave, apply here. The days shown as Absent in your attendance month are the ones counted, except days where there is a punch, an open fix request or a leave.", "own line, list A, can apply");
  eq(el.querySelectorAll("button").length, 2, "with an Apply leave button and the wrong-day link");
  eq(el.querySelector('[data-hm="aw-mine"]').textContent, "A day wrong? Check your attendance", "the link's words");
  went = null; window.acState.employee = "E1";
  click(el.querySelector('[data-hm="aw-mine"]'));
  eq([went, window.acState.employee, window.acState.year, window.acState.month], ["att-record", null, 2026, 12], "the link opens the person's own month, the month of the first counted day");
  el = own({kind: "b", days: 8, can_apply: true});
  eq(el.querySelector("p").textContent, "You were marked absent 8 working days this month. No leave application on record. If you were on leave, apply here. The days shown as Absent in your attendance month are the ones counted, except days where there is a punch, an open fix request or a leave.", "own line, list B");
  el = own({kind: "b", days: 8, can_apply: false});
  eq(el.querySelector("p").textContent, "You were marked absent 8 working days this month. No leave application on record. You cannot apply for these days yourself. Ask HR. The days shown as Absent in your attendance month are the ones counted, except days where there is a punch, an open fix request or a leave.", "own line when they cannot apply");
  eq(el.querySelectorAll("button").length, 1, "and no Apply button, only the wrong-day link");
  went = null; click(el.querySelector('[data-hm="aw-mine"]'));
  const t0 = new Date();
  eq([window.acState.year, window.acState.month], [t0.getFullYear(), t0.getMonth() + 1], "list B opens this month");
  el = own(null);
  yes(el.style.display === "none" && el.innerHTML === "", "no line when not on a list");
  ROUTES = Object.assign({}, BASE, {get_employee_dashboard: {ok: {leave_balances: [], holidays: [], absent_line: {kind: "b", days: 9, can_apply: true}}}});
  window.homeDashboard();
  await settle(120);
  yes(/marked absent 9 working days this month/.test($("home-absent-own").textContent), "the dashboard's absent_line is what draws the line");

  /* ── the phone hero ── */
  const hero = doc.querySelector(".checkin-hero"), btn = $("ci-today-btn");
  yes(!!btn && !!$("ci-btn") && !!$("ci-emp-name") && !!$("ci-dot") && !!$("ci-status-txt") && !!$("ci-marks") && !!$("day-widget") && !!$("live-clock"), "every hero id the page writes into is still there");
  click(btn);
  yes(hero.classList.contains("ci-open") && btn.getAttribute("aria-expanded") === "true", "Today opens the rest of the hero");
  click(btn);
  yes(!hero.classList.contains("ci-open") && btn.getAttribute("aria-expanded") === "false", "and closes it");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
