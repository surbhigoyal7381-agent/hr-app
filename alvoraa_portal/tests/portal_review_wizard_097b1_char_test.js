/* Slice 097b-1, step 1: how the appraisal wizard behaves TODAY, written before the
   frame is restyled (AC-84, US-25: nothing a person types or saves may change
   because of a restyle).

   This is a characterization test. It drives the real page and the real portal.js
   in jsdom against a stub server and records, for the employee pass and the
   manager pass:
     - the order of the pages in the list,
     - Next and Back (through the buttons whose ids are `pr-next-btn` and
       `pr-prev-btn`, never through their words, because the words change),
     - the exact arguments sent to save_review_page for every page key, to
       save_manager_review and to the two submit calls,
     - which calls are NOT sent (the manager pass saves no employee page).

   It must pass on the code before the restyle and again, unchanged, after it.
   Section "today's defects" records three behaviours that are wrong today (a
   failed save moves on and the words are lost). They are asserted as they are so
   the record is true; step 2 of the slice changes them and moves those lines into
   portal_review_wizard_097b1_test.js.

   Run: node alvoraa_portal/tests/portal_review_wizard_097b1_char_test.js \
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
let SAVE_MODE = "ok";          // "ok" | "network" | "refused"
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

function reply(v) {
  return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message: v }), text: () => Promise.resolve("") });
}
function route(name, args) {
  if (name === "get_my_review") return reply(review("Employee Review"));
  if (name === "get_manager_review") return reply(review("Manager Review"));
  if (name === "save_review_page") {
    if (SAVE_MODE === "network") return Promise.reject(new TypeError("Failed to fetch"));
    if (SAVE_MODE === "refused") {
      return Promise.resolve({ ok: false, status: 417,
        json: () => Promise.resolve({ exc_type: "ValidationError", _server_messages: JSON.stringify([JSON.stringify({ message: "Your review is no longer editable." })]) }),
        text: () => Promise.resolve("") });
    }
    if (PAGES_DONE.indexOf(args.page_key) < 0) PAGES_DONE.push(args.page_key);
    return reply({ pages_completed: PAGES_DONE.slice() });
  }
  if (name === "save_manager_review") return reply({ ok: true });
  if (name === "submit_manager_review") return reply({ review_status: "Employee Final Review" });
  if (name === "submit_employee_review") return reply({ review_status: "Manager Review" });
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
  },
});
const { window } = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const $ = id => doc.getElementById(id);
const click = el => el.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
const text = el => (el ? el.textContent.replace(/\s+/g, " ").trim() : "");
const rawSaves = () => CALLS.filter(c => c.name === "save_review_page");
/* Today every Next sends the same save twice (prNextPage saves, then prShowPage saves
   the page it is leaving again). The record below counts each distinct save once; the
   DEFECT section at the end records the duplicate itself. */
const saves = () => { const seen = {}; return rawSaves().filter(c => { const k = JSON.stringify(c.args); return seen[k] ? false : (seen[k] = true); }); };
const lastSave = () => { const s = saves(); return s[s.length - 1]; };
const body = c => JSON.parse(c.args.page_data_json);
const pageTitle = () => text(doc.querySelector("#pr-content .pr-page-title"));
const navLabels = () => Array.from(doc.querySelectorAll("#pr-nav .pr-nav-item")).map(text);
const current = () => navLabels().length && Array.from(doc.querySelectorAll("#pr-nav .pr-nav-item")).findIndex(e => e.classList.contains("active"));
const set = (sel, v) => { const e = doc.querySelector(sel); if (!e) { bad("box not found: " + sel); return; } e.value = v; };
const next = async () => { click($("pr-next-btn")); await settle(60); };
const back = async () => { click($("pr-prev-btn")); await settle(60); };

async function openEmployee() {
  CALLS.length = 0; PAGES_DONE = []; SAVE_MODE = "ok";
  window.prOpenReview("APP-1");
  await settle(120);
}

(async () => {
  await settle(400);
  for (const fn of ["prOpenReview", "prNextPage", "prPrevPage", "prShowPage", "prOpenManagerReview", "prSubmitReview"]) {
    if (typeof window[fn] !== "function") { bad(fn + " is not reachable on the page"); process.exit(1); }
  }

  // ── Employee pass: page order and moving about ──────────────────────────
  await openEmployee();
  eq(CALLS.filter(c => c.name === "get_my_review").map(c => c.args), [{ appraisal: "APP-1" }], "opening asks for the review once, with only the appraisal name");
  eq(navLabels(), ["Past Objectives & KPIs", "Past Development", "Future Objectives & KPIs", "Future Development Plan",
                   "Feedback for Reporting Manager", "Summary & Submit"], "page order in the list");
  eq(current(), 0, "the first page is open");
  eq(pageTitle(), "Past Objectives & KPIs", "page 1 heading");
  yes($("pr-prev-btn").style.display === "none", "Back is hidden on page 1");
  eq(saves().length, 0, "nothing is saved by just opening the review");

  // ── Employee pass: the payload for every page key ───────────────────────
  set(".pr-obj-reflect-ta", "Reflection text");
  set(".pr-kpi-comment", "KPI comment text");
  set(".pr-kpi-rating", "4");
  await next();
  eq(saves().length, 1, "Next on page 1 sends one save");
  eq(lastSave().args.appraisal, "APP-1", "past-objectives: appraisal");
  eq(lastSave().args.page_key, "past-objectives", "past-objectives: page_key");
  eq(Object.keys(lastSave().args).sort(), ["appraisal", "page_data_json", "page_key"], "past-objectives: no extra argument");
  eq(body(lastSave()), { kpis: { "KPI-1": { self_comment: "KPI comment text", self_rating: "4" } },
                         objectives: { "GOAL-1": { reflection: "Reflection text" } } }, "past-objectives: payload");
  eq(current(), 1, "Next moved to page 2");
  eq(pageTitle(), "Past Development", "page 2 heading");

  set('[data-pr-field="achievements"]', "Ach");
  set('[data-pr-field="challenges"]', "Chal");
  set('[data-pr-field="development_needs"]', "Dev");
  set('[data-pr-field="support_needed"]', "Sup");
  await next();
  eq(lastSave().args.page_key, "past-dev", "past-dev: page_key");
  eq(body(lastSave()), { achievements: "Ach", challenges: "Chal", development_needs: "Dev", support_needed: "Sup" }, "past-dev: payload");
  eq(current(), 2, "Next moved to page 3");

  const carry = doc.querySelector('input[data-pr-carry="GOAL-1"]');
  carry.checked = true;
  set('textarea[data-pr-carry="GOAL-1"]', "Carry note");
  await next();
  eq(lastSave().args.page_key, "future-objectives", "future-objectives: page_key");
  eq(body(lastSave()), { carry_forward: { "GOAL-1": { include: true, note: "Carry note" } }, new_goals: [], new_kpis: [] }, "future-objectives: payload");
  eq(current(), 3, "Next moved to page 4");

  set('[data-pr-field="development_goals"]', "Goals");
  set('[data-pr-field="training_needs"]', "Training");
  await next();
  eq(lastSave().args.page_key, "future-dev", "future-dev: page_key");
  eq(body(lastSave()), { development_goals: "Goals", training_needs: "Training" }, "future-dev: payload");
  eq(current(), 4, "Next moved to page 5");

  set('[data-pr-field="overall_comments"]', "For my manager");
  await next();
  eq(lastSave().args.page_key, "employee-pre-review", "employee-pre-review: page_key");
  eq(body(lastSave()), { overall_comments: "For my manager" }, "employee-pre-review: payload");
  eq(current(), 5, "Next moved to the last page");
  eq(pageTitle(), "Summary & Submit", "last page heading");
  yes($("pr-next-btn").style.display === "none", "Next is hidden on the last page");
  eq(saves().length, 5, "five saves in all, one per page left");

  // Back saves nothing today when the Back button is pressed from the last page: it only moves
  // (prShowPage saves the page being left, so the summary page is saved: record it).
  const before = saves().length;
  set('[data-pr-field="overall_comment"]', "Overall note");
  await back();
  eq(current(), 4, "Back moved to page 5");
  eq(saves().length, before + 1, "leaving the summary page by Back saves it");
  eq(lastSave().args.page_key, "summary", "summary: page_key");
  eq(body(lastSave()), { overall_comment: "Overall note" }, "summary: payload");
  await next();    // page 5 -> summary
  set('[data-pr-field="overall_comment"]', "Overall note");

  // ── Submit to manager ──────────────────────────────────────────────────
  CALLS.length = 0;
  window.prSubmitReview(); await settle(60);
  eq(CALLS.filter(c => c.name === "submit_employee_review").map(c => c.args),
     [{ appraisal: "APP-1", overall_comment: "Overall note" }], "submit_employee_review arguments");

  // ── Page list click saves the page being left ──────────────────────────
  await openEmployee();
  set(".pr-obj-reflect-ta", "R");
  click($("pr-ni-3")); await settle(60);
  eq(saves().map(c => c.args.page_key), ["past-objectives"], "clicking a page in the list saves the page being left");
  eq(current(), 3, "the click opened page 4");

  // ── Manager pass ───────────────────────────────────────────────────────
  CALLS.length = 0; PAGES_DONE = [];
  window.prOpenManagerReview("APP-1", "Test Person", "manager"); await settle(150);
  eq(CALLS.filter(c => c.name === "get_manager_review").map(c => c.args), [{ appraisal: "APP-1", view: "manager" }], "manager open: arguments");
  eq(navLabels(), ["Past Objectives & KPIs", "Past Development", "Future Objectives & KPIs", "Future Development Plan",
                   "Feedback for Reporting Manager", "Manager Feedback", "Rate & Submit"], "manager page order");
  eq(text($("pr-title")), "Manager Review — Test Person", "manager title");
  await next(); await next();
  eq(saves().length, 0, "the manager pass saves no employee page when moving on");
  click($("pr-ni-5")); await settle(60);
  eq(pageTitle(), "Manager Feedback", "manager feedback page");
  set("#mgr-feedback-ta", "Well done");
  set("#mgr-notes-ta", "Private");
  window.prSaveManagerDraft(); await settle(60);
  eq(CALLS.filter(c => c.name === "save_manager_review").map(c => c.args),
     [{ appraisal: "APP-1", manager_feedback: "Well done", manager_internal_notes: "Private", overall_rating: 0, potential_rating: 0 }],
     "save_manager_review arguments");
  click($("pr-ni-6")); await settle(60);
  eq(pageTitle(), "Rate & Submit", "rate and submit page");
  yes($("pr-next-btn").style.display === "none", "Next is hidden on the manager's last page");
  CALLS.length = 0;
  window.prSubmitManagerReview(); await settle(60);
  eq(CALLS.filter(c => c.name === "submit_manager_review").map(c => c.args),
     [{ appraisal: "APP-1", manager_feedback: "Well done", manager_internal_notes: "Private", overall_rating: 0, potential_rating: 0, reviewer_comments_visible: 0 }],
     "submit_manager_review arguments");

  // ── Today's defects (these change in step 2; see the header) ───────────
  await settle(2200);   // earlier "Saved" lines clear themselves after 2 s; let them finish first
  await openEmployee();
  set(".pr-obj-reflect-ta", "Once");
  await next();
  eq(rawSaves().length, 2, "DEFECT: one Next press sends the same save twice");
  eq(rawSaves()[0].args, rawSaves()[1].args, "DEFECT: the two saves are identical");
  await openEmployee();
  set(".pr-obj-reflect-ta", "Typed words");
  SAVE_MODE = "network";
  await next();
  eq(rawSaves().length, 2, "DEFECT: a failed save is tried twice, once by Next and once by the page change");
  eq(current(), 1, "DEFECT: after a failed save Next still moves on");
  eq(text($("pr-save-ind")), "Save failed", "DEFECT: the footer says only Save failed");
  SAVE_MODE = "ok";
  await back();
  yes(doc.querySelector(".pr-obj-reflect-ta").value === "", "DEFECT: the typed words are gone when the person comes back");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.log("ERROR " + (e && e.stack || e)); process.exit(1); });
