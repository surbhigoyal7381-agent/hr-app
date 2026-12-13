/* Slice 176: goal check-ins, driven in jsdom against the real page and the real portal.js. The server is a stub.

   Pin tests (a bad merge that drops the feature fails by name):
     - the old one-goal modal and its functions are gone; the new ones are on the page
     - the form shows one block per open goal and tells you how many are covered
     - a goal with no answer sends nothing and says which one
     - "Needs help" without a note is a gap
     - a send posts whole numbers, the outlook and a key, and clears the phone draft
     - a note or a goal name that looks like HTML is drawn as text, never as an element
     - the draft is kept under the person's own id, an old one is swept, and another person's is swept on load
     - the Home card and the HR nav show only what the server says

   Run: node alvoraa_portal/tests/portal_goal_checkins_176_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want) ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));
const yes = (cond, m) => (cond ? ok(m) : bad(m));

const method = s => String(s).split(".").pop();
const BASE = {get_checkin_status: {no_employee: 1}, get_portal_context: {}, get_employee_dashboard: {no_employee: true}};
let ROUTES = Object.assign({}, BASE);
const SENT = [];

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const m = method(url);
      SENT.push({m, body: opts && opts.body ? JSON.parse(opts.body) : null});
      const h = ROUTES[m] === undefined ? {} : ROUTES[m];
      if (typeof h === "function") return h();
      return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve({message: h})});
    };
    w.frappe = {call: o => { const h = ROUTES[method(o.method)] === undefined ? {} : ROUTES[method(o.method)];
        setTimeout(() => { o.callback && o.callback({message: h}); o.always && o.always({}); }, 0); return {status: 200}; },
      csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint: () => {}};
  },
});
const {window} = dom, doc = window.document, ls = window.localStorage;
const settle = ms => new Promise(r => setTimeout(r, ms));
const $ = id => doc.getElementById(id);
const type = (el, v) => { el.value = v; el.dispatchEvent(new window.Event("input", {bubbles: true})); };
const click = el => el.dispatchEvent(new window.MouseEvent("click", {bubbles: true}));
const sentOf = m => SENT.filter(s => s.m === m);

const FORM = (goals, extra) => Object.assign({employee: "EMP-1", manager: "Ravi Menon", due: true, checked_in: false, label: "December 2026",
  next_due: "2027-01-01", rhythm: "Monthly", words: 500, goals}, extra || {});
const GOAL = (id, name, last) => ({goal: id, goal_name: name, kra: "", last: last || null});
const open = async f => { ROUTES.get_checkin_form = f; SENT.length = 0; window.ciOpenForm(); await settle(80); return $("hm-ov"); };
const close = () => { if (typeof window.hmCloseSheet === "function") window.hmCloseSheet(true); };

(async () => {
  await settle(400);

  // ── review M1 / M2: the stylesheet (jsdom does not lay out, so the rules themselves are read) ──
  const css = require("fs").readFileSync(require("path").join(__dirname, "../alvoraa_portal/public/css/ess/panels.css"), "utf8");
  yes(!/\.ci-item\{[^}]*display:flex/.test(css), "review M1: no old timeline rule turns a note into a flex row");
  yes(/\.ci-ol\[aria-pressed=true\]\{[^}]*background:var\(--primary-lt\)/.test(css), "review M2: the pressed outlook button has a fill");
  yes(/\.ci-marker\{[^}]*border:1px dashed/.test(css), "review m4: the manager-change marker is a dashed line");

  // ── the old door is shut, the new one is open ─────────────────────────
  for (const old of ["gpSubmitCheckin", "gpOpenCheckin", "gpSetCheckinTraj"]) yes(typeof window[old] === "undefined", old + " is gone");
  for (const fn of ["ciOpenForm", "ciHome", "ciOpenHistory", "ciOpenWaiting", "ciOpenHr", "ciSweepDrafts", "orgCiPick", "orgCiSave"])
    yes(typeof window[fn] === "function", fn + " is on the page");
  yes(!$("gp-checkin-modal"), "the old modal is not in the page");

  // ── the form: one block per open goal, hostile words drawn as text ────
  const HOSTILE = '<img src=x onerror="window.__pwned=1">';
  let ov = await open(FORM([GOAL("G1", "Close the books"), GOAL("G2", HOSTILE, {date: "2026-11-30", pct: 40, trajectory: "On Track",
    note: HOSTILE, reply_text: HOSTILE, replied_by: "Ravi", replied_on: "2026-12-01", seen: false})]));
  eq(ov.querySelectorAll(".ci-goal").length, 2, "one block per open goal");
  yes(/0 of 2 goals covered/.test(ov.querySelector(".ci-tally").textContent), "the tally says 0 of 2 covered");
  eq(ov.querySelectorAll("img").length, 0, "a goal name, a note and a reply that look like HTML are not elements");
  yes(ov.textContent.includes(HOSTILE), "they are drawn as plain words");
  yes(!window.__pwned, "no handler ran");

  // ── a send with gaps sends nothing ────────────────────────────────────
  SENT.length = 0;
  click(ov.querySelector('[data-ci="send"]'));
  await settle(30);
  eq(sentOf("send_checkin").length, 0, "nothing is sent while a goal has no answer");
  yes([...ov.querySelectorAll(".ci-err")].every(e => e.style.display !== "none" && e.textContent), "every empty goal names what is missing");
  yes(/2 goals still need an answer/.test(ov.querySelector(".ci-top").textContent), "the top line counts them");

  // ── Needs help wants a note ───────────────────────────────────────────
  const goals = () => [...ov.querySelectorAll(".ci-goal")];
  type(goals()[0].querySelector(".ci-pct"), "30");
  click(goals()[0].querySelector('.ci-ol[data-v="Needs Help"]'));
  type(goals()[1].querySelector(".ci-pct"), "60");
  click(goals()[1].querySelector('.ci-ol[data-v="On Track"]'));
  click(ov.querySelector('[data-ci="send"]'));
  await settle(30);
  eq(sentOf("send_checkin").length, 0, "Needs help with no note is still a gap");
  yes(/Ravi/.test(goals()[0].querySelector(".ci-err").textContent), "it tells you to tell the manager by name");
  yes(goals()[1].querySelector(".ci-err").style.display === "none", "the finished goal shows no error");

  // ── the draft is on the phone under the person's own id ───────────────
  yes(ls.getItem("ci-draft:EMP-1") !== null, "the draft is kept under ci-draft:<Employee id>");

  // ── a good send: whole numbers, outlook, a key; the draft goes ────────
  type(goals()[0].querySelector(".ci-text"), "Need the ledger access");
  ROUTES.send_checkin = {ok: true, manager: "Ravi Menon", next_due: "2027-01-01", saved: 2};
  ROUTES.get_checkin_home = {employee: "EMP-1", hr: false, due: false, checked_in: true, label: "December 2026", next_due: "2027-01-01", replies: []};
  SENT.length = 0;
  click(ov.querySelector('[data-ci="send"]'));
  await settle(120);
  const sent = sentOf("send_checkin");
  eq(sent.length, 1, "one send");
  if (sent.length) {
    const rows = JSON.parse(sent[0].body.rows);
    eq(rows.map(r => [r.goal, r.completion_pct, r.trajectory]), [["G1", 30, "Needs Help"], ["G2", 60, "On Track"]], "rows carry whole numbers and the outlook");
    yes(/^[A-Za-z0-9_-]{8,32}$/.test(sent[0].body.client_key), "a key that is safe to send twice");
    eq(JSON.parse(sent[0].body.goals_seen), ["G1", "G2"], "it says which goals it saw");
  }
  eq(ls.getItem("ci-draft:EMP-1"), null, "a send clears the phone draft");
  yes(/Sent to Ravi Menon/.test(ov.textContent), "the person is told who it went to");
  close();

  // ── no open goals ─────────────────────────────────────────────────────
  ov = await open(FORM([]));
  yes(/no open goals/i.test(ov.textContent), "no open goals is said in words, with no form");
  eq(ov.querySelectorAll(".ci-goal").length, 0, "and no blocks");
  close();

  // ── drafts: old swept, another person's swept, mine kept ──────────────
  ls.clear();
  ls.setItem("ci-draft:EMP-1", JSON.stringify({at: Date.now(), rows: {}}));
  ls.setItem("ci-draft:EMP-2", JSON.stringify({at: Date.now(), rows: {}}));
  ls.setItem("other-key", "keep");
  window.ciSweepDrafts("EMP-1");
  yes(ls.getItem("ci-draft:EMP-1") !== null, "my own recent draft stays");
  eq(ls.getItem("ci-draft:EMP-2"), null, "somebody else's draft is deleted");
  eq(ls.getItem("other-key"), "keep", "keys that are not ours are left alone");
  ls.setItem("ci-draft:EMP-1", JSON.stringify({at: Date.now() - 8 * 86400000, rows: {G1: {pct: "5"}}}));
  ov = await open(FORM([GOAL("G1", "Close the books")]));
  eq(ov.querySelector(".ci-pct").value, "", "an old draft is not shown");
  close();

  // ── Home card and the HR nav ──────────────────────────────────────────
  ROUTES.get_checkin_home = {employee: "EMP-1", hr: true, due: true, checked_in: false, label: "December 2026", next_due: "2027-01-01",
    replies: [{goal: "G1", goal_name: HOSTILE, by: "Ravi", on: "2026-12-05 10:00:00"}]};
  window.ciHome(true);
  await settle(80);
  yes($("home-checkin-card").style.display !== "none", "the Home card shows when the server answers");
  yes($("home-pending-card").contains($("home-checkin-card")), "P3 decision D-B: the check-in card sits inside Pending for you, not beside it");
  yes(/due/i.test($("home-checkin-body").textContent), "it says a check-in is due");
  eq($("home-checkin-body").querySelectorAll("img").length, 0, "a reply about a goal named like HTML is not an element");
  eq($("home-checkin-body").querySelectorAll(".ci-note").length, 1, "P3: one reply line for one goal");
  ROUTES.get_checkin_home = {employee: "EMP-1", hr: false, due: false, checked_in: true, label: "December 2026", next_due: "2027-01-01",
    replies: [{goal: "G1", goal_name: "Close the books", by: "Ravi", on: "2026-12-05 10:00:00"}, {goal: "G1", goal_name: "Close the books", by: "Ravi", on: "2026-12-04 10:00:00"},
              {goal: "G2", goal_name: "Count stock", by: "Ravi", on: "2026-12-03 10:00:00"}]};
  window.ciHome(true); await settle(80);
  eq([...$("home-checkin-body").querySelectorAll(".ci-note")].filter(n => /replied on/.test(n.textContent)).length, 2, "P3: two notes answered on one goal read as one line, a second goal as another");
  ROUTES.get_checkin_home = {employee: "EMP-1", hr: true, due: true, checked_in: false, label: "December 2026", next_due: "2027-01-01",
    replies: [{goal: "G1", goal_name: HOSTILE, by: "Ravi", on: "2026-12-05 10:00:00"}]};
  window.ciHome(true); await settle(80);
  yes($("nav-checkins").style.display !== "none", "HR sees the Goal check-ins page link");
  ROUTES.get_checkin_home = {employee: "EMP-1", hr: false, due: false, checked_in: true, label: "December 2026", next_due: "2027-01-01", replies: []};
  window.ciHome(true);
  await settle(80);
  yes($("nav-checkins").style.display === "none", "a person who is not HR does not see it");

  // ── test step (QA): hostile words in the history, the waiting list and the HR list; the reply confirm; the rhythm box ─────
  {
    const closeAll = () => { if (typeof window.hmCloseSheet === "function") window.hmCloseSheet(true); };
    ROUTES.get_history = {viewer: "hr", more: false, page: 0, managers: [{name: HOSTILE, first: "2026-11-01", last: "2026-11-30"}, {name: "Sunil", first: "2026-12-01", last: "2026-12-05"}],
      rows: [{name: "C1", goal: "G1", goal_name: HOSTILE, date: "2026-12-01", completion_pct: 40, trajectory: "On Track", note: HOSTILE, reply_owed: 1,
              reply_text: HOSTILE, seen: 0, replied_by: HOSTILE, replied_on: "2026-12-02", client_key: "k1", manager_then: HOSTILE}]};
    window.ciOpenHistory("EMP-9"); await settle(80);
    let h = $("hm-ov");
    eq(h.querySelectorAll("img").length, 0, "QA AC-51: a note, a reply, a goal name and a manager name that look like HTML are not elements in the history");
    yes(h.textContent.includes(HOSTILE), "QA AC-51: they are drawn as plain words in the history");
    yes(/Your opening of this history is recorded/.test(h.textContent), "QA AC-64: an HR reader is told the opening is recorded");
    eq(h.querySelectorAll('[data-ci="reply"]').length, 0, "QA AC-64: an HR reader has no Reply control in the history");
    closeAll();

    ROUTES.get_waiting = {notes: 1, people: 1, oldest_days: 2, page: 0, more: false, list: [{employee: "E1", employee_name: HOSTILE, covered: 2,
      notes: [{name: "C1", goal: "G1", goal_name: HOSTILE, kra: HOSTILE, date: "2026-12-01", pct: 50, prev_pct: 40, trajectory: "Needs Help", note: HOSTILE, before_you: true}]}]};
    window.ciOpenWaiting(); await settle(80);
    h = $("hm-ov");
    eq(h.querySelectorAll("img").length, 0, "QA AC-51: nothing in the waiting list is drawn as an element");
    yes(h.textContent.includes(HOSTILE), "QA AC-51: the waiting list draws the words as text");
    yes(/40% to 50% done/.test(h.textContent), "QA AC-39: the note shows the earlier percent against this one");
    yes(/Also covered in this check-in: 2 goals, on track, no note\. Nothing to reply to\./.test(h.textContent), "QA AC-43: the covered goals line");
    const item = h.querySelector(".ci-item");
    click(item.querySelector('[data-ci="reply"]')); await settle(20);
    click([...item.querySelectorAll("button")].find(b => /Review reply/.test(b.textContent))); await settle(20);
    yes(/Write a reply, or use Seen\./.test(item.textContent), "QA AC-45: an empty reply says what to do");
    const ta = item.querySelector("textarea"); yes(ta.getAttribute("aria-invalid") === "true", "QA AC-45: the box is marked invalid");
    type(ta, "Scanner arrives Wed.");
    yes(/20 of 500/.test(item.textContent), "QA AC-45: the counter reads 20 of 500");
    SENT.length = 0;
    click([...item.querySelectorAll("button")].find(b => /Review reply/.test(b.textContent))); await settle(20);
    yes(/Send this to .+ now\?/.test(item.textContent) && /You cannot change it after it is sent\./.test(item.textContent), "QA AC-44: the confirm says it is final");
    eq(sentOf("send_reply").length, 0, "QA AC-44: nothing is sent before the confirm");
    ROUTES.send_reply = {ok: true};
    click([...item.querySelectorAll("button")].find(b => /^Send to /.test(b.textContent))); await settle(60);
    eq(sentOf("send_reply").map(s => [s.body.checkin, s.body.text, s.body.seen]), [["C1", "Scanner arrives Wed.", 0]], "QA AC-44: the call carries the note, the words and seen=0, and no writer or date");
    closeAll();

    ROUTES.hr_checkins = {list: {company: HOSTILE, filter: "waiting", total: 1, rows: [{employee: "E1", employee_name: HOSTILE, notes: 1, days: 2}]},
      cards: [{company: HOSTILE, label: "December", rhythm: "Monthly", due_date: "2026-12-01", people: 3, counts: {not_checked: 1, waiting: 1, no_manager: 0, checked_in: 2}}]};
    window.ciOpenHr(HOSTILE, "waiting", 0); await settle(80);
    h = $("hm-ov");
    eq(h.querySelectorAll("img").length, 0, "QA AC-51: the HR list draws a company and a person named like HTML as text");
    yes(![...h.querySelectorAll("button, a")].some(b => /^(export|download|remind|reply|edit|delete)/i.test(b.textContent.trim())), "QA AC-63: the HR page has no export, remind, Reply, edit or delete control");
    yes(!/overdue|late|penalty|%/i.test(h.textContent), "QA AC-60: no overdue, late, penalty or percentage on the HR page");
    closeAll();

    // The rhythm box: choosing Weekly must stay Weekly, and the button must say so. (Pins QA defect 3: onchange="orgCiPick()"
    // reset the box to the saved value, so an HR Manager could never choose a different rhythm.)
    ROUTES.checkin_settings = [{company: "Co A", rhythm: "Monthly", next_due: "2027-01-01", people: 5, can_edit: true}];
    window.orgLoadCheckin(); await settle(80);
    const radios = () => [...$("org-checkin-rhythm").querySelectorAll("input")];
    const chosen = () => (radios().find(r => r.checked) || {}).value;
    eq(radios().map(r => r.value).join(","), "Weekly,Monthly,Quarterly", "D-6 AC-35: the rhythm is three radio rows, not a dropdown");
    yes(/Weekly\s*every Monday\s*Monthly\s*on the 1st of the month\s*Quarterly\s*on 1 Jan, 1 Apr, 1 Jul and 1 Oct/.test($("org-checkin-rhythm").textContent), "D-6 AC-35: each row carries its help text");
    eq(chosen(), "Monthly", "the saved rhythm is the one ticked");
    const wk = radios()[0];
    wk.checked = true; wk.dispatchEvent(new window.Event("change", {bubbles: true})); await settle(20);
    eq(chosen(), "Weekly", "QA AC-35: after choosing Weekly the radio still says Weekly");
    yes(/Save: Weekly, 5 people/.test($("org-checkin-save").textContent), "QA AC-35: and the button says Save: Weekly, 5 people");
    window.orgCiPick();
    eq(chosen(), "Monthly", "fix round 1: loading or picking a company shows the saved rhythm again");
    ROUTES.checkin_settings = [{company: "Co A", rhythm: "Monthly", next_due: "2027-01-01", people: 1, can_edit: true}];
    window.orgLoadCheckin(); await settle(80);
    yes(/Save: Monthly, 1 person$/.test($("org-checkin-save").textContent), "fix round 1: one person reads 1 person, not 1 people");
    $("org-checkin-rhythm").querySelectorAll("input")[2].checked = true;
    ROUTES.save_checkin_settings = {rhythm: "Quarterly", next_due: "2027-01-01"};
    window.orgCiSave(); await settle(40);
    eq((sentOf("save_checkin_settings").pop() || {body: {}}).body.rhythm, "Quarterly", "D-6: Save sends the ticked radio");

    // D-1/D-2: the employee's own door, and the label on the history
    ROUTES.get_history = {viewer: "self", more: false, page: 0, managers: [], rows: []};
    window.ciOpenMine(); await settle(80);
    // (CI.emp is set by the Home card above)
    yes(/All my check-ins/.test($("hm-ov") ? $("hm-ov").textContent : ""), "fix round 1 AC-53: the employee's own screen is titled All my check-ins");
    yes(sentOf("get_history").some(x => x.body && x.body.employee === "EMP-1" && !x.body.goal), "fix round 1 AC-53: it asks for the person's own history, every goal");
    closeAll();

    // D-4 / AC-52: the marker shows before the new manager has replied, and a reply names the manager at the time
    ROUTES.get_history = {viewer: "self", more: false, page: 0, managers: [{name: "Ravi Sharma", first: "2026-11-01", last: "2026-11-30"}, {name: "Sunil Kumar", first: "", last: ""}],
      rows: [{name: "C1", goal: "G1", goal_name: "Close the books", date: "2026-11-29", completion_pct: 40, trajectory: "On Track", note: "ok", reply_owed: 1,
              reply_text: "Good", seen: 0, replied_by: "Ravi Sharma", replied_on: "2026-11-30", client_key: "k1", manager_then: "Ravi Sharma"}]};
    window.ciOpenHistory("EMP-1"); await settle(80);
    h = $("hm-ov");
    yes(/The manager changed\. Ravi Sharma until .*Sunil Kumar now/.test(h.textContent), "fix round 1 AC-59: the marker names the new manager before they have replied");
    yes(/Ravi Sharma \(your manager until .*30 Nov/.test(h.textContent) || /Ravi Sharma \(your manager until/.test(h.textContent), "fix round 1 AC-52: a reply reads Ravi Sharma (your manager until ...)");
    closeAll();

    // AC-70: HR Home row
    ROUTES.get_checkin_home = {employee: "EMP-1", hr: true, hr_no_manager: 3, due: false, checked_in: true, label: "December 2026", next_due: "2027-01-01", replies: []};
    window.ciHome(true); await settle(80);
    yes(/3 people have no manager on record\. Their check-ins wait for HR until a manager is set\./.test($("home-checkin-body").textContent), "fix round 1 AC-70: HR Home carries the no-manager sentence");
    yes($("home-pending-card").classList.contains("ci-busy"), "review m5: something waiting in the card hides Pending's own 'Nothing waiting on you.' above it");
    ROUTES.get_checkin_home = {employee: "EMP-1", hr: false, due: false, checked_in: true, label: "December 2026", next_due: "2027-01-01", replies: []};
    window.ciHome(true); await settle(80);
    yes(!$("home-pending-card").classList.contains("ci-busy"), "review m5: nothing waiting in the card leaves Pending's own empty line alone");

    // review m4: the manager change is a neutral dashed line with an icon, between the new manager's notes and the old one's
    const ROW = (n, date, by) => ({name: n, goal: "G1", goal_name: "Close the books", date, completion_pct: 40, trajectory: "On Track", note: "ok", reply_owed: 0,
      reply_text: "", seen: 0, replied_by: by, replied_on: "", client_key: "k" + n, manager_then: by});
    ROUTES.get_history = {viewer: "self", more: false, page: 0, managers: [{name: "Ravi Sharma", first: "2026-11-01", last: "2026-11-30"}, {name: "Sunil Kumar", first: "2026-12-02", last: "2026-12-02"}],
      rows: [ROW("C2", "2026-12-02", "Sunil Kumar"), ROW("C1", "2026-11-29", "Ravi Sharma")]};
    window.ciOpenHistory("EMP-1"); await settle(80);
    h = $("hm-ov");
    const mk = h.querySelector(".ci-marker");
    yes(mk && mk.tagName === "DIV" && mk.querySelector("svg"), "review m4: the marker is a block with the swap icon, not a pill");
    const kids = [...h.querySelectorAll(".ci-marker, .ci-group")].map(n => n.className);
    eq(kids, ["ci-group", "ci-marker", "ci-group"], "review m4: it sits between the newer and the older group");
    closeAll();

    // review m1 (AC-83): the Team View button is drawn only on a plan with goals
    const TEAM = {team: [{name: "EMP-9", employee_name: "Ola Test", designation: "Clerk"}], today_att: {}, on_leave_today: [], pending_approvals: [], month_leaves: []};
    for (const [feat, want] of [[{goals: true}, 1], [{goals: false}, 0], [{}, 0]]) {
      window._features = feat;
      try { window.renderTeamData(TEAM); } catch (e) { /* the rest of the page is not under test */ }
      eq($("team-grid").querySelectorAll('button[onclick*="ciOpenHistory"]').length, want, "review m1: Check-in history button with features " + JSON.stringify(feat));
    }

    // AC-19: a lost answer says what happened, offers "Check if it went through", and checks before it sends again
    ls.clear();
    ROUTES.get_checkin_home = {employee: "EMP-1", hr: false, due: false, checked_in: true, label: "December 2026", next_due: "2027-01-01", replies: []};
    ov = await open(FORM([GOAL("G1", "Close the books")]));
    yes(/December 2026 check-in/.test(ov.textContent) || /December 2026 check-in/.test(($("hm-ov") || ov).innerHTML), "fix round 1 copy: the form is titled December 2026 check-in");
    eq(ov.querySelector('[data-ci="send"]').textContent, "Send to Ravi", "fix round 1 copy: the button says Send to Ravi");
    type(ov.querySelector(".ci-pct"), "50"); click(ov.querySelector('.ci-ol[data-v="On Track"]'));
    ROUTES.send_checkin = () => Promise.reject(new Error("down"));
    SENT.length = 0;
    click(ov.querySelector('[data-ci="send"]')); await settle(80);
    yes(/may have gone through/.test(ov.querySelector(".ci-tally").textContent), "fix round 1 AC-19: the footer says it may have gone through");
    eq(ov.querySelector('[data-ci="send"]').textContent, "Check if it went through", "fix round 1 AC-19: the button offers Check if it went through");
    eq(sentOf("send_checkin").length, 1, "fix round 1 AC-19: nothing is sent a second time on its own");
    ROUTES.checkin_sent = {saved: false};
    click(ov.querySelector('[data-ci="send"]')); await settle(80);
    eq(sentOf("send_checkin").length, 1, "fix round 1 AC-19: the check does not resend");
    yes(/It did not go through\. What you wrote is still here\. Try again\./.test(ov.querySelector(".ci-tally").textContent), "fix round 1 AC-19: the answer says it did not go through");
    eq(ov.querySelector('[data-ci="send"]').textContent, "Try again", "fix round 1 AC-19: and the button reads Try again");
    close();

    // AC-91: a goal that was closed meanwhile is skipped, and the person is told in words
    ls.clear();
    ov = await open(FORM([GOAL("G1", "Close the books")]));
    type(ov.querySelector(".ci-pct"), "50"); click(ov.querySelector('.ci-ol[data-v="On Track"]'));
    ROUTES.send_checkin = {ok: true, manager: "Ravi Menon", next_due: "2027-01-01", saved: 1, skipped: 1, skipped_message: "1 goal was closed, so it was not sent"};
    click(ov.querySelector('[data-ci="send"]')); await settle(120);
    yes(/Sent to Ravi Menon/.test(ov.textContent) && /1 goal was closed, so it was not sent/.test(ov.textContent), "fix round 1 AC-91: the done screen says a closed goal was not sent");
    close();
    ROUTES.send_checkin = {ok: true, manager: "Ravi Menon", next_due: "2027-01-01", saved: 1, skipped: 0, skipped_message: ""};
    ls.clear();
    ov = await open(FORM([GOAL("G1", "Close the books")]));
    type(ov.querySelector(".ci-pct"), "50"); click(ov.querySelector('.ci-ol[data-v="On Track"]'));
    click(ov.querySelector('[data-ci="send"]')); await settle(120);
    yes(!/closed/.test(ov.textContent), "fix round 1 AC-91: nothing closed, nothing said");
    close();

    // HR with no Employee record: the menu link shows, and there is no card unless there is something to say
    ROUTES.get_checkin_home = {employee: null, hr: true, hr_no_manager: 0, due: false, checked_in: false, label: "", next_due: "", replies: []};
    $("nav-checkins").style.display = "none";
    window.ciHome(true); await settle(80);
    yes($("nav-checkins").style.display !== "none", "fix round 1: HR with no Employee record gets the Goal check-ins link");
    yes($("home-checkin-card").style.display === "none", "fix round 1: and no empty Home card");
  }

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
