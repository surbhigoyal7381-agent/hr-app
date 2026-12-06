/* Slice 097b-1, QA round: what the engineer's own tests did not reach.

   Written by the test engineer, not the builder. Each block names the gap it fills:
     QA-1  no signal at all (navigator.onLine false): nothing is sent, the words stay,
           the connection coming back sends one save
     QA-2  a 502 page from the proxy (a real answer that is not JSON): stay, keep the words,
           and the next Next sends the same words again
     QA-3  an answer that lands after the person opened a different review is ignored
     QA-4  "Saving..." shows while a save runs, and there is still only one save line
     QA-5  a page-list click or Back pressed while a save runs goes to the page asked for,
           with one save; if that save fails the click sends one more and then moves
     QA-6  every frame word goes through the translator (AC-89), proven with a marking translator
     QA-7  the retry sends exactly the arguments of the failed attempt (AC-81, AC-84)
     QA-8  a server sentence that holds markup is shown as text (SEC-11)

   Run: node alvoraa_portal/tests/portal_review_wizard_097b1_qa_test.js \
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
let SAVE_MODE = "ok";          // "ok" | "network" | "html502" | "markup" | "hold"
let HELD = [];
let PAGES_DONE = [];
const APPS = { "APP-1": [], "APP-2": [] };   // pages_completed each review starts with

const GOAL = { name: "GOAL-1", goal_name: "Grow sales", status: "Active", progress_pct: 40, target_value: 100,
               actual_progress: 40, facts_count: 2, unit: "units", trajectory: "On Track",
               kpis: [{ name: "KPI-1", kpi_name: "Calls made", target_value: 50, weightage: 100, attainment_pct: 60 }] };
function review(app) {
  return {
    review_status: "Employee Review", employee_name: "Test Person", cycle: { name: "CYC-1", cycle_name: "Annual review 2026" },
    page_config: { "past-objectives": true, "past-dev": true, "future-objectives": true, "future-dev": true },
    page_data: {}, pages_completed: (APPS[app] || []).slice(), goals: [GOAL], standalone_kpis: [],
    overall_comment: "", viewer_role: "manager", invited_reviewers: [],
    manager_feedback: "", manager_internal_notes: "", rating_scales: {}, page_settings: {},
  };
}
const reply = v => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message: v }), text: () => Promise.resolve("") });
function route(name, args) {
  if (name === "get_my_review") return reply(review(args.appraisal));
  if (name === "save_review_page") {
    if (SAVE_MODE === "network") return Promise.reject(new TypeError("Failed to fetch"));
    if (SAVE_MODE === "html502") return Promise.resolve({ ok: false, status: 502, json: () => Promise.reject(new SyntaxError("not json")), text: () => Promise.resolve("<html>502</html>") });
    if (SAVE_MODE === "markup") return Promise.resolve({ ok: false, status: 417, text: () => Promise.resolve(""),
      json: () => Promise.resolve({ exc_type: "ValidationError", _server_messages: JSON.stringify([JSON.stringify({ message: "<img src=x onerror=window.__x=1>Too big" })]) }) });
    if (SAVE_MODE === "hold") return new Promise(r => HELD.push(r));
    if (PAGES_DONE.indexOf(args.page_key) < 0) PAGES_DONE.push(args.page_key);
    return reply({ pages_completed: PAGES_DONE.slice() });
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
  },
});
const { window } = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const $ = id => doc.getElementById(id);
const click = el => el.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
const text = el => (el ? el.textContent.replace(/\s+/g, " ").trim() : "");
const saves = () => CALLS.filter(c => c.name === "save_review_page");
const reflect = () => doc.querySelector(".pr-obj-reflect-ta");
const items = () => Array.from(doc.querySelectorAll("#pr-nav .pr-nav-item"));
const current = () => items().findIndex(e => e.classList.contains("active"));
const footer = () => text($("pr-save-ind"));
const typeIn = (el, v) => { if (el) el.value = v; else bad("the box to type in is not on the screen"); };
const WORDS = "Your words are still on this screen. We will try again.";
const setOnLine = v => Object.defineProperty(window.navigator, "onLine", { configurable: true, get: () => v });
const releaseHeld = (how) => { const h = HELD; HELD = []; h.forEach(r => r(how())); };
const okAnswer = () => ({ ok: true, status: 200, json: () => Promise.resolve({ message: { pages_completed: ["past-objectives"] } }), text: () => Promise.resolve("") });

async function open(app) {
  CALLS.length = 0; PAGES_DONE = []; SAVE_MODE = "ok"; HELD = []; setOnLine(true);
  window.prOpenReview(app || "APP-1");
  await settle(120);
}

(async () => {
  await settle(400);

  // ── QA-1: no signal at all ───────────────────────────────────────────────
  await open();
  typeIn(reflect(), "Offline words");
  setOnLine(false);
  click($("pr-next-btn")); await settle(80);
  eq(saves().length, 0, "QA-1: with no signal nothing is sent");
  eq(current(), 0, "QA-1: the person stays on the page");
  yes((reflect() || {}).value === "Offline words", "QA-1: the words are still in the box");
  yes(/Not saved/.test(footer()) && footer().indexOf(WORDS) >= 0, "QA-1: the footer says Not saved and promises a retry", footer());
  setOnLine(true);
  window.dispatchEvent(new window.Event("online")); await settle(80);
  eq(saves().length, 1, "QA-1: the signal coming back sends one save");
  eq(JSON.parse((saves()[0] || { args: { page_data_json: "{}" } }).args.page_data_json).objectives, { "GOAL-1": { reflection: "Offline words" } }, "QA-1: with the same words");
  yes(/Saved just now/.test(footer()), "QA-1: and the footer says Saved just now", footer());
  eq(current(), 0, "QA-1: and the retry does not move the person");

  // ── QA-2: a 502 page from the proxy ──────────────────────────────────────
  await open();
  typeIn(reflect(), "Proxy words");
  SAVE_MODE = "html502";
  click($("pr-next-btn")); await settle(80);
  eq(current(), 0, "QA-2: a 502 keeps the person on the page");
  yes((reflect() || {}).value === "Proxy words", "QA-2: the words are still in the box");
  yes(/Not saved/.test(footer()) && footer().indexOf("Your words are still on this screen.") >= 0, "QA-2: the footer says Not saved and the words are still here", footer());
  SAVE_MODE = "ok"; CALLS.length = 0;
  click($("pr-next-btn")); await settle(80);
  eq(saves().length, 1, "QA-2: the next Next sends one save");
  eq(JSON.parse(saves()[0].args.page_data_json).objectives, { "GOAL-1": { reflection: "Proxy words" } }, "QA-2: with the same words");
  eq(current(), 1, "QA-2: and moves on");

  // ── QA-3: a late answer for a review that is no longer open ─────────────
  await open("APP-1");
  typeIn(reflect(), "Late words");
  SAVE_MODE = "hold";
  click($("pr-next-btn")); await settle(40);
  eq(saves().length, 1, "QA-3: the save is on its way");
  APPS["APP-2"] = [];
  window.prOpenReview("APP-2"); await settle(120);
  releaseHeld(okAnswer); await settle(120);
  eq(footer(), "", "QA-3: the late answer writes nothing in the other review's footer");
  eq(items().filter(e => e.classList.contains("done")).length, 0, "QA-3: and ticks no page in the other review");
  eq(current(), 0, "QA-3: and does not move the other review");

  // ── QA-4: "Saving" while it runs, one save line only ─────────────────────
  await open();
  typeIn(reflect(), "Slow words");
  SAVE_MODE = "hold";
  click($("pr-next-btn")); await settle(40);
  yes(/^Saving/.test(footer()), "QA-4: the footer says Saving while the save runs", footer());
  eq(doc.querySelectorAll("#panel-pms-review [role=status]").length, 1, "QA-4: still exactly one save line");
  releaseHeld(okAnswer); await settle(120);
  yes(/Saved just now/.test(footer()) || footer() === "", "QA-4: after it lands the line shows Saved just now (or has cleared)", footer());
  eq(doc.querySelectorAll("#panel-pms-review [role=status]").length, 1, "QA-4: still one save line after it");

  // ── QA-5: a click or Back while a save runs ──────────────────────────────
  await open();
  typeIn(reflect(), "Runs words");
  SAVE_MODE = "hold";
  click($("pr-next-btn")); await settle(40);
  click(items()[3]); await settle(40);
  SAVE_MODE = "ok";
  releaseHeld(okAnswer); await settle(150);
  eq(saves().length, 1, "QA-5: one save for a Next and a click while it ran");
  eq(current(), 3, "QA-5: the person ends on the page they clicked");
  await open();
  typeIn(reflect(), "Fails words");
  SAVE_MODE = "hold";
  click($("pr-next-btn")); await settle(40);
  click(items()[3]); await settle(40);
  SAVE_MODE = "ok";
  releaseHeld(() => Promise.reject(new TypeError("Failed to fetch"))); await settle(200);
  eq(saves().length, 2, "QA-5: the first save failed, the waiting click sent one more");
  eq(current(), 3, "QA-5: and that one worked, so the click was honoured");
  await open();
  window.prShowPage(2);
  typeIn(doc.querySelector('[data-pr-field="development_goals"]') || doc.querySelector("textarea"), "Back runs");
  SAVE_MODE = "hold"; CALLS.length = 0;
  click($("pr-prev-btn")); await settle(40);
  click($("pr-prev-btn")); await settle(40);
  eq(saves().length, 1, "QA-5: two Back presses while a save runs start one request");
  SAVE_MODE = "ok";
  releaseHeld(okAnswer); await settle(150);
  eq(current(), 1, "QA-5: Back ends one page back, where it was asked to go");

  // ── QA-7: the retry is the failed attempt, argument for argument ─────────
  await open();
  typeIn(reflect(), "Same args");
  SAVE_MODE = "network";
  click($("pr-next-btn")); await settle(80);
  const first = saves()[0];
  SAVE_MODE = "ok"; CALLS.length = 0;
  window.dispatchEvent(new window.Event("online")); await settle(80);
  eq(saves().length === 1 ? saves()[0].args : null, first && first.args, "QA-7: the retry sends exactly the arguments of the failed save");

  // ── QA-8: a server sentence with markup is shown as text ─────────────────
  await open();
  typeIn(reflect(), "Markup test");
  SAVE_MODE = "markup";
  click($("pr-next-btn")); await settle(80);
  eq($("pr-save-ind").querySelectorAll("img").length, 0, "QA-8: no element was made from the server's sentence");
  yes(window.__x === undefined, "QA-8: and nothing ran");
  yes(footer().indexOf("<img src=x") >= 0 && /Too big/.test(footer()), "QA-8: the sentence shows as text", footer());

  // ── QA-6: every frame word goes through the translator ───────────────────
  window.__ = s => "T<" + s + ">";
  await open();
  const chk = (got, m) => yes(/T<[^>]*>/.test(got), "QA-6: " + m + " is translated", got);
  chk(text($("pr-stage-line")), "the phone stage line");
  yes(/T<Stage /.test(text($("pr-stage-line"))), "QA-6: the stage line's template goes through it", text($("pr-stage-line")));
  chk(text($("pr-next-btn")), "Next");
  yes(/T<Next: /.test(text($("pr-next-btn"))), "QA-6: Next's template goes through it", text($("pr-next-btn")));
  yes(/T<Back>/.test(text($("pr-prev-btn"))), "QA-6: Back", text($("pr-prev-btn")));
  yes(/T<Reviews>/.test(text(doc.querySelector("#panel-pms-review .pr-topbar .pr-back-btn"))), "QA-6: the top-left button", text(doc.querySelector("#panel-pms-review .pr-topbar .pr-back-btn")));
  yes(/T<All pages>/.test(text($("pr-pagebtn"))) && /T<Page /.test(text($("pr-pagebtn"))), "QA-6: the page line and All pages", text($("pr-pagebtn")));
  yes(/T<Not started>/.test(text($("pr-ss-0"))) && /T<Employee Final Review>/.test(text($("pr-ss-3"))), "QA-6: the stage words", text($("pr-ss-0")) + " / " + text($("pr-ss-3")));
  yes(/T<\(current stage\)>/.test(text($("pr-ss-1"))), "QA-6: the screen-reader words", text($("pr-ss-1")));
  typeIn(reflect(), "Tr words");
  SAVE_MODE = "network";
  click($("pr-next-btn")); await settle(80);
  yes(/T<Not saved>/.test(footer()) && /T<Your words are still on this screen\. We will try again\.>/.test(footer()), "QA-6: the failed-save line", footer());
  SAVE_MODE = "ok";
  click($("pr-next-btn")); await settle(80);
  yes(/T<Saved just now>/.test(footer()) || footer() === "", "QA-6: the saved line", footer());
  delete window.__;

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.log("ERROR " + (e && e.stack || e)); process.exit(1); });
