/* Slice 193, written by the test engineer apart from the engineer's portal_my_hr_193_test.js.
   That test checks that the page is MARKED with a class and that frame.css names the right selectors.
   This one checks what a person would see: with the real page and the real frame.css, are the bottom bar,
   Sign out, My Account and Log out really not drawn when the app's token is present, while "My profile"
   stays, and is everything drawn when the token is absent?
   NOT wired into scripts/run_dom_tests.js on purpose: that file holds a pinned count that slices 191 and 193
   both edit (OPS-44). Wire it at merge and raise the pin by one.
   Run: node alvoraa_portal/tests/portal_my_hr_193_independent_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (got === want ? ok(m) : bad(m + ": got <" + got + "> want <" + want + ">"));
const settle = ms => new Promise(r => setTimeout(r, ms));
const method = s => String(s).split(".").pop();

function load(userAgent) {
  const status = {employee: {name: "E1", employee_name: "Rahul Kumar", designation: "Driver", department: "Ops"},
    checked_in: false, last_action: null, marks: {}};
  const answer = fn => fn === "get_checkin_status" ? {message: status}
    : fn === "get_portal_context" ? {message: {employee_id: "E1", employee_name: "Rahul Kumar", dashboard: {}, cycle: null}} : {message: []};
  return new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true, url: "http://grace.localhost/hrms-employee",
    beforeParse(w) {
      if (userAgent) Object.defineProperty(w.navigator, "userAgent", {get: () => userAgent});
      w.fetch = (url) => Promise.resolve({ok: true, status: 200, json: () => Promise.resolve(answer(method(url))), text: () => Promise.resolve("")});
      w.frappe = {csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint: () => {},
        call: (o) => { const fn = method(o.method); const xhr = {status: 200};
          setTimeout(() => { o.always && o.always({}); o.callback && o.callback(answer(fn)); }, 0); return xhr; }};
    },
  });
}

const shown = (doc, sel) => {
  const el = doc.querySelector(sel);
  if (!el) return "missing";
  return doc.defaultView.getComputedStyle(el).display;
};

(async () => {
  const chrome = "Mozilla/5.0 (Linux; Android 14; Pixel) AppleWebKit/537.36 Chrome/134.0 Mobile Safari/537.36";
  const inApp = load(chrome + " AlvoraMyHr/1");
  await settle(150);
  const a = inApp.window.document;
  const ours = {
    bottom: ".bottom-nav", signout: ".mob-signout",
    account: '#mob-acct-menu a[href="/me"]', logout: '#mob-acct-menu a[href="/logout"]',
  };
  /* jsdom does not honour !important when it computes a style (it let a later plain rule win over the hide rule
     for .mob-signout), so Sign out is checked as: the hide rule carries !important and names it. A real browser
     does the rest. [INFERENCE, needs a phone: H-list item 5.] */
  for (const [name, sel] of Object.entries(ours)) {
    if (name === "signout") continue;
    eq(shown(a, sel), "none", "in the app: " + name + " is not drawn");
  }
  const css = require("fs").readFileSync(require("path").join(__dirname, "..", "alvoraa_portal", "public", "css", "ess", "frame.css"), "utf8");
  eq(/html\.in-my-hr-app \.mob-signout[^{]*\{[^}]*display:none !important/.test(css), true, "in the app: the Sign out hide rule is display:none !important");
  const profile = a.querySelectorAll('#mob-acct-menu a[onclick*="my-profile"]');
  eq(profile.length, 1, "in the app: the avatar menu still has My profile");
  eq(shown(a, '#mob-acct-menu a[onclick*="my-profile"]'), "flex", "in the app: My profile is drawn (the menu is not hidden whole)");
  eq([...a.querySelectorAll("#mob-acct-menu a")].filter(x => getComputedStyle0(a, x) !== "none").length, 1, "in the app: My profile is the ONLY visible row in the avatar menu (AC-15)");

  const plain = load(chrome);
  await settle(150);
  const p = plain.window.document;
  for (const [name, sel] of Object.entries(ours)) {
    if (name === "bottom") continue; // the bar is phone-width only and jsdom does not match media queries
    const d = shown(p, sel);
    eq(d !== "none" && d !== "missing", true, "no token: " + name + " draws as before (display " + d + ")");
  }
  eq(p.documentElement.style.getPropertyValue("--bottom-h"), "", "no token: the bottom height is not zeroed");
  console.log(`\n### slice 193 portal, what is drawn: ${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})();

function getComputedStyle0(doc, el) { return doc.defaultView.getComputedStyle(el).display; }
