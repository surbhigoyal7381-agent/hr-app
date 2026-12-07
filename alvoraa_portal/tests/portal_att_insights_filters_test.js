/* The Attendance Insights filter bar, driven in jsdom against the real page and
   the real portal.js from this checkout.

   Why this test exists (ALV-609). The three organisation filters used to build
   their "All ..." label by lower-casing a singular word and adding an "s", so the
   branch filter read "All branchs" on every multi-branch tenant, DTC included.
   Nothing covered the label, so it shipped and stayed. The plural is now spelled
   out in the list. This test fails the moment anyone goes back to adding an "s".

   What it proves:
     - each of the three filters names its own plural, in full and exactly
     - the words come from the REAL aiBar(), not from a copy of the list here
     - a filter with fewer than two values is still not drawn at all

   Run: node alvoraa_portal/tests/portal_att_insights_filters_test.js */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

/* readPortalSource expands the Jinja includes but does not RENDER the page, so
   server variables are still written as {{ ... }}. One of them sits inside a
   <script> in the head, and jsdom reports it as a SyntaxError that looks, in
   the log, exactly like a real fault in portal.js. They are replaced with null
   rather than hidden behind a quiet console, so a genuine syntax error still
   stops this test. */
const rawHtml = readPortalSource();
const html = rawHtml.replace(/\{\{[^{}]*\}\}/g, "null");
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (got === want
  ? ok(m) : bad(m + ": got <" + got + "> want <" + want + ">"));

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://ppj.localhost/hrms-employee",
  beforeParse(w) {
    /* The bar is drawn from AI alone, so the server is never asked anything. */
    w.fetch = () => new Promise(() => {});
    w.frappe = { call: () => new Promise(() => {}), csrf_token: "x",
                 boot: {}, _messages: {}, ui: {} };
    w.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {},
                            addEventListener() {}, removeEventListener() {} });
    w.scrollTo = () => {};
  },
});
const w = dom.window;

w.document.addEventListener("DOMContentLoaded", () => {});

setTimeout(() => {
  /* If the page ever arrives already rendered, the replace above is dead code
     and should go - so say so rather than let it rot silently. */
  if (rawHtml === html) {
    ok("note: the page had no unrendered {{ }} left; the replace above can go");
  }
  const bar = w.document.getElementById("ai-bar");
  if (!bar) { bad("the page has an #ai-bar for the filters to be drawn into"); done(); return; }
  if (typeof w.aiBar !== "function") { bad("portal.js defines aiBar()"); done(); return; }

  /* Three values each, so every filter is drawn. */
  w.AI.view = "organisation";
  w.AI.opts = {
    department: ["Sales", "Customer Service", "Accounts"],
    branch: ["Karol Bagh", "Pitampura", "Ambala"],
    designation: ["Sales Executive", "Store Manager", "Cashier"],
    manager: [],
  };
  w.aiBar();

  const firstOption = id => {
    const sel = w.document.getElementById(id);
    return sel && sel.options.length ? sel.options[0].textContent : "(no dropdown)";
  };

  eq(firstOption("ai-branch"), "All branches",
     "ALV-609: the branch filter says 'All branches', never 'All branchs'");
  eq(firstOption("ai-department"), "All departments",
     "the department filter says 'All departments'");
  eq(firstOption("ai-designation"), "All roles",
     "the role filter says 'All roles'");

  /* The guard that makes the three above mean something: the labels must come
     from aiBar's own list. If a future change pluralises by adding "s" again,
     "branch" is the word that breaks, so name it. */
  eq(/All branchs\b/.test(bar.innerHTML), false,
     "the rendered bar contains no 'All branchs' anywhere");

  /* A filter with fewer than two values is not drawn at all - existing
     behaviour, asserted here because the loop above is the only place that
     decides it. */
  w.AI.opts = { department: ["Sales"], branch: ["Karol Bagh", "Pitampura"],
                designation: [], manager: [] };
  w.aiBar();
  eq(w.document.getElementById("ai-department"), null,
     "a single-value filter is not drawn");
  eq(firstOption("ai-branch"), "All branches",
     "the branch filter is still drawn and still says 'All branches'");

  done();
}, 300);

function done() {
  console.log("\n  " + pass + " passed, " + fail + " failed");
  w.close();
  process.exit(fail ? 1 : 0);
}
