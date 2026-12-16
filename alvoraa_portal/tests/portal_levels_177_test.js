/* Slice 177: the manager's Approvals page, HR's trail and two quiet groups, the employee's words, the record and
   the notice line, driven in jsdom against the real page and the real portal.js. The server is a stub; the
   markup, the script and every rule about what is drawn and what is sent are real.

   Pin tests (a bad merge that drops the feature fails by name):
     - a manager with no review right gets the page, the count and the right buttons for the stamped rule
     - what each manager button SENDS: clear, approve, decline with a reason, verify; an empty reason sends nothing
     - a request that needs proof has no Clear or Approve; View then Mark proof verified is how a proof is checked
     - HR: the trail line, "Manager checked", no Approve until HR has verified a checked proof; the two quiet
       groups carry no buttons
     - the employee reads the server's pill, never a word of its own, and "Raise again" follows a manager decline
     - the notice sheet prints the clearer's name and date, and nothing when there is no clear

   Run: node alvoraa_portal/tests/portal_levels_177_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const PAGE = process.argv[2];
const html = readPortalSource(PAGE);
const SOURCE = fs.readFileSync(path.join(__dirname, "..", "alvoraa_portal", "public", "js", "ess", "portal.js"), "utf8");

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
        if (h.fail) {
          return Promise.resolve({ok: false, status: h.status || 417, json: () => Promise.resolve(
            {exc_type: "ValidationError", _server_messages: JSON.stringify([JSON.stringify({message: h.fail})])})});
        }
        const v = typeof h.ok === "function" ? h.ok(args || {}) : h.ok;
        return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve({message: v})});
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
  return world;
}

const part = (key, rows, count) => ({key, count: count === undefined ? rows.length : count, rows, shown: rows.length,
  cap: 50, capped: false, route: "", label: ""});
const inbox = (fixCount, extra) => Object.assign({total: fixCount, approvals_total: fixCount, has_employee: true,
  may_review: false, parts: [part("attendance_fixes", [], fixCount), part("policies", []), part("my_requests", [])],
  corrections_hr_scope: false}, extra || {});
const mrow = (name, who, mode, state, extra) => Object.assign({name, employee_name: who, from_date: "2026-11-30",
  to_date: "2026-11-30", reason: "Forgot to punch out", note: "I left at 6:15 pm.", half_day: 0, asks: "18:05", log: "OUT",
  creation: "2026-12-07 09:00:00", mode, proof: {state, one_file: state !== "none", on: ""}}, extra || {});

(async () => {
  /* ── the manager's page ─────────────────────────────────────────────── */
  const mgr = boot({
    get_inbox: {ok: inbox(3)},
    manager_queue: {ok: {rule: "manager_then_hr", rows: [mrow("M1", "Isha B", "clear", "attached"),
      mrow("M2", "Kavya N", "clear", "none", {asks: null, note: ""}), mrow("M3", "Rohit S", "clear", "needs")],
      quiet: [{name: "Q1", employee_name: "Dev M", from_date: "2026-11-26", reason: "Missed punch"}]}}});
  await settle(500);
  yes(mgr.$("nav-approvals").style.display !== "none", "a manager with rows waiting gets the menu item with no review right");
  eq(mgr.$("sb-approvals-badge").textContent, "3", "and the badge is the server's count");
  mgr.window.switchPanel("approvals", null);
  await settle(200);
  eq(mgr.callsTo("manager_queue").map(c => c.method), ["POST"], "opening the page asks manager_queue once, as a POST");
  eq(mgr.callsTo("to_review").length + mgr.callsTo("hr_groups").length, 0, "and never to_review or hr_groups for someone without the review right");
  const heads = [...mgr.doc.querySelectorAll("#ap-body h2")].map(h => h.textContent);
  eq(heads, ["Attendance fixes", "Not yours to clear"], "the manager's group, then the quiet group, in the prototype's order");
  eq(mgr.$("ap-sub").textContent, "3 waiting for you.", "the header counts the three, not the quiet one");
  const grp = mgr.$("ap-g-mgr").closest("section");
  yes(/Clearing sends it to HR\. HR makes the final call and corrects the day\./.test(grp.textContent), "the note under the heading says what Clear does");
  const row = id => mgr.doc.querySelector('.ap-it[data-k="mgr"][data-id="' + id + '"]');
  yes(/Asks to add: Out 18:05|Asks to add: Out 6:05/.test(row("M1").textContent), "the row says what the employee asks to add");
  yes(/I left at 6:15 pm\./.test(row("M1").textContent), "and the employee's own words");
  eq([...row("M1").querySelectorAll(".ap-ax button")].map(b => b.textContent), ["Decline"], "proof not yet verified: Decline only, no Clear");
  yes(/Open the proof and mark it verified to clear this\./.test(row("M1").textContent), "and the line says how to get the Clear button");
  eq([...row("M2").querySelectorAll(".ap-ax button")].map(b => b.textContent), ["Clear for HR", "Decline"], "no proof asked for: Clear for HR and Decline");
  yes(/No proof asked for this one \(optional at this company\)\./.test(row("M2").textContent), "and says no proof was asked for");
  eq([...row("M3").querySelectorAll(".ap-ax button")].map(b => b.textContent), ["Decline"], "needs proof and has none: Decline only");
  yes(/This request needs proof and has none\. Decline it, or ask HR to attach proof first\./.test(row("M3").textContent), "with the manager's sentence, not HR's");
  const quiet = mgr.$("ap-g-mq").closest("section");
  yes(/You raised this one\. Your own manager clears it, so it is not in your number\./.test(quiet.textContent) && !quiet.querySelector("button"),
      "the quiet group says why and has no buttons");

  // View then Mark proof verified
  mgr.ROUTES.verify_manager_proof = {ok: {ok: true}};
  mgr.window.AP.opened.M1 = true;
  mgr.window.apPaint();
  mgr.CALLS.length = 0;
  mgr.click(row("M1").querySelector('[data-ap="verify"]'));
  await settle(100);
  eq(mgr.callsTo("verify_manager_proof").map(c => [c.args, c.method]), [[{name: "M1"}, "POST"]], "Mark proof verified POSTs the request name to the manager's own endpoint");
  eq(mgr.callsTo("verify_proof").length, 0, "and never to the HR endpoint");
  eq([...row("M1").querySelectorAll(".ap-ax button")].map(b => b.textContent), ["Clear for HR", "Decline"], "after it, Clear for HR appears");

  // Clear, then Decline with and without a reason
  mgr.ROUTES.clear = {ok: {ok: true}};
  mgr.CALLS.length = 0;
  mgr.click(row("M1").querySelector('[data-ap="ok"]'));
  await settle(100);
  eq(mgr.callsTo("clear").map(c => [c.args, c.method]), [[{name: "M1"}, "POST"]], "Clear for HR POSTs {name} and nothing else");
  yes(!row("M1"), "the row leaves");
  yes(/Cleared\. It is now with HR\./.test(mgr.$("toast-wrap").textContent), "and the toast says where it went");
  eq(mgr.$("ap-sub").textContent, "2 waiting for you.", "the header falls by one");
  mgr.click(row("M2").querySelector('[data-ap="no"]'));
  const rs = row("M2").querySelector(".ap-rs");
  yes(/Why are you declining\? Kavya will read this\./.test(rs.textContent), "the reason box says who will read it");
  mgr.CALLS.length = 0;
  mgr.click(rs.querySelector('[data-ap="send"]'));
  await settle(50);
  eq(mgr.CALLS.length, 0, "an empty reason sends nothing");
  mgr.ROUTES.decline = {ok: {ok: true}};
  rs.querySelector("textarea").value = "You were on the early shift.";
  mgr.click(rs.querySelector('[data-ap="send"]'));
  await settle(100);
  eq(mgr.callsTo("decline").map(c => c.args), [{name: "M2", reason: "You were on the early shift."}], "Decline POSTs the name and the reason");
  yes(/Declined\. They will see your reason\. HR can read it too\./.test(mgr.$("toast-wrap").textContent), "and the toast says who can read it");

  // Manager only: the button is Approve and it posts approve
  const only = boot({get_inbox: {ok: inbox(1)}, manager_queue: {ok: {rule: "manager_only",
    rows: [mrow("M9", "Tara M", "approve", "none")], quiet: []}}, approve: {ok: {ok: true}}});
  await settle(500);
  only.window.switchPanel("approvals", null);
  await settle(200);
  yes(/Approving corrects the day\. You cannot take it back here\./.test(only.$("ap-g-mgr").closest("section").textContent), "Manager only: the note says approving corrects the day");
  const r9 = only.doc.querySelector('.ap-it[data-id="M9"]');
  eq([...r9.querySelectorAll(".ap-ax button")].map(b => b.textContent), ["Approve", "Decline"], "Manager only: Approve and Decline");
  only.CALLS.length = 0;
  only.click(r9.querySelector('[data-ap="ok"]'));
  await settle(100);
  eq(only.callsTo("approve").map(c => [c.args, c.method]), [[{name: "M9"}, "POST"]], "Approve POSTs to the manager's approve");
  eq(only.callsTo("clear").length, 0, "and not to clear");

  // a refusal keeps the row and says why
  const refuse = boot({get_inbox: {ok: inbox(1)}, manager_queue: {ok: {rule: "manager_then_hr",
    rows: [mrow("M7", "Arjun R", "clear", "none")], quiet: []}}, clear: {fail: "You cannot act on that request."}});
  await settle(500);
  refuse.window.switchPanel("approvals", null);
  await settle(200);
  refuse.click(refuse.doc.querySelector('.ap-it[data-id="M7"] [data-ap="ok"]'));
  await settle(100);
  yes(!!refuse.doc.querySelector('.ap-it[data-id="M7"]') && /You cannot act on that request\./.test(refuse.doc.querySelector('.ap-it[data-id="M7"]').textContent),
      "a refused clear keeps the row and shows the server's sentence on it");

  /* ── HR: trail, Manager checked, and the two quiet groups ───────────── */
  const fix = (name, who, extra) => Object.assign({name, employee: "E-" + name, employee_name: who, from_date: "2026-11-30",
    to_date: "2026-11-30", reason: "Forgot to punch out", explanation: "x", can_decide: true, punch_fix: false,
    has_evidence: true, query_in_todo: false, not_yet: null, proof: {state: "attached", can_verify: true, viewed: false}}, extra || {});
  const hr = boot({
    get_inbox: {ok: inbox(2, {may_review: true})},
    to_review: {ok: [
      fix("H1", "Meera J", {trail: {text: "Cleared by Dev M, Wed 9 Dec", kind: "ok", checked: "Manager checked: Dev M, Wed 9 Dec"}}),
      fix("H2", "Tara M", {has_evidence: false, proof: {state: "none"}, trail: {text: "This person's manager has not acted in 2 working days. You can decide it now.", kind: "warn", checked: ""}})]},
    hr_groups: {ok: {wait_days: 2, with_managers: {count: 5, rows: [{name: "W1", employee_name: "Isha B", from_date: "2026-12-07", reason: "Late start", manager: "Dev M", from: "2026-12-09"}]},
      declined: {count: 1, rows: [{name: "D1", employee_name: "Rohit S", from_date: "2026-12-03", reason: "Missed punch", by: "Asha R", on: "2026-12-07 10:00:00", note: "No scan."}]}}}});
  await settle(500);
  hr.window.switchPanel("approvals", null);
  await settle(200);
  eq(hr.callsTo("hr_groups").length, 1, "HR's page asks hr_groups once");
  eq(hr.$("ap-sub").textContent, "2 waiting for you. 5 more are with managers.", "the header says how many are still with managers");
  const h1 = hr.doc.querySelector('.ap-it[data-k="att"][data-id="H1"]');
  yes(/Cleared by Dev M, Wed 9 Dec/.test(h1.textContent), "HR's row carries the trail line");
  yes(/Manager checked: Dev M, Wed 9 Dec/.test(h1.textContent), "and Manager checked on the proof line");
  yes(!h1.querySelector('[data-ap="ok"]') && h1.querySelector('[data-ap="no"]'), "a checked proof HR has not verified has no Approve button");
  yes(/Open the proof and mark it verified to approve this\./.test(h1.textContent), "and says how to get it");
  const h2 = hr.doc.querySelector('.ap-it[data-k="att"][data-id="H2"]');
  yes(!!h2.querySelector('[data-ap="ok"]') && /has not acted in 2 working days/.test(h2.textContent), "a request the manager let lapse can be approved and says why");
  const wm = hr.doc.querySelector("details.ap-dsc");
  yes(wm && /With managers/.test(wm.textContent) && /With Dev M\. Becomes yours on/.test(wm.textContent) && /and 4 more/.test(wm.textContent), "'With managers' lists the first rows and 'and 4 more'");
  yes(wm && !wm.querySelector("button"), "and has no buttons");
  const dc = [...hr.doc.querySelectorAll("#ap-body h2")].find(h => h.textContent === "Declined by manager").closest("section");
  yes(/Declined by Asha R, .*: .No scan\./.test(dc.textContent) && !dc.querySelector("button"), "'Declined by manager' is read only and carries the reason");
  yes(!/by manager|per manager|managers? (count|rank)/i.test(dc.textContent.replace(/Declined by manager/g, "")), "no per-manager figure on the screen");

  /* ── the employee reads the server's words ──────────────────────────── */
  const emp = boot({});
  await settle(300);
  const w = emp.window;
  eq(w.acOwnStatus({attendance: true, request: {state: "waiting", level: {pill: "With your manager, then HR"}}}), ["With your manager, then HR", "wait"], "a levelled waiting request shows the server's pill");
  eq(w.acOwnStatus({attendance: true, request: {state: "waiting"}}), ["Waiting for HR", "wait"], "an unlevelled one keeps today's words");
  eq(w.acOwnStatus({attendance: true, request: {state: "declined", level: {pill: "Not approved by your manager"}}})[0], "Not approved by your manager", "a manager decline shows its pill");
  const card = w.acReqCard({name: "R1", state: "declined", reason: "Forgot", from_date: "2026-11-30", to_date: "2026-11-30", says: "Not approved by your manager",
    level: {pill: "Not approved by your manager", line: "Dev M, Tue 8 Dec: “Early shift.”", reason: true},
    record: [["Raised by", "Isha B, Mon 7 Dec"], ["Result", "Not approved."]]}, true);
  yes(/Dev M, Tue 8 Dec/.test(card) && /Nothing was changed on your day\. You can raise it again\./.test(card), "the card shows the manager's reason and says the day was not changed");
  yes(/acRaiseAgain\(&quot;2026-11-30&quot;\)/.test(card) && />Raise again</.test(card), "and offers Raise again for that day");
  yes(/<dt>Raised by<\/dt><dd>Isha B, Mon 7 Dec<\/dd>/.test(card), "and the record lines");
  const wcard = w.acReqCard({name: "R2", state: "waiting", reason: "Forgot", from_date: "2026-11-30", to_date: "2026-11-30", says: "x", level: {pill: "With HR", line: "l"}}, true);
  yes(!/Raise again/.test(wcard), "a waiting request has no Raise again");

  /* ── the notice sheet ───────────────────────────────────────────────── */
  const sheet = s => w.rnSheetHtml({employee_name: "A", company: "C", month: "2026-11-01", ref: "R", print_no: 1, changes: [s]});
  const base = {day: "Mon 30 Nov", what: ["x"], counts: null, filed_by: "Dev M", filed_on: "2026-12-01", why: "y"};
  yes(/Cleared by Asha R · /.test(sheet(Object.assign({cleared_by: "Asha R", cleared_on: "2026-12-02"}, base))), "a row that carries a clear prints 'Cleared by {name} · {date}'");
  yes(!/Cleared by/.test(sheet(base)), "a row without a clear prints exactly what it printed before");

  /* ── the settings card (S1, AC-10): the four radios in order, the wait field, what a save sends ─────── */
  const stored = {alvoraa_attendance_approval_rule: "manager_then_hr", alvoraa_attendance_hr_wait_days: "3", alvoraa_employee_filing_window_days: "5"};
  const set = boot({get_org_setting: {ok: a => stored[a.key] === undefined ? "" : stored[a.key]}, set_org_setting: {ok: {ok: true}}});
  await settle(300);
  set.window.orgLoadApprovalRule(true);
  await settle(100);
  eq([...set.doc.querySelectorAll("input[name=org-approval-rule]")].map(r => r.value), ["unchanged", "hr_only", "manager_then_hr", "manager_only"], "the card has the four choices in the prototype's order");
  eq([...set.doc.querySelectorAll("input[name=org-approval-rule]")].filter(r => r.checked).map(r => r.value), ["manager_then_hr"], "and the stored one is ticked");
  eq(set.$("org-approval-set").querySelector("legend").textContent, "Who approves an attendance request an employee raises", "the legend is the prototype's");
  eq(set.$("org-approval-wait").value + "/" + set.$("org-approval-wait").max, "3/5", "the wait shows 3 and cannot go above the employee window of 5");
  yes(set.$("org-approval-wait-field").style.display !== "none", "the wait field shows under a manager rule");
  set.doc.querySelector("input[name=org-approval-rule][value=hr_only]").checked = true;
  set.window.orgSaveApprovalRule("hr_only");
  await settle(100);
  eq(set.callsTo("set_org_setting").map(c => c.args), [{key: "alvoraa_attendance_approval_rule", value: "hr_only"}], "a choice sends the rule key and the value");
  eq(set.$("org-approval-wait-field").style.display, "none", "and HR only hides the wait field");
  set.ROUTES.set_org_setting = {fail: "The wait can be at most 3."};
  set.window.orgSaveApprovalWait({value: "4"});
  await settle(100);
  yes(/at most 3/.test(set.$("org-approval-wait-err").textContent), "a refused wait shows the server's sentence beside the field");
  const off = boot({get_org_setting: {ok: ""}});
  await settle(300);
  off.window.orgLoadApprovalRule(false);
  await settle(100);
  yes(off.$("org-approval-set").disabled, "for someone who may not edit, the whole group is disabled");

  /* ── AC-32: the manager's empty page says what the rule means for them ── */
  const emptyFor = async rule => {
    const w = boot({get_inbox: {ok: inbox(0)}, manager_queue: {ok: {rule, rows: [], quiet: []}}});
    await settle(500);
    w.window.switchPanel("approvals", null);
    await settle(200);
    const e = w.doc.querySelector("#ap-body .ap-empty");
    return e ? e.textContent : "";
  };
  for (const rule of ["manager_then_hr", "manager_only"]) {
    const t = await emptyFor(rule);
    yes(/Nothing is waiting for you\./.test(t) && /Attendance fixes from your team that need you will appear here\./.test(t),
        "AC-32 " + rule + ": the empty page says team fixes will appear here");
  }
  for (const rule of ["unchanged", "hr_only"]) {
    const t = await emptyFor(rule);
    yes(/In this setting HR decides attendance fixes, as it does today, so none come to you\./.test(t),
        "AC-32 " + rule + ": the empty page says HR decides attendance fixes");
  }

  /* ── the page's own code ────────────────────────────────────────────── */
  yes(!/With your manager|Not cleared by your manager|HR decides next/.test(SOURCE), "AC-22: portal.js holds none of the employee pill sentences of its own");
  yes(!/ignore_permissions|decided_as/.test(SOURCE.slice(SOURCE.indexOf("function apMgrProofLine"), SOURCE.indexOf("function apGroupHtml"))), "the manager and HR group code names no permission skip");

  console.log("### Levels 177 DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
