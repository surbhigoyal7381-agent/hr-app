/* Slice 178: the screens of KRA-anchored scoring, driven in jsdom against the real page and the real portal.js.
   The server is a stub; the markup, the script and what is drawn and sent are real.

   Pin tests (a bad merge that drops the feature fails by name):
     - Goals by area: the one rule for a figure, the waiting chip with the manager's name, no 0% for a waiting
       reading, the quiet empty-area line, "counts nowhere", the measures fold, two-decimal format
     - the area guide: nothing pre-picked, loading, failure and refused words, last pick wins
     - the add-a-measure dialog: focus goes in, Escape closes and focus goes back
     - the approval card: "before to after", Why? shows the server's sum, Reject and Approve send what they should
     - HR's ready list: tiles, Fix first links, the inline cost line, what Generate sends
     - the check-in history header: own estimate beside the measures' figure

   Run: node alvoraa_portal/tests/portal_kra_178_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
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
        world.CALLS.push({name, args, method: (opts && opts.method) || "GET", url: String(url)});
        const h = world.ROUTES[name] === undefined ? {ok: {}} : world.ROUTES[name];
        const later = h.after ? settle(h.after) : Promise.resolve();
        if (h.fail) {
          return later.then(() => ({ok: false, status: h.status || 417, json: () => Promise.resolve(
            {exc_type: h.exc || "ValidationError", _server_messages: JSON.stringify([JSON.stringify({message: h.fail})])})}));
        }
        const v = typeof h.ok === "function" ? h.ok(args || {}) : h.ok;
        return later.then(() => ({ok: true, status: 200, json: () => Promise.resolve({message: v})}));
      };
      w.frappe = {call: () => ({status: 200}), csrf_token: "x", boot: {}, ui: {}, _messages: {},
                  utils: {escape_html: s => s}, msgprint: () => {}};
    },
  });
  world.window = dom.window;
  world.doc = dom.window.document;
  dom.window.alert = () => {};
  world.$ = id => world.doc.getElementById(id);
  world.callsTo = n => world.CALLS.filter(c => c.name === n);
  world.click = el => el.dispatchEvent(new dom.window.MouseEvent("click", {bubbles: true}));
  world.text = id => (world.$(id) ? world.$(id).textContent.replace(/\s+/g, " ").trim() : "");
  return world;
}

const meas = (name, title, extra) => Object.assign({name, title, unit: "accounts", target: 10, actual: 0, pct: 0,
  has_reading: false, waiting: false, waiting_value: 0, rejected: false, approved_by: "", approved_on: ""}, extra || {});
const obj = (name, title, kra, extra) => Object.assign({name, goal_name: title, kra, state: "ok", pct: 0, counts: true,
  why: null, measures_total: 2, measures_updated: 0, measures: []}, extra || {});
const page = (extra) => Object.assign({by_kra: 1, employee: "E1", cycle: "C1", manager_name: "Rohit Mehra",
  areas: [{kra: "Sales", title: "Sales", weightage: 40, state: "ok", pct: 88.75, objectives: ["G1"]},
          {kra: "Care", title: "Customer care", weightage: 60, state: "ok", pct: 0, objectives: []}],
  objectives: [obj("G1", "Win 10 new accounts", "Sales", {pct: 88.75, measures_updated: 1, measures: [
      meas("K1", "New accounts signed", {has_reading: true, actual: 8, pct: 80, approved_by: "Rohit Mehra", approved_on: "2026-12-12"}),
      meas("K2", "Demos done", {target: 40})]}),
    obj("G2", "Run the Diwali window display", "Retail", {counts: false, why: "not_on_role", pct: undefined, measures_total: 0})]}, extra || {});

(async () => {
  /* ── Goals by area ─────────────────────────────────────────────────── */
  const w = boot({get_goals_by_area: {ok: page()}, get_manageable_employees: {ok: [{name: "E1", employee_name: "Asha Verma", is_self: 1}]},
    get_active_cascades: {ok: []}});
  await settle(300);
  w.window.gkLoad();
  await settle(200);
  const gk = () => w.text("gk-page");
  yes(w.$("gk-page").style.display !== "none", "a cycle scored by KRA shows the Goals page by area");
  yes(/Your goal score is in your review\./.test(gk()) && /Open my review/.test(gk()) && /\+ New objective/.test(gk()), "the top card, with Open my review and + New objective");
  yes(/Sales\s*counts for 40% of your role/.test(gk()) && /Customer care\s*counts for 60% of your role/.test(gk()), "each area says what it counts for");
  yes(/88\.75%/.test(gk()) && !/89%/.test(gk()), "a figure keeps two decimals, never rounded to a whole number");
  yes(/Customer care is 60% of your role\. No objectives yet\./.test(gk()), "an empty area has the quiet line");
  yes([...w.$("gk-page").querySelectorAll("button")].some(b => b.textContent === "Add an objective"), "with an Add an objective button");
  yes(/Counts nowhere in your review\./.test(gk()) && /not on your role/.test(gk()), "a goal under an area not on the role says it counts nowhere, and why");
  yes(/1 of 2 measures updated/.test(gk()) && /From your measures/.test(gk()), "the label From your measures shows only with a number");
  yes(!/Log a reading/.test(gk()), "the measures are shut until opened");
  w.click(w.$("gk-page").querySelector(".gk-tg"));
  yes(/Log a reading/.test(gk()) && /8 of 10 accounts/.test(gk()) && /Approved by Rohit Mehra, /.test(gk()), "opened: the evidence and the approver");
  yes(/Progress comes from your measures\. To change it, log a reading\./.test(gk()), "and the one sentence that replaces the typed box");
  yes(/No reading yet\. Target 40 accounts\./.test(gk()), "a measure with no reading says so");

  // a waiting reading hides the figure at every level, with the manager's name
  const wait = page();
  wait.areas[0] = {kra: "Sales", title: "Sales", weightage: 40, state: "waiting", objectives: ["G1"]};
  wait.objectives[0] = obj("G1", "Win 10 new accounts", "Sales", {state: "waiting", pct: undefined, measures_updated: 0, measures: [
    meas("K1", "New accounts signed", {waiting: true, waiting_value: 8}), meas("K2", "Demos done", {target: 40})]});
  w.ROUTES.get_goals_by_area = {ok: wait};
  w.window.gkLoad();
  await settle(200);
  const card = () => w.$("gk-o-G1").textContent.replace(/\s+/g, " ");
  yes(/Waiting for Rohit/.test(card()), "a waiting reading shows Waiting for Rohit, by name");
  yes(!/\d%/.test(card().replace(/0 of 2 measures updated/, "")), "and no percentage anywhere on that card");
  yes(/Waiting for Rohit/.test(w.$("gk-page").querySelector(".gk-gh").textContent) && !/\d+%\s*$/.test(w.$("gk-page").querySelector(".gk-gh").textContent.replace(/counts for 40% of your role/, "")),
      "the area header waits too: no figure at any level");
  yes(/8 accounts sent to Rohit\. Not counted until approved\./.test(gk()), "the measure says what was sent and that it is not counted");

  // old cycle: the tree, untouched
  w.ROUTES.get_goals_by_area = {ok: {by_kra: 0}};
  w.window.gkLoad();
  await settle(200);
  eq(w.$("gk-page").style.display, "none", "a cycle scored by item weights has no area page");
  yes(w.$("tv-body").style.display !== "none", "the tree stays as it was");

  // add an objective under an empty area carries the area to the guide
  w.ROUTES.get_goals_by_area = {ok: page()};
  w.window.gkLoad();
  await settle(200);
  w.ROUTES.get_kra_guide = {ok: {designation: "Sales Executive", by_kra: 1, kras: [{kra: "Sales", title: "Sales", weightage: 40, objectives: 2},
                                                                        {kra: "Care", title: "Customer care", weightage: 60, objectives: 0}]}};
  w.click([...w.$("gk-page").querySelectorAll("button")].filter(b => b.textContent === "Add an objective")[0]);
  await settle(300);
  const picked = w.doc.querySelector('input[name="gp-kra-pick"]:checked');
  eq(picked && picked.value, "Care", "Add an objective opens the form with that area chosen");
  eq(w.$("gp-c-kra").value, "Care", "and the value the save sends is that area");

  /* ── the area guide ────────────────────────────────────────────────── */
  w.window.gpLoadKraGuide();
  await settle(300);
  const radios = [...w.doc.querySelectorAll('input[name="gp-kra-pick"]')];
  eq(radios.map(r => r.value), ["Sales", "Care", ""], "the guide lists the areas, then No area");
  eq(radios.filter(r => r.checked).length, 0, "nothing is pre-picked");
  yes(/2 objectives so far/.test(w.text("gp-kra-guide")) && /No objectives yet/.test(w.text("gp-kra-guide")) && /Counts nowhere in the review/.test(w.text("gp-kra-guide")), "each row says how many objectives it has");
  w.ROUTES.get_kra_guide = {fail: "Key Result Areas are not shown to you for this person.", exc: "PermissionError", status: 403};
  w.window.gpLoadKraGuide();
  await settle(300);
  yes(/not shown to you for this person/.test(w.text("gp-kra-guide")) && /counts nowhere/.test(w.text("gp-kra-guide")), "a refusal says the goal can still be saved and counts nowhere until an area is chosen");
  eq(w.$("gp-c-kra").style.display, "none", "and a refusal in a By KRA cycle keeps the old select hidden");
  eq([...w.$("gp-c-kra").options].filter(o => o.value).length, 0, "with no area left in it to pick");
  w.ROUTES.get_kra_guide = {fail: "boom", status: 500, exc: "ValidationError"};
  w.ROUTES.get_kra_guide = {fail: "x", status: 500};
  w.window.gpLoadKraGuide();
  await settle(300);
  eq(w.text("gp-kra-guide"), "", "a failed call adds no words: it cannot say which kind of cycle this is");
  yes(w.$("gp-c-kra").style.display !== "none" && w.$("gp-c-kra").getAttribute("aria-hidden") === null, "and today's area select stays");
  // last pick wins
  w.ROUTES.get_kra_guide = {ok: a => ({designation: "slow", by_kra: 1, kras: [{kra: "Slow", title: "Slow area", weightage: 100, objectives: 0}]}), after: 300};
  w.window.gpLoadKraGuide();
  w.ROUTES.get_kra_guide = {ok: {designation: "fast", by_kra: 1, kras: [{kra: "Fast", title: "Fast area", weightage: 100, objectives: 0}]}};
  w.window.gpLoadKraGuide();
  await settle(700);
  yes(/Fast area/.test(w.text("gp-kra-guide")) && !/Slow area/.test(w.text("gp-kra-guide")), "when two loads overlap, the last one asked is the one drawn");

  /* ── review N2: reopening Create New Goal asks about "(me)", not the last person picked ── */
  w.ROUTES.get_manageable_employees = {ok: [{name: "E1", employee_name: "Asha Verma", is_self: true}, {name: "E2", employee_name: "Rohit Mehra", is_self: false}]};
  w.ROUTES.get_kra_guide = {ok: {designation: "Sales Executive", by_kra: 1, kras: [{kra: "Sales", title: "Sales", weightage: 100, objectives: 0}]}};
  w.window.gpOpenCreateGoal();
  await settle(400);
  w.$("gp-c-employee").value = "E2";
  w.window.gpLoadKraGuide();
  await settle(200);
  w.window.gpCloseCreateGoal();
  w.CALLS.length = 0;
  w.window.gpOpenCreateGoal();
  await settle(400);
  eq(w.$("gp-c-employee").value, "E1", "reopened: the form is back on the caller");
  eq(w.callsTo("get_kra_guide").map(c => c.args.employee), ["E1"], "and the guide is asked about the caller once, never about the last person picked");

  /* ── review B1 and B2: the Create New Goal form itself ─────────────── */
  const fillForm = () => {
    [["gp-c-name", "A goal"], ["gp-c-target", "10"], ["gp-c-start", "2026-12-01"], ["gp-c-end", "2026-12-31"]].forEach(([id, v]) => { w.$(id).value = v; });
    w.$("gp-sel-standalone").value = "1";
  };
  const errText = () => (w.$("gp-create-error").style.display !== "none" ? w.text("gp-create-error") : "");
  w.ROUTES.get_my_kras = {ok: {kras: [{kra: "Sales", title: "Sales", weightage: 40}, {kra: "Care", title: "Customer care", weightage: 60}],
    available: true, mandatory: false, total_weightage: 100}};
  w.ROUTES.create_goal = {ok: {name: "G-NEW"}};
  w.ROUTES.get_kra_guide = {ok: {designation: "Sales Executive", by_kra: 1, kras: [{kra: "Sales", title: "Sales", weightage: 40, objectives: 2},
                                                                                 {kra: "Care", title: "Customer care", weightage: 60, objectives: 0}]}};
  w.window.gpOpenCreateGoal();
  await settle(400);
  fillForm();
  w.window.gpSubmitCreateGoal();
  await settle(100);
  eq(errText(), "Pick the area it belongs to, or choose No area.", "saving with no area ticked says what to do, in the drawn words");
  eq(w.callsTo("create_goal").length, 0, "and no goal is created");
  w.click(w.doc.querySelector('input[name="gp-kra-pick"][value=""]'));
  w.window.gpSubmitCreateGoal();
  await settle(100);
  eq(w.callsTo("create_goal").length, 1, "choosing No area is a choice: the goal is created");
  eq(w.callsTo("create_goal")[0].args.kra, undefined, "with no area");

  // AC-51, while the call runs and when it fails: an old cycle never looks different from today
  w.ROUTES.get_kra_guide = {ok: {designation: "Sales Executive", by_kra: 0, kras: []}, after: 400};
  w.window.gpOpenCreateGoal();
  await settle(150);
  eq(w.text("gp-kra-guide"), "", "while the guide call runs there is no loading line");
  eq([...w.$("gp-c-kra").options].map(o => o.textContent), ["- None -", "Sales  (40%)", "Customer care  (60%)"], "today's select, with today's options, is showing");
  yes(w.$("gp-c-kra").style.display !== "none", "and it is not hidden");
  await settle(500);
  w.ROUTES.get_kra_guide = {fail: "x", status: 500};
  w.window.gpOpenCreateGoal();
  await settle(400);
  eq(w.text("gp-kra-guide"), "", "a failed call shows no message and no Try again");
  eq([...w.$("gp-c-kra").options].map(o => o.textContent), ["- None -", "Sales  (40%)", "Customer care  (60%)"], "today's select stays, with today's options");
  yes(w.$("gp-c-kra").style.display !== "none", "and it is not hidden");

  // an item-weights cycle: today's form, and nothing from the new guide
  w.CALLS.length = 0;
  w.ROUTES.get_kra_guide = {ok: {designation: "Sales Executive", by_kra: 0, kras: []}};
  w.window.gpOpenCreateGoal();
  await settle(400);
  eq(w.doc.querySelectorAll('input[name="gp-kra-pick"]').length, 0, "an item-weights cycle shows no area radios");
  eq(w.text("gp-kra-guide"), "", "and no guide text, so no 'Counts nowhere in the review'");
  yes(w.$("gp-c-kra").style.display !== "none" && w.$("gp-c-kra").getAttribute("aria-hidden") === null, "the old area select is showing");
  eq([...w.$("gp-c-kra").options].map(o => o.textContent), ["- None -", "Sales  (40%)", "Customer care  (60%)"], "with today's 'Title (40%)' options");
  w.$("gp-c-kra").value = "Care";
  fillForm();
  w.window.gpSubmitCreateGoal();
  await settle(100);
  eq(errText(), "", "saving never asks for the new area choice");
  eq(w.callsTo("create_goal").map(c => c.args.kra), ["Care"], "and sends what the old select holds");
  // a person in a By KRA cycle after a person in an old cycle: the select hides again
  w.ROUTES.get_kra_guide = {ok: {designation: "Sales Executive", by_kra: 1, kras: [{kra: "Sales", title: "Sales", weightage: 40, objectives: 0}]}};
  w.window.gpLoadKraGuide();
  await settle(300);
  eq(w.$("gp-c-kra").style.display, "none", "a By KRA cycle hides the old select again");

  /* ── the add-a-measure dialog: focus in, Escape out, focus back ────── */
  w.ROUTES.get_goals_by_area = {ok: page()};
  w.window.gkLoad();
  await settle(200);
  const opener = [...w.$("gk-page").querySelectorAll("button")].filter(b => b.textContent === "+ Add a measure")[0];
  opener.focus();
  w.click(opener);
  eq(w.doc.activeElement && w.doc.activeElement.id, "gp-measure-name", "opening the dialog puts focus on its first question");
  eq(w.$("gp-measure-dialog") === null && !!w.$("gp-measure-modal").classList.contains("open"), true, "the dialog is open");
  w.$("gp-measure-save").click();
  yes(/Say what you count\./.test(w.text("gp-measure-error")), "an empty name says what to do");
  w.$("gp-measure-name").value = "Calls made";
  w.$("gp-measure-save").click();
  yes(/Give a target above 0\./.test(w.text("gp-measure-error")), "an empty target says what to do");
  eq(w.callsTo("save_kpi").length, 0, "and nothing is sent");
  w.$("gp-measure-target").value = "30";
  w.ROUTES.save_kpi = {ok: {name: "K9"}};
  w.$("gp-measure-save").click();
  await settle(200);
  const sent = w.callsTo("save_kpi")[0] && w.callsTo("save_kpi")[0].args;
  eq(sent && [sent.kpi_name, sent.target_value, sent.individual_goal, sent.appraisal_cycle, sent.employee, "weightage" in sent],
     ["Calls made", 30, "G1", "C1", "E1", false], "Add measure sends the name, target, objective, cycle and person, and no weight");
  const opener2 = [...w.$("gk-page").querySelectorAll("button")].filter(b => b.textContent === "+ Add a measure")[0];
  opener2.focus();
  w.click(opener2);
  w.$("gp-measure-modal").querySelector(".gp-modal").dispatchEvent(new w.window.KeyboardEvent("keydown", {key: "Escape", bubbles: true}));
  yes(!w.$("gp-measure-modal").classList.contains("open"), "Escape closes the dialog");
  const back = w.doc.activeElement;
  yes(back && back.textContent === "+ Add a measure" && !!back.closest("#gk-o-G1"), "and focus goes back to the Add a measure button of that objective");

  /* ── the check-in history header ───────────────────────────────────── */
  w.ROUTES.get_history = {ok: {viewer: "self", managers: [], more: 0, rows: [{client_key: "a", date: "2026-12-08", goal_name: "Win 10 new accounts",
    completion_pct: 80, trajectory: "On Track", note: "8 signed.", seen: 0, reply_text: "", reply_owed: 0}]}};
  w.ROUTES.get_waiting = {ok: {notes: 0, people: [], list: []}};
  w.window.ciOpenHistory("E1", "G1");
  await settle(300);
  const sheet = w.doc.body.textContent.replace(/\s+/g, " ");
  yes(/Your own estimate · latest, /.test(sheet) && /80%/.test(sheet), "the history opens with the person's own estimate");
  yes(/From your measures · today/.test(sheet) && /88\.75%/.test(sheet), "beside the figure from the measures");
  yes(/They can differ, for example when a measure has no approved reading yet\. Neither one is wrong\./.test(sheet), "and the line that says neither is wrong");

  /* ── the approval card ─────────────────────────────────────────────── */
  const rowK = {name: "L1", kind: "kpi", employee_name: "Asha Verma", subject: "New accounts signed", value: 8, document: "K1",
    before_pct: 0, after_pct: 40, objective: "Win 10 new accounts", measure: "New accounts signed",
    why: "New accounts signed 8 of 10 = 80%. Demos done no approved reading, counts 0%. (80 + 0) / 2 = 40.",
    waiting_since: "2026-12-12 09:00:00", action: "goal_update"};
  const ap = boot({get_inbox: {ok: {total: 1, approvals_total: 1, has_employee: true, may_review: false,
    parts: [{key: "goal_updates", count: 1, rows: [rowK], shown: 1, cap: 50, capped: false, route: "", label: ""}], corrections_hr_scope: false}}});
  await settle(500);
  ap.window.switchPanel("approvals", null);
  await settle(300);
  const it = ap.doc.querySelector('.ap-it[data-k="goal"]');
  yes(!!it, "a measure reading waiting for the manager is a row on the Approvals page");
  yes(it && /Win 10 new accounts: 0% to 40%/.test(it.textContent), "the row says what approving changes: 0% to 40%");
  yes(it && /\(80 \+ 0\) \/ 2 = 40\./.test(it.querySelector("details").textContent), "Why? opens the server's written sum");
  eq(it && [...it.querySelectorAll(".ap-ax button")].map(b => b.textContent), ["Reject", "Approve"], "Reject and Approve sit on the row");
  ap.ROUTES.approve_kpi_update = {ok: {ok: true}};
  ap.click(it.querySelector('[data-ap="no"]'));
  await settle(200);
  eq(ap.callsTo("approve_kpi_update").map(c => [c.args.kpi, c.args.row_name, c.args.action, c.args.comment]), [["K1", "L1", "Rejected", ""]],
     "Reject is one tap and sends Rejected with no reason box");
  yes(/Rejected\. It does not count\. Asha sees that\./.test(ap.text("toast-wrap")), "and the toast says it does not count");

  /* ── HR's ready list ───────────────────────────────────────────────── */
  const ready = {cycle: "C1", by_kra: 1, counts: {people: 214, ready: 208, need: 6, done: 0},
    fix_first: [{kind: "empty_area", employee: "E7", employee_name: "Vikas Rao", kra: "Sales", weightage: 40},
                {kind: "template_total", template: "Sales Executive", total: 90, people: 12}],
    fix_first_more: 0,
    decision: [{kind: "off_role", employee: "E8", employee_name: "Imran Khan", count: 2, goals: ["G9"], anyway_people: ["E8"]},
               {kind: "waiting", manager: "E2", manager_name: "Rohit Mehra", count: 5, people: ["E3", "E4", "E5"], anyway_people: ["E3", "E4", "E5"], names: ["Asha Verma", "Divya Rao", "Sam Thomas"], more: 0}],
    decision_more: 0};
  const hr = boot({hr_ready_list: {ok: ready}, hr_generate_appraisals: {ok: {message: "2 reviews created.", skipped: []}}});
  await settle(300);
  const sel = hr.$("pf-hr-cycle");
  sel.innerHTML = '<option value="C1" selected>C1</option>';
  hr.window.pfLoadReady();
  await settle(200);
  const rd = () => hr.text("pf-hr-ready");
  yes(/214/.test(rd()) && /208/.test(rd()) && /need you first/.test(rd()), "the three tiles");
  yes(/Vikas Rao.*Sales, 40% of the role, has no objectives\./.test(rd()), "Fix first names the person and the area, never an ID");
  yes(/Sales Executive.*totals 90%, not 100%\. 12 people on it are not generated\./.test(rd()) && /Open the template in Desk/.test(rd()), "a template that does not total 100% is named, with its Desk link");
  yes(/Open Vikas's goals/.test(rd()) && /Open Imran's goals/.test(rd()) && /Open the goal/.test(rd()), "every person row has its Open their goals link");
  yes(/Rohit Mehra has 5 readings waiting, from 3 people: Asha Verma, Divya Rao, Sam Thomas\./.test(rd()), "waiting readings are one row per manager");
  yes(/Generate 208 reviews/.test(rd()), "the button says how many will be created");
  const anyway = i => [...hr.$("pf-hr-ready").querySelectorAll("li")].filter(l => /Generate anyway/.test(l.textContent))[i];
  hr.click([...anyway(1).querySelectorAll("button")].filter(b => b.textContent === "Generate anyway")[0]);
  yes(/Their 5 waiting readings count 0% in the review until Rohit Mehra approves them\./.test(rd()) && /This cannot be changed here afterwards\./.test(rd()), "Generate anyway first says what it costs");
  yes(/Generate 208 reviews/.test(rd()), "and nothing is counted until it is confirmed");
  const waitingLi = () => [...hr.$("pf-hr-ready").querySelectorAll("li")].filter(l => /Rohit Mehra has 5 readings/.test(l.textContent))[0];
  hr.click([...waitingLi().querySelectorAll("button")].filter(b => b.textContent === "Generate anyway")[0]);
  yes(/Will be generated anyway\./.test(rd()) && /Generate 211 reviews/.test(rd()), "confirmed: the three people are added to the count");
  hr.click([...hr.$("pf-hr-ready").querySelectorAll("button")].filter(b => /^Generate 211/.test(b.textContent))[0]);
  await settle(200);
  eq(hr.callsTo("hr_generate_appraisals").map(c => [c.args.cycle, JSON.parse(c.args.anyway)]), [["C1", ["E3", "E4", "E5"]]],
     "Generate sends the cycle and exactly the people HR chose to generate anyway");

  // review item 8 (m4): the count never includes someone the server will hold, and counts a person once
  const dup = boot({hr_ready_list: {ok: {cycle: "C1", by_kra: 1, counts: {people: 3, ready: 0, need: 3, done: 0}, fix_first: [{kind: "empty_area", employee: "E4", employee_name: "Divya Rao", kra: "Sales", weightage: 40}], fix_first_more: 0,
    decision: [{kind: "off_role", employee: "E3", employee_name: "Asha Verma", count: 1, goals: ["G3"], anyway_people: ["E3"], moved: null},
               {kind: "waiting", manager: "E2", manager_name: "Rohit Mehra", count: 2, people: ["E3", "E4"], anyway_people: ["E3"], names: ["Asha Verma", "Divya Rao"], more: 0},
               {kind: "off_role", employee: "E4", employee_name: "Divya Rao", count: 1, goals: ["G4"], anyway_people: [], moved: null}], decision_more: 0}},
    hr_generate_appraisals: {ok: {message: "ok", skipped: []}}});
  await settle(300);
  dup.$("pf-hr-cycle").innerHTML = '<option value="C1" selected>C1</option>';
  dup.window.pfLoadReady();
  await settle(200);
  const dr = () => dup.text("pf-hr-ready");
  const lis = () => [...dup.$("pf-hr-ready").querySelectorAll("li")];
  [0, 1].forEach(i => {
    dup.click([...lis().filter(l => /Generate anyway/.test(l.textContent))[0].querySelectorAll("button")].filter(b => b.textContent === "Generate anyway")[0]);
    dup.click(lis().filter(l => /Their|The 1 objective/.test(l.textContent) && l.querySelector(".btn-primary"))[0].querySelector(".btn-primary"));
  });
  yes(/Generate 1 review\b/.test(dr()), "a person named in two decisions is counted once, and a person with a cause to fix first is not counted");
  yes(/Fix the cause above first/.test(lis()[3].textContent) && ![...lis()[3].querySelectorAll("button")].some(b => /Generate/.test(b.textContent)), "a row where nobody can be generated has no Generate anyway button");

  /* ── slice 198: start a cycle, late objectives, the manager's status control ── */
  const cyc = status => ({ok: {cycles: [{name: "C9", cycle_name: "Q3 FY27", status: status}], active_cycle: {name: "C9"}}});
  const lateOut = {cycle: "C9", by_kra: 1, counts: {people: 2, ready: 0, need: 0, done: 2}, fix_first: [], fix_first_more: 0, decision: [], decision_more: 0,
    late: [{employee_name: "Asha <b>Verma", count: 2, joins: 1}, {employee_name: "Imran Khan", count: 1, joins: 0}], late_more: 0, late_count: 2};
  const st = boot({get_performance_context: cyc("Not Started"), hr_ready_list: {ok: lateOut}, hr_list_appraisals: {ok: []},
    hr_start_cycle: {ok: {message: "Cycle started. It is now the one people see."}}, hr_generate_appraisals: {ok: {message: "Pulled in 2.", skipped: []}}});
  await settle(300);
  st.window.pfBoot();
  await settle(100);
  st.window.pfLoadHr(true);
  await settle(400);
  const startBtn = () => st.$("pf-hr-start").querySelector("button");
  yes(startBtn() && /Start cycle/.test(startBtn().textContent), "ALV-758: a Not Started cycle has a Start cycle button");
  yes(/Asha <b>Verma: 2/.test(st.text("pf-hr-ready")) && /Imran Khan: 1\. The review has already been sent, so this stays out of it\./.test(st.text("pf-hr-ready")), "ALV-759: HR sees who has late objectives, and which stay out");
  const addBtn = [...st.$("pf-hr-ready").querySelectorAll("button")].filter(b => /^Add 2 late to the reviews$/.test(b.textContent))[0];
  yes(addBtn && !addBtn.disabled, "ALV-759: with nobody left to generate, the button still works and says what it adds");
  st.click(addBtn);
  await settle(200);
  eq(st.callsTo("hr_generate_appraisals").map(c => c.args.cycle), ["C9"], "and it generates again for that cycle");
  st.ROUTES.get_performance_context = cyc("In Progress");
  st.click(startBtn());
  await settle(300);
  eq(st.callsTo("hr_start_cycle").map(c => c.args), [{cycle: "C9"}], "Start sends the chosen cycle and nothing else");
  yes(!startBtn(), "and the button goes once the cycle has started");
  yes(/joins when HR adds late objectives/.test(st.window.riReviewBadge({in_review: 0, late: "joins"})) && /the review has already been sent/.test(st.window.riReviewBadge({in_review: 0, late: "closed"})) && st.window.riReviewBadge(null) === "", "the badge says which of the two it is");

  const det = can => ({ok: {name: "G5", goal_name: "Win", status: "Active", progress_pct: 0, can_set_status: can, evidence: [{evidence_type: "Manual Entry", value: 1200, validation_status: "Pending"}], contributors: []}});
  const mg = boot({get_goal_detail: det(1), update_goal_status: {ok: {}}});
  await settle(300);
  mg.window.gpOpenDetail("G5");
  await settle(200);
  yes(mg.$("gp-dp-st-section").style.display !== "none" && mg.$("gp-dp-st-sel").value === "Active", "ALV-760: a manager gets the status control");
  yes(/1,200/.test(mg.text("gp-dp-evidence")), "ALV-696: evidence shows its value");
  mg.$("gp-dp-st-sel").value = "Cancelled";
  const statusCalls = [];
  mg.window.frappe.call = o => { statusCalls.push([o.method.split(".").pop(), o.args]); return {status: 200}; };
  mg.click(mg.$("gp-dp-st-section").querySelector("button"));
  await settle(200);
  eq(statusCalls, [["update_goal_status", {goal_id: "G5", new_status: "Cancelled"}]], "and it sends the goal and the new status");
  mg.ROUTES.get_goal_detail = det(0);
  mg.window.gpOpenDetail("G5");
  await settle(200);
  yes(mg.$("gp-dp-st-section").style.display === "none", "and it is hidden where the server would refuse");

  /* ── part 3 (Surbhi, 16 Dec 2026): the rest of prototype-v1 ──────── */

  // tree rows name the manager
  const tg = {name: "G1", goal_name: "Win 10 new accounts", scored_by_kra: 1, employee: "E1", appraisal_cycle: "C1", status: "Active",
    progress_pct: 0, is_own: 1, can_edit: 1, children: [], kpis: [], area: {kra: "Sales", title: "Sales"},
    figure: {state: "waiting", counts: true, measures_total: 2, measures_updated: 0, manager_name: "Rohit Mehra"}};
  const tr = boot({get_goals_by_area: {ok: {by_kra: 0}}, get_performance_tree: {ok: {roots: [tg], flat_goals: [tg], unattached_kpis: [], employee_id: "E1", categories: []}},
    get_manageable_employees: {ok: []}, get_active_cascades: {ok: []}});
  await settle(300);
  tr.window.tvLoad();
  await settle(300);
  yes(/Waiting for Rohit/.test(tr.text("tv-body")) && !/Waiting for approval/.test(tr.text("tv-body")), "a tree row says Waiting for the manager's first name, not Waiting for approval");

  // the approvals page: initials circle and the one-line intro
  const ap2 = boot({get_inbox: {ok: {total: 1, approvals_total: 1, has_employee: true, may_review: false,
    parts: [{key: "goal_updates", count: 1, rows: [rowK], shown: 1, cap: 50, capped: false, route: "", label: ""}], corrections_hr_scope: false}}});
  await settle(500);
  ap2.window._me = {name: "E2", employee_name: "Rohit Mehra"};
  ap2.window.switchPanel("approvals", null);
  await settle(300);
  const it3 = ap2.doc.querySelector('.ap-it[data-k="goal"]');
  yes(it3 && it3.firstElementChild && it3.firstElementChild.textContent === "AV" && it3.firstElementChild.getAttribute("aria-hidden") === "true",
      "the reading's row starts with the person's initials, hidden from a screen reader");
  yes(/Asha sees "Waiting for Rohit" until you answer\. HR sees waiting readings before reviews are made\./.test(ap2.text("ap-body")), "the Goal updates group has the one-line intro");

  // the area guide's hint
  w.ROUTES.get_kra_guide = {ok: {designation: "Sales Executive", by_kra: 1, kras: [{kra: "Sales", title: "Sales", weightage: 40, objectives: 1}]}};
  w.window._me = {name: "E1", employee_name: "Asha Verma"};
  w.window.gpLoadKraGuide();
  await settle(300);
  yes(/Your areas \(Sales Executive\)\. "Counts for" is how much of the role an area is worth\. It is a guide, not a target\./.test(w.text("gp-kra-guide")),
      "the guide's hint reads as drawn: Your areas (role). \"Counts for\" is how much of the role an area is worth...");

  w.window._me = {name: "E2", employee_name: "Rohit Mehra"};   // a manager adding a goal for Asha
  w.window.gpLoadKraGuide();
  await settle(300);
  yes(/^Asha Verma's areas \(Sales Executive\)\. "Counts for"/.test(w.text("gp-kra-guide")), "for a manager the hint names the person: Asha Verma's areas (role)");

  // the goal-score card on the review
  const REVIEW = Object.assign({review_status: "Employee Review", employee_name: "Asha Verma", employee: "E1", by_kra: 1, manager_name: "Rohit Mehra",
    cycle: {name: "C1", cycle_name: "Review H2 2026"}, page_config: {"past-objectives": true}, page_data: {}, pages_completed: [],
    goals: [{name: "G1", goal_name: "Win 10 new accounts", status: "Active", progress_pct: 40, target_value: 10, actual_progress: 4, facts_count: 1, unit: "x", trajectory: "On Track", kpis: []}],
    standalone_kpis: [], overall_comment: "", viewer_role: "", invited_reviewers: [], manager_feedback: "", manager_internal_notes: "", rating_scales: {}, page_settings: {}});
  const SCORE = {released: true, total_pct: 77.5, total_rating: 3.88, sentence: "40% x 88.75 + 60% x 70 = 35.5 + 42 = 77.5%. 77.5% of 5 is 3.88.",
    areas: [{kra: "Sales", title: "Sales", weightage: 40, pct: 88.75, adds: 35.5, line: "Every objective in an area counts the same. 2 objectives: (80 + 97.5) / 2 = 88.75.",
             objectives: [{title: "Win 10 new accounts", pct: 80, measures: [{title: "New accounts signed", text: "8 of 10 = 80%"}]}]},
            {kra: "Care", title: "Customer care", weightage: 60, pct: 70, adds: 42, line: "One objective in this area: 70.", objectives: []}]};
  const rv = boot({get_my_review: {ok: REVIEW}, get_goal_score: {ok: SCORE}});
  await settle(300);
  rv.window.prOpenReview("APP-1");
  await settle(300);
  const card3 = () => rv.text("pr-goal-score");
  yes(/Your goal score/.test(card3()) && /It is made from the readings Rohit approved, area by area\. Open it when you want to see it\./.test(card3()),
      "closed: the card says whose approved readings it is made from");
  const lock = rv.$("pr-goal-score").querySelector("svg.pr-gs-lock");
  yes(lock && lock.getAttribute("aria-hidden") === "true" && lock.parentNode.textContent.trim() === "Your goal score", "the closed card has the lock icon before its title, hidden from a screen reader, and the title still says it in words");
  const openBtn = rv.$("pr-goal-score") && rv.$("pr-goal-score").querySelector("button");
  yes(openBtn && openBtn.textContent === "Open my goal score" && /btn-primary/.test(openBtn.className), "with Open my goal score as the main button");
  yes(rv.callsTo("get_goal_score").length === 0, "and no score is asked for until it is opened");
  rv.click(openBtn);
  await settle(300);
  yes(/Goal score\s*77\.5%\s*= 3\.88 of 5/.test(card3()), "opened: the big figure reads 77.5% = 3.88 of 5");
  yes(/Area\s*Your figure\s*Adds/.test(card3()) && /Sales\s*counts for 40%\s*88\.75%\s*35\.5/.test(card3()), "the table has Area, Your figure, Adds");
  yes(/40% x 88\.75 \+ 60% x 70 = 35\.5 \+ 42 = 77\.5%/.test(card3()), "the written sum is printed as the server wrote it");
  yes(/How each figure was made/.test(card3()) && rv.$("pr-goal-score").querySelectorAll("details").length === 2, "one fold per area under How each figure was made");
  yes(rv.$("pr-goal-score").querySelectorAll("details")[0].open && !rv.$("pr-goal-score").querySelectorAll("details")[1].open, "the first area is open");
  yes(/Win 10 new accounts · 80%/.test(card3()) && /New accounts signed: 8 of 10 = 80%/.test(card3()), "its objective and measures are written out");
  yes([...rv.$("pr-goal-score").querySelectorAll("button")].some(b => b.textContent === "Hide"), "the employee can hide it again");

  // re-review N6: the manager opens the review. In a By KRA cycle the screen knows it; in an old cycle it is unchanged.
  const MGR = Object.assign({}, REVIEW, {review_status: "Manager Review", viewer_role: "manager", by_kra: 1, kra_on: 1});
  const mk = boot({get_manager_review: {ok: MGR}, get_goal_score: {ok: SCORE}});
  await settle(300);
  mk.window.prOpenManagerReview("APP-1", "Asha Verma", "manager");
  await settle(600);
  yes(/You no longer type a rating on each measure\./.test(mk.text("pr-content")), "the manager's By KRA review shows the AC-80 line");
  yes(mk.callsTo("get_goal_score").length === 1 && /Goal score\s*77\.5%/.test(mk.text("pr-goal-score")), "and asks for the goal score once and shows it");
  yes(!/Fill empty ratings from attainment/.test(mk.text("pr-content")) && !mk.$("pr-content").querySelector(".pr-rating-inp"),
      "with no fill-from-attainment button and no per-item Manager rating box");
  const mo = boot({get_manager_review: {ok: Object.assign({}, MGR, {by_kra: 0, cycle: {name: "C0", cycle_name: "Review H1 2026"}})}});
  await settle(300);
  mo.window.prOpenManagerReview("APP-0", "Asha Verma", "manager");
  await settle(600);
  yes(!/You no longer type a rating/.test(mo.text("pr-content")) && mo.callsTo("get_goal_score").length === 0 && !mo.$("pr-goal-score"),
      "an old cycle's manager review has no note, no card and no score call");
  yes(/Fill empty ratings from attainment/.test(mo.text("pr-content")), "and keeps today's fill-from-attainment button");

  // her rule, 17 Dec 2026: in a By KRA review the employee cannot add or remove items and her target is read-only
  const own = boot({get_my_review: {ok: Object.assign({}, REVIEW, {review_status: "Employee Review", by_kra: 1, kra_on: 1})}});
  await settle(300);
  own.window.prOpenReview("APP-1");
  await settle(600);
  yes(!/Add\/remove Objectives|Add\/remove KPIs/.test(own.text("pr-content")), "By KRA, the employee sees no Add/remove buttons");
  yes(!/Remove/.test(own.text("pr-content")) && !own.$("pr-content").querySelector("[onclick*=riOpenRemove]"), "and no Remove on any item");
  own.window.riOpenEditItem("G1");
  yes(own.$("ri-edit-target").readOnly && own.$("ri-edit-from").readOnly && own.$("ri-edit-to").readOnly && !own.$("ri-edit-title").readOnly,
      "the edit form shows her target and period read-only, and the title still editable");
  const own0 = boot({get_my_review: {ok: Object.assign({}, REVIEW, {review_status: "Employee Review", by_kra: 0, kra_on: 1, cycle: {name: "C0", cycle_name: "Review H1 2026"}})}});
  await settle(300);
  own0.window.prOpenReview("APP-0");
  await settle(600);
  yes(/Add\/remove Objectives/.test(own0.text("pr-content")) && /Add\/remove KPIs/.test(own0.text("pr-content")), "an old cycle keeps both Add/remove buttons");
  yes(!!own0.$("pr-content").querySelector("[onclick*=riOpenRemove]"), "and a Remove on its items");
  own0.window.riOpenEditItem("G1");
  yes(!own0.$("ri-edit-target").readOnly, "and an editable target");

  // review item 11 (AC-84): an item-weights review says so, in the drawn words, and is not shut
  const oldRv = boot({get_my_review: {ok: Object.assign({}, REVIEW, {by_kra: 0, kra_on: 1, cycle: {name: "C0", cycle_name: "Review H1 2026"}})}});
  await settle(300);
  oldRv.window.prOpenReview("APP-0");
  await settle(300);
  const oldText = oldRv.text("pr-content");
  yes(/Scored by item weights/.test(oldText) && /This cycle started before KRA scoring, so it keeps the item weights it started with\. Nothing here has changed\./.test(oldText),
      "an old cycle's review carries the label and the 'nothing has changed' line");
  yes(!oldRv.$("pr-goal-score") && oldRv.callsTo("get_goal_score").length === 0 && !/Your goal score/.test(oldText), "with no goal-score card and no score call");

  // AC-84, the other tenant: KRA scoring never switched on, so the label would not be true. No label.
  const offRv = boot({get_my_review: {ok: Object.assign({}, REVIEW, {by_kra: 0, kra_on: 0, cycle: {name: "C0", cycle_name: "Review H1 2026"}})}});
  await settle(300);
  offRv.window.prOpenReview("APP-0");
  await settle(300);
  const offText = offRv.text("pr-content");
  yes(offText.length > 0 && !/Scored by item weights/.test(offText) && !/started before KRA scoring/.test(offText), "where KRA scoring is not switched on the review has no new label");

  // AC-65: an empty Approvals page says what will show here
  const emptyAp = boot({get_inbox: {ok: {total: 0, approvals_total: 0, has_employee: true, may_review: false, kra_on: 1,
    parts: [{key: "goal_updates", count: 0, rows: [], shown: 0, cap: 50, capped: false, route: "", label: ""}], corrections_hr_scope: false}}});
  await settle(500);
  emptyAp.window.switchPanel("approvals", null);
  await settle(300);
  yes(/Nothing is waiting for you\./.test(emptyAp.text("ap-body")) && /When someone logs a reading on a measure, it shows here with what your answer will change\./.test(emptyAp.text("ap-body")),
      "an empty Approvals page has the second line from the prototype");

  // the same line where KRA scoring is not switched on: not said
  const emptyOff = boot({get_inbox: {ok: {total: 0, approvals_total: 0, has_employee: true, may_review: false, kra_on: 0,
    parts: [{key: "goal_updates", count: 0, rows: [], shown: 0, cap: 50, capped: false, route: "", label: ""}], corrections_hr_scope: false}}});
  await settle(500);
  emptyOff.window.switchPanel("approvals", null);
  await settle(300);
  yes(/Nothing is waiting for you\./.test(emptyOff.text("ap-body")) && !/with what your answer will change/.test(emptyOff.text("ap-body")),
      "with the switch off the empty Approvals page does not mention measures");

  // the HR ready list in an old cycle: the item-weights line only where the switch is on
  for (const [on, expect] of [[1, true], [0, false]]) {
    const hrOld = boot({hr_ready_list: {ok: {cycle: "C0", by_kra: 0, kra_on: on}}});
    await settle(300);
    hrOld.$("pf-hr-cycle").innerHTML = '<option value="C0" selected>C0</option>';
    hrOld.window.pfLoadReady();
    await settle(300);
    yes(/scored by item weights/.test(hrOld.text("pf-hr-ready")) === expect, "old cycle ready list, switch " + (on ? "on" : "off") + ": the item-weights line is " + (expect ? "shown" : "not shown"));
  }

  // the check-in form: the longer 'Your own estimate' wording only for an objective in a KRA cycle
  w.ROUTES.get_checkin_form = {ok: {employee: "E1", manager: "Rohit Mehra", checked_in: 0, label: "this month",
    goals: [{goal: "G1", goal_name: "Win 10 new accounts", kra: "Sales", last: null}, {goal: "G9", goal_name: "Old cycle goal", kra: "", last: null}]}};
  w.window.ciOpenForm("G1");
  await settle(300);
  const ciLabels = [...w.doc.querySelectorAll(".ci-goal")].map(g => g.querySelector("label").textContent);
  yes(/^Your own estimate: /.test(ciLabels[0] || "") && /^How far along is it\? Type a whole number from 0 to 100\.$/.test(ciLabels[1] || ""),
      "check-in form: a KRA objective has the longer wording, an objective outside the KRA cycle keeps today's");

  // AC-75: a capped ready list has a link for the rest
  const capped = boot({hr_ready_list: {ok: {cycle: "C1", by_kra: 1, counts: {people: 80, ready: 0, need: 80, done: 0}, fix_first: [{kind: "no_template", employee: "E7", employee_name: "Vikas Rao"}],
    fix_first_more: 30, decision: [], decision_more: 0}}});
  await settle(300);
  capped.$("pf-hr-cycle").innerHTML = '<option value="C1" selected>C1</option>';
  capped.window.pfLoadReady();
  await settle(200);
  const moreLink = [...capped.$("pf-hr-ready").querySelectorAll("a")].filter(a => /^See this cycle's goals in Desk$/.test(a.textContent))[0];
  yes(/and 30 more\./.test(capped.text("pf-hr-ready")) && moreLink && /appraisal_cycle=C1/.test(moreLink.getAttribute("href")), "the 'and N more' line has a link to the whole cycle");

  // HR's ready list: a role change
  const mv = boot({hr_ready_list: {ok: {cycle: "C1", by_kra: 1, counts: {people: 3, ready: 1, need: 2, done: 0}, fix_first: [], fix_first_more: 0,
    decision: [{kind: "off_role", employee: "E9", employee_name: "Sunita Das", count: 2, goals: ["G9"], anyway_people: ["E9"], moved: {from: "Sales Executive", to: "Store Manager", on: "2026-11-01"}},
               {kind: "off_role", employee: "E8", employee_name: "Imran Khan", count: 1, goals: ["G8"], anyway_people: ["E8"], moved: null}], decision_more: 0}},
    hr_generate_appraisals: {ok: {message: "ok", skipped: []}}});
  await settle(300);
  mv.$("pf-hr-cycle").innerHTML = '<option value="C1" selected>C1</option>';
  mv.window.pfLoadReady();
  await settle(200);
  const mr = () => mv.text("pf-hr-ready");
  yes(/Sunita Das moved from Sales Executive to Store Manager on 1 Nov\. 2 objectives are under areas the new role does not have\./.test(mr()), "a person who changed role in the cycle is named with the old role, the new role and the day");
  yes(/Imran Khan has 1 objective under an area the role does not have\./.test(mr()), "a person with no work-history move keeps the plain wording");
  const labels = [...mv.$("pf-hr-ready").querySelectorAll("li")].map(l => [...l.querySelectorAll("button")].map(b => b.textContent).filter(t => /^Generate/.test(t))[0]);
  eq(labels, ["Generate with the Store Manager role", "Generate anyway"], "the button names the role for the mover, and says Generate anyway for the other");
  const sLi = [...mv.$("pf-hr-ready").querySelectorAll("li")][0];
  mv.click([...sLi.querySelectorAll("button")].filter(b => /^Generate with/.test(b.textContent))[0]);
  yes(/The 2 objectives will count nowhere in their review\./.test(mr()) && /This cannot be changed here afterwards\./.test(mr()), "pressing it says what it costs first");
  mv.click([...mv.$("pf-hr-ready").querySelectorAll("li")][0].querySelector(".btn-primary"));
  mv.click([...mv.$("pf-hr-ready").querySelectorAll("button")].filter(b => /^Generate \d/.test(b.textContent))[0]);
  await settle(200);
  eq(mv.callsTo("hr_generate_appraisals").map(c => JSON.parse(c.args.anyway)), [["E9"]], "and it sends the same list as Generate anyway: this person only");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
