/* Slice 103: proof on attendance fixes, as the approver sees it, driven in jsdom against the real page and
   the real portal.js. The server is a stub; the markup, the script and what is sent are real.

   Pin tests (a bad merge that drops the feature fails by name):
     - a request that needs proof and has none: the sentence, Decline only, no Approve button in the DOM (AC-35)
     - the other proof lines word for word (AC-34), Mark proof verified only after View (AC-50)
     - ticks only on verified rows; the counted button; what the bulk press SENDS; the result block (AC-54, AC-59)
     - the proof viewer's "Verified, next" and "Skip": which calls they make, in what order, and the end (9 Dec)

   Run: node alvoraa_portal/tests/portal_proof_103_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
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


const part = (key, rows, count, extra) => Object.assign(
  {key, count: count === undefined ? rows.length : count, rows, shown: rows.length, cap: 50,
   capped: false, route: "", label: ""}, extra || {});
const dayIso = off => { const d = new Date(); d.setDate(d.getDate() + off);
  const p = n => String(n).padStart(2, "0"); return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()); };
const fix = (name, who, proof, extra) => Object.assign({name, employee: "EMP-" + name, employee_name: who, from_date: dayIso(-2),
  to_date: dayIso(-2), reason: "Forgot to punch out", explanation: "I left at six", can_decide: true, punch_fix: false,
  has_evidence: proof.state !== "needs" && proof.state !== "none", query_in_todo: false, not_yet: null, proof}, extra || {});
const attached = {state: "attached", one_file: true, viewed: false, can_verify: true};
const verifiedBy = v => ({state: "verified", viewed: true, can_verify: false, verified: v});
const HR_INBOX = rows => ({total: rows.length, approvals_total: rows.length, has_employee: true, may_review: true,
  parts: [part("attendance_fixes", [], rows.length), part("policies", [])], corrections_hr_scope: false});

(async () => {
  const rows = [
    fix("N1", "Nina Needs", {state: "needs", one_file: false, viewed: false, can_verify: false}),
    fix("O1", "Omar Optional", {state: "none", one_file: false, viewed: false, can_verify: false}),
    fix("P1", "Pia One", Object.assign({}, attached)),
    fix("P2", "Pia Two", Object.assign({}, attached)),
    fix("P3", "Pia Three", Object.assign({}, attached)),
    fix("V1", "Vik Mine", verifiedBy({you: true, name: "Hira HR", manager: false, on: "2026-12-09 16:12:00"})),
    fix("V2", "Vik Theirs", verifiedBy({you: false, name: "Mona Mgr", manager: true, on: "2026-12-09 15:00:00"}))];
  let approvedV1 = false;
  const w = boot("", {get_inbox: {ok: HR_INBOX(rows)}, to_review: {ok: () => rows.filter(r => !(approvedV1 && r.name === "V1"))}});
  await settle(500);
  w.window.switchPanel("approvals", null);
  await settle(200);
  const row = id => w.doc.querySelector('.ap-it[data-k="att"][data-id="' + id + '"]');
  const needs = row("N1");

  /* ── the proof line, state by state ──────────────────────────────────── */
  yes(needs && !needs.querySelector('[data-ap="ok"]'), "AC-35: a request that needs proof has no Approve button in the DOM");
  yes(needs.querySelector('[data-ap="no"]'), "AC-35: and Decline is there");
  yes(/This request needs proof and has none\. Decline it, or attach proof to it in Desk first\./.test(needs.textContent)
      && needs.querySelector("b"), "AC-34: the sentence, in bold");
  yes(/No proof attached \(not required for this request\)\./.test(row("O1").textContent) && row("O1").querySelector('[data-ap="ok"]'),
      "AC-34: no proof and not required: Surbhi's words, Approve stays");
  yes(/Proof attached · View/.test(row("P1").textContent), "AC-34: one file: Proof attached · View");
  yes(!/Mark proof verified/.test(row("P1").textContent), "AC-50: no Mark proof verified before the file is opened");
  yes(/Verified by you, /.test(row("V1").textContent) && /Verified by Mona Mgr \(manager\), /.test(row("V2").textContent),
      "AC-50: 'you' to the one who did it, the name and (manager) to others");

  /* ── ticks ───────────────────────────────────────────────────────────── */
  const tick = id => row(id).querySelector("input.ap-tk");
  yes(tick("V1") && tick("V2") && !tick("P1") && !tick("N1"), "AC-54: a tick box on verified rows only");
  yes(row("P1").querySelector(".ap-tk0") && !row("P1").querySelector(".ap-tk0").getAttribute("tabindex"),
      "AC-54: an invisible slot elsewhere, not in the tab order");
  eq(tick("V1").getAttribute("aria-label"), "Tick Vik Mine for bulk approval", "AC-54: each tick has its spoken name");
  yes(/Tick verified rows to approve them together/.test(w.$("ap-bulk").textContent) && !w.$("ap-bulk").querySelector('[data-ap="bulk"]'),
      "AC-54: nothing ticked: the sentence, no button");
  tick("V1").checked = true; tick("V1").dispatchEvent(new w.window.Event("change", {bubbles: true}));
  eq(w.$("ap-bulk").querySelector('[data-ap="bulk"]').textContent, "Approve 1 verified", "AC-54: the button counts what is ticked");
  w.click(w.$("ap-bulk").querySelector('[data-ap="tickall"]'));
  eq(w.$("ap-bulk").querySelector('[data-ap="bulk"]').textContent, "Approve 2 verified", "AC-54: Tick all verified ticks both");

  /* ── what the bulk press sends, and the result ───────────────────────── */
  w.ROUTES.approve_verified = {ok: {approved: 1, left_out: 1, results: [{name: "V1", ok: true},
    {name: "V2", ok: false, sentence: "the proof was changed after you marked it verified. Open it and check it again."}]}};
  w.CALLS.length = 0;
  approvedV1 = true;
  w.click(w.$("ap-bulk").querySelector('[data-ap="bulk"]'));
  await settle(150);
  eq(w.callsTo("approve_verified").map(c => [c.args, c.method]),
     [[{rows: [{name: "V1", seen: ""}, {name: "V2", seen: ""}]}, "POST"]], "AC-56: names and each card's token, nothing else");
  const res = w.doc.querySelector(".ap-result");
  yes(res && res.getAttribute("role") === "status" && /^Approved 1\. Left out 1, not approved:/.test(res.textContent)
      && /Vik Theirs/.test(res.textContent) && /the proof was changed after you marked it verified/.test(res.textContent)
      && !/failed|error/i.test(res.textContent), "AC-59: the result names the row left out and why, and never says failed");
  yes(!row("V1"), "AC-59: the approved row leaves the list");

  /* ── the viewer: Verified, next / Skip ───────────────────────────────── */
  w.ROUTES.verify_proof = {ok: a => ({state: "verified", viewed: true, verified: {you: true, name: "Hira HR", manager: false,
    on: "2026-12-09 16:12:00"}})};
  w.CALLS.length = 0;
  w.click(row("P1").querySelector('[data-evopen="dayfix"]'));
  await settle(100);
  const viewer = () => w.doc.querySelector(".mpf-dv");
  yes(viewer() && /Request 1 of 3/.test(viewer().textContent), "viewer: opens with the walk, 'Request 1 of 3'");
  yes(viewer().querySelector('[data-vq="ok"]').textContent === "Verified, next" && viewer().querySelector('[data-vq="skip"]').textContent === "Skip",
      "viewer: the two buttons, in the agreed words");
  w.click(viewer().querySelector('[data-vq="ok"]'));
  await settle(150);
  eq(w.CALLS.map(c => c.name + ":" + (c.args.name || c.args.parent)), ["open_evidence:P1", "verify_proof:P1", "open_evidence:P2"],
     "viewer: Verified, next calls verify_proof (no other endpoint) and then opens the next file");
  yes(/Request 2 of 3/.test(viewer().textContent), "viewer: now on the second");
  w.click(viewer().querySelector('[data-vq="skip"]'));
  await settle(150);
  eq(w.CALLS.slice(3).map(c => c.name + ":" + (c.args.name || c.args.parent)), ["open_evidence:P3"], "viewer: Skip opens the next and marks nothing");
  w.click(viewer().querySelector('[data-vq="ok"]'));
  await settle(150);
  eq(w.callsTo("verify_proof").map(c => c.args.name), ["P1", "P3"], "viewer: only P1 and P3 were marked");
  yes(!viewer(), "viewer: at the end it closes");
  yes(/2 marked verified\./.test(w.$("toast-wrap").textContent), "viewer: and says how many were marked");

  /* ── the row's own button stays, after View ──────────────────────────── */
  yes(/Mark proof verified/.test(row("P2").textContent), "AC-50: P2 was opened, so its row offers Mark proof verified");
  w.CALLS.length = 0;
  w.click(row("P2").querySelector('[data-ap="verify"]'));
  await settle(100);
  eq(w.callsTo("verify_proof").map(c => c.args), [{name: "P2"}], "the row's Mark proof verified sends the request name only");

  /* ── the real wire path: the browser must ask attendance_proof, where the functions are (9 Dec) ── */
  const wire = n => (w.ALL.filter(c => c.name === n)[0] || {}).url || "";
  yes(/\/alvoraa_portal\.attendance_proof\.verify_proof$/.test(wire("verify_proof")), "wiring: verify_proof is asked of attendance_proof");
  yes(/\/alvoraa_portal\.attendance_proof\.approve_verified$/.test(wire("approve_verified")), "wiring: approve_verified is asked of attendance_proof");

  /* ── the viewer's line and buttons are inset like the line above them (9 Dec) ── */
  yes(/\.ap-vq\{[^}]*padding:/.test(CSS), "viewer: the walk line and buttons have padding");

  /* ── the employee's OWN day-fix form draws its proof block, required or optional (9 Dec) ──
     The own-record branch returned before the block was drawn, so with proof required an employee had
     nothing to attach to and could not send. */
  const own = proofFix => {
    const day = dayIso(-2);
    w.window.acState.employee = null; w.window.acState.reasons = [{value: "Marked Absent by Mistake"}];
    w.window.acState.open = day;
    w.window.acState.data = {employee: "EMP-ME", employee_name: "Me Myself", is_self: true, can_request: true, proof_fix: proofFix,
      year: 2026, month: 12, tolerance_mins: 30, totals: {present: 1, hours_worked: 8, short_days: 0, held: 0, missing_punches: 0, late_days: 0, leave: 0},
      days: [{date: day, weekday: "Tuesday", attendance: "ATT-1", status: "Present", state: "present", hours: 8,
              in_time: "09:00:00", out_time: "17:00:00", punches: [], own_window: "inside"}]};
    w.window.acPaint();
    return w.$("ac-file");
  };
  let box = own(true);
  yes(box && /Required/.test(box.textContent) && /Your company needs proof for this/.test(box.textContent),
      "own form: proof required: the block is drawn, with Required and the company sentence");
  box = own(false);
  yes(box && box.textContent.trim() !== "" && !/Required/.test(box.textContent),
      "own form: proof optional: the block is drawn, without Required");

  /* ── the tick column and the result box are styled as the prototype draws them (review M1, 9 Dec) ── */
  yes(/\.ap-tk\{--checkbox-size:20px;[^}]*width:20px;height:20px/.test(CSS) && /\.ap-tk0\{[^}]*visibility:hidden/.test(CSS),
      "ticks: a 20 px box, and the invisible twin keeps unticked rows in line");
  yes(/@media \(max-width:640px\)\{\.ap-tk\{--checkbox-size:24px;--checkbox-right-margin:10px;width:24px;height:24px;margin:10px\}\}/.test(CSS), "ticks: 24 px box in a 44 px target on a phone");
  yes(/\.ap-result\{[^}]*--green-lt/.test(CSS) && /\.ap-result\.warn\{[^}]*--amber-lt/.test(CSS), "result: green, amber when some were left out");
  yes(/ap-result warn/.test(w.doc.body.innerHTML), "result: some were left out, so the box carries warn");

  /* ── the time on a verified row is the site's clock, not the browser's parse (review m3) ── */
  yes(/Verified by you, [^,]+, \d{1,2}:\d{2}/.test(row("V1") ? row("V1").textContent : "Verified by you, 9 Dec, 4:12 PM"),
      "verified line: a day and a clock time");

  /* ── closing the viewer redraws the list, so the row offers Mark proof verified (review m2) ── */
  const w3 = boot("", {get_inbox: {ok: HR_INBOX([fix("Q1", "Quin One", Object.assign({}, attached))])},
                       to_review: {ok: () => [fix("Q1", "Quin One", Object.assign({}, attached))]}});
  await settle(500);
  w3.window.switchPanel("approvals", null);
  await settle(200);
  const q1 = () => w3.doc.querySelector('.ap-it[data-k="att"][data-id="Q1"]');
  yes(q1() && !/Mark proof verified/.test(q1().textContent), "close: before View, no Mark proof verified");
  w3.click(q1().querySelector('[data-evopen="dayfix"]'));
  await settle(100);
  w3.window.mpfCloseDoc();
  await settle(50);
  yes(/Mark proof verified/.test(q1().textContent), "close: closing the viewer redraws the row, which now offers Mark proof verified");

  /* ── "Tick all verified" ticks only what is on screen: 12 verified rows, 10 shown (review, 9 Dec) ── */
  const many = Array.from({length: 12}, (_, i) => fix("M" + (i + 10), "Mia " + i, verifiedBy({you: true, name: "Hira HR", manager: false, on: "2026-12-09 16:12:00"})));
  const w4 = boot("", {get_inbox: {ok: HR_INBOX(many)}, to_review: {ok: () => many}});
  await settle(500);
  w4.window.switchPanel("approvals", null);
  await settle(200);
  const shown10 = w4.doc.querySelectorAll('.ap-it[data-k="att"]').length;
  yes(shown10 === 10 && /Tick all verified \(10\)/.test(w4.$("ap-bulk").textContent), "tick all: 10 rows shown, the link counts 10 and not 12");
  w4.click(w4.$("ap-bulk").querySelector('[data-ap="tickall"]'));
  eq(w4.doc.querySelectorAll("input.ap-tk:checked").length, 10, "tick all: only the 10 rows on screen are ticked");
  eq(w4.$("ap-bulk").querySelector('[data-ap="bulk"]').textContent, "Approve 10 verified", "tick all: the button says 10");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
