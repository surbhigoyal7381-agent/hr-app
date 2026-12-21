/* Slice 187: when My HR was opened from the phone app (the address carries from=app), Home draws no Check In /
   Check Out button, only one line that says where to go. Without the marker the button is there as before.
   Also pins the third Check In button (the preview page's #nf-home-checkin-btn in next-home.js): the live page
   must not load next-home.js. If someone swaps the live page onto the preview's Home, this fails and the hide
   has to follow. Run: node alvoraa_portal/tests/portal_my_hr_187_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (got === want ? ok(m) : bad(m + ": got <" + got + "> want <" + want + ">"));
const method = s => String(s).split(".").pop();
const settle = ms => new Promise(r => setTimeout(r, ms));

function load(search, checkedIn) {
  const status = {employee: {name: "E1", employee_name: "Rahul Kumar", designation: "Driver", department: "Ops"},
    checked_in: !!checkedIn, last_action: checkedIn ? {time: "2026-12-18 09:00:00"} : null, marks: {}};
  const answer = fn => fn === "get_checkin_status" ? {message: status}
    : fn === "get_portal_context" ? {message: {employee_id: "E1", employee_name: "Rahul Kumar", dashboard: {}, cycle: null}} : {message: []};
  return new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true, url: "http://grace.localhost/hrms-employee" + search,
    beforeParse(w) {
      w.fetch = (url) => Promise.resolve({ok: true, status: 200, json: () => Promise.resolve(answer(method(url))), text: () => Promise.resolve("")});
      w.frappe = {csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint: () => {},
        call: (o) => { const fn = method(o.method); const xhr = {status: 200};
          setTimeout(() => { o.always && o.always({}); o.callback && o.callback(answer(fn)); }, 0); return xhr; }};
    },
  });
}

(async () => {
  for (const [label, checkedIn] of [["not checked in", false], ["checked in", true]]) {
    const inApp = load("?from=app", checkedIn);
    await settle(150);
    const d = inApp.window.document;
    eq(d.getElementById("ci-btn").style.display, "none", "inside the app view, Check In/Out is hidden (" + label + ")");
    const line = d.getElementById("ci-from-app");
    eq(line && line.textContent, "Check in and out with the Alvora Attendance app. Tap the X at the top to go back.", "and one line says where to go (" + label + ")");
    eq(d.querySelectorAll("#ci-from-app").length, 1, "the line is drawn once (" + label + ")");

    const plain = load("", checkedIn);
    await settle(150);
    const p = plain.window.document;
    eq(p.getElementById("ci-btn").style.display, "", "without the marker the button shows as before (" + label + ")");
    eq(p.getElementById("ci-from-app"), null, "and there is no line (" + label + ")");

    const other = load("?from=web", checkedIn);
    await settle(150);
    eq(other.window.document.getElementById("ci-btn").style.display, "", "a different from= value does not hide it (" + label + ")");
  }

  /* The pin. The live page must not carry the preview Home's own Check In. */
  const nextHome = fs.readFileSync(path.join(__dirname, "..", "alvoraa_portal", "public", "js", "ess", "next-home.js"), "utf8");
  eq(/nf-home-checkin-btn/.test(nextHome), true, "pin: the preview Home still has its own Check In button");
  eq(/next-home\.js/.test(fs.readFileSync(process.argv[2], "utf8")), false, "pin: the live page does not load next-home.js, so the app view hides every Check In it shows");
  eq(/nf-home-checkin-btn/.test(html), false, "pin: and the live page has no #nf-home-checkin-btn");

  console.log(`\n### slice 187 My HR view: ${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})();
