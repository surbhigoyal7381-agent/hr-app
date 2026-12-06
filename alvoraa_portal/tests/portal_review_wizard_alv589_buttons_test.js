/* ALV-589 PM gaps: after a send-back the employee does not see Add, Remove or Delete
   (the server still refuses them, performance_api._refuse_items_changing_after_send_back),
   and the manager is told what the employee sees until they submit.

   Pin tests:
     LOCK-1  items_locked true: no Add/remove, no Remove button, in the hierarchical and the list view
     LOCK-2  items_locked false: the same buttons show
     LOCK-3  items_locked true: Edit and the rating boxes still work
     HINT-1  the manager sees the one line, in Manager Review, translated
     HINT-2  the employee never sees it

   Run: node alvoraa_portal/tests/portal_review_wizard_alv589_buttons_test.js \
          alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const yes = (cond, m, detail) => (cond ? ok(m) : bad(m + (detail ? ": " + detail : "")));
const method = s => String(s).split(".").pop().split("?")[0];

let LOCKED = true;
function review(status, viewer) {
  return {
    review_status: status, employee_name: "Test Person", cycle: { name: "CYC-1", cycle_name: "Annual review 2026" },
    page_config: { "past-objectives": true }, items_locked: LOCKED,
    page_data: {}, pages_completed: [], goals: [GOAL], standalone_kpis: [],
    overall_comment: "", viewer_role: viewer, invited_reviewers: [],
    manager_feedback: "", manager_internal_notes: "", rating_scales: {}, page_settings: {},
  };
}
const GOAL = { name: "GOAL-1", goal_name: "Grow sales", status: "Active", progress_pct: 40, target_value: 100,
               actual_progress: 40, facts_count: 2, unit: "units", trajectory: "On Track",
               kpis: [{ name: "KPI-1", kpi_name: "Calls made", target_value: 50, weightage: 100, attainment_pct: 60 }] };
const reply = v => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message: v }), text: () => Promise.resolve("") });
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url) => {
      const name = method(url);
      if (name === "get_my_review") return reply(review("Employee Review", null));
      if (name === "get_manager_review") return reply(review("Manager Review", "manager"));
      return reply({});
    };
    w.confirm = () => true; w.alert = () => {};
    w.frappe = { call: () => Promise.resolve({}), csrf_token: "x", boot: {}, ui: {}, _messages: {},
                 utils: { escape_html: s => s }, msgprint: () => {} };
  },
});
const { window } = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const text = el => (el ? el.textContent.replace(/\s+/g, " ").trim() : "");
const content = () => doc.getElementById("pr-content");
const has = re => re.test(text(content()));
const removeBtns = () => content().querySelectorAll("button.tv-danger, .tv-acts .tv-danger").length;

(async () => {
  await settle(400);
  const openMine = async (view) => {
    window.prOpenReview("APP-1"); await settle(150);
    if (view) { window.prSetView(view); await settle(30); }
  };

  for (const view of ["hierarchical", "list"]) {
    LOCKED = true; await openMine(view);
    yes(content().querySelector(".pr-obj-reflect-ta") || content().querySelector("textarea") || has(/Calls made/), "LOCK-1 (" + view + "): the page drew", text(content()).slice(0, 120));
    yes(!has(/Add\/remove Objectives/) && !has(/Add\/remove KPIs/), "LOCK-1 (" + view + "): no Add/remove buttons when locked");
    yes(!/riOpenRemove/.test(content().innerHTML), "LOCK-1 (" + view + "): no Remove button when locked");
    yes(/riOpenEditItem/.test(content().innerHTML), "LOCK-3 (" + view + "): Edit is still there when locked");
    yes(content().querySelectorAll("input.pr-kpi-rating:not([readonly])").length > 0, "LOCK-3 (" + view + "): the rating box is still open when locked");

    LOCKED = false; await openMine(view);
    yes(has(/Add\/remove Objectives/) && has(/Add\/remove KPIs/), "LOCK-2 (" + view + "): Add/remove buttons show when not locked");
    yes(/riOpenRemove/.test(content().innerHTML), "LOCK-2 (" + view + "): Remove shows when not locked");
  }

  // HINT: the manager's page
  const HINT = "Your employee sees your last submitted version until you submit.";
  LOCKED = false;
  window.prOpenManagerReview("APP-1", "Test Person", "manager"); await settle(150);
  window.prShowPage(0); await settle(30);
  yes(has(new RegExp(HINT.replace(/\./g, "\\."))), "HINT-1: the manager sees the line", text(content()).slice(0, 200));
  window.__ = s => "T<" + s + ">";
  window.prShowPage(0); await settle(30);
  yes(has(/T<Your employee sees your last submitted version until you submit\.>/), "HINT-1: and it goes through the translator");
  delete window.__;
  await openMine("hierarchical");
  yes(!has(/Your employee sees your last submitted version/), "HINT-2: the employee never sees it");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.log("ERROR " + (e && e.stack || e)); process.exit(1); });
