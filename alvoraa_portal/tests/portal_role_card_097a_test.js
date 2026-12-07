/* Slice 097a in the browser: the read-only "Your role" card on My profile and the
   same card on the manager and HR scorecard. Driven in jsdom against the real
   rendered page and the real portal.js (read from this checkout). The server is
   a stub, so this proves the SCREEN: what is drawn, what is sent, and that
   nothing HR typed is ever run as markup. The server's rules are in
   test_role_card_097a.py.

   Pin tests, so a bad merge that drops one fails here by name:
     - AC-29  get_my_profile and get_my_role are both started before either answers
     - AC-14  a skeleton is on screen before any answer
     - SEC-1  the call carries no employee, designation or any other argument
     - AC-2   the card sits between the picture card and Your details, with the
              Read-more button doing what it says and no edit control
     - AC-8..12 each empty state says its own sentence, and weights that do not
              add up show no percentages
     - AC-7   Goals off: no "You are measured on" section at all
     - AC-13  a failed call says so, offers Try again, and the rest of the page draws
     - AC-16  HR-typed text is drawn as text, on both screens
     - AC-19  the scorecard card is the first card after the numbers and costs no
              extra network call

   Run: node alvoraa_portal/tests/portal_role_card_097a_test.js \
          alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const yes = (cond, m, detail) => (cond ? ok(m) : bad(m + (detail ? ": " + detail : "")));
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want)
  ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));

const method = s => String(s).split(".").pop().split("?")[0];
const CALLS = [];
let ROLE = null;          // what get_my_role answers: an object, "fail", or "hold"
let HELD = [];            // resolvers of held answers
let SCORECARD = null;

const ROLE_FULL = () => ({
  designation: "Store Clerk",
  description: "Welcome customers.\nKeep the counter tidy.",
  kras: [{ title: "Sales", description: "Meet the target.", weightage: 40 },
         { title: "Service", description: "", weightage: 30 },
         { title: "Stock", description: "Count daily.", weightage: 30 }],
  weights_ok: true,
});

function route(name, w) {
  const done = v => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message: v }), text: () => Promise.resolve("") });
  if (name === "get_my_role") {
    if (ROLE === "fail") return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({ exc_type: "ValidationError" }), text: () => Promise.resolve("") });
    if (ROLE === "hold") return new Promise(r => HELD.push(() => r({ ok: true, status: 200, json: () => Promise.resolve({ message: ROLE_FULL() }), text: () => Promise.resolve("") })));
    return done(ROLE);
  }
  if (name === "get_my_profile") return done({ employee: "E1", employee_name: "Test Person", image: null, thumb: null, fields: [], password_last_set: "2026-10-12" });
  if (name === "get_employee_scorecard") return done(SCORECARD);
  if (name === "get_checkin_status") return done({ no_employee: 1 });
  if (name === "get_portal_context") return done({});
  if (name === "get_employee_dashboard") return done({ no_employee: true });
  if (name === "birthdays_this_month") return done({ on: 0 });
  return done({});
}

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const name = method(url);
      CALLS.push({ name, args: opts && opts.body ? JSON.parse(opts.body) : {} });
      return route(name, w);
    };
    w.frappe = {
      call: (o) => { const name = method(o.method); CALLS.push({ name, args: o.args || {} });
        return route(name, w).then(r => r.json()).then(j => { o.callback && o.callback(j); return j; }); },
      csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: { escape_html: s => s }, msgprint: () => {},
    };
  },
});
const { window } = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const $ = id => doc.getElementById(id);
const click = el => el.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
const text = el => (el ? el.textContent.replace(/\s+/g, " ").trim() : "");
const callsTo = n => CALLS.filter(c => c.name === n);

async function openProfile(role) {
  ROLE = role; CALLS.length = 0; HELD = [];
  window.switchPanel("my-profile", null);
  await settle(120);
}
async function openScorecard(role, name) {
  SCORECARD = { employee: { name: "E9", employee_name: name || "Ravi Test", designation: "Store Clerk", department: "Retail",
                            date_of_joining: "2025-01-01", status: "Active" },
                personal: {}, can_report: false, open_report: null, month_att_summary: {}, avg_hours: 0,
                monthly_att: [], leave_balances: [], pending_leaves: [], goals: [], goals_available: false,
                appraisal_history: [] };
  if (role) SCORECARD.role = role;
  CALLS.length = 0;
  window.openEmpScorecard("E9", "#123");
  await settle(150);
}
const cardOf = () => $("myp-role");
const without = (o, k) => { const c = Object.assign({}, o); delete c[k]; return c; };

(async () => {
  await settle(400);
  for (const fn of ["roleBodyHtml", "mypLoadRole", "openEmpScorecard"]) {
    if (typeof window[fn] !== "function") { bad(fn + " is not reachable on the page"); process.exit(1); }
  }

  // ── 0. the page itself carries a skeleton, so the card is on screen before any script answers ──
  yes(!!$("myp-role") && !!$("myp-role").querySelector(".rc-skel") && /Your role/.test(text($("myp-role"))),
      "AC-14: the static page already holds the Your role heading and a skeleton");

  // ── 1. both calls start together, a skeleton is up at once, nothing is sent but {} ──
  await openProfile("hold");
  eq(callsTo("get_my_role").length, 1, "get_my_role is called once when My profile opens");
  yes(callsTo("get_my_profile").length === 1 && callsTo("get_my_role").length === 1 && HELD.length === 1,
      "AC-29: both calls are started before the role answer arrives");
  yes(!!cardOf().querySelector(".rc-skel"), "AC-14: a skeleton is on screen while the answer is awaited");
  yes(/Your role/.test(text(cardOf())), "the heading is there while loading");
  eq(callsTo("get_my_role")[0].args, {}, "SEC-1: the call sends no employee, designation or any other argument");
  HELD.forEach(f => f()); await settle(80);
  yes(!cardOf().querySelector(".rc-skel"), "the skeleton goes when the answer arrives");

  // ── 2. the full card ─────────────────────────────────────────────────────
  await openProfile(ROLE_FULL());
  /* ALV-585: the role card is the first cell of the grid under the picture banner, so it can
     sit beside Your details on a wide window. Source order is still picture, role, details. */
  const pic = $("myp-pic"), role = $("myp-role");
  yes(!!pic && !!role && !!role.closest(".myp-two-up")
      && (pic.compareDocumentPosition(role) & window.Node.DOCUMENT_POSITION_FOLLOWING),
      "AC-2: the role card comes after the picture card, in the grid below it");
  yes(role.nextElementSibling && role.nextElementSibling.id === "myp-det",
      "AC-2: Your details follows the role card");
  const c = cardOf();
  yes(/Your role/.test(text(c.querySelector(".nc-h3"))), "the heading reads Your role");
  yes(text(c.querySelector(".rc-title")) === "Store Clerk", "the job title is the card's title");
  yes(/What the job is/.test(text(c)) && /You are measured on/.test(text(c)) && /Weight/.test(text(c)),
      "the three section labels are there");
  const jd = c.querySelector(".rc-jd");
  yes(jd.classList.contains("rc-clamp"), "the description starts clamped");
  const more = c.querySelector('[data-rc="more"]');
  yes(more.getAttribute("aria-expanded") === "false" && text(more) === "Read the full description",
      "Read the full description starts closed");
  click(more);
  yes(!jd.classList.contains("rc-clamp") && more.getAttribute("aria-expanded") === "true" && text(more) === "Show less",
      "a tap opens the whole description and the button says Show less");
  click(more);
  yes(jd.classList.contains("rc-clamp") && more.getAttribute("aria-expanded") === "false", "a second tap shuts it again");
  const rows = Array.from(c.querySelectorAll(".rc-kra"));
  eq(rows.length, 3, "one row per KRA");
  yes(/40%/.test(text(rows[0])) && /Counts for/.test(text(rows[0])) && /Meet the target/.test(text(rows[0])),
      "a row shows the name, its line, the weight and screen-reader words");
  yes(!rows[1].querySelector(".rc-d"), "a KRA with no description draws no description line");
  yes(/Your scores are not shown here/.test(text(c)), "the hint says scores are not here");
  yes(!c.querySelector("input,textarea,select") && c.querySelectorAll("button").length === 1,
      "no edit control: the only button is Read the full description");

  // ── 3. empty states ──────────────────────────────────────────────────────
  await openProfile({ designation: "", description: "", kras: [], weights_ok: false });
  yes(/Your job title has not been added to your record yet\. Your HR team adds it\./.test(text(cardOf())),
      "AC-8: no designation says so");
  yes(!cardOf().querySelector(".rc-title"), "AC-8: nothing else is drawn");

  await openProfile(Object.assign(ROLE_FULL(), { description: "" }));
  yes(/The job description for Store Clerk has not been added yet\. Your HR team adds it\./.test(text(cardOf())) &&
      cardOf().querySelectorAll(".rc-kra").length === 3, "AC-9: no job description, KRAs still shown");

  await openProfile(Object.assign(ROLE_FULL(), { kras: [], weights_ok: false }));
  yes(/No KRAs have been added for this role yet\. Your HR team adds them\./.test(text(cardOf())) &&
      /Greet|Welcome/.test(text(cardOf())), "AC-10: no KRAs, description shown");
  yes(!/Needs review/.test(text(cardOf())) && !cardOf().querySelector(".rc-pill") &&
      /Weight/.test(text(cardOf().querySelector(".rc-sec:last-of-type") || cardOf())),
      "AC-10 (M-1): no KRAs shows the plain Weight heading, not the Needs review tag");

  await openProfile({ designation: "Store Clerk", description: "", kras: [], weights_ok: false });
  yes(/The job description and KRAs for Store Clerk have not been added yet\. Your HR team adds them\./.test(text(cardOf())),
      "AC-11: neither, one sentence");

  await openProfile(Object.assign(ROLE_FULL(), { weights_ok: false }));
  yes(!/%/.test(text(cardOf().querySelector(".rc-kra"))) && /Needs review/.test(text(cardOf())) &&
      /The weights do not add up to 100% yet\. HR is checking them\./.test(text(cardOf())),
      "AC-12: weights that do not add up show no percentages, a Needs review tag and the sentence");

  await openProfile(without(ROLE_FULL(), "kras"));
  yes(!/You are measured on/.test(text(cardOf())) && !cardOf().querySelector(".rc-kra") &&
      !/No KRAs/.test(text(cardOf())) && /Welcome customers/.test(text(cardOf())),
      "AC-7: Goals off, so the server sent no kras, so there is no measured-on section and no empty message");

  await openProfile({ no_employee: true });
  yes(cardOf().innerHTML.trim() === "", "AC-15: no active employee draws no role card");

  // ── 4. a failed call ─────────────────────────────────────────────────────
  await openProfile("fail");
  yes(/We could not load your role\. Check your connection and try again\./.test(text(cardOf())),
      "AC-13: the failure says what happened and what to do");
  yes(/Add your picture|Your picture/.test(text($("myp-pic"))), "AC-13: the rest of My profile still draws");
  const retry = cardOf().querySelector('[data-rc="retry"]');
  yes(!!retry && /Try again/.test(text(retry)), "AC-13: a Try again button");
  ROLE = ROLE_FULL(); CALLS.length = 0; click(retry); await settle(80);
  yes(callsTo("get_my_role").length === 1 && cardOf().querySelectorAll(".rc-kra").length === 3,
      "Try again calls again and draws the card");

  // ── 5. what HR typed is only ever text ───────────────────────────────────
  const evil = { designation: "<b>x</b>", description: "<img src=x onerror=window.__x=1>",
                 kras: [{ title: "<i>k</i>", description: "<script>window.__x=2</script>", weightage: 100 }], weights_ok: true };
  await openProfile(evil);
  yes(/<b>x<\/b>/.test(text(cardOf())) && /<img src=x onerror=window\.__x=1>/.test(text(cardOf())),
      "AC-16: the markup shows literally on My profile");
  yes(!cardOf().querySelector("img,script,.rc-title *,.rc-kra b *,.rc-kra .rc-d *,.rc-jd *") && window.__x === undefined,
      "AC-16: no element was made from the typed text, and nothing ran, on My profile");
  await openScorecard(evil);
  yes(!$("sc-body").querySelector(".rc-card img, .rc-card script, .rc-card .rc-title *, .rc-card .rc-kra b *, .rc-card .rc-jd *") &&
      /<b>x<\/b>/.test(text($("sc-body").querySelector(".rc-card"))) && window.__x === undefined,
      "AC-16: the markup shows literally on the scorecard, and nothing ran");

  // ── 6. the scorecard ─────────────────────────────────────────────────────
  await openScorecard(ROLE_FULL(), "Ravi Test");
  const body = $("sc-body");
  const first = body.querySelector(".rc-card");
  yes(!!first && /Role and KRAs/.test(text(first.querySelector(".sc-card-hdr"))), "AC-19: the card is headed Role and KRAs");
  yes((first.compareDocumentPosition(body.querySelector(".sc-grid")) & 4) !== 0 &&
      (body.querySelector(".sc-stat-row").compareDocumentPosition(first) & 4) !== 0,
      "AC-19: the card sits after the headline numbers and above the attendance, goals, leave and appraisal cards");
  yes(/This is the role as HR wrote it\. Scores are in the review, not here\./.test(text(first)),
      "the manager wording of the hint");
  eq(callsTo("get_my_role").length, 0, "AC-19: the scorecard makes no get_my_role call");
  yes(callsTo("get_employee_scorecard").length === 1 && CALLS.filter(c => /role/i.test(c.name)).length === 0,
      "AC-19: the role rides in the scorecard call, no extra call");

  await openScorecard({ designation: "", description: "", kras: [], weights_ok: false }, "Ravi Test");
  yes(/Ravi Test has no job title on record yet\. HR adds it\./.test(text($("sc-body").querySelector(".rc-card"))),
      "AC-22: the manager sentence names the person");
  await openScorecard({ designation: "Store Clerk", description: "", kras: [], weights_ok: false }, "Ravi Test");
  yes(/have not been added yet\. HR adds them\./.test(text($("sc-body").querySelector(".rc-card"))),
      "AC-22: neither added, HR wording");
  await openScorecard(null, "Ravi Test");
  yes(!$("sc-body").querySelector(".rc-card"), "no role key, no card (and no error)");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
