/* Slice 104, Part 0b: the Attendance banner counts every month, with four states, driven in jsdom against the
   real page and the real portal.js. The server is a stub; the markup, the script and what is sent are real.

   Pin tests (a bad merge that drops the feature fails by name):
     - state A is the only state with a tick; the check in flight draws a skeleton and never green;
       a failed check draws grey with Try again and never green (AC-8, AC-10)
     - B, C, singular, two months and three months say what AC-9 says; Show names the oldest month (AC-9, AC-11)
     - opening the panel makes exactly 1 held_months call, month arrows make 0 more, Show makes 0 more (AC-11)
     - ?held=me opens Attendance on the oldest held month with 1 check call and no other month asked first (AC-32)
     - the first-sight line shows once per device, only for self, and writes nothing to the server (AC-13)

   Run: node alvoraa_portal/tests/portal_held_months_104_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const fs = require("fs");
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const yes = (cond, m, d) => (cond ? ok(m) : bad(m + (d ? ": " + d : "")));
const settle = ms => new Promise(r => setTimeout(r, ms));
const method = s => String(s).split(".").pop().split("?")[0];

function boot(hash, routes) {
  const world = {CALLS: [], ALL: [], ROUTES: Object.assign({
    get_checkin_status: {ok: {no_employee: 1}}, get_portal_context: {ok: {}},
    get_employee_dashboard: {ok: {no_employee: true}}, get_available_features: {ok: {}},
    notices_feed: {ok: {unread: 0, any: false, can_send: 0, items: []}}}, routes || {})};
  const dom = new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true,
    url: "http://dtc.localhost/hrms-employee" + (hash || ""),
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



const MONTH = (y, m, held) => ({employee: "EMP-ME", employee_name: "Me Myself", is_self: true, can_request: true, hold_on: true,
  year: y, month: m, tolerance_mins: 30,
  totals: {present: 1, hours_worked: 8, short_days: 0, held, missing_punches: 0, late_days: 0, leave: 0}, days: []});
const months = list => ({months: list, oldest: list[0] || null});
const banner = w => { const el = w.$("ac-held"); return el ? el.textContent.replace(/\s+/g, " ").trim() : ""; };
const paint = (w, data, held) => { w.window.acState.data = data; w.window.acState.held = Object.assign(
  {who: "", answer: null, error: false, loading: false}, held); w.window.acPaint(); };
const NOW = new Date();
const CY = NOW.getFullYear(), CM = NOW.getMonth() + 1;
const prev = n => { const d = new Date(CY, CM - 1 - n, 1); return {year: d.getFullYear(), month: d.getMonth() + 1}; };
const NAMES = ["January","February","March","April","May","June","July","August","September","October","November","December"];
const nm = o => NAMES[o.month - 1];

(async () => {
  const w = boot("", {get_inbox: {ok: {total: 0, parts: []}}});
  await settle(400);
  const here = MONTH(CY, CM, 0);
  const cur = nm({month: CM}) + " " + CY;

  /* A: every month clear is the only state with a tick */
  paint(w, here, {answer: months([])});
  yes(banner(w) === "\u2713 No held days in " + cur + ". Earlier months are clear too.", "A: the exact sentence", banner(w));
  yes(!!w.doc.querySelector("#ac-held .ac-banner.ok") && w.$("ac-held").getAttribute("role") === "status", "A: green, and the banner has role=status");

  /* in flight: skeleton, never green */
  paint(w, here, {loading: true});
  yes(!!w.doc.querySelector("#ac-held .ac-banner.skel") && !/\u2713/.test(banner(w)) && !w.doc.querySelector("#ac-held .ok"),
      "in flight: a skeleton, no tick, nothing green", banner(w));

  /* D: failed check, grey, Try again, never green */
  paint(w, here, {error: true});
  yes(banner(w) === "No held days in " + cur + ". We could not check earlier months. Try again", "D: the exact sentence", banner(w));
  yes(!!w.doc.querySelector("#ac-held .ac-banner.grey") && !w.doc.querySelector("#ac-held .ok") && !/\u2713/.test(banner(w)),
      "D: grey, no tick, not green");
  yes(!!w.doc.querySelector("#ac-held button.ac-again"), "D: has a Try again button");

  /* no answer yet and no error is never green either */
  paint(w, here, {});
  yes(!w.doc.querySelector("#ac-held .ok"), "no answer and no error: not green");

  /* B: this month clear, one earlier month */
  const p1 = prev(1), p2 = prev(2), p3 = prev(3);
  paint(w, here, {answer: months([Object.assign({unpaid: 3}, p1)])});
  yes(banner(w).startsWith("\u26a0 3 days from " + nm(p1) + (p1.year !== CY ? " " + p1.year : "") + " are still not paid."), "B: sentence", banner(w));
  yes(banner(w).includes(nm({month: CM}) + " has no held days.") && !/\u2713/.test(banner(w)), "B: names this month as clear, no tick");
  const show = w.doc.querySelector("#ac-held .ac-show");
  yes(show && show.getAttribute("aria-label") === "Show the 3 held days in " + nm(p1), "B: Show names the oldest month and its count", show && show.getAttribute("aria-label"));
  paint(w, here, {answer: months([Object.assign({unpaid: 1}, p1)])});
  yes(/1 day from .* is still not paid\./.test(banner(w)), "B: singular", banner(w));
  paint(w, here, {answer: months([Object.assign({unpaid: 2}, p2), Object.assign({unpaid: 3}, p1)])});
  yes(/5 days from .* and .* are still not paid\./.test(banner(w)), "B: two months name both", banner(w));
  paint(w, here, {answer: months([Object.assign({unpaid: 1}, p3), Object.assign({unpaid: 1}, p2), Object.assign({unpaid: 1}, p1)])});
  yes(/3 days from [^,]+, [^,]+ and .* are still not paid\./.test(banner(w)), "B: three months are listed the same way", banner(w));

  /* C: this month holds days and an earlier month does too */
  paint(w, MONTH(CY, CM, 2), {answer: months([Object.assign({unpaid: 3}, p1)])});
  yes(banner(w).startsWith("\u26a0 2 days are Held in " + nm({month: CM}) + ". Not paid until fixed."), "C: this month first", banner(w));
  yes(banner(w).includes("And 3 days from " + nm(p1)), "C: and the earlier month after it", banner(w));
  /* viewing a month with held days and nothing earlier shows the existing sentence unchanged */
  paint(w, MONTH(CY, CM, 2), {answer: months([{year: CY, month: CM, unpaid: 2}])});
  yes(/^\u26a0 2 days are Held\. Not paid until fixed\./.test(banner(w)), "viewing a held month with nothing earlier: the existing sentence", banner(w));

  /* the first-sight line: once per device, self only, no server write */
  w.window.localStorage.removeItem("alvoraa_held_seen_104");
  const before = w.CALLS.length;
  paint(w, here, {answer: months([Object.assign({unpaid: 3}, p1)])});
  yes(/We used to show only one month here, so you could not see these\. That was our fault, not yours\./.test(w.$("ac-held").textContent), "first-sight line is shown");
  const okb = Array.from(w.doc.querySelectorAll("#ac-held .ac-first button"))[0];
  w.click(okb);
  yes(!/our fault, not yours/.test(w.$("ac-held").textContent), "OK dismisses it");
  paint(w, here, {answer: months([Object.assign({unpaid: 3}, p1)])});
  yes(!/our fault, not yours/.test(w.$("ac-held").textContent), "and it stays dismissed on this device");
  yes(w.CALLS.length === before, "showing and dismissing it makes no server call");
  w.window.localStorage.removeItem("alvoraa_held_seen_104");
  paint(w, Object.assign({}, here, {is_self: false, employee_name: "Sunita Devi"}), {answer: months([Object.assign({unpaid: 3}, p1)])});
  yes(!/our fault, not yours/.test(w.$("ac-held").textContent) && /Sunita Devi/.test(banner(w)), "not shown for another person's record, who is named instead", banner(w));
  paint(w, here, {answer: months([])});
  yes(!/our fault/.test(banner(w)), "not shown in state A");

  /* an answer that is not a list of months (a stub, a proxy page) is a failed check, never clear and never a crash */
  {
    const q = boot("", {get_inbox: {ok: {total: 0, parts: []}}, held_months: {ok: {}}, month: {ok: a => MONTH(+a.year, +a.month, 0)}});
    await settle(400);
    await q.window.acOpen();
    await settle(200);
    yes(!!q.doc.querySelector("#ac-held .ac-banner.grey") && !q.doc.querySelector("#ac-held .ok"),
        "an answer without months draws grey, not clear", banner(q));
  }

  /* held days off and nothing earlier: no banner at all */
  paint(w, Object.assign({}, here, {hold_on: false}), {answer: months([])});
  yes(banner(w) === "", "held days off and nothing earlier: no banner");
  paint(w, Object.assign({}, here, {hold_on: false}), {answer: months([Object.assign({unpaid: 1}, p1)])});
  yes(/still not paid/.test(banner(w)), "held days off but an earlier month is held: the banner shows");

  /* calls: one check on open, none on arrows, Show makes none; ?held=me opens on the oldest month */
  {
    const route = {get_inbox: {ok: {total: 0, parts: []}}, held_months: {ok: months([Object.assign({unpaid: 3}, p1)])},
      month: {ok: a => MONTH(+a.year, +a.month, 0)}};
    const x = boot("", route);
    await settle(400);
    await x.window.acOpen();
    await settle(200);
    const checks = () => x.callsTo("held_months").length;
    yes(checks() === 1, "opening the panel makes exactly 1 check call", "calls: " + checks());
    yes(x.callsTo("held_months")[0].method === "POST", "and it is a POST");
    x.window.acNav(-1); await settle(100); x.window.acNav(-1); await settle(100); x.window.acNav(1); await settle(100);
    yes(checks() === 1, "three month arrows make 0 more", "calls: " + checks());
    x.window.acJump(CY + "-" + String(CM).padStart(2, "0")); await settle(100);
    yes(checks() === 1, "and the month list makes 0 more", "calls: " + checks());
    x.window.acHeldShow(); await settle(200);
    yes(checks() === 1 && x.window.acState.month === p1.month && x.window.acState.year === p1.year,
        "Show opens the oldest held month and asks nothing more", checks() + " " + x.window.acState.year + "-" + x.window.acState.month);
    await x.window.acLoad(); await settle(100);
    yes(checks() === 2, "a reload after a fix makes 1 more", "calls: " + checks());
  }
  {
    const route = {get_inbox: {ok: {total: 0, parts: []}}, held_months: {ok: months([Object.assign({unpaid: 3}, p2)])},
      month: {ok: a => MONTH(+a.year, +a.month, 3)}};
    const y = boot("?held=me", route);
    await settle(700);
    const asked = y.callsTo("month");
    yes(y.callsTo("held_months").length === 1, "?held=me makes exactly 1 check call", "calls: " + y.callsTo("held_months").length);
    yes(asked.length >= 1 && +asked[0].args.month === p2.month && +asked[0].args.year === p2.year,
        "and the first month asked for is the oldest held month", JSON.stringify(asked.map(c => c.args)));
    yes(y.window.location.search === "", "the query is removed from the address");
  }
  {
    const route = {get_inbox: {ok: {total: 0, parts: []}}, held_months: {fail: "boom"}, month: {ok: a => MONTH(+a.year, +a.month, 0)}};
    const z = boot("?held=me", route);
    await settle(700);
    const asked = z.callsTo("month");
    yes(asked.length >= 1 && +asked[0].args.month === CM, "?held=me with a failed check opens the current month", JSON.stringify(asked.map(c => c.args)));
    yes(!z.doc.querySelector("#ac-held .ok"), "and nothing is green", banner(z));
  }
  {
    const route = {get_inbox: {ok: {total: 0, parts: []}}, held_months: {ok: months([])}};
    for (const q of ["?held=xyz", "?held=", "?held=me&held=team"]) {
      const v = boot(q, route);
      await settle(300);
      yes(v.callsTo("held_months").length === 0, q + " does not ask the check");
    }
  }

  console.log(pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
