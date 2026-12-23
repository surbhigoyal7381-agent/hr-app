/* Slice 199: the company lines on the HR Setup tab and in the cycle wizard, driven in jsdom against the real page
   and the real portal.js. The server is a stub, so this proves what the SCREEN draws and sends. The server's
   own rules (who may see or save what) are proven in test_company_checks_199.py.

   Pin tests, so a bad merge that drops one fails here by name:
     - HR Setup tab: "Showing people of ..." for one, two and three companies, as typed (no markup), no line for a CXO
     - HR with no company: the setup line replaces the body, + New Cycle and Export CSV are hidden, the cycle is not loaded
     - wizard step "Select Employees": the same line above the filters
     - Launch Cycle: the left-out callout (singular and plural, no names), nothing when none were left out
     - a refused save: the server's words in the wizard error box, Launch Cycle enabled again

   Run: node alvoraa_portal/tests/portal_company_checks_199_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const PAGE = process.argv[2];
const html = readPortalSource(PAGE);

let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want)
  ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));
const yes = (cond, m) => (cond ? ok(m) : bad(m));
const settle = ms => new Promise(r => setTimeout(r, ms));
const method = s => String(s).split(".").pop();

function boot(routes) {
  const world = {CALLS: [], ROUTES: Object.assign({
    get_checkin_status: {ok: {no_employee: 1}}, get_portal_context: {ok: {}},
    get_employee_dashboard: {ok: {no_employee: true}}, get_available_features: {ok: {}},
    notices_feed: {ok: {unread: 0, any: false, can_send: 0, items: []}}}, routes || {})};
  const dom = new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true, url: "http://grace.localhost/hrms-employee",
    beforeParse(w) {
      w.fetch = (url, opts) => {
        const name = method(url);
        const args = opts && opts.body ? JSON.parse(opts.body) : undefined;
        world.CALLS.push({name, args});
        const h = world.ROUTES[name] === undefined ? {ok: {}} : world.ROUTES[name];
        if (h.fail) {
          return Promise.resolve({ok: false, status: 403, json: () => Promise.resolve(
            {exc_type: "PermissionError", _server_messages: JSON.stringify([JSON.stringify({message: h.fail})])})});
        }
        const v = typeof h.ok === "function" ? h.ok(args || {}) : h.ok;
        return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve({message: v})});
      };
      w.frappe = {call: () => ({status: 200}), csrf_token: "x", boot: {}, ui: {}, _messages: {},
                  utils: {escape_html: s => s}, msgprint: () => {}};
    },
  });
  world.window = dom.window;
  world.$ = id => dom.window.document.getElementById(id);
  world.callsTo = n => world.CALLS.filter(c => c.name === n);
  world.click = el => el.dispatchEvent(new dom.window.MouseEvent("click", {bubbles: true}));
  world.text = id => (world.$(id) ? world.$(id).textContent.replace(/\s+/g, " ").trim() : "");
  dom.window.alert = () => {};
  return world;
}

const setup = extra => ({ok: Object.assign({employees: [], cycles: [], cascades: [], companies: [], no_company: false,
  max_rating: 5}, extra)});
const cyc = {ok: {cycles: [{name: "C9", cycle_name: "Q3", status: "In Progress"}], active_cycle: {name: "C9"}}};

async function hrTab(extra) {
  const w = boot({hr_get_setup: setup(extra), get_performance_context: cyc, hr_list_appraisals: {ok: []},
    hr_ready_list: {ok: {cycle: "C9", counts: {people: 0, ready: 0, need: 0, done: 0}, fix_first: [], decision: [], late: []}}});
  await settle(300);
  w.window.pfBoot();
  await settle(100);
  w.window.pfLoadHr(true);
  await settle(300);
  return w;
}

(async () => {
  /* ── the line on the HR Setup tab ─────────────────────────────────── */
  let w = await hrTab({companies: ["Acme Retail"]});
  eq(w.text("pf-hr-scope"), "Showing people of Acme Retail.", "AC-34: one company, the exact words");
  yes(w.$("pf-hr-new").style.display !== "none" && w.$("pf-hr-export").style.display !== "none", "and both buttons stay");
  yes(w.$("pf-hr-cycle").style.display !== "none", "and the cycle drop-down stays");
  eq(w.$("pf-hr-scope").getAttribute("role"), "status", "the line is read out when it changes (role=status)");

  w = await hrTab({companies: ["Acme Retail", "Acme Foods"]});
  eq(w.text("pf-hr-scope"), "Showing people of Acme Retail and Acme Foods.", "AC-35: two companies read 'A and B'");
  w = await hrTab({companies: ["Acme Retail", "Acme Foods", "Acme Cafe"]});
  eq(w.text("pf-hr-scope"), "Showing people of Acme Retail, Acme Foods and Acme Cafe.", "AC-35: three read 'A, B and C'");

  w = await hrTab({companies: ["Smith & Sons <Retail>"]});
  eq(w.text("pf-hr-scope"), "Showing people of Smith & Sons <Retail>.", "AC-40: a company name shows as typed");
  eq(w.$("pf-hr-scope").children.length, 0, "and is never read as markup");

  w = await hrTab({companies: []});
  eq(w.text("pf-hr-scope"), "", "AC-41: a CXO (no companies sent) sees no line");

  /* ── HR with no company ───────────────────────────────────────────── */
  w = await hrTab({no_company: true});
  eq(w.text("pf-hr-body"), "You are not set up to look after any company, so no people or reviews are listed. Ask an HR manager to add your company.",
    "AC-32: the setup line replaces the body");
  yes(w.$("pf-hr-body").querySelector(".callout-warn"), "in a warning callout");
  eq([w.$("pf-hr-new").style.display, w.$("pf-hr-export").style.display], ["none", "none"], "and + New Cycle and Export CSV are hidden");
  eq(w.$("pf-hr-cycle").style.display, "none", "review m1: the cycle drop-down is hidden too, as in the prototype");
  eq(w.$("pf-hr-body").querySelector(".callout-warn").getAttribute("role"), "status", "and the callout has role=status");
  eq(w.callsTo("hr_list_appraisals").length + w.callsTo("hr_ready_list").length, 0, "and no cycle is loaded");
  w.window.pfLoadHr();
  await settle(100);
  yes(/not set up to look after any company/.test(w.text("pf-hr-body")), "AC-32: reopening the tab from memory keeps the line");

  /* ── the wizard ───────────────────────────────────────────────────── */
  async function wizard(saveRoute, opts) {
    const g = boot(Object.assign({
      hr_get_setup: setup({companies: ["Acme Retail"]}), get_performance_context: cyc, hr_list_appraisals: {ok: []},
      hr_ready_list: {ok: {cycle: "C9", counts: {people: 0, ready: 0, need: 0, done: 0}, fix_first: [], decision: [], late: []}},
      get_rating_scales: {ok: []},
      get_wizard_filter_options: {ok: Object.assign({departments: [], designations: [], managers: [], grades: [],
        companies: ["Acme Retail", "Acme Foods"], no_company: false}, opts || {})},
      get_filterable_employees: {ok: [{name: "E1", employee_name: "Asha Verma", designation: "Clerk", department: "", reports_to: "", reports_to_name: ""},
                                      {name: "E2", employee_name: "Imran Khan", designation: "Clerk", department: "", reports_to: "", reports_to_name: ""}]},
      save_cycle_wizard: saveRoute}));
    await settle(300);
    g.window.pfBoot();
    await settle(100);
    g.window.apsOpenSetup();
    await settle(50);
    g.$("aps-cy-name").value = "Q3 Review";
    g.$("aps-cy-start").value = "2026-10-01";
    g.$("aps-cy-end").value = "2026-12-31";
    g.window.apsTogglePageMenu();
    g.click(document_first(g, ".aps-page-menu-item"));
    await settle(50);
    g.window.apsShowItem("select-emps");
    await settle(200);
    return g;
  }
  const document_first = (g, sel) => g.window.document.querySelector(sel);

  let g = await wizard({ok: {name: "Q3 Review", message: "Appraisal cycle created. 2 appraisals generated.", created: 2, skipped: 0}});
  eq(g.text("aps-scope-line"), "Showing people of Acme Retail and Acme Foods.", "AC-36: the same line sits above the filters in the wizard");
  eq(g.$("aps-scope-line").getAttribute("role"), "status", "and has role=status");
  g.window.apsToggleAll(true);
  const btn = () => g.$("aps-launch-btn");
  g.window.apsLaunch(true);
  await settle(300);
  eq(g.callsTo("save_cycle_wizard").map(c => JSON.parse(c.args.selected_employees)), [["E1", "E2"]], "Launch sends the people picked");
  eq(g.text("pf-hr-msg"), "", "AC-22: nobody left out, no callout");

  g = await wizard({ok: {name: "Q3 Review", message: "Appraisal cycle created. 1 appraisals generated.", created: 1, skipped: 0, left_out: 2}});
  g.window.apsToggleAll(true);
  g.window.apsLaunch(true);
  await settle(300);
  eq(g.text("pf-hr-msg"), "2 people are not in your companies and were left out.", "AC-38: the plural callout, a number and no names");
  yes(g.$("pf-hr-msg").querySelector(".callout-warn"), "in a callout that stays (not a toast)");
  eq(g.$("pf-hr-msg").querySelector(".callout-warn").getAttribute("role"), "status", "and it has role=status");

  g = await wizard({ok: {name: "Q3 Review", message: "Appraisal cycle created. 2 appraisals generated.", created: 2, skipped: 0, left_out: 1}});
  g.window.apsToggleAll(true);
  g.window.apsLaunch(true);
  await settle(300);
  eq(g.text("pf-hr-msg"), "1 person is not in your companies and was left out.", "AC-38: the singular callout");

  g = await wizard({fail: "This review cycle belongs to a company you do not look after."});
  g.window.apsToggleAll(true);
  g.window.apsLaunch(true);
  await settle(300);
  eq(g.text("aps-header-error"), "This review cycle belongs to a company you do not look after.", "AC-39: a refused save shows the server's words in the wizard error box");
  yes(btn() && !btn().disabled && btn().textContent === "Launch Cycle", "and Launch Cycle works again, with its own label");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
