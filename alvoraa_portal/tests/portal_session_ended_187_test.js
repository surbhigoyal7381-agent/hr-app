/* Slice 187 (AC-92): on the LIVE portal page, a call that fails because the session has ended sends the worker to
   sign in - to the closed screen's address when the visit began in the app. An ordinary refusal ("you may not see
   this") must NOT leave the page: it still reaches the caller as a refusal. 585 people use this page, so the second
   half matters more than the first. Both call paths are covered: api() and gpFetch().
   Run: node alvoraa_portal/tests/portal_session_ended_187_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM, VirtualConsole } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (got === want ? ok(m) : bad(m + ": got <" + got + "> want <" + want + ">"));
const settle = ms => new Promise(r => setTimeout(r, ms));

/* answer = {status, body}; cookie = the user_id cookie the answer left behind. */
function load(search, cookie, answer) {
  const nav = [];
  const vc = new VirtualConsole();
  vc.on("jsdomError", e => { if (/Not implemented: navigation/.test(e.message)) nav.push(1); });
  const dom = new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc,
    url: "http://grace.localhost/hrms-employee" + search,
    beforeParse(w) {
      w.document.cookie = "user_id=" + cookie;
      const quiet = fn => fn === "get_checkin_status" ? {message: {no_employee: 1}} : {message: []};
      w.fetch = (url) => {
        const fn = String(url).split(".").pop();
        if (fn === "TESTCALL") {
          return Promise.resolve({ok: answer.status < 400, status: answer.status, json: () => Promise.resolve(answer.body), text: () => Promise.resolve("")});
        }
        return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve(quiet(fn)), text: () => Promise.resolve("")});
      };
      w.frappe = {csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint: () => {},
        call: (o) => {
          const fn = String(o.method).split(".").pop();
          const xhr = {status: fn === "TESTCALL" ? answer.status : 200};
          setTimeout(() => {
            if (fn === "TESTCALL") { o.always && o.always(answer.body); }
            else { o.always && o.always({}); o.callback && o.callback(quiet(fn)); }
          }, 0);
          return xhr;
        }};
    },
  });
  return {dom, nav};
}

const PERM = {exc_type: "PermissionError", _server_messages: JSON.stringify([JSON.stringify({message: "You may not see this."})])};

async function viaApi(search, cookie, status, body) {
  const t = load(search, cookie, {status, body});
  await settle(150);
  t.nav.length = 0;
  let failure = null;
  t.dom.window.api("TESTCALL", {}, () => {}, r => { failure = r; });
  await settle(100);
  return {nav: t.nav.length, failure, win: t.dom.window};
}
async function viaGp(search, cookie, status, body) {
  const t = load(search, cookie, {status, body});
  await settle(150);
  t.nav.length = 0;
  let failure = null;
  await t.dom.window.gpFetch("x.y.TESTCALL", {}).catch(e => { failure = e; });
  await settle(50);
  return {nav: t.nav.length, failure, win: t.dom.window};
}

(async () => {
  for (const [path, run] of [["api()", viaApi], ["gpFetch()", viaGp]]) {
    /* the session has ended, as a real request showed it: 403, session_expired in the body, no cookie left */
    let r = await run("?from=app", "", 403, Object.assign({session_expired: 1}, PERM));
    eq(r.nav > 0, true, path + ": a session_expired answer inside the app leaves the page");
    /* or the cookie says Guest */
    r = await run("?from=app", "Guest", 403, PERM);
    eq(r.nav > 0, true, path + ": an ended session inside the app leaves the page");
    eq(r.win.signInAddress(), "/alvoraa-login?redirect-to=%2Fhrms-employee%3Ffrom%3Dapp",
       path + ": it goes to the login page by its own name, with the marker kept");
    r = await run("", "Guest", 403, PERM);
    eq(r.nav > 0, true, path + ": an ended session outside the app also leaves the page");
    eq(r.win.signInAddress(), "/login?redirect-to=%2Fhrms-employee", path + ": to the ordinary sign-in, no marker");
    r = await run("", "", 401, {});
    eq(r.nav > 0, true, path + ": a 401 is an ended session");

    /* an ordinary refusal: still signed in, so the cookie holds the person's own address */
    r = await run("?from=app", "rahul%40example.com", 403, PERM);
    eq(r.nav, 0, path + ": a refusal while signed in does NOT leave the page, even inside the app");
    eq(r.failure && r.failure.kind, "refused", path + ": it still reaches the caller as a refusal");
    r = await run("", "rahul%40example.com", 403, PERM);
    eq(r.nav, 0, path + ": and the same outside the app");
    r = await run("", "", 403, PERM);
    eq(r.nav, 0, path + ": a refusal with no cookie at all is still just a refusal");
    eq(r.failure && r.failure.kind, "refused", path + ": and reaches the caller as one");
    r = await run("", "rahul%40example.com", 417, {exc_type: "ValidationError"});
    eq(r.nav, 0, path + ": an ordinary server error does not leave the page");
  }

  /* the refusal card is still the refusal card */
  const t = load("?from=app", "rahul%40example.com", {status: 403, body: PERM});
  await settle(150);
  const box = t.dom.window.document.createElement("div");
  t.dom.window.document.body.appendChild(box);
  t.dom.window.failBox(box, Object.assign({kind: "refused", status: 403}, PERM), () => {});
  eq(/ask /i.test(box.textContent) && !/Try again/.test(box.textContent), true, "failBox still shows the refusal card with no Try again");
  eq(/My HR has closed/.test(box.textContent), false, "and the closed screen is never shown on this page");

  console.log(`\n### slice 187 session ended on the live page: ${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})();
