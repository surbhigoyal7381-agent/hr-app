/* Slice 175, Option A: HR's two loan reminders on the live Home "Pending for you" card, driven in jsdom against the
   real page and the real portal.js. The server is a stub.

   Pin tests (a bad merge that drops the feature fails by name):
     - a loan_reminders row draws its own sentence, not "Your request"
     - the reminders are in the bell number
     - a tap follows /app/employee-advance/<name> and nothing else
     - a System Manager (the CXO view) still sees the kind, as a count row that opens the oldest

   Run: node alvoraa_portal/tests/portal_loan_reminders_175_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM, VirtualConsole } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want) ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));
const yes = (cond, m) => (cond ? ok(m) : bad(m));

const method = s => String(s).split(".").pop();
const BASE_ROUTES = {get_checkin_status: {ok: {no_employee: 1}}, get_portal_context: {ok: {}},
  get_employee_dashboard: {ok: {no_employee: true}}};
let ROUTES = Object.assign({}, BASE_ROUTES);

/* jsdom cannot navigate. It reports the attempt on the virtual console, which is how a tap that follows a link is seen. */
const NAV = [];
const vc = new VirtualConsole();
vc.on("jsdomError", e => { if (/navigation/i.test(String(e.message))) NAV.push(String(e.message)); });

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc,
  url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const h = ROUTES[method(url)] === undefined ? {ok: {}} : ROUTES[method(url)];
      return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve({message: h.ok})});
    };
    const call = (o) => {
      const h = ROUTES[method(o.method)] === undefined ? {ok: {}} : ROUTES[method(o.method)];
      setTimeout(() => { o.callback && o.callback({message: h.ok}); o.always && o.always({}); }, 0);
      return {status: 200};
    };
    w.frappe = {call, csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint: () => {}};
  },
});
const {window} = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const $ = id => doc.getElementById(id);
const click = el => el.dispatchEvent(new window.MouseEvent("click", {bubbles: true}));
const rowsOf = id => [...$(id).querySelectorAll(".hm-row")];

const LONG = "Ramesh Kumar accepted an advance of ₹5,000, but no deduction was made. Open the request to decide.";
const loanRow = (name, route, title) => ({name, title: title || LONG, action: "open_request", route, waiting_since: "2026-12-10 09:00:00"});
function inbox(parts) {
  return {total: 0, approvals_total: 0, has_employee: true, parts};
}
const part = (key, rows) => ({key, count: rows.length, rows});
const none = ["leave_approvals", "goal_updates", "attendance_fixes", "shift_requests", "policies", "my_requests"].map(k => part(k, []));

async function loadHomeWith(parts) {
  ROUTES = Object.assign({}, BASE_ROUTES, {get_inbox: {ok: inbox(parts)}, notices_feed: {ok: {unread: 0, any: false, items: []}}});
  window.loadHome();
  await settle(120);
}

(async () => {
  await settle(400);
  for (const fn of ["loadHome", "hmPendOpen", "hmPaintPending"]) {
    if (typeof window[fn] !== "function" && fn !== "hmPendOpen") { bad(fn + " is not on the page"); process.exit(1); }
  }

  // ── HR Manager: the row, the words, the bell ──────────────────────────
  await loadHomeWith(none.concat([part("loan_reminders", [loanRow("HR-ADV-2026-00001", "/app/employee-advance/HR-ADV-2026-00001")])]));
  let rows = rowsOf("home-pending-body");
  eq(rows.length, 1, "HR sees the loan reminder on Pending for you");
  yes(rows[0].textContent.includes("Ramesh Kumar accepted an advance of ₹5,000, but no deduction was made."),
      "the row says who, what and what to do, in the server's words");
  yes(!/Your request/.test(rows[0].textContent), "the row is not drawn as 'Your request'");
  yes(/Open/.test(rows[0].querySelector(".hm-go").textContent), "the row says Open");
  eq(rows[0].querySelector(".hm-l1").style.whiteSpace, "normal", "the long sentence wraps instead of being cut off");
  eq($("home-pending-chip").textContent, "1 waiting", "the bell number and the chip count the loan reminder");

  // ── a tap follows only a request address ──────────────────────────────
  NAV.length = 0;
  click(rows[0]);
  yes(NAV.length === 1, "a tap on the row goes to the request (one navigation)");

  for (const bad_route of ["https://evil.example/app/employee-advance/X", "/app/user/Administrator",
                           "/app/employee-advance/X?x=1", "//evil.example/app/employee-advance/X", "javascript:alert(1)"]) {
    await loadHomeWith(none.concat([part("loan_reminders", [loanRow("X", bad_route)])]));
    NAV.length = 0;
    click(rowsOf("home-pending-body")[0]);
    yes(NAV.length === 0, "a tap does not follow <" + bad_route + ">");
  }

  // ── slice 176: the old loans on hold open their list, and only that list address is followed ──
  const LIST = "/app/employee-advance?alvoraa_opening=1&alvoraa_open_batch=B-1&alvoraa_open_signed=0&alvoraa_slip_signed_on=%5B%22is%22%2C%22not+set%22%5D";
  await loadHomeWith(none.concat([part("loan_reminders", [loanRow("B-1", LIST, "12 old loans are on hold until the signed slip is back. Nothing is being deducted from them.")])]));
  NAV.length = 0;
  click(rowsOf("home-pending-body")[0]);
  yes(NAV.length === 1, "176: a tap on the old-loans row opens that batch's list");
  for (const bad_list of ["/app/employee-advance?x=<script>", "/app/user?a=1", "//evil.example/app/employee-advance?a=1"]) {
    await loadHomeWith(none.concat([part("loan_reminders", [loanRow("X", bad_list)])]));
    NAV.length = 0;
    click(rowsOf("home-pending-body")[0]);
    yes(NAV.length === 0, "176: a tap does not follow <" + bad_list + ">");
  }

  // ── a hostile name is text ────────────────────────────────────────────
  await loadHomeWith(none.concat([part("loan_reminders", [loanRow("HR-ADV-9", "/app/employee-advance/HR-ADV-9", "<img src=x onerror=alert(1)> accepted")])]));
  yes(!$("home-pending-body").querySelector("img") && $("home-pending-body").textContent.includes("<img src=x"),
      "a name written as <img onerror> is shown as text");

  // ── CXO (System Manager): a count row that opens the oldest ───────────
  window._roles.is_system_manager = true;
  await loadHomeWith(none.concat([part("loan_reminders", [loanRow("HR-ADV-2026-00002", "/app/employee-advance/HR-ADV-2026-00002"),
                                                           loanRow("HR-ADV-2026-00003", "/app/employee-advance/HR-ADV-2026-00003")])]));
  rows = rowsOf("home-pending-body");
  eq(rows.length, 1, "a System Manager gets one row for the kind");
  yes(/Loans and advances for HR/.test(rows[0].textContent), "the row names the kind");
  NAV.length = 0;
  click(rows[0]);
  yes(NAV.length === 1, "the count row opens the oldest request");
  window._roles.is_system_manager = false;

  // ── Notifications: a capped list names the kind with HR in capitals (review P4) ──
  const many = Array.from({length: 50}, (_, i) => loanRow("HR-ADV-" + i, "/app/employee-advance/HR-ADV-" + i));
  ROUTES = Object.assign({}, BASE_ROUTES, {get_inbox: {ok: inbox(none.concat([{key: "loan_reminders", count: 60, shown: 50, cap: 50, capped: true, rows: many}]))},
                                           notices_feed: {ok: {unread: 0, any: false, items: []}}});
  window.nfOpen();
  await settle(150);
  window.nfSetChip("todo");
  yes(/Showing the first 50 of 60 loans and advances for HR\b/.test(doc.body.textContent), "the capped note says 'for HR', not 'for hr'");

  console.log(`\n### Loan reminders 175 DOM test: ${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})();
