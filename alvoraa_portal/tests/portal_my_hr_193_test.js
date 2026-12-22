/* Slice 193: the portal inside the one-app wrapper. The app's page view adds the token "AlvoraMyHr/1" to the user
   agent. With it the portal hides its own bottom bar, Sign out, My Account, Log out and Check In, and the Home line says
   where Check in is now. Without it (Chrome, an older app) every one of them draws as before, word for word (AC-15, AC-17).
   Run: node alvoraa_portal/tests/portal_my_hr_193_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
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
const OLD_LINE = "Check in and out with the Alvora Attendance app. Tap the X at the top to go back.";
const NEW_LINE = "To check in or out, tap Check in at the bottom of the screen.";

function load(userAgent, search) {
  const status = {employee: {name: "E1", employee_name: "Rahul Kumar", designation: "Driver", department: "Ops"},
    checked_in: false, last_action: null, marks: {}};
  const answer = fn => fn === "get_checkin_status" ? {message: status}
    : fn === "get_portal_context" ? {message: {employee_id: "E1", employee_name: "Rahul Kumar", dashboard: {}, cycle: null}}
    : fn === "get_checkin_form" ? {message: {employee: "E1", manager: "Ravi Menon", due: true, checked_in: false, label: "December 2026",
        next_due: "2027-01-01", rhythm: "Monthly", words: 500, goals: [{goal: "G1", goal_name: "Deliver on time", kra: "", last: null}]}}
    : {message: []};
  return new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true, url: "http://grace.localhost/hrms-employee" + search,
    beforeParse(w) {
      if (userAgent) Object.defineProperty(w.navigator, "userAgent", {get: () => userAgent});
      w.fetch = (url) => Promise.resolve({ok: true, status: 200, json: () => Promise.resolve(answer(method(url))), text: () => Promise.resolve("")});
      w.frappe = {csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint: () => {},
        call: (o) => { const fn = method(o.method); const xhr = {status: 200};
          setTimeout(() => { o.always && o.always({}); o.callback && o.callback(answer(fn)); }, 0); return xhr; }};
    },
  });
}

(async () => {
  const chrome = "Mozilla/5.0 (Linux; Android 14; Pixel) AppleWebKit/537.36 Chrome/134.0 Mobile Safari/537.36";
  const inApp = load(chrome + " AlvoraMyHr/1", "?from=app");
  await settle(150);
  const a = inApp.window.document;
  eq(a.documentElement.classList.contains("in-my-hr-app"), true, "token present: the page is marked, which hides the bar, Sign out, My Account and Log out");
  eq(a.getElementById("ci-btn").style.display, "none", "token present: the portal's own Check In is hidden");
  const line = a.getElementById("ci-from-app");
  eq(line && line.textContent, NEW_LINE, "token present: the Home line says where Check in is");

  const old = load(chrome, "?from=app");
  await settle(150);
  const o = old.window.document;
  eq(o.documentElement.classList.contains("in-my-hr-app"), false, "token absent (older app): nothing is hidden");
  eq(o.getElementById("ci-btn").style.display, "none", "token absent, from=app: Check In is hidden as in slice 187");
  eq(o.getElementById("ci-from-app").textContent, OLD_LINE, "token absent: the old words, word for word (AC-17)");

  const web = load(chrome, "");
  await settle(150);
  const w = web.window.document;
  eq(w.documentElement.classList.contains("in-my-hr-app"), false, "a browser: not marked");
  eq(w.getElementById("ci-btn").style.display, "", "a browser: the Check In button shows");
  eq(w.getElementById("ci-from-app"), null, "a browser: no line");

  /* A token that is only part of a word is not the token. */
  const lookalike = load(chrome + " NotAlvoraMyHr/1 AlvoraMyHrX", "");
  await settle(100);
  eq(lookalike.window.document.documentElement.classList.contains("in-my-hr-app"), false, "a look-alike is not the token");

  /* The hide rules and the things they hide must still be there and still match. */
  const css = fs.readFileSync(path.join(__dirname, "..", "alvoraa_portal", "public", "css", "ess", "frame.css"), "utf8");
  for (const sel of [".bottom-nav", ".mob-signout", 'a[href="/me"]', 'a[href="/logout"]']) {
    eq(css.includes("html.in-my-hr-app") && new RegExp("in-my-hr-app[^{]*" + sel.replace(/[.[\]/]/g, "\\$&")).test(css), true, "frame.css hides " + sel + " only under the token class");
  }
  eq(/class="mob-signout"/.test(html) && /href="\/me"/.test(html) && /href="\/logout"/.test(html) && /class="bottom-nav"/.test(html), true,
     "the four things the rules hide are still on the page (a rename would leave the rules hiding nothing)");
  eq(/AlvoraMyHr/.test(html), true, "the portal reads the token");

  /* W-5a: the goal check-in no-signal line has both versions. */
  eq(html.includes("What you wrote is still here, but only while My HR stays open. Try again when you have signal, before My HR locks."), true,
     "the app's no-signal line (W-5a) is in the page");
  eq(html.includes("What you wrote is still here and saved on this phone. Try again when you have signal."), true,
     "the browser keeps its own no-signal line");

  /* The goal check-in sheet (decision of 22 Dec 2026). In the app, My HR locks after the hour and clears what was
     typed, so the sheet must not promise the words are kept on the phone. A browser keeps its own line. */
  const APP_KEPT = "Your words are kept while My HR stays open. Send them before it locks.";
  const WEB_KEPT = "Your words are kept on this phone until you send them.";
  const sheetText = async (page) => { page.window.ciOpenForm(); await settle(120);
    const ov = page.window.document.getElementById("hm-ov"); return ov ? ov.textContent : ""; };
  const appSheet = await sheetText(inApp), webSheet = await sheetText(web), oldSheet = await sheetText(old);
  eq(appSheet.includes("Deliver on time"), true, "the check-in sheet opened in the app (the goal is on it)");
  eq(appSheet.includes(APP_KEPT), true, "in the app: the sheet says the words are kept only while My HR stays open");
  eq(appSheet.includes(WEB_KEPT), false, "in the app: the sheet does not promise the words are kept on the phone");
  eq(webSheet.includes(WEB_KEPT) && !webSheet.includes(APP_KEPT), true, "a browser: the sheet keeps its own line, word for word");
  eq(oldSheet.includes(WEB_KEPT) && !oldSheet.includes(APP_KEPT), true, "an older app (no token): the sheet keeps the old line");

  /* No server code reads the token (SEC-13, AC-20). */
  const root = path.join(__dirname, "..", "alvoraa_portal");
  const hits = [];
  (function walk(dir) {
    for (const e of fs.readdirSync(dir, {withFileTypes: true})) {
      const p = path.join(dir, e.name);
      if (e.isDirectory()) { if (e.name !== "tests" && e.name !== "node_modules" && e.name !== "public") walk(p); }
      else if (e.name.endsWith(".py") && fs.readFileSync(p, "utf8").includes("AlvoraMyHr")) hits.push(p);
    }
  })(root);
  eq(hits.length, 0, "no server Python reads the token (" + hits.length + " files)");

  console.log(`\n### slice 193 portal in the one app: ${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})();
