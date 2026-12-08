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
     SAVE-9  a pending retry never saves a team member's review page when the connection returns
     SAVE-11 after a good save, Back shows the saved words and the next Next sends them
     SAVE-12 "← Reviews" asks first when words are not saved, and not otherwise
     SAVE-10 a save that was waiting never goes out for a different review than the one it was for
     SAVE-13 a manager's page asks too, only when feedback or notes are not saved (R-1)
     SAVE-14 a review still loading never asks about the last review's words (R-2)

   ALV-606 (read-only words are plain text, never a box), pin tests:
     R606-1..4  the manager's page after submit has no box, shows the words, hides Add Reviewers, and sends no save on Next or Back
     R606-5..9  "Not written yet", "Not rated", "4.5 out of 5"; no label points at a missing box
     R606-10    the employee after submit sees text
     R606-11    a viewer who is not the manager gets no boxes at Manager Review
     R606-12,13 the boxes are still boxes where a person can type
     R606-14    Next from a page with no feedback box never sends empty feedback or notes (the real blanking trap)

   ALV-603 (no Save buttons in a review), pin tests:
     A603-1  feedback saves 2 s after typing stops, and at once when the box is left; both boxes go
     A603-2  a rating box saves when it changes, never per key
     A603-3  a rating save sends only the field that changed
     A603-4  a value already saved is not sent again
     A603-5  Next on a manager page sends first, and stays put when the save fails
     A603-6  Back and the page list do the same; so does a rating comment
     A603-7  two saves never run together: the second waits for the first
     A603-8  "Fill empty ratings" saves the rows it filled, one at a time, and no other
     A603-9  a rating outside 1 to 5 is not sent, and says why in the row
     A603-10 a refusal shows the server's words in the footer, never an alert
     A603-11 offline: the footer says it will try again, and one retry goes when the connection returns
     A603-12 leaving with an unsaved rating still asks; a save already on its way does not make it ask
     A603-13 a save waiting when another review opens is never sent for that review
     A603-14 no Save rating and no Save Draft anywhere, at any stage
     A603-18 Next on a rating outside 1 to 5 says so in the footer and focuses the box
     A603-19 emptying a rating box clears its message
     A603-17 an employee's typing saves after 2 s and at once when the box is left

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
const ASKED = [];
const ALERTS = [];
let ANSWER = true;
let MGR_HOLD = false;           // true: get_manager_review never answers
let PAGES_DONE = [];
let STATUS = "Employee Review";   // what get_my_review says
let MSTATUS = "Manager Review";   // what get_manager_review says
let MVIEWER = "manager";
let MODE2 = "ok";                 // manager saves: "ok" | "network" | "refused" | "hold"
let HELD2 = [];
let FB = "", NOTES = "";           // ALV-606: the manager's saved words
let FILLED = false;               // ALV-606: the KPI carries a self-rating, a comment and a manager rating
let EXTRA_KPI = false;            // a second KPI, so "fill empty ratings" has two rows to fill

const GOAL = { name: "GOAL-1", goal_name: "Grow sales", status: "Active", progress_pct: 40, target_value: 100,
               actual_progress: 40, facts_count: 2, unit: "units", trajectory: "On Track",
               kpis: [{ name: "KPI-1", kpi_name: "Calls made", target_value: 50, weightage: 100, attainment_pct: 60 }] };

function review(status) {
  return {
    review_status: status, employee_name: "Test Person", cycle: { name: "CYC-1", cycle_name: "Annual review 2026" },
    page_config: { "past-objectives": true, "past-dev": true, "future-objectives": true, "future-dev": true },
    page_data: {}, pages_completed: PAGES_DONE.slice(), standalone_kpis: [],
    goals: [Object.assign({}, GOAL, { kpis: GOAL.kpis.map(k => FILLED ? Object.assign({}, k, { self_rating: 4.5, self_comment: "My KPI note", manager_rating: 3 }) : k)
      .concat(EXTRA_KPI ? [{ name: "KPI-2", kpi_name: "Visits", target_value: 10, weightage: 0, attainment_pct: 50 }] : []) })],
    overall_comment: "", viewer_role: MVIEWER, invited_reviewers: [],
    manager_feedback: FB, manager_internal_notes: NOTES, rating_scales: {}, page_settings: {},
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
// ALV-608: a load that answers late, per review. MGR_SLOW["APP-A"] = 1 holds the next get_manager_review for APP-A.
const MGR_SLOW = {}, MY_SLOW = {}, HELDM = [];
let HOLD_WRITE = false;   // true: the next invite or submit answers only when release() is called
const mgrOf = ap => { const r = review(MSTATUS);
  if (ap === "APP-A") Object.assign(r, { employee_name: "Person A", manager_feedback: "A-PRIVATE-WORDS" });
  if (ap === "APP-B") Object.assign(r, { employee_name: "Person B" });
  return r; };
const myStale = () => { const r = review(STATUS); r.goals = [Object.assign({}, GOAL, { goal_name: "STALE-GOAL-FROM-A" })]; return r; };
function route(name, args) {
  if (name === "get_my_review") {
    if (MY_SLOW[args.appraisal] > 0) { MY_SLOW[args.appraisal]--; return new Promise(r => HELDM.push(() => r(reply(myStale()).then(x => x)))); }
    return reply(review(STATUS));
  }
  if (name === "get_manager_review") {
    if (MGR_SLOW[args.appraisal] > 0) { MGR_SLOW[args.appraisal]--; return new Promise(r => HELDM.push(() => r(reply(mgrOf(args.appraisal))))); }
    return MGR_HOLD ? new Promise(() => {}) : reply(mgrOf(args.appraisal));
  }
  if (name === "save_review_page") {
    if (SAVE_MODE === "network") return Promise.reject(new TypeError("Failed to fetch"));
    if (SAVE_MODE === "refused") return refusal("Your review is no longer editable.");
    if (SAVE_MODE === "hold") return new Promise(r => HELD.push(r));
    return reply(saved(args));
  }
  if (name === "save_manager_review" || name === "save_review_item_rating") {
    if (MODE2 === "network") return Promise.reject(new TypeError("Failed to fetch"));
    if (MODE2 === "refused") return refusal("You cannot change this review now.");
    if (MODE2 === "hold") return new Promise(r => HELD2.push(() => r({ ok: true, status: 200, json: () => Promise.resolve({ message: { ok: true } }), text: () => Promise.resolve("") })));
    return reply({ ok: true });
  }
  if (name === "invite_reviewers_batch" || name === "submit_manager_review") {
    const out = name === "submit_manager_review" ? { review_status: "Employee Final Review" }
      : { invited: [{ employee: "EMP-9", employee_name: "Person Nine", status: "Pending", allowed_pages: [] }] };
    return HOLD_WRITE ? new Promise(r => HELDM.push(() => r(reply(out)))) : reply(out);
  }
  if (name === "suggest_ratings") return reply([{ item: "GOAL-1", suggested_rating: 3 }, { item: "KPI-1", suggested_rating: 4 }, { item: "KPI-2", suggested_rating: 2 }]);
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
    w.confirm = m => { ASKED.push(m); return ANSWER; };
    w.alert = m => { ALERTS.push(m); };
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
const fs = require("fs");
// Computed styles of the reviewer panel on origin/dev (c6c46ae4), taken before this slice changed anything.
const MR_BASE = {"topbar":{"display":"flex","width":"","min-width":"","padding":"12px 20px","border-right":"","border-top":"","background-color":"rgba(0, 0, 0, 0)","min-height":"","height":"","flex":"","flex-direction":"","justify-content":"","align-items":"center","gap":"12px","font-size":"","overflow-y":""},"back":{"display":"inline-block","width":"","min-width":"","padding":"6px 14px","border-right":"","border-top":"","background-color":"rgba(0, 0, 0, 0)","min-height":"","height":"","flex":"","flex-direction":"","justify-content":"","align-items":"","gap":"","font-size":"var(--fs-base)","overflow-y":""},"body":{"display":"flex","width":"","min-width":"","padding":"","border-right":"","border-top":"","background-color":"rgba(0, 0, 0, 0)","min-height":"","height":"","flex":"1 1 0%","flex-direction":"","justify-content":"","align-items":"","gap":"","font-size":"","overflow-y":""},"nav":{"display":"block","width":"220px","min-width":"220px","padding":"10px 0px","border-right":"","border-top":"","background-color":"rgba(0, 0, 0, 0)","min-height":"","height":"","flex":"","flex-direction":"","justify-content":"","align-items":"","gap":"","font-size":"","overflow-y":"auto"},"item":{"display":"flex","width":"","min-width":"","padding":"9px 16px","border-right":"","border-top":"","background-color":"rgba(0, 0, 0, 0)","min-height":"","height":"","flex":"","flex-direction":"","justify-content":"","align-items":"center","gap":"8px","font-size":"var(--fs-base)","overflow-y":""},"content":{"display":"block","width":"","min-width":"","padding":"24px","border-right":"","border-top":"","background-color":"rgba(0, 0, 0, 0)","min-height":"","height":"","flex":"1 1 0%","flex-direction":"","justify-content":"","align-items":"","gap":"","font-size":"","overflow-y":"auto"},"footer":{"display":"flex","width":"","min-width":"","padding":"12px 20px","border-right":"","border-top":"","background-color":"rgba(0, 0, 0, 0)","min-height":"","height":"","flex":"","flex-direction":"","justify-content":"space-between","align-items":"center","gap":"10px","font-size":"","overflow-y":""},"ind":"MISSING"};
const WORDS = "Your words are still on this screen. We will try again.";

async function open() {
  CALLS.length = 0; PAGES_DONE = []; SAVE_MODE = "ok"; HELD = []; STATUS = "Employee Review";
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


  // ═══════════════ the frame ═══════════════════════════════════════════
  const stageWords = () => Array.from(doc.querySelectorAll("#pr-stage-strip > li")).map(li => text(li).replace(/ \(current stage\)/, ""));
  const lit = () => Array.from(doc.querySelectorAll("#pr-stage-strip > li")).map((li, i) => li.classList.contains("on") ? i : -1).filter(i => i >= 0);
  const SIX = ["Not started", "Employee Review", "Manager Review", "Employee Final Review", "HR Review", "Completed"];
  const visible = el => !!el && el.style.display !== "none";
  const primaries = () => Array.from(doc.querySelectorAll("#panel-pms-review .btn-primary")).filter(visible);

  // FRAME-1 (AC-73): six stages, words, one current, not colour alone
  await open();
  eq(stageWords(), SIX, "FRAME-1: six stages, in order, each with its word");
  eq(lit(), [1], "FRAME-1: Employee Review is the current stage");
  eq(doc.querySelectorAll("#pr-stage-strip [aria-current]").length, 1, "FRAME-1: exactly one stage is marked current");
  eq((doc.querySelector("#pr-stage-strip [aria-current]") || {}).id, "pr-ss-1", "FRAME-1: and it is the right one");
  yes(!/current stage/.test(text($("pr-ss-1"))) && $("pr-ss-1").getAttribute("aria-current") === "step", "FRAME-1: no hidden words, the current stage carries aria-current");
  yes(!!$("pr-ss-0").querySelector(".ic-check") && $("pr-ss-0").classList.contains("done"), "FRAME-1: a finished stage carries a tick");
  eq(text($("pr-stage-line")), "Stage 2 of 6: Employee Review", "FRAME-1: the phone line follows the stage");
  STATUS = "Not Started"; window.prOpenReview("APP-1"); await settle(120);
  eq(lit(), [0], "FRAME-1: Not Started lights the first segment, not the second");
  eq(text($("pr-stage-line")), "Stage 1 of 6: Not started", "FRAME-1: and the phone line says so");
  STATUS = "Employee Final Review"; window.prOpenReview("APP-1"); await settle(120);
  eq(lit(), [3], "FRAME-1: Employee Final Review lights the fourth");
  eq(text($("pr-stage-line")), "Stage 4 of 6: Employee Final Review", "FRAME-1: spelled in full on the phone line");
  STATUS = "Completed"; window.prOpenReview("APP-1"); await settle(120);
  eq(lit(), [5], "FRAME-1: Completed lights the sixth");
  MSTATUS = "Manager Review"; MVIEWER = "manager";
  window.prOpenManagerReview("APP-1", "Test Person", "manager"); await settle(150);
  eq([lit(), stageWords()], [[2], SIX], "FRAME-1: the manager pass shows the same bar");
  MSTATUS = "HR Review"; MVIEWER = "hr";
  window.prOpenManagerReview("APP-1", "Test Person", "hr"); await settle(150);
  eq(lit(), [4], "FRAME-1: and HR sees it too, on HR Review");
  MVIEWER = "manager"; MSTATUS = "Manager Review";

  // FRAME-2 (AC-74): the page list on a laptop
  await open();
  const rows = items();
  eq(rows.length, 6, "FRAME-2: one row per page");
  yes(rows.every(r => r.tagName === "BUTTON"), "FRAME-2: each row is a button, so the keyboard reaches it");
  eq(rows.map(r => r.getAttribute("aria-current")), ["page", null, null, null, null, null], "FRAME-2: the current page is marked, once");
  yes(rows.every(r => window.getComputedStyle(r).minHeight === "44px"), "FRAME-2: every row is at least 44 px high");
  typeIn(reflect(), "x");
  click($("pr-next-btn")); await settle(80);
  yes(items()[0].classList.contains("done") && !!items()[0].querySelector(".ic-check"), "FRAME-2: a saved page keeps its tick");

  // FRAME-3 (AC-76): the phone's page line and "All pages"
  await open();
  const pgb = $("pr-pagebtn");
  eq(text(pgb), "Page 1 of 6 · Past Objectives & KPIs All pages", "FRAME-3: the page line");
  eq(pgb.getAttribute("aria-expanded"), "false", "FRAME-3: the list starts shut");
  click(pgb);
  eq([pgb.getAttribute("aria-expanded"), $("panel-pms-review").classList.contains("pr-list-open"), text(pgb.lastElementChild)],
     ["true", true, "Hide pages"], "FRAME-3: one tap opens the list");
  click(items()[3]); await settle(80);
  eq(current(), 3, "FRAME-3: picking a page opens it");
  eq([$("panel-pms-review").classList.contains("pr-list-open"), text(pgb)], [false, "Page 4 of 6 · Future Development Plan All pages"],
     "FRAME-3: and closes the list and updates the line");

  // FRAME-4 (AC-77, 78, 79): Back, Next, the top-left button
  await open();
  eq(text($("pr-next-btn")), "Next: Past Development →", "FRAME-4: Next names the next page");
  yes(!visible($("pr-prev-btn")), "FRAME-4: no Back on page 1");
  click($("pr-next-btn")); await settle(80);
  yes(visible($("pr-prev-btn")) && /Back/.test(text($("pr-prev-btn"))), "FRAME-4: Back shows from page 2");
  yes(window.getComputedStyle($("pr-next-btn")).minHeight === "44px" && window.getComputedStyle($("pr-prev-btn")).minHeight === "44px",
      "FRAME-4: both buttons are 44 px high");
  window.prShowPage(4);
  eq(text($("pr-next-btn")), "Next: Summary & Submit →", "FRAME-4: the second-last page leads to the summary");
  window.prShowPage(5);
  yes(!visible($("pr-next-btn")), "FRAME-4: no Next on the last page");
  eq(primaries().length, 1, "FRAME-4: the last page has one primary button");
  yes(/Submit to Manager/.test(text(primaries()[0])), "FRAME-4: and it is the page's own");
  const top = doc.querySelector("#panel-pms-review .pr-topbar .pr-back-btn");
  yes(/Reviews/.test(text(top)) && !/Back/.test(text(top)), "FRAME-4: the top-left button says Reviews, not Back");
  yes(top.getAttribute("onclick").indexOf("prLeaveReview()") >= 0, "FRAME-4: and it goes through prLeaveReview, which leaves to the Reviews tab (SAVE-12)");
  MSTATUS = "Manager Review";
  window.prOpenManagerReview("APP-1", "Test Person", "manager"); await settle(150);
  window.prShowPage(6);
  yes(!visible($("pr-next-btn")) && primaries().length === 1, "FRAME-4: the manager's last page has no Next and one primary button");

  // FRAME-5 (AC-88): manager boxes outside Manager Review
  const feedbackPage = async status => {
    MSTATUS = status;
    window.prOpenManagerReview("APP-1", "Test Person", "manager"); await settle(150);
    window.prShowPage(5);
  };
  await feedbackPage("Manager Review");
  yes(!$("mgr-feedback-ta").readOnly && !$("mgr-notes-ta").readOnly && !$("mgr-invite-search").readOnly &&
      !/Save Draft/.test(text($("pr-content"))), "FRAME-5: in Manager Review the boxes are open and there is no Save Draft (ALV-603)");
  for (const st of ["Employee Final Review", "HR Review", "Completed"]) {
    await feedbackPage(st);
    yes(!$("mgr-feedback-ta") && !$("mgr-notes-ta") && !$("mgr-invite-search") &&
        !/Save Draft/.test(text($("pr-content"))), "FRAME-5: at " + st + " there are no boxes (ALV-606: plain text) and there is no Save Draft");
  }
  MSTATUS = "Manager Review";

  // ALV-606: what a person cannot change is drawn as plain text, never as a box
  const FIELDS = "textarea, input, select, [data-pr-field], [data-pr-kpi-name], [data-pr-obj-name], [data-pr-carry], [data-ri-row], [data-ri-field]";
  const orphanLabels = () => Array.from(doc.querySelectorAll("#pr-content label[for]")).filter(l => !doc.getElementById(l.getAttribute("for")));
  FB = "Great work"; NOTES = "Private note"; FILLED = true;
  for (const st of ["Employee Final Review", "HR Review", "Completed"]) {
    await feedbackPage(st);
    const c = $("pr-content");
    yes(c.querySelectorAll(FIELDS).length === 0, "R606-1 (" + st + "): the manager's feedback page has no box and no save attribute");
    yes(/Great work/.test(text(c)) && /Private note/.test(text(c)), "R606-2 (" + st + "): the saved words are shown as text");
    yes(!/Add to List|Add Reviewers/.test(text(c)), "R606-3 (" + st + "): Add Reviewers and Add to List are not drawn after the manager has submitted");
    CALLS.length = 0;
    window.prNextPage(); await settle(150);
    window.prPrevPage(); await settle(150);
    yes(CALLS.filter(x => x.name === "save_manager_review" || x.name === "save_review_item_rating" || x.name === "save_review_page").length === 0,
        "R606-4 (" + st + "): after submit, Next and Back send no save (the stage stops it; R606-14 guards the missing-box check)");
  }
  FB = ""; NOTES = "";
  await feedbackPage("Employee Final Review");
  yes((text($("pr-content")).match(/Not written yet/g) || []).length === 2, "R606-5: empty feedback and empty notes both say Not written yet");
  window.prShowPage(0); await settle(50);
  {
    const c = $("pr-content");
    yes(c.querySelectorAll(FIELDS).length === 0, "R606-6: the manager's read-only objectives page has no box and no save attribute");
    yes(/4\.5 out of 5/.test(text(c)) && /My KPI note/.test(text(c)) && /3 out of 5/.test(text(c)), "R606-7: ratings read '4.5 out of 5' and the comment is text");
    yes(/Not rated/.test(text(c)) && /Not written yet/.test(text(c)), "R606-8: an empty rating says Not rated and an empty reflection Not written yet");
    yes(orphanLabels().length === 0, "R606-9: no label points at a box that is not there");
  }
  // The employee, after submitting
  STATUS = "Manager Review"; FILLED = true;
  window.prOpenReview("APP-1"); await settle(150);
  yes($("pr-content").querySelectorAll(FIELDS).length === 0 && orphanLabels().length === 0 && /My KPI note/.test(text($("pr-content"))),
      "R606-10: the employee's own words after submit are text, with no box and no orphan label");
  STATUS = "Employee Review"; FILLED = false;
  // An HR viewer is never given live boxes on the manager's page, whatever the status
  MVIEWER = "hr"; await feedbackPage("Manager Review");
  yes(!$("mgr-feedback-ta") && !$("mgr-notes-ta") && !/Add to List/.test(text($("pr-content"))), "R606-11: a viewer who is not the manager gets no boxes even at Manager Review");
  MVIEWER = "manager";
  // The boxes are still boxes where a person can type
  await feedbackPage("Manager Review");
  yes($("mgr-feedback-ta") && $("mgr-notes-ta") && /Add to List/.test(text($("pr-content"))), "R606-12: the manager's boxes and Add to List are still there at Manager Review");
  window.prShowPage(0); await settle(50);
  yes(!!doc.querySelector("textarea.pr-kpi-comment[id^=ri-c-]") && orphanLabels().length === 0, "R606-13: the manager's own rating boxes are still drawn at Manager Review");
  // R606-14: the real blanking trap. Feedback and notes are saved, the manager opens the feedback
  // page, goes back to Past Objectives (no feedback box on screen) and clicks Next. Nothing may be
  // sent with the feedback or notes missing or empty: the server writes both fields as given.
  FB = "Saved feedback"; NOTES = "Saved private note";
  await feedbackPage("Manager Review");
  window.prShowPage(0); await settle(50);
  yes(!$("mgr-feedback-ta") && !$("mgr-notes-ta"), "R606-14: Past Objectives has no feedback or notes box on screen");
  CALLS.length = 0;
  window.prNextPage(); await settle(300);
  const blanking = CALLS.filter(x => x.name === "save_manager_review" &&
    (!x.args.manager_feedback || !x.args.manager_internal_notes));
  yes(blanking.length === 0, "R606-14: Next from a page with no feedback box sends no save_manager_review with empty feedback or notes",
      JSON.stringify(blanking.map(x => x.args)));
  FB = ""; NOTES = "";
  FB = ""; NOTES = "";

  // FRAME-6 (AC-85, AC-86): the invited-reviewer panel does not change
  const probe = doc.createElement("div");
  probe.className = "pr-nav-item active"; $("mr-rv-nav").appendChild(probe);
  const sel = { topbar: ".pr-topbar", back: ".pr-back-btn", body: ".pr-body", nav: ".pr-nav", item: ".pr-nav-item", content: ".pr-content", footer: ".pr-footer", ind: ".pr-save-indicator" };
  const diffs = [];
  Object.keys(MR_BASE).forEach(k => {
    const e = doc.querySelector("#panel-mr-review " + sel[k]);
    if (MR_BASE[k] === "MISSING") { if (e) diffs.push(k + " now exists"); return; }
    if (!e) { diffs.push(k + " is missing"); return; }
    const cs = window.getComputedStyle(e);
    Object.keys(MR_BASE[k]).forEach(pn => { if (cs.getPropertyValue(pn) !== MR_BASE[k][pn]) diffs.push(k + " " + pn + ": " + cs.getPropertyValue(pn) + " (was " + MR_BASE[k][pn] + ")"); });
  });
  eq(diffs, [], "FRAME-6: the reviewer panel's computed layout is what it was on origin/dev");
  yes(!doc.querySelector("#panel-mr-review .pr-sb, #panel-mr-review .pr-sbp, #panel-mr-review .pr-pgb"), "FRAME-6: it has no stage bar and no page line");
  const css = fs.readFileSync(require("path").join(__dirname, "..", "alvoraa_portal", "public", "css", "ess", "panels.css"), "utf8");
  const a = css.indexOf("097b-1: the appraisal frame"), b = css.indexOf(".pr-body{display:flex");
  const block = css.slice(css.lastIndexOf("/*", a), b).replace(/\/\*[\s\S]*?\*\//g, "");
  const selectors = [];
  block.replace(/([^{}]+)\{/g, (m, sels) => { if (!/^\s*@media/.test(sels)) sels.split(",").forEach(x => selectors.push(x.trim())); return m; });
  yes(a > 0 && b > a && selectors.length > 10, "FRAME-6: the frame's rules were found (" + selectors.length + " selectors)");
  eq(selectors.filter(x => x.indexOf("#panel-pms-review") !== 0), [], "FRAME-6: every selector in the frame's CSS, phone block included, starts with #panel-pms-review");
  const rest = css.slice(0, a) + css.slice(b);
  yes(!/pr-sb\b|pr-sbp|pr-pgb|pr-fb|pr-list-open/.test(rest), "FRAME-6: no frame class is styled anywhere else in panels.css");
  yes(/#panel-pms-review \.pr-pgb\{display:flex[^}]*min-height:44px/.test(css), "FRAME-3: the phone page line is 44 px high");
  yes(/@media\(max-width:640px\)\{[^]*?#panel-pms-review \.pr-nav\{display:none/.test(css), "FRAME-3: on a phone the list is hidden until the page line is tapped");
  yes(/#panel-pms-review \.pr-content textarea[^{]*\{font-size:16px\}/.test(css), "FRAME-3: phone fields are 16 px");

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

  // These once had to run before SAVE-9 and SAVE-14, which leave a get_manager_review that never answers
  // (its time-out wrote over whatever review was on screen). ALV-608 fixed that; the order is kept.
  // ══ ALV-603: no Save buttons in a review ═══════════════════════════════
  const fire = (el, type) => el.dispatchEvent(new window.Event(type, { bubbles: true }));
  const keys = c => Object.keys(c.args);
  const mgrSaves = () => CALLS.filter(c => c.name === "save_manager_review");
  const rowSaves = () => CALLS.filter(c => c.name === "save_review_item_rating");
  const onlineSoon = async () => { window.dispatchEvent(new window.Event("online")); await settle(300); };
  /* The page is redrawn once or twice after a review opens; type only when it has stopped changing. */
  const stable = async () => { let last = "", n = 0; for (let i = 0; i < 200 && n < 4; i++) { await settle(50); const now = $("pr-content").innerHTML; n = now === last ? n + 1 : 0; last = now; } };
  const until = async f => { for (let i = 0; i < 200 && !f(); i++) await settle(25); };
  const typeKey = (el, v) => { el.value = v; fire(el, "input"); };
  const leaveBox = el => fire(el, "focusout");
  const mOpen = async (page, status) => {
    MSTATUS = status || "Manager Review"; MODE2 = "ok"; HELD2 = []; ALERTS.length = 0; ASKED.length = 0;
    window.prOpenManagerReview("APP-1", "Test Person", "manager");
    await until(() => items().length >= 7 && $("ri-r-GOAL-1"));
    if (page) window.prShowPage(page);
    if (page === 5) await until(() => $("mgr-feedback-ta"));
    await stable();
    CALLS.length = 0;
  };
  ANSWER = false;
  const left603 = [], origSwitch603 = window.switchPanel;
  window.switchPanel = function(n) { left603.push(n); return origSwitch603.apply(this, arguments); };

  // A603-1: 2 seconds after typing stops, and at once when the box is left; both boxes go
  await mOpen(5);
  typeKey($("mgr-feedback-ta"), "Well done");
  await settle(1500);
  eq(mgrSaves().length, 0, "A603-1: 1.5 s after typing nothing has been sent");
  await settle(1300);
  eq(mgrSaves().map(c => c.args), [{ appraisal: "APP-1", manager_feedback: "Well done", manager_internal_notes: "", overall_rating: 0, potential_rating: 0 }],
     "A603-1: 2 s after typing stops, one save, with BOTH boxes (the private notes are not blanked)");
  await mOpen(5);
  typeIn($("mgr-notes-ta"), "Private"); typeKey($("mgr-feedback-ta"), "Fast");
  leaveBox($("mgr-feedback-ta")); await settle(250);
  eq(mgrSaves().map(c => [c.args.manager_feedback, c.args.manager_internal_notes]), [["Fast", "Private"]], "A603-1: leaving the box saves at once, both boxes sent");
  await settle(2600);
  eq(mgrSaves().length, 1, "A603-1: and the 2 s timer does not send it a second time");

  // A603-2: a rating box saves on change, never per key
  await mOpen(0);
  typeKey($("ri-r-GOAL-1"), "4"); typeKey($("ri-r-GOAL-1"), "4.5"); await settle(200);
  eq(rowSaves().length, 0, "A603-2: typing 4 then 4.5 sends nothing while the box is still being typed in");
  fire($("ri-r-GOAL-1"), "change"); await settle(250);
  eq(rowSaves().map(c => c.args.rating), ["4.5"], "A603-2: the change sends one save, with 4.5, never 4");

  // A603-3: only the field that changed is sent
  eq(keys(rowSaves()[0]), ["appraisal", "row", "rating"], "A603-3: a rating save carries the rating and nothing else (no comment, no potential)");
  CALLS.length = 0;
  typeKey($("ri-c-GOAL-1"), "Solid quarter"); leaveBox($("ri-c-GOAL-1")); await settle(250);
  eq(rowSaves().map(c => c.args), [{ appraisal: "APP-1", row: "GOAL-1", comment: "Solid quarter" }], "A603-3: a comment save carries the comment alone, so the rating is not re-stamped");
  CALLS.length = 0;
  $("ri-p-GOAL-1").value = "3"; fire($("ri-p-GOAL-1"), "change"); await settle(250);
  eq(rowSaves().map(c => c.args), [{ appraisal: "APP-1", row: "GOAL-1", potential_rating: "3" }], "A603-3: a potential save carries the potential alone");

  // A603-4: a value already saved is not sent again
  CALLS.length = 0;
  fire($("ri-r-GOAL-1"), "change"); fire($("ri-p-GOAL-1"), "change"); leaveBox($("ri-c-GOAL-1")); await settle(250);
  eq(rowSaves().length, 0, "A603-4: leaving the same boxes again with nothing new sends nothing");

  // A603-5: Next sends first, and a failed save keeps the person on the page
  await mOpen(5);
  typeIn($("mgr-feedback-ta"), "Unsaved at Next");
  click($("pr-next-btn")); await settle(250);
  eq(mgrSaves().map(c => c.args.manager_feedback), ["Unsaved at Next"], "A603-5: Next on the feedback page sends the words");
  eq(current(), 6, "A603-5: and then moves");
  await mOpen(5); MODE2 = "refused";
  typeIn($("mgr-feedback-ta"), "Will be refused");
  click($("pr-next-btn")); await settle(250);
  eq(current(), 5, "A603-5: a refused save keeps the person on the page");
  yes(/Not saved/.test(footer()) && $("mgr-feedback-ta").value === "Will be refused", "A603-5: the footer says so and the words are still in the box", footer());
  await mOpen(5); MODE2 = "hold";
  typeIn($("mgr-feedback-ta"), "Slow save");
  click($("pr-next-btn")); await settle(250);
  eq(current(), 5, "A603-5: the page does not move until the save has answered");
  HELD2.forEach(r => r()); await settle(250);
  eq(current(), 6, "A603-5: and moves once it has");

  // A603-6: Back, the page list, and a rating comment do the same
  await mOpen(5);
  typeIn($("mgr-notes-ta"), "Private at Back");
  click($("pr-prev-btn")); await settle(250);
  eq([mgrSaves().map(c => c.args.manager_internal_notes), current()], [["Private at Back"], 4], "A603-6: Back sends the words and moves");
  await mOpen(5);
  typeIn($("mgr-feedback-ta"), "At the list");
  click(items()[6]); await settle(250);
  eq([mgrSaves().map(c => c.args.manager_feedback), current()], [["At the list"], 6], "A603-6: a click in the page list sends the words and moves");
  await mOpen(0);
  typeIn($("ri-c-KPI-1"), "Typed, not left yet");
  click($("pr-next-btn")); await settle(250);
  eq(rowSaves().map(c => [c.args.row, c.args.comment]), [["KPI-1", "Typed, not left yet"]], "A603-6: Next on the rating page sends a comment that was still being typed");

  // A603-7: two saves never run together
  await mOpen(0); MODE2 = "hold";
  $("ri-r-GOAL-1").value = "2"; fire($("ri-r-GOAL-1"), "change");
  $("ri-r-KPI-1").value = "3"; fire($("ri-r-KPI-1"), "change"); await settle(250);
  eq(rowSaves().map(c => c.args.row), ["GOAL-1"], "A603-7: the second row is not sent while the first is still on its way");
  HELD2[0](); await settle(250);
  eq(rowSaves().map(c => c.args.row), ["GOAL-1", "KPI-1"], "A603-7: it goes when the first has answered");
  HELD2.slice(1).forEach(r => r()); await settle(200);

  // A603-8: Fill empty ratings saves what it filled, in turn, and nothing else
  EXTRA_KPI = true;
  await mOpen(0);
  $("ri-r-GOAL-1").value = "2";          // typed, not left: it is not "empty", so it is not filled and not saved
  window.riSuggestRatings(); await settle(150);
  eq(rowSaves().map(c => [c.args.row, c.args.rating]), [["KPI-1", "4"], ["KPI-2", "2"]], "A603-8: the two empty rows are saved, in turn; the row that already held a value is not");
  EXTRA_KPI = false;

  // A603-9: out of range is not sent
  await mOpen(0);
  for (const bad of ["6", "0.2"]) {
    $("ri-r-GOAL-1").value = bad; fire($("ri-r-GOAL-1"), "change"); await settle(200);
    eq([rowSaves().length, footer()], [0, ""], "A603-9: " + bad + " sends nothing and the footer stays quiet");
    yes(/1 to 5/.test(text($("ri-err-GOAL-1"))), "A603-9: " + bad + " says why, in the row", text($("ri-err-GOAL-1")));
  }
  $("ri-r-GOAL-1").value = "5"; fire($("ri-r-GOAL-1"), "change"); await settle(250);
  eq([rowSaves().length, text($("ri-err-GOAL-1"))], [1, ""], "A603-9: a good value clears the message and saves");

  // A603-18: Next meets a rating outside 1 to 5 - it stays, says why in the footer, and takes her to the row
  await mOpen(0);
  $("ri-r-KPI-1").value = "9"; fire($("ri-r-KPI-1"), "change"); await settle(100);
  eq(footer(), "", "A603-18: setup, typing 9 alone leaves the footer quiet (A603-9)");
  click($("pr-next-btn")); await settle(250);
  eq(current(), 0, "A603-18: Next stays on the page");
  yes(/Not saved/.test(footer()) && /outside 1 to 5/.test(footer()), "A603-18: the footer says a rating is outside 1 to 5", footer());
  yes(doc.activeElement === $("ri-r-KPI-1"), "A603-18: and the box with the bad value has the focus");
  eq(rowSaves().length, 0, "A603-18: nothing was sent");

  // A603-19: emptying the box clears its message
  await mOpen(0);
  $("ri-r-GOAL-1").value = "9"; fire($("ri-r-GOAL-1"), "change"); await settle(100);
  yes(/1 to 5/.test(text($("ri-err-GOAL-1"))) && $("ri-r-GOAL-1").getAttribute("aria-invalid") === "true", "A603-19: setup, 9 shows the message");
  $("ri-r-GOAL-1").value = ""; fire($("ri-r-GOAL-1"), "change"); await settle(100);
  eq([text($("ri-err-GOAL-1")), $("ri-r-GOAL-1").getAttribute("aria-invalid")], ["", "false"], "A603-19: emptied, the message is gone and the box is no longer marked wrong");

  // A603-10: a refusal shows the server's words in the footer, never an alert
  await mOpen(5); MODE2 = "refused";
  typeKey($("mgr-feedback-ta"), "Refused words"); leaveBox($("mgr-feedback-ta")); await settle(250);
  yes(/Not saved/.test(footer()) && /You cannot change this review now\./.test(footer()), "A603-10: the footer shows the server's sentence", footer());
  eq(ALERTS.length, 0, "A603-10: and no alert box appears");
  await mOpen(0); MODE2 = "refused";
  $("ri-r-GOAL-1").value = "3"; fire($("ri-r-GOAL-1"), "change"); await settle(250);
  yes(/Not saved/.test(footer()) && ALERTS.length === 0, "A603-10: a refused rating shows it in the footer too", footer());

  // A603-11: offline, then back online
  await mOpen(5); MODE2 = "network";
  typeKey($("mgr-feedback-ta"), "Offline words"); leaveBox($("mgr-feedback-ta")); await settle(250);
  yes(footer().indexOf(WORDS) >= 0, "A603-11: offline, the footer says the words are kept and it will try again", footer());
  eq(mgrSaves().length, 1, "A603-11: one attempt so far");
  MODE2 = "ok"; await onlineSoon();
  eq(mgrSaves().map(c => c.args.manager_feedback), ["Offline words", "Offline words"], "A603-11: when the connection returns the same words go once more");
  await onlineSoon();
  eq(mgrSaves().length, 2, "A603-11: and a second 'online' event sends nothing");
  await mOpen(0); MODE2 = "network";
  $("ri-r-GOAL-1").value = "4"; fire($("ri-r-GOAL-1"), "change"); await settle(250);
  MODE2 = "ok"; await onlineSoon();
  eq(rowSaves().map(c => c.args.rating), ["4", "4"], "A603-11: a rating that failed for lack of a connection is retried too");

  // A603-12: leaving still asks about unsaved ratings, and does not ask when a save is on its way
  const reviewsTop = () => doc.querySelector("#panel-pms-review .pr-topbar .pr-back-btn");
  const goes = () => left603.filter(n => n === "goals").length;
  await mOpen(0); left603.length = 0;
  $("ri-r-GOAL-1").value = "3";                      // typed, box not left yet
  click(reviewsTop()); await settle(100);
  eq([ASKED.length, goes()], [1, 0], "A603-12: an unsaved rating makes it ask, and it stays when she says no");
  await mOpen(0); left603.length = 0; MODE2 = "hold";
  $("ri-r-GOAL-1").value = "3"; fire($("ri-r-GOAL-1"), "change"); await settle(100);
  click(reviewsTop()); await settle(200);
  eq([ASKED.length, goes()], [0, 0], "A603-12: a save on its way is waited for, not asked about");
  HELD2.forEach(r => r()); await settle(250);
  eq([ASKED.length, goes()], [0, 1], "A603-12: once it has saved, she leaves without a question");
  MODE2 = "ok";

  // A603-13: a save waiting when another review opens is never sent for that review
  await mOpen(0); MODE2 = "hold";
  $("ri-r-GOAL-1").value = "2"; fire($("ri-r-GOAL-1"), "change");
  $("ri-r-KPI-1").value = "3"; fire($("ri-r-KPI-1"), "change"); await settle(200);
  window.prOpenManagerReview("APP-OTHER", "Someone Else", "manager"); await settle(300);
  CALLS.length = 0; MODE2 = "ok";
  HELD2.forEach(r => r()); await settle(120);
  eq(CALLS.filter(c => /^save_/.test(c.name)).map(c => c.args.appraisal), [], "A603-13: when the first review's save answers, nothing is sent for the review now on screen");

  // A603-14: no Save buttons at any stage
  for (const st of ["Manager Review", "Employee Final Review", "HR Review", "Completed"]) {
    for (const pg of [0, 5, 6]) {
      await mOpen(pg, st);
      yes(!/Save rating|Save Draft/.test(text($("pr-content"))), "A603-14: no Save rating or Save Draft at " + st + ", page " + (pg + 1));
    }
  }
  yes(!doc.querySelector("[onclick*='riSaveItemRating'],[onclick*='prSaveManagerDraft']"), "A603-14: and nothing on the page calls the removed buttons' functions");
  MSTATUS = "Manager Review";

  // A603-17: an employee's typing saves after 2 s, and at once when the box is left
  await open(); await until(() => reflect());
  typeKey(reflect(), "Typed by the employee");
  await settle(1500);
  eq(saves().length, 0, "A603-17: 1.5 s after typing nothing has been sent");
  await settle(1300);
  eq(saves().map(c => body(c).objectives), [{ "GOAL-1": { reflection: "Typed by the employee" } }], "A603-17: 2 s after typing stops, the page is saved");
  await open(); await until(() => reflect());
  typeKey(reflect(), "Left at once"); leaveBox(reflect()); await settle(250);
  eq(saves().length, 1, "A603-17: leaving the box saves at once");
  await settle(2600);
  eq(saves().length, 1, "A603-17: and the timer does not send it again");
  ANSWER = true; window.switchPanel = origSwitch603;

  // ── SAVE-9: a pending retry dies when a team member's review is opened ─
  await open();
  typeIn(reflect(), "my own words");
  SAVE_MODE = "network";
  click($("pr-next-btn")); await settle(80);
  yes(/Not saved/.test(footer()), "SAVE-9: setup, the own review shows 'Not saved' and a retry is waiting");
  MGR_HOLD = true;
  window.prOpenManagerReview("APP-TEAM", "Someone", "manager"); await settle(40);
  CALLS.length = 0; SAVE_MODE = "ok";
  await online();
  eq(saves().length, 0, "SAVE-9: the connection coming back sends no save while a team member's review is opening");
  MGR_HOLD = false;

  // ── SAVE-10: a waiting save never goes to a different review ────────────
  await open();
  typeIn(reflect(), "A words");
  SAVE_MODE = "hold";
  click($("pr-next-btn")); await settle(30);
  click($("pr-next-btn")); await settle(30);
  window.prOpenReview("APP-B"); await settle(150);
  CALLS.length = 0; SAVE_MODE = "ok";
  HELD.forEach(r => r({ ok: true, status: 200, json: () => Promise.resolve({ message: { pages_completed: ["past-objectives"] } }), text: () => Promise.resolve("") }));
  await settle(120);
  eq(saves().map(c => c.args.appraisal), [], "SAVE-10: when the first review's save answers, nothing is sent for the review now on screen");

  // ── SAVE-11: after a good save the saved words are kept ────────────────
  await open();
  typeIn(reflect(), "Kept words");
  click($("pr-next-btn")); await settle(80);
  click($("pr-prev-btn")); await settle(80);
  yes((reflect() || {}).value === "Kept words", "SAVE-11: Back shows the words that were saved", (reflect() || {}).value);
  CALLS.length = 0;
  click($("pr-next-btn")); await settle(80);
  eq(saves().length && body(saves()[0]).objectives, { "GOAL-1": { reflection: "Kept words" } }, "SAVE-11: the next Next sends the words, not an empty box");

  // ── SAVE-12: "← Reviews" asks only when words are not saved ────────────
  const left = [], origSwitch = window.switchPanel;
  window.switchPanel = function(n) { left.push(n); return origSwitch.apply(this, arguments); };
  const reviewsBtn = () => doc.querySelector("#panel-pms-review .pr-topbar .pr-back-btn");
  const leaves = () => left.filter(n => n === "goals").length;
  await open(); left.length = 0; ASKED.length = 0;
  click(reviewsBtn()); await settle(30);
  eq([ASKED.length, leaves()], [0, 1], "SAVE-12: nothing typed, it leaves without asking");
  await open(); left.length = 0; ASKED.length = 0;
  typeIn(reflect(), "typed, not saved"); ANSWER = false;
  click(reviewsBtn()); await settle(30);
  eq(ASKED.length, 1, "SAVE-12: typed words, it asks once");
  yes(/You have words that are not saved\. Leave anyway\?/.test(ASKED[0] || ""), "SAVE-12: in those words", ASKED[0]);
  eq(leaves(), 0, "SAVE-12: and stays when she says no");
  ANSWER = true;
  click(reviewsBtn()); await settle(30);
  eq(leaves(), 1, "SAVE-12: and leaves when she says yes");
  await open(); left.length = 0; ASKED.length = 0;
  typeIn(reflect(), "failed words"); SAVE_MODE = "network";
  click($("pr-next-btn")); await settle(80);
  ASKED.length = 0; ANSWER = false;
  click(reviewsBtn()); await settle(30);
  eq([ASKED.length, leaves()], [1, 0], "SAVE-12: after a failed save it asks and stays");
  await open(); left.length = 0; ASKED.length = 0; ANSWER = false;
  typeIn(reflect(), "good words");
  click($("pr-next-btn")); await settle(80);
  click(reviewsBtn()); await settle(30);
  eq([ASKED.length, leaves()], [0, 1], "SAVE-12: after a good save and nothing new, it leaves without asking");

  // ── SAVE-13 (R-1, her yes): a manager's page asks too ──────────────────
  MSTATUS = "Manager Review";
  const mgrPage = async () => {
    window.prOpenManagerReview("APP-1", "Test Person", "manager"); await settle(150);
    window.prShowPage(5); left.length = 0; ASKED.length = 0;
  };
  await mgrPage(); ANSWER = false;
  click(reviewsBtn()); await settle(30);
  eq([ASKED.length, leaves()], [0, 1], "SAVE-13: manager page, nothing typed, it leaves without asking");
  await mgrPage(); ANSWER = false;
  typeIn($("mgr-feedback-ta"), "feedback not saved");
  click(reviewsBtn()); await settle(30);
  eq([ASKED.length, leaves()], [1, 0], "SAVE-13: typed feedback, it asks and stays when she says no");
  await mgrPage(); ANSWER = false;
  typeIn($("mgr-notes-ta"), "private note not saved");
  click(reviewsBtn()); await settle(30);
  eq([ASKED.length, leaves()], [1, 0], "SAVE-13: a typed private note counts too");
  await mgrPage(); ANSWER = false;
  typeIn($("mgr-feedback-ta"), "saved feedback");
  $("mgr-feedback-ta").dispatchEvent(new window.Event("focusout", { bubbles: true })); await settle(80);
  click(reviewsBtn()); await settle(30);
  eq([ASKED.length, leaves()], [0, 1], "SAVE-13: after the box is left (it saves by itself) and nothing new, it leaves without asking");
  for (const st of ["Employee Final Review", "Completed"]) {
    MSTATUS = st; await mgrPage(); ANSWER = false;
    click(reviewsBtn()); await settle(30);
    eq([ASKED.length, leaves()], [0, 1], "SAVE-13: at " + st + " (read-only) it never asks");
  }
  MSTATUS = "Manager Review";

  // ── SAVE-14 (R-2): one review's words never make another ask ───────────
  await open(); typeIn(reflect(), "own words, not saved");
  MGR_HOLD = true;
  window.prOpenManagerReview("APP-TEAM", "Someone", "manager"); await settle(40);
  left.length = 0; ASKED.length = 0; ANSWER = false;
  click(reviewsBtn()); await settle(30);
  eq([ASKED.length, leaves()], [0, 1], "SAVE-14: a team review still loading does not ask about the last review's words");
  MGR_HOLD = false;
  ANSWER = true; window.switchPanel = origSwitch;

  // ══ ALV-608: a late answer for one review never lands on another ═══════
  window.CALL_LIMIT_MS = 300;
  const mgr = async (name, page) => {
    window.prOpenManagerReview(name, "x", "manager");
    $("pr-sub").textContent = "";
    await until(() => $("pr-sub") && /Person [AB]/.test(text($("pr-sub"))) || false);
    if (page != null) { window.prShowPage(page); await until(() => $("mgr-feedback-ta")); }
    await stable();
  };
  const release = async () => { while (HELDM.length) HELDM.shift()(); await settle(150); };
  MSTATUS = "Manager Review"; MODE2 = "ok"; HELDM.length = 0;

  // A608-1: review A hangs; B is opened and shown; A's time-out must not write over B
  MGR_SLOW["APP-A"] = 1;
  window.prOpenManagerReview("APP-A", "Person A", "manager"); await settle(30);
  await mgr("APP-B", 5);
  if (!$("mgr-feedback-ta")) bad("A608-1: B's feedback box is on screen after A's time-out"); else typeKey($("mgr-feedback-ta"), "words typed in B");
  await settle(600);
  yes($("mgr-feedback-ta") && $("mgr-feedback-ta").value === "words typed in B", "A608-1: A's time-out does not wipe the page of B that is on screen", text($("pr-content")).slice(0, 80));
  await release();

  window.CALL_LIMIT_MS = 5000;   // a late ANSWER (not a time-out) needs the limit to be longer than the wait
  // A608-2: A answers late but inside the limit; the screen stays on B
  MGR_SLOW["APP-A"] = 1; MGR_SLOW["APP-B"] = 0;
  window.prOpenManagerReview("APP-A", "Person A", "manager"); await settle(30);
  await mgr("APP-B", 5);
  await release();
  yes(/Person B/.test(text($("pr-sub"))) && !/Person A/.test(text($("pr-sub"))), "A608-2: a late answer for A leaves B on screen", text($("pr-sub")));
  eq($("mgr-feedback-ta") && $("mgr-feedback-ta").value, "", "A608-2: and B's feedback box does not hold A's words");

  // A608-3: a slow reload of A lands after B is open; A's words are never drawn or saved into B
  await mgr("APP-A", 5);
  MGR_SLOW["APP-A"] = 1;
  window.riAnswerFlag("GOAL-1", true, "rater"); await settle(60);
  await mgr("APP-B", 5);
  CALLS.length = 0;
  await release();
  yes($("mgr-feedback-ta") && !/A-PRIVATE/.test($("mgr-feedback-ta").value), "A608-3: A's feedback is not drawn into B's box", $("mgr-feedback-ta") && $("mgr-feedback-ta").value);
  if ($("mgr-feedback-ta")) { typeKey($("mgr-feedback-ta"), $("mgr-feedback-ta").value + " one more word"); leaveBox($("mgr-feedback-ta")); await settle(300); }
  yes(!mgrSaves().some(c => /A-PRIVATE/.test(JSON.stringify(c.args))), "A608-3: nothing carrying A's words was saved for B", JSON.stringify(mgrSaves().map(c => c.args)));

  window.CALL_LIMIT_MS = 300;
  // A608-4: a hang on the review that IS on screen still shows its error
  MGR_SLOW["APP-A"] = 1;
  window.prOpenManagerReview("APP-A", "Person A", "manager"); await settle(600);
  yes(text($("pr-content")) !== "" && !/Loading review/.test(text($("pr-content"))) && !$("mgr-feedback-ta"), "A608-4: the review on screen still shows its own error", text($("pr-content")));
  await release();

  // A608-5: the SAME review opened again while its first call hangs
  MGR_SLOW["APP-B"] = 1;
  window.prOpenManagerReview("APP-B", "Person B", "manager"); await settle(30);
  await mgr("APP-B", 5);
  if (!$("mgr-feedback-ta")) bad("A608-5: the second open's feedback box is on screen"); else typeKey($("mgr-feedback-ta"), "second open words");
  await settle(600);
  yes($("mgr-feedback-ta") && $("mgr-feedback-ta").value === "second open words", "A608-5: the first open's time-out does not wipe the second open of the same review");
  await release();

  window.CALL_LIMIT_MS = 5000;
  // A608-6: the employee's refresh of review 1 answers after review 2 was opened
  await open(); await until(() => reflect());
  MY_SLOW["APP-1"] = 1;
  window.riAnswerFlag("GOAL-1", true, "rater"); await settle(60);
  window.prOpenReview("APP-2"); await settle(200);
  await release();
  yes(!/STALE-GOAL-FROM-A/.test(text($("pr-content"))), "A608-6: the older review's refresh draws nothing into the review now open", text($("pr-content")).slice(0, 80));

  // A608-7: the employee's own open; a late answer or a time-out for one review does not land on the next
  MY_SLOW["APP-X"] = 1;
  window.prOpenReview("APP-X"); await settle(30);
  window.prOpenReview("APP-2"); await until(() => reflect());
  await release();
  yes(!/STALE-GOAL-FROM-A/.test(text($("pr-content"))), "A608-7: a late answer for an older own review does not replace the one now open", text($("pr-content")).slice(0, 80));
  window.CALL_LIMIT_MS = 300;
  MY_SLOW["APP-X"] = 1;
  window.prOpenReview("APP-X"); await settle(30);
  window.prOpenReview("APP-2"); await until(() => reflect());
  await settle(600);
  yes(!!reflect() && !/could not reach/i.test(text($("pr-content"))), "A608-7: the older own review's time-out does not write over the one now open", text($("pr-content")).slice(0, 80));
  await release();

  // ALV-618 / review m3: a reviewer added on A is never invited on B
  window.CALL_LIMIT_MS = 5000;
  const addPerson = () => { $("mgr-invite-emp-id").value = "EMP-9"; $("mgr-invite-search").value = "Person Nine"; window.prAddToPending(); };
  await mgr("APP-A", 5); addPerson();
  await mgr("APP-B", 5); CALLS.length = 0; ALERTS.length = 0;
  window.prSendAllInvites(); await settle(150);
  eq(CALLS.filter(c => c.name === "invite_reviewers_batch").map(c => c.args.appraisal), [], "A608-8: Send on review B sends no invite for the person added on review A");
  yes(ALERTS.some(m => /No reviewers to invite/.test(m)), "A608-8: and says there is nobody to invite", ALERTS.join("|"));

  await mgr("APP-A", 5); addPerson();
  window.prOpenReview("APP-2"); await settle(150); CALLS.length = 0;
  window.prSendAllInvites(); await settle(100);
  eq(CALLS.filter(c => c.name === "invite_reviewers_batch").length, 0, "A608-8: opening the person's own review also drops the list, so nothing is invited from it");

  // A608-9 (m1): A's invite answers after B is open; B's page is not redrawn with A's invitees
  await mgr("APP-A", 5); addPerson();
  HOLD_WRITE = true; window.prSendAllInvites(); await settle(30); HOLD_WRITE = false;
  eq(CALLS.filter(c => c.name === "invite_reviewers_batch").length, 1, "A608-9: setup, the invite for A is on its way");
  await mgr("APP-B", 5);
  await release();
  yes(!/Person Nine/.test(text($("pr-content"))) && /Person B/.test(text($("pr-sub"))), "A608-9: A's late invite answer draws nothing on B's page", text($("pr-content")).slice(0, 80));

  // A608-10 (m1): A's submit answers after B is open; the person is not taken off B's screen
  const wentTo = [], origSw608 = window.switchPanel;
  window.switchPanel = function(n) { wentTo.push(n); return origSw608.apply(this, arguments); };
  await mgr("APP-A", 5); ANSWER = true;
  typeIn($("mgr-feedback-ta"), "final words");
  if ($("mgr-overall-rating")) $("mgr-overall-rating").value = "3";
  HOLD_WRITE = true; CALLS.length = 0; window.prSubmitManagerReview(); await settle(30); HOLD_WRITE = false;
  eq(CALLS.filter(c => c.name === "submit_manager_review").length, 1, "A608-10: setup, the submit for A is on its way");
  await mgr("APP-B", 5); wentTo.length = 0;
  await release();
  eq(wentTo.filter(n => n === "goals"), [], "A608-10: A's late submit answer does not move the person off B's review");
  window.switchPanel = origSw608; ANSWER = true;
  window.CALL_LIMIT_MS = 15000;


  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.log("ERROR " + (e && e.stack || e)); process.exit(1); });
