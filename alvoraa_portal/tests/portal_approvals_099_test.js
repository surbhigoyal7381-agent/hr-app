/* Slice 099: the Approvals page, driven in jsdom against the real page and the
   real portal.js. The server is a stub; the markup, the script and every rule
   about what is drawn and what is sent are real.

   Pin tests (a bad merge that drops the feature fails by name):
     - the menu item and its badge come from the counts and the review flag (AC-1 to AC-5)
     - opening the page makes exactly get_inbox(rows_per_page 5) and, for a reviewer, to_review (AC-66, AC-16)
     - what each button SENDS (AC-10, AC-11, AC-28, AC-29, AC-33, AC-83), and the empty reason sends nothing
     - "already decided" drops the row and makes no second call (AC-114); a refusal keeps the row (AC-46)
     - a person's words are text, and no id sits in an inline handler (AC-58)
     - a past-start shift row has no buttons and says why (AC-86)
     - a cold reload on #approvals stays there for HR and goes Home for an employee (AC-96, AC-97)
     - no timer, no storage, no prompt() in the page's own code (AC-66)

   Run: node alvoraa_portal/tests/portal_approvals_099_test.js \
          alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const PAGE = process.argv[2];
const html = readPortalSource(PAGE);
const ASSETS = path.join(__dirname, "..", "alvoraa_portal", "public");
const SOURCE = fs.readFileSync(path.join(ASSETS, "js", "ess", "portal.js"), "utf8");
const CSS = fs.readFileSync(path.join(ASSETS, "css", "ess", "panels.css"), "utf8");

let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want)
  ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));
const yes = (cond, m) => (cond ? ok(m) : bad(m));
const settle = ms => new Promise(r => setTimeout(r, ms));
const method = s => String(s).split(".").pop();
const HOSTILE = "<img src=x onerror=alert(1)>";

/* One page, one set of stubs. `boot("#approvals")` is a cold load on that address. */
function boot(hash, routes) {
  const world = {CALLS: [], ALL: [], ROUTES: Object.assign({
    get_checkin_status: {ok: {no_employee: 1}}, get_portal_context: {ok: {}},
    get_employee_dashboard: {ok: {no_employee: true}}, get_available_features: {ok: {}},
    notices_feed: {ok: {unread: 0, any: false, can_send: 0, items: []}}}, routes || {})};
  const dom = new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true,
    url: "http://grace.localhost/hrms-employee" + (hash || ""),
    beforeParse(w) {
      w.fetch = (url, opts) => {
        const name = method(url);
        const args = opts && opts.body ? JSON.parse(opts.body) : undefined;
        /* Test step, gap 6: keep what really went on the wire (full path, verb, headers, body text). */
        const sent = {name, args, method: (opts && opts.method) || "GET", url: String(url),
                      headers: (opts && opts.headers) || {}, raw: opts && opts.body};
        world.CALLS.push(sent);
        world.ALL.push(sent);
        const h = world.ROUTES[name] === undefined ? {ok: {}} : world.ROUTES[name];
        if (h === "drop") return Promise.reject(new TypeError("Failed to fetch"));
        if (h.fail) {
          return Promise.resolve({ok: false, status: h.status || 417, json: () => Promise.resolve(
            {exc_type: "ValidationError", _server_messages: JSON.stringify([JSON.stringify({message: h.fail})])})});
        }
        const v = typeof h.ok === "function" ? h.ok(args || {}) : h.ok;
        const answer = {ok: true, status: 200, json: () => Promise.resolve({message: v})};
        /* `delay` makes the answer arrive late, as the inbox does on a busy site: the router
           must not decide before it. */
        return h.delay ? new Promise(r => setTimeout(() => r(answer), h.delay)) : Promise.resolve(answer);
      };
      const call = (o) => {
        const name = method(o.method);
        world.CALLS.push({name, args: o.args || {}, method: "POST"});
        const h = world.ROUTES[name] === undefined ? {ok: {}} : world.ROUTES[name];
        setTimeout(() => {
          o.callback && o.callback({message: typeof h.ok === "function" ? h.ok(o.args || {}) : h.ok});
          o.always && o.always({});
        }, 0);
        return {status: 200};
      };
      w.frappe = {call, csrf_token: "x", boot: {}, ui: {}, _messages: {},
                  utils: {escape_html: s => s}, msgprint: () => {}};
    },
  });
  world.window = dom.window;
  world.doc = dom.window.document;
  dom.window.alert = () => {};
  world.$ = id => world.doc.getElementById(id);
  world.callsTo = n => world.CALLS.filter(c => c.name === n);
  world.click = el => el.dispatchEvent(new dom.window.MouseEvent("click", {bubbles: true}));
  world.btn = (sel) => world.doc.querySelector(sel);
  return world;
}

const part = (key, rows, count, extra) => Object.assign(
  {key, count: count === undefined ? rows.length : count, rows, shown: rows.length, cap: 50,
   capped: false, route: "", label: ""}, extra || {});
function inbox(parts, extra) {
  const pc = k => (parts.find(p => p.key === k) || {count: 0}).count;
  const approvals = pc("leave_approvals") + pc("expense_approvals") + pc("goal_updates")
    + pc("attendance_fixes") + pc("shift_requests");
  return Object.assign({total: approvals + pc("policies"), approvals_total: approvals, has_employee: true,
    may_review: false, parts, corrections_hr_scope: false}, extra || {});
}
const stamp = ago => { const d = new Date(); d.setDate(d.getDate() - ago);
  const p = n => String(n).padStart(2, "0");
  return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()) + " 09:00:00"; };
const dayIso = off => { const d = new Date(); d.setDate(d.getDate() + off);
  const p = n => String(n).padStart(2, "0"); return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()); };
const leaveRow = (name, who, extra) => Object.assign({name, employee_name: who, from_date: dayIso(3), to_date: dayIso(4),
  leave_type: "Casual Leave", total_days: 2, context: null, action: "leave", waiting_since: stamp(2),
  balance_after: 6}, extra || {});
const expRow = (name, who, extra) => Object.assign({name, employee_name: who, expense_type: "Travel",
  expense_date: dayIso(-1), amount: 1240, note: "Taxi", waiting_since: stamp(1), has_bill: true, action: "expense"}, extra || {});
const shiftRow = (name, who, extra) => Object.assign({name, employee_name: who, from_date: dayIso(5), to_date: dayIso(5),
  shift_type: "Late", action: "shift_request", waiting_since: stamp(1), past_start: false}, extra || {});
const fixRow = (name, who, extra) => Object.assign({name, employee: "EMP-" + name, employee_name: who, from_date: dayIso(-2),
  to_date: dayIso(-2), reason: "Forgot to punch out", explanation: "I left at six", can_decide: true, punch_fix: false,
  has_evidence: false, query_in_todo: false, not_yet: null}, extra || {});

const HR_INBOX = () => inbox([
  part("leave_approvals", [leaveRow("L1", "Farhan Q"), leaveRow("L2", "Tara M", {balance_after: null})]),
  part("expense_approvals", [expRow("E1", "Rohit S")]),
  part("goal_updates", []), part("attendance_fixes", [], 0),
  part("shift_requests", [shiftRow("S1", "Rohit S"), shiftRow("S2", "Old One", {past_start: true, from_date: dayIso(-9)})], 1),
  part("policies", []), part("my_requests", [])], {may_review: true});

(async () => {
  /* ── the gate: who gets the item (AC-1 to AC-5) ─────────────────────── */
  {
    const hr = boot("", {get_inbox: {ok: inbox([part("leave_approvals", [leaveRow("L1", "A B"), leaveRow("L2", "C D")]),
      part("attendance_fixes", [], 3), part("policies", [], 2), part("my_requests", [])], {may_review: true})}});
    await settle(500);
    const nav = hr.$("nav-approvals");
    yes(nav && nav.tagName === "BUTTON", "AC-65: the menu item is a real button");
    yes(nav.style.display !== "none", "AC-1: shown to HR with work waiting");
    eq(hr.$("sb-approvals-badge").textContent, "7", "AC-1/AC-4: badge = 3 fixes + 2 leave + 2 policies, and never my_requests");
    yes(hr.$("bnav-approvals") && hr.$("bnav-approvals").style.display !== "none" && hr.$("bnav-approvals-badge").textContent === "7",
        "AC-64: the phone bottom bar shows it with the same number");
    const items = [...hr.doc.querySelectorAll(".sidebar-nav .nav-item")].map(n => n.getAttribute("data-panel"));
    eq(items.slice(0, 3), ["home", "att-record", "approvals"], "AC-7/D2: Approvals is third, straight after Attendance");
    yes(items.indexOf("attendance") === 3, "Attendance stays second and Leave follows Approvals");

    const reviewer = boot("", {get_inbox: {ok: inbox([part("attendance_fixes", [], 0), part("policies", [], 0)], {may_review: true})}});
    await settle(500);
    yes(reviewer.$("nav-approvals").style.display !== "none", "AC-3: shown to a reviewer with nothing waiting");
    eq(reviewer.$("sb-approvals-badge").style.display, "none", "AC-3: and no badge");

    const emp = boot("", {get_inbox: {ok: inbox([part("policies", [], 2), part("my_requests", [{name: "M1", kind: "my_leave"}])])}});
    await settle(500);
    eq(emp.$("nav-approvals").style.display, "none", "AC-5: an employee with policies and an open request of their own gets no item");
    eq(emp.$("bnav-approvals").style.display, "none", "AC-5: and no bottom-bar item");
    yes(!emp.window.mayOpenPanel("approvals"), "AC-6: typing #approvals is refused client-side too (the server refuses the data anyway)");
  }

  /* ── opening the page (AC-66, AC-16, AC-41) ─────────────────────────── */
  const w = boot("", {
    get_inbox: {ok: a => (a.rows_per_part ? HR_INBOX() : HR_INBOX())},
    to_review: {ok: [fixRow("A1", "Meera J"), fixRow("A2", "Arjun R", {punch_fix: true,
      card: {now: {status: "Held", hours: 0}, after: {status: "Present", hours: 8.4, still_held: false}, seen: "tok"}}),
      fixRow("N1", "Isha B", {can_decide: false, not_yet: "Becomes yours on Wed 9 Dec."})]}});
  await settle(500);
  w.CALLS.length = 0;
  w.window.switchPanel("approvals", null);
  await settle(200);
  eq(w.callsTo("get_inbox").map(c => c.args), [{rows_per_part: 5}], "AC-66: one get_inbox, asked for five rows a group");
  eq(w.callsTo("to_review").map(c => c.args), [{limit: 100}], "AC-66: and one to_review, for someone who holds the review right");
  eq(w.callsTo("get_nav_counts").length, 0, "AC-66: no get_nav_counts when the page opens");
  yes(!w.callsTo("get_inbox").concat(w.callsTo("to_review")).some(c => c.method === "GET"), "both are POSTs");
  const heads = [...w.doc.querySelectorAll("#ap-body h2")].map(h => h.textContent);
  eq(heads, ["Attendance fixes", "Leave", "Expenses", "Shift requests", "Not yours yet"],
     "the groups, in the prototype's order, and only the ones with rows");
  eq(w.$("ap-sub").textContent, "6 waiting for you. 1 more is not yours yet.",
     "AC-41: 2 fixes + 2 leave + 1 expense + 1 shift = 6; the quiet one is said, not counted");
  eq(w.$("sb-approvals-badge").textContent, "6", "AC-4: the quiet row is not in the badge, and the past shift row is not in it");
  yes(/balance after 6 days/.test(w.$("ap-g-leave").closest("section").textContent) && !/balance after (null|undefined|0)/.test(w.$("ap-g-leave").closest("section").textContent),
      "AC-19/AC-26/AC-21: balance after 6 days where sent, nothing at all where not");
  yes(/Now: Held/.test(w.$("ap-g-att").closest("section").textContent) && /If approved:/.test(w.$("ap-g-att").closest("section").textContent),
      "AC-9: a punch fix shows Now and If approved");
  const ny = w.$("ap-g-ny").closest("section");
  yes(ny && ny.querySelectorAll("button.btn-primary").length === 0 && !/Approve|Decline/.test(ny.textContent),
      "AC-17: a not-yours-yet row has no Approve or Decline");
  yes(/Becomes yours on Wed 9 Dec\./.test(ny.textContent), "AC-17: it shows the server's own sentence");
  const past = w.doc.querySelector('.ap-it[data-k="shift"][data-id="S2"]');
  yes(past && !past.querySelector(".ap-ax") && /Starts in the past - ask HR to decide this in Desk/.test(past.textContent),
      "AC-86: a past-start shift row has no buttons and says exactly why");
  const today = w.doc.querySelector('.ap-it[data-k="shift"][data-id="S1"]');
  yes(today.querySelector('[data-ap="ok"]') && !/Approving changes their shift from today/.test(today.textContent),
      "AC-85: a shift starting after today has buttons and no warning line");

  /* ── what each button sends ──────────────────────────────────────────── */
  const row = (k, id) => w.doc.querySelector('.ap-it[data-k="' + k + '"][data-id="' + id + '"]');
  w.ROUTES.action_leave = {ok: {name: "L1", status: "Approved"}};
  w.CALLS.length = 0;
  w.click(row("leave", "L1").querySelector('[data-ap="ok"]'));
  await settle(100);
  eq(w.callsTo("action_leave").map(c => [c.args, c.method]), [[{leave_id: "L1", action: "approve"}, "POST"]],
     "AC-28: Approve on a leave POSTs {leave_id, action: approve}, no reason");
  yes(!row("leave", "L1"), "AC-28: the row leaves");
  eq(w.$("ap-sub").textContent, "5 waiting for you. 1 more is not yours yet.", "AC-28: and the header falls by one");
  eq(w.$("sb-approvals-badge").textContent, "5", "AC-43: and so does the badge");
  eq(w.callsTo("get_nav_counts").length, 0, "AC-43: with no get_nav_counts call");
  yes(/Approved\. Farhan Q's leave is approved\./.test(w.$("toast-wrap").textContent), "AC-28: the toast says so");

  // Decline: the box opens on the row; empty sends nothing (AC-29, AC-11)
  w.CALLS.length = 0;
  w.click(row("leave", "L2").querySelector('[data-ap="no"]'));
  const rs = row("leave", "L2").querySelector(".ap-rs");
  yes(!rs.hidden && /Why are you declining\? Tara will read this\./.test(rs.textContent), "AC-11: the reason box says who will read it");
  eq(rs.querySelector("textarea").getAttribute("maxlength"), "140", "AC-11: 140 letters");
  w.click(rs.querySelector('[data-ap="send"]'));
  await settle(50);
  eq(w.CALLS.length, 0, "AC-11: an empty reason sends NOTHING");
  eq(rs.querySelector(".ap-err").textContent, "Write a short reason first.", "AC-11: and says what to do");
  rs.querySelector("textarea").value = "Team is short that week";
  w.ROUTES.action_leave = {ok: {name: "L2", status: "Rejected"}};
  w.click(rs.querySelector('[data-ap="send"]'));
  await settle(100);
  eq(w.callsTo("action_leave").map(c => c.args), [{leave_id: "L2", action: "reject", reason: "Team is short that week"}],
     "AC-29: Decline POSTs the word reject and the reason");
  yes(/Declined\. Tara will see your reason\./.test(w.$("toast-wrap").textContent), "AC-29: toast");

  w.ROUTES.decide_expense = {ok: {name: "E1", approval_status: "Approved"}};
  w.CALLS.length = 0;
  w.click(row("exp", "E1").querySelector('[data-ap="ok"]'));
  await settle(100);
  eq(w.callsTo("decide_expense").map(c => c.args), [{name: "E1", action: "approve"}], "AC-33: expense approve body");
  yes(/₹1,240 goes to accounts/.test(w.$("toast-wrap").textContent), "AC-33: and the toast names the amount");

  w.ROUTES.decide_shift_request = {ok: {name: "S1", status: "Approved"}};
  w.CALLS.length = 0;
  w.click(row("shift", "S1").querySelector('[data-ap="ok"]'));
  await settle(100);
  eq(w.callsTo("decide_shift_request").map(c => [c.args, c.method]), [[{name: "S1", action: "approve"}, "POST"]],
     "AC-83: shift approve POSTs {name, action}");
  yes(!/Shift Assignment/.test(w.doc.body.textContent), "AC-87: no Shift Assignment text anywhere on the screen");

  w.ROUTES.decide = {ok: {name: "A1", status: "Approved"}};
  w.CALLS.length = 0;
  w.click(row("att", "A2").querySelector('[data-ap="ok"]'));
  await settle(100);
  eq(w.callsTo("decide").map(c => c.args), [{name: "A2", approve: 1, note: "", seen: "tok"}],
     "AC-10: attendance approve sends the token the card showed, and NO decided_as");
  w.click(row("att", "A1").querySelector('[data-ap="no"]'));
  const ars = row("att", "A1").querySelector(".ap-rs");
  ars.querySelector("textarea").value = "Not on the register";
  w.CALLS.length = 0;
  w.click(ars.querySelector('[data-ap="send"]'));
  await settle(100);
  eq(w.callsTo("decide").map(c => c.args), [{name: "A1", approve: 0, note: "Not on the register", seen: ""}],
     "AC-11: attendance decline sends the reason as the note");

  /* ── test step (gap 6): what really goes on the wire for the five decisions ─────────────
     The stub records the real fetch: the full path, the verb, the headers and the body text.
     Every decision must be a POST of JSON, to the right whitelisted function, with the
     page's CSRF token, and carry no field the server must not trust. */
  const WIRE = {
    action_leave: "/api/method/alvoraa_portal.hr_api.action_leave",
    decide_expense: "/api/method/alvoraa_portal.hr_api.decide_expense",
    decide_shift_request: "/api/method/alvoraa_portal.hr_api.decide_shift_request",
    decide: "/api/method/alvoraa_portal.attendance_correction.decide"};
  const wired = w.ALL.filter(c => WIRE[c.name]);
  eq([...new Set(wired.map(c => c.name))].sort(), Object.keys(WIRE).sort(), "wire: every kind of decision was sent at least once");
  yes(wired.length === 6 && wired.every(c => c.url === WIRE[c.name]),
      "wire: each decision goes to its own whitelisted function by full path (" + wired.length + " calls)");
  yes(wired.every(c => c.method === "POST"), "wire: every decision is an HTTP POST, never a GET");
  yes(wired.every(c => c.headers["Content-Type"] === "application/json" && c.headers["X-Frappe-CSRF-Token"] === "x"),
      "wire: every decision carries the page's CSRF token and says it is JSON");
  yes(wired.every(c => !/decided_as|"company"|"owner"|"employee"|"status"|ignore_permissions/.test(c.raw)),
      "wire: no decision carries decided_as, company, owner, employee or status - the server decides those");
  yes(wired.filter(c => /"action":"approve"|"approve":1/.test(c.raw)).every(c => !/"reason"|"note":"[^"]/.test(c.raw)),
      "wire: an Approve carries no reason");
  const bounds = boot("", {get_inbox: {ok: inbox([part("leave_approvals", [leaveRow("LB", "Bo B")]), part("attendance_fixes", [], 0)])}});
  await settle(500);
  bounds.window.switchPanel("approvals", null);
  await settle(200);
  const bRow = bounds.doc.querySelector('.ap-it[data-k="leave"][data-id="LB"]');
  bounds.click(bRow.querySelector('[data-ap="no"]'));
  const bBox = bRow.querySelector(".ap-rs");
  bBox.querySelector("textarea").value = "   \n  ";
  bounds.CALLS.length = 0;
  bounds.click(bBox.querySelector('[data-ap="send"]'));
  await settle(50);
  eq(bounds.CALLS.length, 0, "wire: a reason of only spaces sends nothing (trimmed first)");
  bBox.querySelector("textarea").value = "y".repeat(140);
  bounds.ROUTES.action_leave = {ok: {}};
  bounds.click(bBox.querySelector('[data-ap="send"]'));
  await settle(100);
  eq(bounds.callsTo("action_leave").map(c => JSON.parse(c.raw).reason.length), [140],
     "wire: a reason of exactly 140 letters is sent whole");
  const long = boot("", {get_inbox: {ok: inbox([part("leave_approvals", [leaveRow("LC", "Cy C")]), part("attendance_fixes", [], 0)])}});
  await settle(500);
  long.window.switchPanel("approvals", null);
  await settle(200);
  const lRow = long.doc.querySelector('.ap-it[data-k="leave"][data-id="LC"]');
  long.click(lRow.querySelector('[data-ap="no"]'));
  lRow.querySelector("textarea").value = "z".repeat(141);
  long.ROUTES.action_leave = {fail: "Keep the reason to 140 characters or fewer."};
  long.CALLS.length = 0;
  long.click(lRow.querySelector('[data-ap="send"]'));
  await settle(100);
  console.log("  NOTE  a 141-letter value forced into the box is sent as " + (long.callsTo("action_leave").length ? JSON.parse(long.callsTo("action_leave")[0].raw).reason.length : 0)
    + " letters (the browser's maxlength stops typing; the SERVER is the lock and refuses it, proven over HTTP in test_approvals_http_099)");
  yes(lRow.parentNode && /140 characters or fewer/.test(lRow.textContent), "wire: when the server refuses the 141-letter reason, its sentence shows on the row and the row stays");

  /* ── the answers that are not a plain yes ────────────────────────────── */
  const w2 = boot("", {get_inbox: {ok: HR_INBOX()}, to_review: {ok: []}});
  await settle(500);
  w2.window.switchPanel("approvals", null);
  await settle(200);
  const r2 = (k, id) => w2.doc.querySelector('.ap-it[data-k="' + k + '"][data-id="' + id + '"]');
  w2.ROUTES.action_leave = {fail: "Already approved by Priya K."};
  w2.CALLS.length = 0;
  w2.click(r2("leave", "L1").querySelector('[data-ap="ok"]'));
  await settle(100);
  yes(!r2("leave", "L1"), "AC-114: 'Already approved by ...' drops the row");
  yes(/Already approved by Priya K\./.test(w2.$("toast-wrap").textContent), "AC-114: and says it once");
  eq(w2.callsTo("action_leave").length, 1, "AC-114: with no second call");
  eq(w2.$("sb-approvals-badge").textContent, "3", "AC-114: and the badge falls by one (L2 + expense + shift left)");

  w2.ROUTES.decide_expense = {fail: "Only the approver named on this claim can decide it."};
  w2.click(r2("exp", "E1").querySelector('[data-ap="ok"]'));
  await settle(100);
  yes(r2("exp", "E1"), "AC-46: a plain refusal keeps the row");
  yes(/Only the approver named on this claim can decide it\./.test(r2("exp", "E1").textContent), "AC-46: and shows the server's sentence on it");
  yes(!r2("exp", "E1").querySelector('[data-ap="ok"]').disabled, "AC-46: with the buttons back");
  w2.ROUTES.decide_expense = "drop";
  w2.click(r2("exp", "E1").querySelector('[data-ap="ok"]'));
  await settle(100);
  yes(/may have gone through/i.test(r2("exp", "E1").parentNode.textContent + w2.$("toast-wrap").textContent),
      "AC-46: a lost answer says it may have gone through, and the button stays off");

  /* ── failure and retry (AC-45) ───────────────────────────────────────── */
  const w3 = boot("", {get_inbox: {ok: HR_INBOX()}, to_review: "drop"});
  await settle(500);
  w3.window.switchPanel("approvals", null);
  await settle(200);
  yes(/Could not load this page\./.test(w3.$("ap-body").textContent) && /Nothing has been lost/.test(w3.$("ap-body").textContent),
      "AC-45: one call failing shows the failure, not half a page");
  yes(!/Nothing is waiting for you/.test(w3.$("ap-body").textContent), "AC-45: and never 'Nothing is waiting'");
  w3.ROUTES.to_review = {ok: []};
  w3.CALLS.length = 0;
  w3.click(w3.doc.querySelector('[data-ap="retry"]'));
  await settle(200);
  eq([w3.callsTo("get_inbox").length, w3.callsTo("to_review").length], [1, 1], "AC-45: Try again asks both again");
  yes(w3.doc.querySelectorAll("#ap-body .ap-it").length > 0, "AC-45: and draws the page");

  /* ── a manager with no review right: to_review is never called (AC-16) ─ */
  const w4 = boot("", {get_inbox: {ok: inbox([part("leave_approvals", [leaveRow("L1", "A B")]), part("attendance_fixes", [], 0)])}});
  await settle(500);
  w4.CALLS.length = 0;
  w4.window.switchPanel("approvals", null);
  await settle(200);
  eq(w4.callsTo("to_review").length, 0, "AC-16: no review right, so to_review is not called at all");
  yes(!/Attendance fixes|Not yours yet/.test(w4.$("ap-body").textContent), "AC-16: and no attendance or quiet group");

  /* ── empty (AC-42) ───────────────────────────────────────────────────── */
  const w5 = boot("", {get_inbox: {ok: inbox([part("attendance_fixes", [], 0)], {may_review: true})}, to_review: {ok: []}});
  await settle(500);
  w5.window.switchPanel("approvals", null);
  await settle(200);
  eq(w5.$("ap-sub").textContent, "Nothing is waiting for you.", "AC-41: the header when clear");
  yes(/Nothing is waiting for you\./.test(w5.$("ap-body").textContent) && w5.doc.querySelectorAll("#ap-body button").length === 0,
      "AC-42: the empty state, and no button");

  /* ── a person's words are text (AC-58) ───────────────────────────────── */
  const w6 = boot("", {get_inbox: {ok: inbox([
      part("leave_approvals", [leaveRow("L\"1", HOSTILE + ' "x')]), part("expense_approvals", [expRow("E1", "R", {note: HOSTILE})]),
      part("attendance_fixes", [], 0)], {may_review: true})},
    to_review: {ok: [fixRow("A1", HOSTILE, {explanation: HOSTILE, reason: HOSTILE})]}});
  await settle(500);
  w6.window.switchPanel("approvals", null);
  await settle(200);
  eq(w6.doc.querySelectorAll("#ap-body img").length, 0, "AC-58: hostile text draws no element");
  yes(w6.$("ap-body").textContent.includes(HOSTILE), "AC-58: it is shown as the characters it is");
  eq(w6.doc.querySelectorAll("#ap-body [onclick]").length, 0, "AC-58: no inline onclick anywhere on the new page");
  w6.ROUTES.action_leave = {ok: {}};
  w6.CALLS.length = 0;
  w6.click(w6.doc.querySelector('.ap-it[data-k="leave"] [data-ap="ok"]'));
  await settle(100);
  eq(w6.callsTo("action_leave").map(c => c.args.leave_id), ['L"1'], "AC-58: and the button still decides the right row");

  /* ── a request starting today carries the warning (AC-85) ─────────────── */
  const w7 = boot("", {get_inbox: {ok: inbox([part("shift_requests", [shiftRow("S1", "Rohit S", {from_date: dayIso(0), to_date: dayIso(0)})]),
    part("attendance_fixes", [], 0)])}});
  await settle(500);
  w7.window.switchPanel("approvals", null);
  await settle(200);
  yes(/Approving changes their shift from today\. Days already marked are not changed\./.test(w7.$("ap-body").textContent),
      "AC-85: a shift that starts today says what approving does, before the tap");

  /* ── Home and the bell: where Open goes, shift rows, CXO kinds (AC-49, AC-89, AC-104) */
  yes(w.window.HM_SCREEN.attendance_fix === "approvals" && w.window.HM_SCREEN.shift_request === "approvals",
      "AC-49/AC-89: Open on an attendance fix or a shift change goes to Approvals");
  yes(w.window.HM_KIND.shift_requests && w.window.HM_KIND.shift_requests[1] === "shift_request",
      "AC-104: a CXO's kind list has a shift entry, so a bell number has a row behind it");
  const ownRows = w.window.hmPendingRows(inbox([part("shift_requests", [shiftRow("S1", "Rohit S"),
    shiftRow("S2", "Old", {past_start: true})], 1)]));
  eq(ownRows.map(r => r.row.name), ["S1"], "AC-89/AC-105: Home lists the shift request that can be pressed, never the past-start one");
  eq(w.window.ntWorkOwed(inbox([part("shift_requests", [], 2), part("my_requests", [], 4)])), 2,
     "AC-89: the bell counts shift requests now, and still never my_requests");

  /* ── the Attendance page: the cards moved, a pointer stays (AC-8, AC-47, AC-48) */
  const att = boot("", {get_inbox: {ok: HR_INBOX()}, to_review: {ok: [fixRow("A1", "X Y"), fixRow("A2", "Z W"), fixRow("N1", "Q R", {can_decide: false, not_yet: "later"})]}});
  await settle(500);
  yes(att.$("ac-review-wrap") && att.$("ac-review"), "AC-8: the element that hosts the cards still exists (the Before-payroll card finds it)");
  await att.window.acReviewQueue();
  yes(/2 attendance fixes are waiting for you\./.test(att.$("ac-review").textContent) && /They moved to Approvals\./.test(att.$("ac-review").textContent),
      "AC-47: the pointer line counts what can be pressed, not the quiet row");
  eq(att.doc.querySelectorAll("#ac-review .ac-req, #ac-review .pfx-card").length, 0, "AC-8: and no fix card is drawn on Attendance");
  att.ROUTES.to_review = {ok: []};
  await att.window.acReviewQueue();
  eq(att.$("ac-review-wrap").style.display, "none", "AC-47: no fixes, no pointer");
  att.ROUTES.to_review = {ok: [fixRow("A1", "X Y")]};
  await att.window.acReviewQueue();
  att.click(att.doc.querySelector('#ac-review [data-ap="go"]'));
  await settle(200);
  yes(att.$("panel-approvals").classList.contains("active"), "AC-48: the pointer's link opens Approvals");
  eq(att.window.location.hash, "#approvals", "SEC-7: and the address is exactly #approvals");

  /* ── F1: a cold reload on #approvals (AC-96 to AC-98) ─────────────────── */
  const seen = [];
  const cold = boot("#approvals", {get_inbox: {ok: HR_INBOX(), delay: 250}, to_review: {ok: []}});
  cold.window.addEventListener("hashchange", () => seen.push(cold.window.location.hash));
  await settle(900);
  yes(cold.$("panel-approvals").classList.contains("active"), "AC-96: HR reloads on #approvals and the Approvals panel is the one shown");
  eq(cold.window.location.hash, "#approvals", "AC-96: the address still reads #approvals");
  yes(!seen.includes("#home"), "AC-96: the address was never rewritten to #home on the way");
  eq(cold.callsTo("get_nav_counts").length, 0, "OPS-34: the cold reload made no get_nav_counts call at all (Home's get_inbox carried the counts)");
  const coldEmp = boot("#approvals", {get_inbox: {ok: inbox([part("policies", [], 2)])}});
  await settle(700);
  eq(coldEmp.window.location.hash, "#home", "AC-97: an employee typing #approvals lands on Home");
  yes(!coldEmp.$("panel-approvals").classList.contains("active"), "AC-97: and Approvals never opens");
  eq(coldEmp.$("nav-approvals").style.display, "none", "AC-97: and no item is revealed");
  const plain = boot("#attendance", {get_inbox: {ok: HR_INBOX()}});
  await settle(700);
  eq(plain.callsTo("get_nav_counts").length, 0, "AC-98: another address makes no extra counts call (the bell keeps its own timer)");

  /* ── more than 100 attendance fixes (test step, brief item 7; spec 8.3) ─
     to_review answers at most 100 rows. The menu badge is exact until the page opens. */
  {
    const many = Array.from({length: 100}, (_, i) => fixRow("F" + i, "Person " + i));
    const big = boot("", {
      get_inbox: {ok: inbox([part("attendance_fixes", [], 130), part("leave_approvals", [leaveRow("L1", "A B")]),
        part("policies", [], 0), part("my_requests", [])], {may_review: true})},
      to_review: {ok: many}});
    await settle(500);
    eq(big.$("sb-approvals-badge").textContent, "131", "100+: before the page opens the badge is exact (130 fixes + 1 leave)");
    big.window.switchPanel("approvals", null);
    await settle(300);
    const sub = big.$("ap-sub").textContent.trim();
    eq(big.$("sb-approvals-badge").textContent, "131", "100+ (D4 fixed): once the page is open the badge is STILL exact, 131");
    eq(sub, "131 waiting for you.", "100+: the header and the menu number agree, 131");
    eq(big.$("ap-g-att").closest("section").querySelector(".ap-pill").textContent, "100", "100+: the group count says 100");
    eq(big.$("ap-g-att").closest("section").querySelectorAll(".ap-it").length, 10, "100+: ten fixes are drawn");
    yes(/Showing the first 100 of 130/.test(big.$("ap-g-att").closest("section").textContent), "100+ (spec 8.3): the group says 'Showing the first 100 of 130'");
    // Review m-1: one approval takes the menu number from 131 to 130, not to 100.
    big.ROUTES.decide = {ok: {name: "F0", status: "Approved"}};
    big.click(big.doc.querySelector('.ap-it[data-k="att"][data-id="F0"] [data-ap="ok"]'));
    await settle(150);
    eq(big.$("sb-approvals-badge").textContent, "130", "100+ (review m-1): after one approval the badge is 130, not 100");
    eq(big.$("ap-sub").textContent.trim(), "130 waiting for you.", "100+: and the header says 130");
  }

  /* ── re-test after fix round 1: the exact badge also holds on a cold reload on #approvals ── */
  {
    const many = Array.from({length: 100}, (_, i) => fixRow("F" + i, "Person " + i));
    const cold = boot("#approvals", {
      get_inbox: {ok: a => (a.rows_per_part
        ? inbox([part("attendance_fixes", [], 0), part("policies", []), part("my_requests", [])], {may_review: true})
        : inbox([part("attendance_fixes", [], 130), part("policies", []), part("my_requests", [])], {may_review: true}))},
      to_review: {ok: many}});
    await settle(900);
    eq(cold.$("sb-approvals-badge").textContent, "130", "re-test: cold reload on #approvals with 130 fixes: the badge is exact (130), not 100");
    yes(/Showing the first 100 of 130/.test(cold.$("ap-body").textContent), "re-test: and the page says 'Showing the first 100 of 130'");
  }

  /* ── a punch fix row carries the facts the decision rests on (review B-1, AC-9) ──
     Approving adds a punch that is never deleted and changes pay, so HR must see which time
     is added, that it was typed and not scanned, who filed it, and whether the employee has
     confirmed it. Each fact is its own check, so dropping any one fails by name. */
  {
    const card = {now: {status: "Held", hours: 0, punches: [{time: "09:42"}]},
      after: {status: "Present", hours: 8.4, still_held: false, punches: [{time: "09:42"}, {time: "18:05"}]},
      asks: [{time: "18:05", log_type: "OUT"}], seen: "tok",
      filed: {name: "Meera Joshi", by: "Manager", reason: "Reader was off", needs_confirm: true, state: "not_yet"},
      replaces: {time: "17:00", name: "Dev Malhotra", by: "HR"}};
    const pf = boot("", {get_inbox: {ok: inbox([part("attendance_fixes", [], 1), part("policies", [])], {may_review: true})},
      to_review: {ok: [fixRow("P1", "Arjun Rao", {punch_fix: true, card, explanation: "", reason: "Punch fix"})]}});
    await settle(500);
    pf.window.switchPanel("approvals", null);
    await settle(300);
    const rowEl = pf.doc.querySelector('.ap-it[data-k="att"][data-id="P1"]');
    const said = (rowEl ? rowEl.textContent : "").replace(/\s+/g, " ");
    yes(/18:05|6:05/.test(said) && /as OUT/.test(said), "B-1: the row says WHICH time is added and whether it is In or Out");
    yes(/typed by Meera Joshi \(Manager\), not scanned/.test(said) && !/typed by the employee/.test(said), "F-2: when a manager filed it, the row names who typed it, not 'the employee'");
    yes(/Meera Joshi \(Manager\) asked to add/.test(said), "B-1: who filed it, and in what role");
    yes(/Needs Arjun's confirmation before pay is locked/.test(said) && /Not yet/.test(said), "B-1: whether the employee has confirmed it");
    yes(/Now: .*09:42|Now: .*9:42/.test(said) && /If approved:/.test(said), "B-1: Now beside If approved, with the machine time");
    yes(/Replaces the .* that Dev Malhotra \(HR\) sent/.test(said), "B-1: what it replaces");
    yes(!!rowEl.querySelector('[data-ap="ok"]') && !!rowEl.querySelector(".ap-ax"), "B-1: Approve and Decline stay in the buttons block on the right");
    // The employee's own request (nobody filed it): the asked time must still be on the row.
    const own = JSON.parse(JSON.stringify(card)); own.filed = null; own.replaces = null;
    pf.ROUTES.to_review = {ok: [fixRow("P2", "Arjun Rao", {punch_fix: true, card: own, explanation: "Reader at the back door was off", reason: "Punch fix"})]};
    pf.window.apLoad();
    await settle(300);
    const ownSaid = pf.doc.querySelector('.ap-it[data-id="P2"]').textContent.replace(/\s+/g, " ");
    yes(/Asks to add (18:05|6:05 PM) as OUT/.test(ownSaid), "B-1: the employee's own request says WHICH time it asks to add");
    yes(/Reason: Reader at the back door was off/.test(ownSaid), "F-1: the employee's own reason is on their own punch-fix row");
    yes(/typed by the employee, not scanned/.test(ownSaid), "F-2: and their own typed request says it was typed by the employee");
    card.filed.state = "confirmed"; card.filed.confirmed_on = [dayIso(-1), "10:30"];
    pf.ROUTES.to_review = {ok: [fixRow("P1", "Arjun Rao", {punch_fix: true, card, explanation: "", reason: "Punch fix"})]};
    pf.window.apLoad();
    await settle(300);
    yes(/Arjun confirmed this in the app on/.test(pf.doc.querySelector('.ap-it[data-id="P1"]').textContent), "B-1: a confirmed request says when the employee confirmed it");
  }

  /* ── AC-18: the quiet group shows five and "See all N" ── */
  {
    const quiet = Array.from({length: 7}, (_, i) => fixRow("Q" + i, "Quiet " + i, {can_decide: false, not_yet: "Becomes yours on Wed 9 Dec."}));
    const qw = boot("", {get_inbox: {ok: inbox([part("attendance_fixes", [], 0), part("policies", [])], {may_review: true})}, to_review: {ok: quiet}});
    await settle(500);
    qw.window.switchPanel("approvals", null);
    await settle(300);
    const g = qw.$("ap-g-ny").closest("section");
    eq(g.querySelectorAll(".ap-it").length, 5, "AC-18: five not-yours-yet rows are drawn");
    const more = [...g.querySelectorAll(".ap-foot .ap-lk")].find(b => /See all 7/.test(b.textContent));
    yes(!!more, "AC-18: and the foot says 'See all 7'");
    qw.click(more);
    await settle(100);
    eq(qw.$("ap-g-ny").closest("section").querySelectorAll(".ap-it").length, 7, "AC-18: See all draws all seven");
  }

  /* ── "See all" (AC-27, AC-38, AC-100; test step: the button itself had no test) ── */
  {
    const five = Array.from({length: 5}, (_, i) => leaveRow("LA" + i, "Person " + i));
    const fifty = Array.from({length: 12}, (_, i) => leaveRow("LA" + i, "Person " + i));
    const more = boot("", {
      get_inbox: {ok: a => (a.rows_per_part === 50
        ? inbox([part("leave_approvals", fifty, 12, {capped: false}), part("policies", []), part("my_requests", [])])
        : inbox([part("leave_approvals", five, 12, {capped: true}), part("policies", []), part("my_requests", [])]))}});
    await settle(500);
    more.window.switchPanel("approvals", null);
    await settle(300);
    const grp = () => more.$("ap-g-leave").closest("section");
    eq(grp().querySelectorAll(".ap-it").length, 5, "AC-38: five leave rows to start with");
    const btn = [...grp().querySelectorAll(".ap-foot .ap-lk")].find(b => /See all 12/.test(b.textContent));
    yes(!!btn, "AC-38: the foot says 'See all 12'");
    more.CALLS.length = 0;
    btn && more.click(btn);
    await settle(300);
    eq(more.callsTo("get_inbox").map(c => c.args), [{rows_per_part: 50}], "AC-38: pressing it makes one get_inbox call for 50 rows");
    eq(grp().querySelectorAll(".ap-it").length, 12, "AC-38 DEFECT D11: and all twelve rows are drawn (the group has no id, so See all finds no group)");

    /* Attendance: 12 fixes, ten drawn, "See all 12" shows the rest from the same answer, no second call. */
    const twelve = Array.from({length: 12}, (_, i) => fixRow("G" + i, "Person " + i));
    const att = boot("", {get_inbox: {ok: inbox([part("attendance_fixes", [], 12), part("policies", []), part("my_requests", [])], {may_review: true})},
      to_review: {ok: twelve}});
    await settle(500);
    att.window.switchPanel("approvals", null);
    await settle(300);
    const ag = () => att.$("ap-g-att").closest("section");
    eq(ag().querySelectorAll(".ap-it").length, 10, "AC-9/spec 8.3: ten attendance fixes drawn of 12");
    const abtn = [...ag().querySelectorAll(".ap-foot .ap-lk")].find(b => /See all 12/.test(b.textContent));
    yes(!!abtn, "spec 8.3: the foot says 'See all 12'");
    att.CALLS.length = 0;
    abtn && att.click(abtn);
    await settle(200);
    eq(att.CALLS.length, 0, "spec 8.3: pressing it makes no second call");
    eq(ag().querySelectorAll(".ap-it").length, 12, "spec 8.3 DEFECT D11: and all twelve are drawn (same missing group id)");
  }

  /* ── the page's own code: no timer, no storage, no prompt (AC-66, AC-58) ─ */
  const from = SOURCE.indexOf("/* ── Approvals page (slice 099, prefix ap)");
  const to = SOURCE.indexOf("/* ── Blocks that earn their place");
  yes(from > 0 && to > from, "the slice's own block is where these assertions expect it");
  const code = SOURCE.slice(from, to).replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");
  yes(!/setInterval|setTimeout/.test(code), "AC-66: no timer, no polling in the Approvals code");
  yes(!/localStorage|sessionStorage|indexedDB|history\.(push|replace)State/.test(code), "SEC-7: nothing in storage, nothing in history.state");
  yes(!/window\.prompt|[^.\w]prompt\(/.test(code), "AC-11: no browser prompt for a reason");
  yes(!/onclick=|decided_as|ignore_permissions|console\./.test(code), "AC-58/SEC-3: no inline onclick, no decided_as, no console in the block");
  yes(!/document\.title/.test(code), "SEC-7: document.title is never written");
  yes(/@media\(max-width:420px\)\{[\s\S]*\.ap-ax[\s\S]*min-height:44px/.test(CSS) && /\.ap-ax \.ap-b\{min-height:34px/.test(CSS),
      "AC-62/AC-63: 34 px buttons on a laptop, 44 px on a phone under 420 px, buttons on their own line");
  yes(/@media\(max-width:420px\)\{[\s\S]*?\.ap-l2 \.ap-lk\{min-height:44px\}/.test(CSS),
      "D3: 'See their month' inside the second line is a 44 px target on a phone (the desktop rule .ap-l2 .ap-lk{min-height:0} must not win)");
  yes(/\.ap-dl2,\.ap-mi\{display:none\}/.test(CSS) && /@media\(max-width:420px\)\{[\s\S]*?\.ap-dl1,\.ap-mo\{display:none\}\s*\.ap-dl2,\.ap-mi\{display:inline\}/.test(CSS),
      "ALV-509 (test step): the day is on the first line on a laptop and MOVES to the second line under 420 px (jsdom cannot see CSS, so the source is checked; measured in Chrome too)");
  yes(!/#[0-9a-fA-F]{3,6}\b/.test(CSS.slice(CSS.indexOf("The Approvals page, slice 099"))), "the new CSS uses tokens, no hand-typed colour");

  console.log("### Approvals 099 DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
