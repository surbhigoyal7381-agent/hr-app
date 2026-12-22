// Slice 193, written by the test engineer, apart from the engineer's own tests.
// What each test proves is named in its title. Where the app is wrong today, the
// test is marked `todo` with the defect number from 04-test-report.md: it runs, it
// fails for the reason written, and it does not turn the suite red. Remove the
// `todo` when the defect is fixed.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.join(__dirname, "..");
const read = (f) => fs.readFileSync(path.join(root, f), "utf8");
const strings = require("../web/js/strings.js");
const screens = require("../web/js/checkin-screens.js");
const myHr = require("../web/js/my-hr.js");

// Typographic apostrophes are the same words; the design wrote straight ones.
const plain = (s) => String(s).replace(/[\u2018\u2019]/g, "'");

// ── (a) F-1: forgetting the phone wipes My HR, for each way a phone is forgotten ──

// Pull a named function out of checkin.js by matching its braces, so the REAL code runs.
function functionSource(src, name) {
  const start = src.indexOf("  function " + name + "(");
  assert.ok(start >= 0, "function not found: " + name);
  let depth = 0;
  let i = src.indexOf("{", start);
  for (; i < src.length; i++) {
    if (src[i] === "{") depth++;
    else if (src[i] === "}" && --depth === 0) break;
  }
  return src.slice(start, i + 1);
}

// A phone world: the real forgetPhoneLocally, signInAgain, confirmRemove, doRemove
// and handleGateRefusal, with the phone's pieces stubbed and every call logged in order.
function phone(opts = {}) {
  const src = read("web/js/checkin.js");
  const names = ["forgetPhoneLocally", "signInAgain", "confirmRemove", "doRemove", "handleGateRefusal", "wipeMyHr", "wipeIfStopped"];
  const table = /  var WIPE_ON_REFUSAL = [^\n]*/.exec(src);
  assert.ok(table, "the refusal table WIPE_ON_REFUSAL is in checkin.js");
  const body = table[0] + "\n" + names.map((n) => functionSource(src, n)).join("\n");
  const log = [];
  const state = { onMyHr: true, secret: "S", origin: "https://x.alvoraa.co", company: "X", status: {}, removeLocal: !!opts.removeLocal };
  const win = {
    AlvoraaDeviceSecret: { clear: () => { log.push("secret-cleared"); return Promise.resolve(); } },
    AlvoraaNoticeCache: { clear: () => log.push("notice-cleared") },
    AlvoraaTheme: { reset: () => log.push("theme") },
    AlvoraaGateRefusal: require("../web/js/gate-refusal.js"),
    AlvoraaSignin: { start: () => log.push("signin-start") },
    AlvoraaJoin: { start: () => log.push("join-start") },
    AlvoraaApi: { removeMyPhone: () => Promise.resolve(opts.removeAnswer || { ok: true }) },
  };
  const plugin = { wipe: () => { log.push("wipe"); return Promise.resolve(); } };
  const fn = new Function("state", "stopCamera", "myHrPlugin", "window", "localStorage", "COMPANY_NAME_KEY",
    "el", "showProblem", "renderNoticeAgain", "probeNotice", "loadStatus",
    body + "\nreturn { forgetPhoneLocally, signInAgain, confirmRemove, doRemove, handleGateRefusal, wipeIfStopped };");
  const el = () => ({ hidden: false, textContent: "" });
  const api = fn(state, () => {}, () => (opts.noPlugin ? null : plugin), win, { removeItem() {} }, "k",
    el, (code) => log.push("problem:" + code), () => log.push("notice-again"), () => {}, () => log.push("load-status"));
  return { api, log, state };
}
const settle = () => new Promise((r) => setTimeout(r, 5));

test("F-1 (phone removed by HR or by the worker, on the server's word): My HR is wiped before the join screen", async () => {
  for (const code of ["NOT_SET_UP", "DEVICE_PENDING", "DEVICE_REMOVED"]) {
    const p = phone();
    p.api.handleGateRefusal(code, {});
    await settle();
    assert.ok(p.log.includes("wipe"), code + ": wipe is called");
    assert.ok(p.log.indexOf("wipe") < p.log.indexOf("join-start"), code + ": wipe comes before the next person can join");
  }
});

test("F-1 (password changed): My HR is wiped before the sign-in screen opens", async () => {
  const p = phone();
  p.api.handleGateRefusal("PASSWORD_CHANGED_SIGN_IN_AGAIN", {});
  await settle();
  assert.ok(p.log.includes("wipe"));
  assert.ok(p.log.indexOf("wipe") < p.log.indexOf("signin-start"));
});

test("F-1 (worker taps Remove this phone): wiped on the local remove and on the server remove, and not when there is no internet", async () => {
  const local = phone({ removeLocal: true });
  local.api.confirmRemove();
  await settle();
  assert.ok(local.log.includes("wipe") && local.log.includes("join-start"));

  const online = phone({ removeAnswer: { ok: true } });
  online.api.confirmRemove();
  await settle();
  assert.ok(online.log.includes("wipe"));

  const gone = phone({ removeAnswer: { ok: false, code: "DEVICE_REMOVED" } });
  gone.api.confirmRemove();
  await settle();
  assert.ok(gone.log.includes("wipe"), "already gone on the server: still forgotten here, so still wiped");

  // The phone is NOT forgotten when there is no internet, so nothing may be wiped and nothing may join.
  const offline = phone({ removeAnswer: { ok: false, code: "NO_INTERNET" } });
  offline.api.confirmRemove();
  await settle();
  assert.deepEqual(offline.log.filter((x) => x === "wipe" || x === "join-start"), []);
});

test("F-1 (a phone with no My HR plugin at all): forgetting still finishes and the next screen still comes", async () => {
  const p = phone({ noPlugin: true });
  p.api.handleGateRefusal("DEVICE_REMOVED", {});
  await settle();
  assert.ok(p.log.includes("secret-cleared") && p.log.includes("join-start"));
});

test("D-1 (SEC-10, AC-29, AC-57): a refusal that says blocked or left wipes My HR at once, on EVERY path that draws it (security m-1)", async () => {
  // The wipe lives in showProblem's first statement, so a punch, the start screen and a My HR open all reach it.
  const src = read("web/js/checkin.js");
  const shows = functionSource(src, "showProblem");
  const firstStatement = shows.slice(shows.indexOf("{") + 1).trim().split("\n")[0].trim();
  assert.equal(firstStatement, "wipeIfStopped(code);", "showProblem starts by wiping for a stopped phone");
  for (const code of ["DEVICE_BLOCKED", "DEVICE_REPLACED", "DEVICE_REMOVED", "LOGIN_UNLINKED", "EMPLOYEE_NOT_ACTIVE"]) {
    const p = phone();
    p.api.wipeIfStopped(code);
    await settle();
    assert.ok(p.log.includes("wipe"), code + ": My HR is wiped");
  }
  for (const code of ["APP_TOO_OLD", "NO_INTERNET", "LOCATION_OUTSIDE", "MYHR_OPEN"]) {
    const p = phone();
    p.api.wipeIfStopped(code);
    await settle();
    assert.ok(!p.log.includes("wipe"), code + ": an ordinary problem does not wipe My HR");
  }
});

// ── (g) the agreed words W-1 to W-6 (01b section 14), exactly ──────────────────

test("W-1: the old-phone note says exactly the agreed words", () => {
  const t = (k) => plain(strings.t(k));
  assert.equal(t("phoneHeading"), "My HR is not available on this phone");
  assert.equal(t("phoneLine"), "This phone's software is too old to keep your pay private in this app. Check in works as normal.");
  assert.equal(t("phoneCode"), "To ask about My HR, tell HR this code: MYHR-PHONE");
});

test("W-2: the locked screen says exactly the agreed four lines and names no cause", () => {
  const t = (k) => plain(strings.t(k));
  assert.equal(t("lockedHeading"), "My HR is locked");
  assert.equal(t("lockedLine1"), "Open it again with your fingerprint or phone PIN.");
  assert.equal(t("lockedLine2"), "Anything you had not sent is not saved.");
  assert.equal(t("lockedLine3"), "Check in still works. You did nothing wrong.");
  assert.equal(t("lockedButton"), "Open My HR");
});

test("W-3 and W-4: the two payslip lines say exactly the agreed words; W-3 never says internet, host, file or size", () => {
  const t = (k) => plain(strings.t(k));
  const w3 = t("stripRefused");
  assert.equal(w3, "We could not download this file. Tap Download PDF to try again. If it still does not work, tell HR this code: MYHR-FILE.");
  assert.doesNotMatch(w3, /internet|alvoraa|\.pdf|MB|KB|http/i);
  assert.equal(t("stripNoViewer"),
    "This phone has no app that can open PDF files. You can still read your payslip on this page. To save a copy, install a PDF reader from the Play Store, then tap Download PDF again.");
});

test("W-5b: the standing Settings line says exactly the agreed words", () => {
  const t = (k) => plain(strings.t(k));
  assert.equal(t("myHrPdfHeading"), "Payslips and your phone's PDF app");
  assert.equal(t("myHrPdfLine"),
    "Payslips you open in your phone's PDF app may stay in that app. We cannot delete them from there. Delete them in that app when you are done.");
});

test("W-5a: the portal's in-app line says exactly the agreed words (the portal file, not the app)", () => {
  const portal = fs.readFileSync(path.join(root, "../../alvoraa_portal/alvoraa_portal/public/js/ess/portal.js"), "utf8");
  assert.ok(portal.includes("Not sent. There is no signal. What you wrote is still here, but only while My HR stays open. Try again when you have signal, before My HR locks."));
});

test("W-6: the 11th ticket gets its own screen with the agreed words, the wait phrase, the code, and not the 'check your internet' words", () => {
  const cases = [[30, "a minute"], [60, "a minute"], [300, "5 minutes"], [3600, "an hour"]];
  for (const [secs, phrase] of cases) {
    const s = screens.screenFor("MYHR_WAIT", { retry_after_s: secs }, {});
    assert.equal(s.heading, "Too many tries");
    assert.equal(s.body, "Please wait " + phrase + ", then tap Try again. Check in still works.");
    assert.equal(s.footerCode, "MYHR-WAIT");
    assert.deepEqual(s.buttons, ["Try again"]);
    assert.doesNotMatch(JSON.stringify(s), /internet/i);
  }
  // And the opener routes the server's TOO_MANY_TRIES there, not to "could not open".
  const deps = {
    origin: "https://sargam.alvoraa.co", buildType: "release",
    portalState: () => ({ supported: true, open: false }), hasScreenLock: () => true, promptForLock: () => Promise.resolve(),
    showNoLockWarning: () => Promise.resolve(), showPortal: () => Promise.resolve(), openPortal: () => Promise.resolve(),
    startMyHr: () => Promise.resolve({ ok: false, code: "TOO_MANY_TRIES", values: { retry_after_s: 300 } }),
  };
  return myHr.createOpener().open(deps).then((done) => {
    assert.equal(done.outcome, "wait");
    assert.equal(done.values.retry_after_s, 300);
  });
});

test("the My HR could-not-open and could-not-sign-in screens say exactly the agreed words (AC-34, AC-35)", () => {
  const open = screens.screenFor("MYHR_OPEN", {}, {});
  assert.equal(open.heading, "My HR could not open");
  assert.equal(open.body, "Check that your phone has internet, then try again.");
  assert.equal(open.card.note, "Still not opening? Tell HR this code: MYHR-OPEN");
  assert.deepEqual(open.buttons, ["Try again"], "no Back to Check In button");
  const refused = screens.screenFor("SIGN_IN_IN_PORTAL", {}, {});
  assert.equal(refused.heading, "My HR could not sign you in");
  assert.equal(refused.body, "Checking in still works. Ask HR to help you open My HR on this phone.");
  assert.equal(refused.footerCode, "PORTAL-NOSIGNIN");
  assert.deepEqual(refused.buttons, [], "no button, and no password button");
});

test("every help code on a screen is written in the HR note (AC-82)", () => {
  const note = fs.readFileSync(path.join(root, "..", "..", "docs", "slices", "193-one-app-portal-wrapper", "06-hr-note-why-no-my-hr-tab.md"), "utf8");
  for (const code of ["MYHR-OPEN", "PORTAL-NOSIGNIN", "MYHR-PHONE", "MYHR-FILE", "MYHR-WAIT"]) {
    assert.ok(note.includes(code), code + " is missing from the HR note");
  }
});

// ── (h) the in-app browser is gone from everywhere ──────────────────────────────

test("(h) @capacitor/browser is gone from package.json, the lock file, both Gradle files, every Java file and the bundled page (OPS-34, AC-87)", () => {
  const pkg = JSON.parse(read("package.json"));
  assert.equal("@capacitor/browser" in (pkg.dependencies || {}), false);
  assert.equal("@capacitor/browser" in (pkg.devDependencies || {}), false);
  const lock = JSON.parse(read("package-lock.json"));
  assert.equal(Object.keys(lock.packages || {}).some((k) => k.includes("capacitor/browser")), false, "lock packages");
  assert.equal(JSON.stringify(lock).includes("capacitor/browser"), false, "lock, anywhere");
  for (const f of ["android/capacitor.settings.gradle", "android/app/capacitor.build.gradle", "android/app/build.gradle"]) {
    assert.doesNotMatch(read(f), /capacitor-browser|capacitor\/browser|capacitorjs\.plugins\.browser/i, f);
  }
  const javaDir = path.join(root, "android/app/src/main/java");
  const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]);
  for (const f of walk(javaDir)) assert.doesNotMatch(fs.readFileSync(f, "utf8"), /capacitorjs\.plugins\.browser|\bBrowser\.open\b/, f);
  for (const f of fs.readdirSync(path.join(root, "web/js")).filter((n) => n.endsWith(".js"))) {
    assert.doesNotMatch(read("web/js/" + f), /plugin\("Browser"\)|openBrowser|Browser\.open/, f);
  }
  assert.doesNotMatch(read("web/js/my-hr.js"), /openBrowser/, "mint no longer calls deps.openBrowser");
});

// ── (c) the Java gate: gaps found by reading it against 01c section 9b ─────────

test("D-2 (01c 9b rule J10, SEC-4): the gate must fail when mixed content is allowed on the portal view", async () => {
  const { checkJava } = await import("../scripts/check_app.mjs");
  const files = {
    "co/alvoraa/app/PortalView.java": `package a; final class PortalView { void b(WebView w){
      WebViewCompat.setProfile(w,"portal"); s.setJavaScriptEnabled(true); s.setAllowFileAccess(false); s.setAllowContentAccess(false);
      s.setGeolocationEnabled(false); s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW); }
      void wipe(){ emptyProfile(); } void o(){ view.loadUrl(HostRule.openingAddress(a,"release")); }
      public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d){return true;}
      public boolean onConsoleMessage(ConsoleMessage m){return true;} void onPageStarted(){} }`,
    "co/alvoraa/app/MainActivity.java": "public class MainActivity { public void onCreate(Bundle b){ PortalView.wipeAtStart(this); super.onCreate(b);} }",
    "co/alvoraa/app/MyHrPlugin.java": "class MyHrPlugin { void open(){shown(true);} void show(){shown(true);} void hide(){shown(false);} void wipeNow(){shown(false);} void shown(boolean on){ getActivity().setRecentsScreenshotEnabled(!on);} protected void handleOnDestroy(){ wipeNow(); } }",
  };
  assert.ok(checkJava(files).length > 0, "the gate passed a portal view with MIXED_CONTENT_ALWAYS_ALLOW");
});

test("D-3 (J25): the gate fails an empty handleOnDestroy that does not wipe anything", async () => {
  const { checkJava } = await import("../scripts/check_app.mjs");
  const good = {
    "co/alvoraa/app/PortalView.java": `package a; final class PortalView { void b(WebView w){
      WebViewCompat.setProfile(w,"portal"); s.setJavaScriptEnabled(true); s.setAllowFileAccess(false); s.setAllowContentAccess(false);
      s.setGeolocationEnabled(false); s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW); }
      void wipe(){ emptyProfile(); } void o(){ view.loadUrl(HostRule.openingAddress(a,"release")); }
      public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d){return true;}
      public boolean onConsoleMessage(ConsoleMessage m){return true;} void onPageStarted(){} }`,
    "co/alvoraa/app/MainActivity.java": "public class MainActivity { public void onCreate(Bundle b){ PortalView.wipeAtStart(this); super.onCreate(b);} }",
    "co/alvoraa/app/MyHrPlugin.java": "class MyHrPlugin { void open(){shown(true);} void show(){shown(true);} void hide(){shown(false);} void wipeNow(){shown(false);} void shown(boolean on){ getActivity().setRecentsScreenshotEnabled(!on);} protected void handleOnDestroy(){  } }",
  };
  const problems = checkJava(good);
  assert.ok(problems.some((p) => p.includes("J25,")), "an empty handleOnDestroy satisfied J25: " + JSON.stringify(problems));
  assert.equal(problems.length, 1, "only J25 fails in this sample, so the test is about J25: " + JSON.stringify(problems));
});

test("the gate's J20 and the real MainActivity: the wipe is the first thing onCreate does, before super.onCreate loads the app page", () => {
  const main = read("android/app/src/main/java/co/alvoraa/app/MainActivity.java");
  const body = main.slice(main.indexOf("public void onCreate"));
  assert.ok(body.indexOf("PortalView.wipeAtStart") >= 0);
  assert.ok(body.indexOf("PortalView.wipeAtStart") < body.indexOf("super.onCreate"), "wipe before anything loads");
});

test("the real portal view: every permission asked by a page is denied, nothing is granted, and the view has no bridge (SEC-2, SEC-4)", () => {
  // comments stripped: the file's own comment says "never import com.getcapacitor"
  const java = read("android/app/src/main/java/co/alvoraa/app/PortalView.java")
    .replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");
  assert.match(java, /onPermissionRequest\([^)]*\)\s*\{\s*request\.deny\(\);\s*\}/);
  assert.match(java, /callback\.invoke\(origin,\s*false,\s*false\)/);
  assert.doesNotMatch(java, /request\.grant|invoke\(origin,\s*true/);
  assert.match(java, /MIXED_CONTENT_NEVER_ALLOW/);
  assert.match(java, /new WebView\(activity\)/);
  assert.doesNotMatch(java, /getBridge|com\.getcapacitor/);
});

test("the manifest holds no new permission and no second process; the file provider shares the payslips folder only for read (AC-42, M1, M4)", () => {
  const manifest = read("android/app/src/main/AndroidManifest.xml");
  const perms = [...manifest.matchAll(/<uses-permission[^>]*android:name="([^"]+)"/g)].map((m) => m[1]).sort();
  const before = require("child_process").execFileSync("git", ["show", "origin/dev:mobile/field-app/android/app/src/main/AndroidManifest.xml"],
    { cwd: root, encoding: "utf8" });
  const was = [...before.matchAll(/<uses-permission[^>]*android:name="([^"]+)"/g)].map((m) => m[1]).sort();
  assert.deepEqual(perms, was, "the permission list did not change");
  assert.doesNotMatch(manifest, /android:process=/);
  assert.match(manifest.replace(/<!--[\s\S]*?-->/g, ""), /<meta-data android:name="android\.webkit\.WebView\.MetricsOptOut"\s+android:value="true"\s*\/>/);
});

// ── AC-1, AC-4, AC-51: when the bar is drawn and when the app is the plain Check In app ──

// The real drawBar from checkin.js with a tiny stand-in for the page.
function barWorld(status, flags) {
  const src = read("web/js/checkin.js");
  const bar = src.slice(src.indexOf("  var BAR_SCREENS = {"), src.indexOf("  var STRIP_SECONDS"));
  const body = bar + "\n" + functionSource(src, "drawBar") + "\nreturn { drawBar };";
  const nodes = {};
  const node = (id) => (nodes[id] = nodes[id] || {
    hidden: false, textContent: "", attrs: {}, classes: new Set(),
    setAttribute(k, v) { this.attrs[k] = v; },
    classList: { toggle: (c, on) => (on ? nodes[id].classes.add(c) : nodes[id].classes.delete(c)) },
    getBoundingClientRect: () => ({ height: 64 }),
  });
  const body_ = { classList: { toggle: (c, on) => (on ? node("body").classes.add(c) : node("body").classes.delete(c)) } };
  const state = Object.assign({ status, portalOk: true, keyboardUp: false, onMyHr: false, myHrProblem: false }, flags);
  const fn = new Function("state", "window", "document", "el", "t", body);
  const doc = { body: body_, documentElement: { style: { setProperty() {} } } };
  const api = fn(state, { AlvoraaMyHr: myHr }, doc, node, (k) => k);
  return { draw: (screen) => api.drawBar(screen), node, state };
}

test("AC-1/AC-4/AC-51: the bar shows only for a login the server says My HR is meant for, on a phone that can hold it, on the right screens", () => {
  const screensWithBar = ["home", "settings", "records", "myHrOpening", "myHrLocked", "myHrNoLock"];
  const screensWithout = ["camera", "notice", "join", "signin", "homeLoading", "problem"];
  const yes = barWorld({ my_hr_for_you: 1 });
  for (const s of screensWithBar) assert.equal(yes.draw(s), true, s + " has the bar");
  for (const s of screensWithout) assert.equal(yes.draw(s), false, s + " has no bar");
  assert.equal(barWorld({ my_hr_for_you: 1 }, { myHrProblem: true }).draw("problem"), true, "a My HR problem keeps the bar");
  // plain Check In app, all the same: key 0, key missing (an older server), a phone that cannot hold it, the keyboard up
  for (const [name, w] of Object.entries({
    "key 0": barWorld({ my_hr_for_you: 0 }),
    "key missing": barWorld({ my_hr: 1 }),
    "no status yet": barWorld(null),
    "phone cannot hold it": barWorld({ my_hr_for_you: 1 }, { portalOk: false }),
    "keyboard up": barWorld({ my_hr_for_you: 1 }, { keyboardUp: true }),
  })) {
    for (const s of screensWithBar) assert.equal(w.draw(s), false, name + " / " + s);
    assert.equal(w.node("app-foot").hidden, true, name + ": the bar is hidden");
  }
  // the old key alone (the tenant's switch) must never draw the tab
  assert.equal(barWorld({ my_hr: 1, my_hr_for_you: 0 }).draw("home"), false);
});

test("AC-1: the selected tab has the 'current page' signal for a screen reader, and only one tab at a time", () => {
  const w = barWorld({ my_hr_for_you: 1 });
  w.draw("home");
  assert.equal(w.node("bar-checkin").attrs["aria-current"], "page");
  assert.equal(w.node("bar-myhr").attrs["aria-current"], "false");
  w.state.onMyHr = true;
  w.draw("home");
  assert.equal(w.node("bar-myhr").attrs["aria-current"], "page");
  assert.equal(w.node("bar-checkin").attrs["aria-current"], "false");
});

// ── Decision of 22 Dec 2026: the two long payslip lines stay until tapped away ──

// The real say and onPortalEvent from checkin.js, with a stand-in page and a clock we hold.
function stripWorld() {
  const src = read("web/js/checkin.js");
  const head = src.slice(src.indexOf("  var STRIP_SECONDS"), src.indexOf("  function myHrPlugin"));
  const words = /  var STRIP_WORDS = \{[\s\S]*?\};/.exec(src);
  assert.ok(words, "the table STRIP_WORDS is in checkin.js");
  const body = head + words[0] + "\n" + functionSource(src, "say") + "\n" + functionSource(src, "onPortalEvent")
    + "\nreturn { say, onPortalEvent };";
  const nodes = {};
  const el = (id) => (nodes[id] = nodes[id] || { hidden: true, textContent: "" });
  const timers = [];
  const setT = (fn, ms) => { timers.push({ fn, ms, live: true }); return timers.length; };
  const clearT = (n) => { if (timers[n - 1]) timers[n - 1].live = false; };
  const fn = new Function("state", "el", "t", "myHrPlugin", "setTimeout", "clearTimeout", "drawLocked", "goHome", body);
  const api = fn({ onMyHr: false }, el, (k) => strings.t(k), () => null, setT, clearT, () => {}, () => {});
  const live = () => timers.filter((x) => x.live);
  return { api, el, live };
}

test("the two long payslip lines (W-3, W-4) stay until Close is tapped: no timer hides them", () => {
  for (const [kind, key] of [["download-refused", "stripRefused"], ["payslip-no-viewer", "stripNoViewer"]]) {
    const w = stripWorld();
    w.api.onPortalEvent({ kind });
    assert.equal(w.el("app-strip-text").textContent, strings.t(key), kind + ": the agreed words are on the strip");
    assert.equal(w.el("app-strip").hidden, false, kind + ": the strip shows");
    assert.equal(w.el("app-strip-close").hidden, false, kind + ": Close shows");
    assert.equal(w.el("app-strip-close").textContent, "Close");
    assert.equal(w.live().length, 0, kind + ": nothing is set to hide it");
    w.api.say("");   // what the Close tap runs
    assert.equal(w.el("app-strip").hidden, true, kind + ": Close hides it");
    assert.equal(w.el("app-strip-close").hidden, true);
  }
});

test("every other strip line still goes by itself after 8 seconds, with no Close", () => {
  for (const kind of ["payslip-preparing", "payslip-failed", "download-blob"]) {
    const w = stripWorld();
    w.api.onPortalEvent({ kind });
    assert.equal(w.el("app-strip").hidden, false, kind);
    assert.equal(w.el("app-strip-close").hidden, true, kind + ": no Close on a short line");
    assert.deepEqual(w.live().map((x) => x.ms), [8000], kind + ": one timer, 8 seconds");
    w.live()[0].fn();
    assert.equal(w.el("app-strip").hidden, true, kind + ": hidden when the timer fires");
  }
});

test("a short line after a long one takes the strip over: Close goes, the 8 seconds start; and a long one after a short one stops the clock", () => {
  const w = stripWorld();
  w.api.onPortalEvent({ kind: "download-refused" });
  w.api.onPortalEvent({ kind: "payslip-preparing" });
  assert.equal(w.el("app-strip-close").hidden, true);
  assert.equal(w.live().length, 1);
  w.api.onPortalEvent({ kind: "payslip-no-viewer" });
  assert.equal(w.live().length, 0, "the short line's timer must not hide the long line");
  assert.equal(w.el("app-strip-close").hidden, false);
});

test("the Close tap is wired: the button is inside the strip with the action, and the action clears the strip", () => {
  const page = read("web/index.html");
  const strip = page.slice(page.indexOf('id="app-strip"'), page.indexOf('id="app-bar"'));
  assert.match(strip, /<button type="button" class="strip-close" id="app-strip-close" data-action="strip-close" hidden><\/button>/);
  assert.match(strip, /id="app-strip-text"/);
  assert.match(read("web/js/checkin.js"), /"strip-close": function \(\) \{ say\(""\); \},/);
});

test("MYHR-SAVE: the cannot-save line says exactly the agreed words", () => {
  assert.equal(plain(strings.t("stripBlob")), "Saving this file is not available in the app yet. Ask HR for a copy. Code for HR: MYHR-SAVE");
});
