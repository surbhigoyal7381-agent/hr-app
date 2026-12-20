/* Slice 188: the marks and the waive-off screens, driven in jsdom against the real page and the real portal.js
   and waiver.js. The server is a stub; the markup, the script and what is SENT are real.

   Pin tests (a bad merge that drops the feature fails by name):
     - a tenant with no `waivers` key shows no marks and no button
     - an unjudged day shows nothing; an ordinary absent day shows its red and no button; a green is shown, not waivable
     - the form sends exactly {employee, date, reason, file_id}; no reason or no file sends nothing and says why
     - the server's own refusal is shown word for word and the typed words stay; offline keeps them and says Try again
     - withdraw asks first, then sends {name}
     - the approver cannot approve before pressing View and ticking; Decline needs a reason; what decide_waiver gets
     - a hostile reason is text, never markup
     - the Approvals page has a Waive-off requests group and its Open button opens the card

   Run: node alvoraa_portal/tests/portal_waiver_188_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const fs = require("fs");
const path = require("path");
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
      w.URL.createObjectURL = () => "blob:proof";
      w.URL.revokeObjectURL = () => {};
      w.fetch = (url, opts) => {
        const name = method(url);
        if (name === "open_evidence") {
          /* The file itself comes back as bytes, never as a url (081). */
          world.CALLS.push({name, args: JSON.parse(opts.body), method: "POST"});
          return Promise.resolve({ok: true, status: 200, headers: {get: () => 'attachment; filename="proof.png"'},
                                  blob: () => Promise.resolve({type: "image/png"})});
        }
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



const day = (date, extra) => Object.assign({date, weekday: "Thursday", attendance: "ATT-" + date, status: "Absent", state: "marked", in_time: "", out_time: "",
  hours: 0, future: false, held: false}, extra || {});
const mine = (waivers, days) => ({employee: "EMP-ME", employee_name: "Me Myself", is_self: true, can_request: true, hold_on: false,
  year: 2026, month: 12, tolerance_mins: 30,
  totals: {present: 1, hours_worked: 8, short_days: 0, held: 0, missing_punches: 0, late_days: 0, leave: 0},
  days: days, waivers: waivers});
const ASK = {ok: true, last_day: "2026-12-31", as: "Employee", approver: "Asha Approver"};
const WV = days => ({days, totals: {reds: 2, quarters: 1, greens: 1, waived_days: 0}, free_reds: 1, can_raise: true, as: "Employee", approver: "Asha Approver"});
const DAYS = [day("2026-12-10"), day("2026-12-09"), day("2026-12-08"), day("2026-12-07")];
const MARKS = {
  "2026-12-10": {reds: 1, quarters: 1, greens: 0, ask: ASK},
  "2026-12-08": {reds: 1, quarters: 0, greens: 0},
  "2026-12-07": {reds: 0, quarters: 0, greens: 1, ask: {why: "green"}}};

const paint = (w, data) => { w.window.acState.data = data; w.window.acState.open = null; w.window.acPaint(); };
const openDay = async (w, date) => { w.window.acOpenDay(date); await settle(30); };
const panel = w => { const p = w.doc.querySelector(".aco-panel") || w.doc.querySelector(".ac-detail"); return p ? p.textContent.replace(/\s+/g, " ") : ""; };
const fillForm = (w, reason, file) => {
  w.$("wv-reason").value = reason;
  w.$("wv-reason").dispatchEvent(new w.window.Event("input", {bubbles: true}));
  if (file) { const st = w.window.EV["wv-file"]; st.fileId = file; w.window.evPaint("wv-file", "attached"); }
};

(async () => {
  const w = boot("", {get_inbox: {ok: {total: 0, parts: []}}, reasons: {ok: []}});
  await settle(400);
  w.window.acState.reasons = [];

  /* ── a tenant with no pay rule set: no `waivers` key, nothing drawn ──── */
  paint(w, mine(undefined, DAYS));
  yes(!w.$("wv-mline") && !w.doc.querySelector(".wv-mk"), "no rule set: no month line and no marks anywhere");
  await openDay(w, "2026-12-10");
  yes(!/Ask to waive|Marks on this day/.test(panel(w)) && !w.doc.querySelector("[data-wv]"), "no rule set: no waive-off button in the day panel");

  /* ── the marks ──────────────────────────────────────────────────────── */
  paint(w, mine(WV(MARKS), DAYS));
  yes(w.$("wv-mline") && /2 reds/.test(w.$("wv-mline").textContent) && /1 quarter lost/.test(w.$("wv-mline").textContent), "the month line counts the reds and the quarter");
  const rowOf = d => [...w.doc.querySelectorAll(".aco-tbl tbody tr")].find(r => r.textContent.indexOf(d) >= 0);
  const cells = d => { const r = [...w.doc.querySelectorAll(".aco-tbl tbody tr")]; return r; };
  eq(w.doc.querySelectorAll(".aco-tbl tbody tr").length, 4, "four days in the table");
  const marks = [...w.doc.querySelectorAll(".aco-tbl tbody tr")].map(r => r.querySelectorAll("td")[4].textContent.replace(/\s+/g, " ").trim());
  eq(marks, ["\u2713 1 green", "\u25cf 1 red", "", "\u25cf 1 red\u25d4 1 quarter lost"], "marks per day, newest last: green; ordinary absent red; unjudged none; red and quarter");

  await openDay(w, "2026-12-08");
  yes(/Marks on this day/.test(panel(w)) && !w.doc.querySelector('[data-wv="ask"]'), "an ordinary absent day shows its red and no waive-off button");
  await openDay(w, "2026-12-08");
  await openDay(w, "2026-12-09");
  yes(!/Marks on this day/.test(panel(w)) && !w.doc.querySelector("[data-wv]"), "an unjudged day shows no marks and no button");
  await openDay(w, "2026-12-09");
  await openDay(w, "2026-12-07");
  yes(/Green marks cannot be waived/.test(panel(w)) && /Nothing to waive on this day/.test(panel(w)) && !w.doc.querySelector('[data-wv="ask"]'),
      "a green day is shown and cannot be waived");
  await openDay(w, "2026-12-07");

  /* ── the form, and what it sends ────────────────────────────────────── */
  await openDay(w, "2026-12-10");
  yes(/Ask Asha Approver to waive it/.test(panel(w)) && w.doc.querySelector('[data-wv="ask"]') && w.doc.querySelector('[data-wv="fix"]'),
      "the day asks what is wrong: Fix a punch, or Ask to waive");
  w.click(w.doc.querySelector('[data-wv="ask"]'));
  await settle(50);
  yes(w.$("wv-form") && w.$("wv-reason") && w.$("wv-file"), "the form has a reason box and a proof block");
  yes(w.doc.querySelector('label[for="wv-reason"]'), "the reason box has its label");

  w.click(w.doc.querySelector('[data-wv="send"]'));
  await settle(50);
  eq(w.callsTo("raise_waiver").length, 0, "no reason and no file: nothing is sent");
  yes(/Say in a line what happened\./.test(w.$("wv-err").textContent) && /Proof is needed/.test(w.$("wv-err").textContent), "both gaps are named in words");

  fillForm(w, "Road was closed", null);
  w.click(w.doc.querySelector('[data-wv="send"]'));
  await settle(50);
  eq(w.callsTo("raise_waiver").length, 0, "a reason but no file: nothing is sent");
  yes(/Proof is needed/.test(w.$("wv-err").textContent) && w.$("wv-reason").value === "Road was closed", "the proof gap is named and the typed words stay");

  /* the server refuses: its sentence is shown word for word and the words stay */
  w.ROUTES.raise_waiver = {fail: "The last day to ask for this day was 5 Dec."};
  fillForm(w, HOSTILE + " Road closed", "FILE-1");
  w.click(w.doc.querySelector('[data-wv="send"]'));
  await settle(80);
  eq(w.callsTo("raise_waiver").map(c => [c.args, c.method]),
     [[{employee: "EMP-ME", date: "2026-12-10", reason: HOSTILE + " Road closed", file_id: "FILE-1"}, "POST"]],
     "raise_waiver gets exactly employee, date, reason and file_id");
  yes(w.$("wv-err").textContent === "The last day to ask for this day was 5 Dec." && !w.$("wv-err").hidden, "the server's sentence is shown as it came");
  yes(w.$("wv-reason").value === HOSTILE + " Road closed", "the typed words are kept after a refusal");
  yes(!w.doc.querySelector("[onerror='alert(1)']") && w.$("wv-reason").value.indexOf("<img") === 0, "a hostile reason is text, never markup");

  /* offline: words and file kept, the button says Try again */
  w.ROUTES.raise_waiver = "drop";
  w.CALLS.length = 0;
  w.click(w.doc.querySelector('[data-wv="send"]'));
  await settle(200);
  yes(/Not yet sent\. Your words and your file are kept/.test(w.$("wv-err").textContent), "offline: says it was not sent and that the words are kept");
  eq(w.doc.querySelector('[data-wv="send"]').textContent, "Try again", "offline: the button says Try again");
  yes(w.$("wv-reason").value === HOSTILE + " Road closed" && w.window.evFileId("wv-file") === "FILE-1", "offline: the words and the file are still there");

  /* success: one more send, then the month is asked again */
  w.ROUTES.raise_waiver = {ok: {name: "WV-1"}};
  w.ROUTES.month = {ok: mine(WV(MARKS), DAYS)};
  w.CALLS.length = 0;
  w.click(w.doc.querySelector('[data-wv="send"]'));
  await settle(200);
  eq(w.callsTo("raise_waiver").length, 1, "the retry sends once");
  yes(w.callsTo("month").length >= 1, "after a send the month is asked for again");
  yes(!w.window.wv.state.form, "after a send the form is closed");

  /* ── a waiting request: withdraw asks first ─────────────────────────── */
  const WAIT = Object.assign({}, MARKS, {"2026-12-10": {reds: 1, quarters: 1, greens: 0,
    request: {name: "WV-9", status: "Waiting", readable: true, closed: null, can_withdraw: true, asked_on: "2026-12-11", cutoff: "2026-12-31",
              charged_reds: 1, charged_quarters: 1, mine: true, raised_as: "Employee", reason: "Road closed"}}});
  paint(w, mine(WV(WAIT), DAYS));
  await openDay(w, "2026-12-10");
  yes(/Waiting for the approver/.test(panel(w)) && !w.doc.querySelector('[data-wv="ask"]'), "a waiting request is shown and no second ask is offered");
  w.CALLS.length = 0;
  w.click(w.doc.querySelector('[data-wv="withdraw"]'));
  eq(w.callsTo("withdraw_waiver").length, 0, "the first Withdraw press only asks 'are you sure'");
  yes(/Withdraw this request\?/.test(panel(w)), "the question is shown");
  w.click(w.doc.querySelector('[data-wv="withdraw-keep"]'));
  eq(w.callsTo("withdraw_waiver").length, 0, "Keep waiting sends nothing");
  w.click(w.doc.querySelector('[data-wv="withdraw"]'));
  w.click(w.doc.querySelector('[data-wv="withdraw-go"]'));
  await settle(100);
  eq(w.callsTo("withdraw_waiver").map(c => c.args), [{name: "WV-9"}], "withdraw sends only the request name");

  /* ── the manager sees that it was asked, never the words ────────────── */
  const MGR = Object.assign({}, MARKS, {"2026-12-10": {reds: 1, quarters: 1, greens: 0,
    request: {name: "WV-9", status: "Waiting", readable: false, closed: null, asked_on: "2026-12-11", cutoff: "2026-12-31",
              charged_reds: 1, charged_quarters: 1}}});
  const mdata = mine(WV(MGR), DAYS); mdata.is_self = false; mdata.employee_name = "Tara Team";
  w.window.acState.open = null;
  w.window.acState.data = mdata; w.window.acPaint();
  const rowTxt = w.$("ac-body").textContent;
  yes(/Waiting for the approver/.test(rowTxt), "a manager sees the day is waiting");
  w.window.acState.data = mdata;
  yes(!/Road closed/.test(w.$("ac-body").textContent) && !w.doc.querySelector('[data-evopen="waiver"]'), "the manager gets no reason and no file link");

  /* ── the approver's card ────────────────────────────────────────────── */
  const CARD = {name: "WV-9", employee_name: "Tara Team", attendance_date: "2026-12-10", charged_reds: 1, charged_quarters: 1,
    charged_why: "Late by 40 minutes", raised_by_name: "Tara Team", raised_as: "Employee", asked_on: "2026-12-11", cutoff_date: "2026-12-31",
    reason: HOSTILE + " Road closed", has_file: true, status: "Waiting", closed: null, can_decide: true, opened: false};
  w.ROUTES.waivers = {ok: CARD};
  w.window.wv.openCard({name: "WV-9"});
  await settle(80);
  yes(w.$("wv-sheet") && /Waive-off request/.test(w.$("wv-sheet").textContent) && /Late by 40 minutes/.test(w.$("wv-sheet").textContent), "the card opens with the day and what the engine said");
  yes(!w.doc.querySelector("[onerror='alert(1)']") && w.$("wv-sheet").textContent.indexOf(HOSTILE) >= 0, "the card shows a hostile reason as text");
  w.CALLS.length = 0;
  w.click(w.doc.querySelector('[data-wv="approve"]'));
  await settle(30);
  eq(w.callsTo("decide_waiver").length, 0, "approve before opening the file sends nothing");
  yes(/Open the file first/.test(w.$("wv-card-err").textContent), "and says to open the file first");
  w.click(w.doc.querySelector('[data-wv="view"]'));
  await settle(80);
  eq(w.callsTo("open_evidence").map(c => [c.args.kind, c.args.parent]), [["waiver", "WV-9"]], "View asks the server for that request's file, by kind and parent");
  w.click(w.doc.querySelector('[data-wv="approve"]'));
  await settle(30);
  eq(w.callsTo("decide_waiver").length, 0, "approve with the file opened but the box not ticked sends nothing");
  w.$("wv-tick").checked = true;
  w.ROUTES.decide_waiver = {ok: {}};
  w.click(w.doc.querySelector('[data-wv="approve"]'));
  await settle(80);
  eq(w.callsTo("decide_waiver").map(c => c.args), [{name: "WV-9", approve: 1}], "approve sends the name and approve=1");
  yes(!w.$("wv-sheet"), "the card closes after a decision");

  /* decline needs a reason */
  w.window.wv.openCard({name: "WV-9"});
  await settle(80);
  w.CALLS.length = 0;
  w.click(w.doc.querySelector('[data-wv="decline"]'));
  w.click(w.doc.querySelector('[data-wv="decline-go"]'));
  await settle(30);
  eq(w.callsTo("decide_waiver").length, 0, "decline with no reason sends nothing");
  w.$("wv-why").value = "Punches show you were late";
  w.click(w.doc.querySelector('[data-wv="decline-go"]'));
  await settle(80);
  eq(w.callsTo("decide_waiver").map(c => c.args), [{name: "WV-9", approve: 0, decline_reason: "Punches show you were late"}], "decline sends the name, approve=0 and the reason");

  /* the server says no: its sentence shows inside the card */
  w.window.wv.openCard({name: "WV-9"});
  await settle(80);
  w.click(w.doc.querySelector('[data-wv="view"]')); await settle(80);
  w.$("wv-tick").checked = true;
  w.ROUTES.decide_waiver = {fail: "Pay for this month is already worked out."};
  w.click(w.doc.querySelector('[data-wv="approve"]'));
  await settle(80);
  yes(w.$("wv-sheet") && /Pay for this month is already worked out\./.test(w.$("wv-card-err").textContent), "a server refusal is shown in the card, which stays open");
  w.window.wv.state.card && w.click(w.doc.querySelector('[data-wv="card-close"]'));

  /* ── the Approvals page ─────────────────────────────────────────────── */
  const row = {name: "WV-9", employee_name: "Tara Team", attendance_date: "2026-12-10", charge: "1 red \u00b7 1 quarter lost", cutoff_date: "2026-12-31",
    action: "waiver", waiting_since: "2026-12-11"};
  const w2 = boot("", {get_inbox: {ok: {total: 1, approvals_total: 1, has_employee: true, may_review: true,
    parts: [{key: "waiver_requests", count: 1, rows: [row], shown: 1, cap: 50, capped: false, route: "#approvals", label: ""}]}},
    to_review: {ok: []}, waivers: {ok: CARD}});
  await settle(500);
  w2.window.switchPanel("approvals", null);
  await settle(250);
  const it = w2.doc.querySelector('.ap-it[data-k="wv"]');
  yes(it && /Tara Team/.test(it.textContent) && /1 red/.test(it.textContent), "Approvals has a Waive-off requests row naming the person and the charge");
  yes(it && !/Road closed/.test(it.textContent), "the row never shows the reason");
  w2.click(it.querySelector('[data-ap="wvopen"]'));
  await settle(120);
  yes(w2.$("wv-sheet") && w2.callsTo("waivers").length === 1, "Open reads the request once and opens the card");

  /* ── fix round 2: the person's own waiting request, the raiser's words, HR's record, the approver's rows ── */
  const REQ = (extra) => Object.assign({name: "WV-9", status: "Waiting", readable: true, closed: null, can_withdraw: true, asked_on: "2026-12-11",
    cutoff: "2026-12-31", charged_reds: 1, charged_quarters: 1, mine: true, raised_as: "Employee", reason: "Road closed", by_name: "Tara Team",
    charged_why: "Late by 40 minutes"}, extra || {});
  const withReq = (req, as, approver) => { const v = WV(Object.assign({}, MARKS, {"2026-12-10": {reds: 1, quarters: 1, greens: 0, request: req}}));
    v.as = as; v.approver = approver === undefined ? null : approver; return v; };
  paint(w, mine(withReq(REQ(), "Employee"), DAYS));
  await openDay(w, "2026-12-10");
  yes(/Your reason: \u201cRoad closed\u201d/.test(panel(w)) && w.doc.querySelector('.aco-panel [data-evopen="waiver"][data-name="WV-9"]'),
      "the person's own waiting request shows her reason and a link to her proof");
  await openDay(w, "2026-12-10");

  /* a manager two levels up: the payload has no waived count and no request, so the screen draws no waive-off state */
  const skip = mine(WV(Object.assign({}, MARKS)), DAYS); skip.is_self = false; skip.employee_name = "Tara Team"; skip.waivers.as = "Manager";
  skip.days.forEach(x => { if (x.date === "2026-12-10") x.rules_why = "Late by 40 minutes."; });
  w.window.acState.data = skip; w.window.acState.open = null; w.window.acPaint();
  await openDay(w, "2026-12-10");
  yes(!/waived/i.test(w.$("wv-mline").textContent) && !/Waived|waive-off was/i.test(panel(w).replace(/Ask|Raise a waive-off/g, "")),
      "a skip-level month draws no 'days waived' and no waived state on the day");
  await openDay(w, "2026-12-10");

  /* nobody holds the approver role yet: the person is told to ask HR, and there is no button */
  const noAppr = mine(WV(Object.assign({}, MARKS, {"2026-12-10": {reds: 1, quarters: 1, greens: 0, ask: {why: "no_approver"}}})), DAYS);
  noAppr.waivers.can_raise = false; noAppr.waivers.approver = null;
  paint(w, noAppr);
  await openDay(w, "2026-12-10");
  yes(/Ask HR about this day\./.test(panel(w)) && !w.doc.querySelector("[data-wv]") && /1 red/.test(panel(w)), "no approver yet: the day shows its marks, says to ask HR, and has no waive-off button");
  await openDay(w, "2026-12-10");

  /* a manager raising: the notice names the person; the box says what the raiser may and may not do */
  const mgr = mine(WV(Object.assign({}, MARKS, {"2026-12-10": {reds: 1, quarters: 1, greens: 0, ask: ASK}})), DAYS);
  mgr.is_self = false; mgr.employee_name = "Tara Team"; mgr.waivers.as = "Manager"; mgr.waivers.approver = null;
  w.window.acState.data = mgr; w.window.acState.open = null; w.window.acPaint();
  await openDay(w, "2026-12-10");
  yes(/Tara is in your direct team\./.test(panel(w)) && /The approver decides\./.test(panel(w)), "a manager's box: 'in your direct team', and 'The approver decides.' starts with a capital");
  w.click(w.doc.querySelector('[data-wv="ask"]'));
  await settle(50);
  const notice = () => w.$("wv-file").textContent.replace(/\s+/g, " ");
  yes(/Only you, Tara, the approver and HR can see it\./.test(notice()) && !/Your manager is told you asked/.test(notice()),
      "a raiser's proof notice names the person, and does not say 'Your manager is told you asked'");
  yes(/a gate slip or a note\./.test(notice()) && !/supervisor/.test(notice()), "the raiser's proof line says 'a gate slip or a note', as the prototype draws it");
  yes(/Tara will be told you raised this, and can follow it or withdraw it\. You cannot decide it\./.test(w.$("wv-form").textContent.replace(/\s+/g, " ")),
      "the raiser's line: she will be told, and you cannot decide it");
  w.click(w.doc.querySelector('[data-wv="cancel"]'));
  mgr.waivers.as = "HR";
  w.window.acState.data = mgr; w.window.acState.open = null; w.window.acPaint();
  await openDay(w, "2026-12-10");
  yes(!/in your direct team|in your care/.test(panel(w)), "HR's box does not say the person is in HR's care or direct team");
  w.click(w.doc.querySelector('[data-wv="cancel"]') || w.doc.body);
  await openDay(w, "2026-12-10");

  /* HR's audit record on a waived day, and only HR gets it */
  const waived = REQ({status: "Waived", can_withdraw: false, mine: false, decided_by_name: "Kavita Iyer", decided_on: "2026-12-12", by_name: "Tara Team"});
  const hrData = mine(withReq(waived, "HR"), DAYS); hrData.is_self = false; hrData.employee_name = "Tara Team";
  hrData.waivers.days["2026-12-10"].reds = 0; hrData.waivers.days["2026-12-10"].quarters = 0;      /* what the server stores after the waive-off */
  w.window.acState.data = hrData; w.window.acState.open = null; w.window.acPaint();
  await openDay(w, "2026-12-10");
  const rec = panel(w);
  yes(/Waive-off record \(audit trail\)/.test(rec) && /Raised byTara Team, 11 Dec/.test(rec) && /Charged by the engineLate by 40 minutes/.test(rec)
      && /ReasonRoad closed/.test(rec) && /Approved byKavita Iyer, 12 Dec/.test(rec) && !/box ticked|Verified and approved/.test(rec)
      && /Now on the day0 reds \u00b7 0 quarters lost \(was 1 red \u00b7 1 quarter lost\)/.test(rec) && /Openings are recorded, once a day per person\./.test(rec),
      "HR's waived day carries the audit record with who, why, the proof, who approved and what is on the day now");
  yes(w.doc.querySelector('.ac-detail [data-evopen="waiver"]'), "HR's record has a way to open the proof");
  const live = mine(withReq(waived, "HR", undefined), DAYS); live.is_self = false; live.employee_name = "Tara Team";
  live.waivers.days["2026-12-10"].reds = 1; live.waivers.days["2026-12-10"].quarters = 0;
  w.window.acState.data = live; w.window.acState.open = null; w.window.acPaint();
  await openDay(w, "2026-12-10");
  yes(/Now on the day1 red \u00b7 0 quarters lost \(was 1 red \u00b7 1 quarter lost\)/.test(panel(w)), "HR's record shows the real marks on the day, not a fixed zero");
  const liveRow = [...w.doc.querySelectorAll(".ac-detail .wv-mrow:not(.gone)")].map(e => e.textContent).join("|");
  yes(/1 red/.test(liveRow) && w.doc.querySelector(".ac-detail .wv-mrow.gone"), "a mark that came back after the waive-off is drawn on the day, next to the struck ones");
  await openDay(w, "2026-12-10");
  await openDay(w, "2026-12-10");
  const notHr = mine(withReq(waived, "Manager"), DAYS); notHr.is_self = false;
  w.window.acState.data = notHr; w.window.acState.open = null; w.window.acPaint();
  await openDay(w, "2026-12-10");
  yes(!/audit trail/.test(panel(w)), "a manager does not get HR's audit record");
  await openDay(w, "2026-12-10");

  /* the approver's list: a request about her or raised by her is listed with the reason, and has no Open button */
  const mkRow = (name, who, can, why) => ({name, employee_name: who, attendance_date: "2026-12-10", charge: "1 red", cutoff_date: "2026-12-31",
    action: "waiver", waiting_since: "2026-12-11 09:00:00", can_decide: can, why});
  const w3 = boot("", {get_inbox: {ok: {total: 1, approvals_total: 1, has_employee: true, may_review: true,
    parts: [{key: "waiver_requests", count: 1, shown: 2, cap: 50, capped: false, route: "#approvals", label: "",
      rows: [mkRow("WV-1", "Ravi P.", true, null), mkRow("WV-2", "Kavita I.", false, "This request is about you. You cannot decide it. Someone else must decide it.")]}]}},
    to_review: {ok: []}});
  await settle(500);
  w3.window.switchPanel("approvals", null);
  await settle(250);
  const r1 = w3.doc.querySelector('.ap-it[data-k="wv"][data-id="WV-1"]'), r2 = w3.doc.querySelector('.ap-it[data-k="wv"][data-id="WV-2"]');
  yes(r1 && /^Ravi P\. \u00b7 /.test(r1.textContent) && /1 red/.test(r1.textContent) && /asked 11 Dec/.test(r1.textContent) && /closes /.test(r1.textContent)
      && r1.querySelector('[data-ap="wvopen"]'), "AC-42: the row reads name, day, charge, asked, closes, and has Open");
  yes(r2 && /This request is about you\. You cannot decide it\./.test(r2.textContent) && !r2.querySelector('[data-ap="wvopen"]'),
      "a request about the approver is listed with the reason and no Open button");
  /* Home's "Pending for you" lists what the number counts: a row she cannot decide is on the Approvals page only */
  const homeRows = w3.window.hmPendingRows(w3.window.HM && w3.window.HM.pend ? w3.window.HM.pend : {parts: [{key: "waiver_requests", count: 1,
    rows: [mkRow("WV-1", "Ravi P.", true, null), mkRow("WV-2", "Kavita I.", false, "x")]}]});
  eq(homeRows.length, 1, "Home lists one waive-off row: the one she can decide, the same as the number");
  yes(homeRows[0].title === "Ravi P." && /Waive-off request/.test(homeRows[0].sub) && /10 Dec/.test(homeRows[0].sub) && /1 red/.test(homeRows[0].sub),
      "Home's waive-off row has the person's name, the day and the charge, not 'Your request'");
  eq(w3.window.HM_SCREEN.waiver, "approvals", "a Home waive-off row opens the Approvals page");

  /* an approver with nothing to decide and nothing about her: the empty page speaks of waive-offs, not of "HR decides" */
  const w4 = boot("", {get_inbox: {ok: {total: 0, approvals_total: 0, has_employee: true, may_review: false,
    parts: [{key: "waiver_requests", count: 0, shown: 0, cap: 50, capped: false, route: "#approvals", label: "", rows: []}]}}, to_review: {ok: []},
    manager_queue: {ok: {rows: [], quiet: [], rule: "hr_only"}}});
  await settle(500);
  w4.window.switchPanel("approvals", null);
  await settle(250);
  const emptyTxt = w4.doc.querySelector(".ap-empty") ? w4.doc.querySelector(".ap-empty").textContent : "(no empty box)";
  yes(/Waive-off requests that need you will appear here\./.test(emptyTxt) && !/HR decides attendance fixes/.test(emptyTxt), "a waive-off approver's empty Approvals page does not say HR decides");
  /* and her own request, which she cannot decide, keeps the page from being called empty */
  const w5 = boot("", {get_inbox: {ok: {total: 0, approvals_total: 0, has_employee: true, may_review: false, waiver_open: true,
    parts: [{key: "waiver_requests", count: 0, shown: 1, cap: 50, capped: false, route: "#approvals", label: "",
      rows: [mkRow("WV-2", "Kavita I.", false, "This request is about you. You cannot decide it. Someone else must decide it.")]}]}}, to_review: {ok: []}});
  await settle(500);
  w5.window.switchPanel("approvals", null);
  await settle(250);
  yes(w5.doc.querySelector('.ap-it[data-k="wv"][data-id="WV-2"]') && !w5.doc.querySelector(".ap-empty"), "a request about the approver is still listed when nothing else is waiting");
  yes(w5.callsTo("to_review").length === 0 && w5.callsTo("hr_groups").length === 0, "the page does not ask for the corrections queue of someone who may not review corrections");
  yes(w5.doc.getElementById("nav-approvals") && w5.doc.getElementById("nav-approvals").style.display !== "none", "the Approvals menu item shows for her own open request");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
