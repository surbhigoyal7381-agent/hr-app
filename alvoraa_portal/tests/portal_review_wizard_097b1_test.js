/* Slice 097b-1: the appraisal wizard's save fix and its restyled frame.

   Her decision V3-1 (5 Dec 2026): a failed save keeps the person on the page, keeps
   their words in the box, says so, and tries again. It covers every way of leaving a
   page: Next, Back and a click in the page list. Driven in jsdom against the real page
   and the real portal.js; the server is a stub, so this proves the SCREEN and what it
   sends. The server's own rules are untouched by 097b-1.

   Pin tests, so a bad merge that drops one fails here by name:
     SAVE-1  a failed save stays on the page, same words in the box, the footer says so
     SAVE-2  the connection coming back (the browser "online" event) sends one new save
     SAVE-3  after a failure, typing more and pressing Next sends the NEWER text
     SAVE-4  a refusal with a sentence from the server shows it and never retries by itself
     SAVE-5  a second trigger while a save is running starts no second request
     SAVE-6  a page-list click and Back wait for the save too
     SAVE-7  one Next sends one save
     SAVE-8  the words are never kept on the device or written to the console

   Run: node alvoraa_portal/tests/portal_review_wizard_097b1_test.js \
          alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const yes = (cond, m, detail) => (cond ? ok(m) : bad(m + (detail ? ": " + detail : "")));
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want)
  ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));

const method = s => String(s).split(".").pop().split("?")[0];
const CALLS = [];
const CONSOLE = [];
let SAVE_MODE = "ok";          // "ok" | "network" | "refused" | "hold"
let HELD = [];
let PAGES_DONE = [];

const GOAL = { name: "GOAL-1", goal_name: "Grow sales", status: "Active", progress_pct: 40, target_value: 100,
               actual_progress: 40, facts_count: 2, unit: "units", trajectory: "On Track",
               kpis: [{ name: "KPI-1", kpi_name: "Calls made", target_value: 50, weightage: 100, attainment_pct: 60 }] };

function review(status) {
  return {
    review_status: status, employee_name: "Test Person", cycle: { name: "CYC-1", cycle_name: "Annual review 2026" },
    page_config: { "past-objectives": true, "past-dev": true, "future-objectives": true, "future-dev": true },
    page_data: {}, pages_completed: PAGES_DONE.slice(), goals: [GOAL], standalone_kpis: [],
    overall_comment: "", viewer_role: "manager", invited_reviewers: [],
    manager_feedback: "", manager_internal_notes: "", rating_scales: {}, page_settings: {},
  };
}
const reply = v => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message: v }), text: () => Promise.resolve("") });
const refusal = msg => Promise.resolve({ ok: false, status: 417,
  json: () => Promise.resolve({ exc_type: "ValidationError", _server_messages: JSON.stringify([JSON.stringify({ message: msg })]) }),
  text: () => Promise.resolve("") });
function saved(args) {
  if (PAGES_DONE.indexOf(args.page_key) < 0) PAGES_DONE.push(args.page_key);
  return { pages_completed: PAGES_DONE.slice() };
}
function route(name, args) {
  if (name === "get_my_review") return reply(review("Employee Review"));
  if (name === "get_manager_review") return reply(review("Manager Review"));
  if (name === "save_review_page") {
    if (SAVE_MODE === "network") return Promise.reject(new TypeError("Failed to fetch"));
    if (SAVE_MODE === "refused") return refusal("Your review is no longer editable.");
    if (SAVE_MODE === "hold") return new Promise(r => HELD.push(r));
    return reply(saved(args));
  }
  return reply({});
}

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const name = method(url);
      const args = opts && opts.body ? JSON.parse(opts.body) : {};
      CALLS.push({ name, args });
      return route(name, args);
    };
    w.confirm = () => true;
    w.alert = () => {};
    w.frappe = { call: () => Promise.resolve({}), csrf_token: "x", boot: {}, ui: {}, _messages: {},
                 utils: { escape_html: s => s }, msgprint: () => {} };
    ["log", "info", "warn", "error", "debug"].forEach(k => { w.console[k] = (...a) => CONSOLE.push(a.join(" ")); });
  },
});
const { window } = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const $ = id => doc.getElementById(id);
const click = el => el.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
const text = el => (el ? el.textContent.replace(/\s+/g, " ").trim() : "");
const saves = () => CALLS.filter(c => c.name === "save_review_page");
const body = c => (c ? JSON.parse(c.args.page_data_json) : null);
const reflect = () => doc.querySelector(".pr-obj-reflect-ta");
const items = () => Array.from(doc.querySelectorAll("#pr-nav .pr-nav-item"));
const current = () => items().findIndex(e => e.classList.contains("active"));
const footer = () => text($("pr-save-ind"));
const typeIn = (el, v) => { if (el) el.value = v; else bad("the box to type in is not on the screen"); };
const WORDS = "Your words are still on this screen. We will try again.";

async function open() {
  CALLS.length = 0; PAGES_DONE = []; SAVE_MODE = "ok"; HELD = [];
  window.prOpenReview("APP-1");
  await settle(120);
}
const online = async () => { window.dispatchEvent(new window.Event("online")); await settle(60); };

(async () => {
  await settle(400);

  // ── SAVE-7: one Next, one save (it used to send the same save twice) ───
  await open();
  typeIn(reflect(), "Once");
  click($("pr-next-btn")); await settle(80);
  eq(saves().length, 1, "SAVE-7: one Next sends exactly one save");
  eq(current(), 1, "SAVE-7: and moves on");

  // ── SAVE-1: a failed save stays on the page ─────────────────────────────
  await open();
  typeIn(reflect(), "Typed words");
  SAVE_MODE = "network";
  click($("pr-next-btn")); await settle(80);
  eq(current(), 0, "SAVE-1: after a failed save the person is still on page 1");
  yes((reflect() || {}).value === "Typed words", "SAVE-1: the typed words are still in the box");
  yes(/Not saved/.test(footer()) && footer().indexOf(WORDS) >= 0, "SAVE-1: the footer says Not saved and that the words are still here", footer());
  eq($("pr-save-ind").getAttribute("role"), "status", "SAVE-1: the save line is a status region");
  eq(doc.querySelectorAll("#panel-pms-review [role=status]").length, 1, "SAVE-1: exactly one save line on the screen");

  // ── SAVE-2: the connection comes back ────────────────────────────────────
  SAVE_MODE = "ok"; CALLS.length = 0;
  await online();
  eq(saves().length, 1, "SAVE-2: the online event sends one new save");
  eq((body(saves()[0]) || {}).objectives, { "GOAL-1": { reflection: "Typed words" } }, "SAVE-2: it carries the same words");
  yes(/Saved just now/.test(footer()), "SAVE-2: the footer says Saved just now", footer());
  eq(current(), 0, "SAVE-2: a retry does not move the person");
  CALLS.length = 0; await online();
  eq(saves().length, 0, "SAVE-2: a second online event sends nothing (the retry is once)");
  click($("pr-next-btn")); await settle(80);
  eq(saves().length, 1, "SAVE-7: after the retry, one Next sends one save");
  eq(current(), 1, "SAVE-2: and Next then moves on");

  // ── SAVE-3: Next after a failure sends the newer text ───────────────────
  await open();
  typeIn(reflect(), "First");
  SAVE_MODE = "network";
  click($("pr-next-btn")); await settle(80);
  typeIn(reflect(), "First and more");
  SAVE_MODE = "ok"; CALLS.length = 0;
  click($("pr-next-btn")); await settle(80);
  eq(saves().length, 1, "SAVE-3: one save on the second Next");
  eq((body(saves()[0]) || {}).objectives, { "GOAL-1": { reflection: "First and more" } }, "SAVE-3: it sends the newer text");
  eq(current(), 1, "SAVE-3: and moves on");

  // ── SAVE-4: a refusal with a sentence is shown and not retried ──────────
  await open();
  typeIn(reflect(), "Refused words");
  SAVE_MODE = "refused";
  click($("pr-next-btn")); await settle(80);
  eq(current(), 0, "SAVE-4: a refused save keeps the person on the page");
  yes((reflect() || {}).value === "Refused words", "SAVE-4: the words are still in the box");
  yes(/Your review is no longer editable\./.test(footer()) && /Not saved/.test(footer()), "SAVE-4: the server's own sentence is shown", footer());
  yes(footer().indexOf("We will try again") < 0, "SAVE-4: it does not promise a retry", footer());
  CALLS.length = 0; SAVE_MODE = "ok";
  await online();
  eq(saves().length, 0, "SAVE-4: nothing retries by itself after a refusal");

  // ── SAVE-5: a second trigger while a save runs ──────────────────────────
  await open();
  typeIn(reflect(), "Held words");
  SAVE_MODE = "hold";
  click($("pr-next-btn")); await settle(40);
  click($("pr-next-btn")); await settle(40);
  eq(saves().length, 1, "SAVE-5: a second Next while a save is running starts no second request");
  click(items()[2]); await settle(40);
  eq(saves().length, 1, "SAVE-5: nor does a click in the page list");
  eq(current(), 0, "SAVE-5: nobody has moved while the save is running");
  SAVE_MODE = "ok";
  HELD.forEach(r => r({ ok: true, status: 200, json: () => Promise.resolve({ message: saved({ page_key: "past-objectives" }) }), text: () => Promise.resolve("") }));
  await settle(120);
  eq(saves().length, 1, "SAVE-5: after it succeeds exactly one write has happened");
  eq((body(saves()[0]) || {}).objectives, { "GOAL-1": { reflection: "Held words" } }, "SAVE-5: with the typed words");
  yes(current() > 0, "SAVE-5: and the person has moved on");

  // after a failure only one retry is queued
  await open();
  typeIn(reflect(), "Queued words");
  SAVE_MODE = "hold";
  click($("pr-next-btn")); await settle(40);
  click($("pr-next-btn")); await settle(40);
  click($("pr-next-btn")); await settle(40);
  SAVE_MODE = "ok";
  HELD.forEach(r => r(Promise.reject(new TypeError("Failed to fetch"))));
  await settle(200);
  eq(saves().length, 2, "SAVE-5: one run that failed and one retry, not three requests");
  eq(current(), 1, "SAVE-5: the retry succeeded and the person moved on once");

  // ── SAVE-6: the page list and Back wait too ─────────────────────────────
  await open();
  typeIn(reflect(), "List words");
  SAVE_MODE = "network";
  click(items()[3]); await settle(80);
  eq(current(), 0, "SAVE-6: a page-list click stays on the page when the save fails");
  yes((reflect() || {}).value === "List words", "SAVE-6: the words stay in the box");
  yes(/Not saved/.test(footer()), "SAVE-6: and the footer says so", footer());
  SAVE_MODE = "ok"; CALLS.length = 0;
  click(items()[3]); await settle(80);
  eq(current(), 3, "SAVE-6: once the save works the click opens the page");
  eq(saves().length, 1, "SAVE-6: with one save");
  SAVE_MODE = "network";
  typeIn(doc.querySelector('[data-pr-field="development_goals"]'), "Back words");
  click($("pr-prev-btn")); await settle(80);
  eq(current(), 3, "SAVE-6: Back stays on the page when the save fails");
  yes((doc.querySelector('[data-pr-field="development_goals"]') || {}).value === "Back words", "SAVE-6: and keeps the words");

  // ── SAVE-8: nothing on the device, nothing in the console ───────────────
  await open();
  CONSOLE.length = 0;
  typeIn(reflect(), "SECRET-MARKER-123");
  SAVE_MODE = "network";
  click($("pr-next-btn")); await settle(80);
  await online();
  const stores = [];
  for (let i = 0; i < window.localStorage.length; i++) stores.push(window.localStorage.getItem(window.localStorage.key(i)));
  for (let i = 0; i < window.sessionStorage.length; i++) stores.push(window.sessionStorage.getItem(window.sessionStorage.key(i)));
  stores.push(doc.cookie);
  yes(!stores.join("|").includes("SECRET-MARKER-123"), "SAVE-8: the words are in no storage and no cookie");
  yes(!CONSOLE.join("|").includes("SECRET-MARKER-123"), "SAVE-8: the words are not written to the console");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.log("ERROR " + (e && e.stack || e)); process.exit(1); });
