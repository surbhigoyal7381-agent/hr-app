/* Slice 097a, QA: markup typed by HR or in an employee's name is only ever text,
   including the places the engineer's own DOM test does not reach: the name and the
   job title inside the empty-state SENTENCES on the scorecard, quote characters that
   could break out of an attribute, HTML entities typed as text (shown as typed, never
   decoded), and placeholder-looking text ({0}, $&) inside a KRA description.

   Run: node alvoraa_portal/tests/portal_role_card_097a_qa_test.js \
          alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const yes = (c, m) => { if (c) { pass++; console.log("  PASS  " + m); } else { fail++; console.log("  FAIL  " + m); } };
const method = s => String(s).split(".").pop().split("?")[0];
let ROLE = null, SCORECARD = null;
const done = v => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message: v }), text: () => Promise.resolve("") });
const route = name => name === "get_my_role" ? done(ROLE)
  : name === "get_my_profile" ? done({ employee: "E1", employee_name: "Test Person", image: null, thumb: null, fields: [], password_last_set: "2026-10-12" })
  : name === "get_employee_scorecard" ? done(SCORECARD)
  : name === "get_checkin_status" ? done({ no_employee: 1 }) : done({});

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url) => route(method(url));
    w.frappe = { call: (o) => route(method(o.method)).then(r => r.json()).then(j => { o.callback && o.callback(j); return j; }),
      csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: { escape_html: s => s }, msgprint: () => {} };
  },
});
const { window } = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const text = el => (el ? el.textContent.replace(/\s+/g, " ").trim() : "");

const NAME = 'Mira "><img src=x onerror=window.__q=1> {0}';
const TITLE = 'Clerk" onmouseover="window.__q=2" <u>t</u>';
const ENTITY = "&lt;b&gt;bold&lt;/b&gt; &amp; {0} $& {1}";
const KRA_T = "</div><script>window.__q=3</script>";

const clean = (root, what) => {
  yes(!root.querySelector("img, script, u, i, svg, iframe, b b") && window.__q === undefined, what + ": no element was made from typed text and nothing ran");
  yes(!Array.from(root.querySelectorAll("*")).some(e => Array.from(e.attributes).some(a => /^on/i.test(a.name))), what + ": no event attribute was injected");
};

(async () => {
  await settle(400);
  for (const fn of ["roleBodyHtml", "openEmpScorecard"]) {
    if (typeof window[fn] !== "function") { console.log("FAIL " + fn + " is not reachable"); process.exit(1); }
  }
  const sc = role => {
    SCORECARD = { employee: { name: "E9", employee_name: NAME, designation: "x", department: "d", date_of_joining: "2025-01-01", status: "Active" },
      personal: {}, can_report: false, open_report: null, month_att_summary: {}, avg_hours: 0, monthly_att: [], leave_balances: [],
      pending_leaves: [], goals: [], goals_available: false, appraisal_history: [], role };
    window.openEmpScorecard("E9", "#1");
    return settle(150).then(() => doc.getElementById("sc-body").querySelector(".rc-card"));
  };

  let card = await sc({ designation: "", description: "", kras: [], weights_ok: false });
  yes(text(card).indexOf(NAME + " has no job title on record yet. HR adds it.") >= 0, "the name is shown as typed inside the sentence (quotes, tags and {0} included)");
  clean(card, "name in the no-title sentence");

  card = await sc({ designation: TITLE, description: "", kras: [], weights_ok: false });
  yes(text(card).indexOf("The job description and KRAs for " + TITLE + " have not been added yet. HR adds them.") >= 0, "the job title is shown as typed inside the sentence");
  yes(text(card.querySelector(".rc-title")) === TITLE, "the title line shows the quote characters as typed");
  clean(card, "title in the empty sentence");

  card = await sc({ designation: TITLE, description: ENTITY, weights_ok: true,
    kras: [{ title: KRA_T, description: ENTITY, weightage: 100 }] });
  yes(text(card.querySelector(".rc-jd")) === ENTITY, "entities typed as text are shown as typed, not decoded; {0} and $& are not replaced");
  yes(text(card.querySelector(".rc-kra b")) === KRA_T && text(card.querySelector(".rc-kra .rc-d")) === ENTITY, "a KRA title with a closing tag and a script, and a KRA line with entities, show as typed");
  clean(card, "KRA text");

  ROLE = { designation: TITLE, description: ENTITY, weights_ok: true, kras: [{ title: KRA_T, description: ENTITY, weightage: 100 }] };
  window.switchPanel("my-profile", null);
  await settle(150);
  const mine = doc.getElementById("myp-role");
  yes(text(mine.querySelector(".rc-jd")) === ENTITY && text(mine.querySelector(".rc-kra b")) === KRA_T, "My profile shows the same text as typed");
  clean(mine, "My profile card");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
