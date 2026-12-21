// Slice 187: My HR inside the app, and the phone's own lock before it.
// Pure logic (my-hr.js) with the phone's lock, the server and the portal view
// all stubbed (slice 193 replaced the in-app browser with a view of our own). These prove the app's decisions; AC-90 / HW-9 repeat the lock on a
// real handset, because a stub cannot say what a phone does.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const myHr = require("../web/js/my-hr.js");
const api = require("../web/js/api.js");
const screens = require("../web/js/checkin-screens.js");

const ORIGIN = "https://sargam.alvoraa.co";
const TICKET = "A".repeat(43);
const root = path.join(__dirname, "..");
const read = (f) => fs.readFileSync(path.join(root, f), "utf8");

// A world for one tap: the lock, the server and the portal view, with a log of what
// was called and in which order.
function world(opts = {}) {
  const log = [];
  const deps = {
    origin: opts.origin === undefined ? ORIGIN : opts.origin,
    buildType: "release",
    hasScreenLock: () => {
      log.push("hasScreenLock");
      if (opts.lockThrows) throw new Error("no plugin");
      return Promise.resolve(opts.hasLock !== false);
    },
    promptForLock: () => {
      log.push("prompt");
      // the server must not have been asked yet while the prompt is open (AC-78)
      assert.equal(log.includes("start"), false);
      return opts.promptFails ? Promise.reject({ code: opts.promptFails }) : Promise.resolve();
    },
    showNoLockWarning: () => { log.push("warning"); return Promise.resolve(); },
    startMyHr: () => {
      log.push("start");
      return Promise.resolve(opts.answer || { ok: true, data: { ticket: TICKET } });
    },
    portalState: () => {
      log.push("state");
      return Promise.resolve({ supported: opts.supported !== false, open: !!opts.hourRunning });
    },
    showPortal: () => {
      log.push("showPortal");
      return opts.hourEnded ? Promise.reject({ code: "LOCKED" }) : Promise.resolve();
    },
    openPortal: (url) => {
      log.push("browser:" + url);
      if (opts.unsupportedAtOpen) return Promise.reject({ code: "UNSUPPORTED" });
      return opts.browserFails ? Promise.reject(new Error("no portal view")) : Promise.resolve();
    },
  };
  return { log, deps };
}

const count = (log, what) => log.filter((x) => x === what).length;
const opened = (log) => log.filter((x) => x.startsWith("browser:"));

test("a phone with a lock: the phone's prompt first, then one ticket, then one browser (AC-78, AC-79)", async () => {
  const w = world();
  const done = await myHr.createOpener().open(w.deps);
  assert.equal(done.outcome, "opened");
  assert.deepEqual(w.log.slice(0, 4), ["state", "hasScreenLock", "prompt", "start"]);
  assert.equal(count(w.log, "start"), 1);
  assert.deepEqual(opened(w.log), ["browser:" + ORIGIN + "/api/method/alvoraa_portal.field_app_portal_bridge.open_my_hr?t=" + TICKET]);
  assert.equal(count(w.log, "warning"), 0);
});

test("a wrong finger or a sensor lock-out tells the worker to use the PIN; no ticket, no browser (PM finding 3)", async () => {
  // authenticationFailed is the reachable one. With allowDeviceCredential the
  // phone offers its own PIN, so biometryLockout may never arrive on Android;
  // that half pins the string only (architect R-4).
  for (const code of ["authenticationFailed", "biometryLockout"]) {
    const w = world({ promptFails: code });
    const done = await myHr.createOpener().open(w.deps);
    assert.equal(done.outcome, "tryPin", code);
    assert.equal(count(w.log, "start"), 0, code + ": the server was never asked");
    assert.equal(opened(w.log).length, 0, code);
    assert.equal(count(w.log, "warning"), 0, code);
  }
});

test("the two outcome names are the library's own (a renamed one would fall to the quiet path)", () => {
  const lib = require("fs").readFileSync(
    require.resolve("@aparajita/capacitor-biometric-auth/dist/esm/definitions.js"), "utf8");
  for (const name of ["authenticationFailed", "biometryLockout", "userCancel", "systemCancel"]) {
    assert.ok(lib.includes('BiometryErrorType["' + name + '"]'), name);
  }
});

test("cancelling the prompt: no ticket, no browser, nothing said (AC-80)", async () => {
  for (const code of ["userCancel", "systemCancel"]) {
    const w = world({ promptFails: code });
    const done = await myHr.createOpener().open(w.deps);
    assert.equal(done.outcome, "cancelled", code);
    assert.equal(count(w.log, "start"), 0, code + ": the server was never asked");
    assert.equal(opened(w.log).length, 0, code);
    assert.equal(count(w.log, "warning"), 0, code + ": backing out is not the no-lock case");
  }
});

test("with no hour running, every open asks for the lock; an hour running shows the kept page with no prompt (AC-7)", async () => {
  const opener = myHr.createOpener();
  const w = world();
  await opener.open(w.deps);
  await opener.open(w.deps);
  assert.equal(count(w.log, "prompt"), 2);
});

test("a second tap while one is running does nothing (AC-2)", async () => {
  const opener = myHr.createOpener();
  const w = world();
  const first = opener.open(w.deps);
  const second = await opener.open(w.deps);
  assert.equal(second.outcome, "busy");
  await first;
  assert.equal(count(w.log, "start"), 1);
});

test("no screen lock: one warning, then My HR opens; every tap; no refusal (AC-83, AC-85)", async () => {
  const opener = myHr.createOpener();
  const w = world({ hasLock: false });
  const a = await opener.open(w.deps);
  const b = await opener.open(w.deps);
  assert.equal(a.outcome, "opened");
  assert.equal(b.outcome, "opened");
  assert.equal(count(w.log, "warning"), 2);
  assert.equal(count(w.log, "prompt"), 0);
  assert.equal(count(w.log, "start"), 2);
  assert.ok(w.log.indexOf("warning") < w.log.indexOf("start"), "the warning is shown before the ticket is asked for");
});

test("the lock check itself fails: the same warning, then My HR opens, no raw error (AC-86)", async () => {
  const w = world({ lockThrows: true });
  const done = await myHr.createOpener().open(w.deps);
  assert.equal(done.outcome, "opened");
  assert.equal(count(w.log, "warning"), 1);
});

test("the phone says it has a lock but cannot show the prompt: warning, then open (AC-86)", async () => {
  for (const code of ["noDeviceCredential", "biometryNotAvailable", "someNewCode"]) {
    const w = world({ promptFails: code });
    const done = await myHr.createOpener().open(w.deps);
    assert.equal(done.outcome, "opened", code);
    assert.equal(count(w.log, "warning"), 1, code);
  }
});

test("the warning offers no choice: its words have no cancel, no yes/no, no settings link (AC-84)", () => {
  const words = Object.values(myHr.NO_LOCK).join(" ");
  assert.doesNotMatch(words, /cancel|not now|set a lock now|\?|do not show/i);
  const html = read("web/index.html");
  const section = html.slice(html.indexOf('data-screen="myHrNoLock"'), html.indexOf('data-screen="myHrOpening"'));
  assert.equal((section.match(/<button/g) || []).length, 1, "exactly one control, and it only moves forward");
  assert.match(section, /data-action="myhr-nolock-go"/);
  assert.match(section, /lang="hi"/);
});

test("what the server says: refused, could not open, or an existing gate screen (AC-5, AC-47, AC-49)", async () => {
  const cases = [
    [{ ok: false, code: "SIGN_IN_IN_PORTAL", values: {} }, "refused"],
    [{ ok: false, code: "NO_INTERNET", values: {} }, "failed"],
    [{ ok: false, code: "INVALID_REQUEST", values: {} }, "failed"],
    [{ ok: false, code: "TOO_MANY_TRIES", values: { wait: "5 minutes" } }, "wait"],
    [{ ok: false, code: "SERVER_ERROR", values: {} }, "failed"],
    [{ ok: false, code: "DEVICE_BLOCKED", values: {} }, "gate"],
    [{ ok: false, code: "APP_TOO_OLD", values: {} }, "gate"],
  ];
  for (const [answer, outcome] of cases) {
    const w = world({ answer });
    const done = await myHr.createOpener().open(w.deps);
    assert.equal(done.outcome, outcome, answer.code);
    assert.equal(opened(w.log).length, 0, answer.code + ": nothing opens");
  }
});

test("a hostile answer is not an address (AC-3)", async () => {
  for (const data of [{ ticket: "short" }, { ticket: "A".repeat(44) }, { ticket: "A".repeat(42) + "/" },
    { ticket: 5 }, {}, null]) {
    const w = world({ answer: { ok: true, data } });
    const done = await myHr.createOpener().open(w.deps);
    assert.equal(done.outcome, "failed", JSON.stringify(data));
    assert.equal(opened(w.log).length, 0);
  }
  // Extra keys are ignored: the address always starts from the stored origin.
  const w = world({ answer: { ok: true, data: { ticket: TICKET, url: "https://evil.example", origin: "https://evil.example" } } });
  await myHr.createOpener().open(w.deps);
  assert.ok(opened(w.log)[0].startsWith("browser:" + ORIGIN + "/"));
  // A stored origin that is not a company host is refused too.
  for (const bad of ["https://evil.example", "http://sargam.alvoraa.co", "https://sargam.alvoraa.co/x", null]) {
    assert.equal(myHr.addressFor(bad, { ticket: TICKET }, "release"), null, String(bad));
  }
});

test("the browser would not open: could not open, never a raw error", async () => {
  const w = world({ browserFails: true });
  assert.equal((await myHr.createOpener().open(w.deps)).outcome, "failed");
});

test("a mint sends the phone secret and NOTHING about the lock (AC-82, PRIV-7)", async () => {
  const bodies = [];
  const fetchImpl = (url, init) => {
    bodies.push({ url, body: JSON.parse(init.body) });
    return Promise.resolve({ ok: true, status: 200, text: () => Promise.resolve('{"message":{"ticket":"' + TICKET + '"}}') });
  };
  await api.startMyHr(ORIGIN, "secret-secret-secret-secret", { fetchImpl, appVersion: "0.3.1" });
  await api.endMyHr(ORIGIN, "secret-secret-secret-secret", { fetchImpl, appVersion: "0.3.1" });
  assert.deepEqual(bodies.map((b) => Object.keys(b.body)), [["token"], ["token"]]);
  assert.match(bodies[0].url, /field_app_portal_bridge\.start_my_hr$/);
  assert.match(bodies[1].url, /field_app_portal_bridge\.end_my_hr$/);
});

test("the app stores nothing about the lock or the ticket (AC-82)", async () => {
  const written = [];
  const spy = { setItem: (k) => written.push(k), getItem: () => null, removeItem: () => {} };
  globalThis.localStorage = spy;
  globalThis.sessionStorage = spy;
  try {
    for (const opts of [{}, { hasLock: false }, { promptFails: "userCancel" }]) {
      await myHr.createOpener().open(world(opts).deps);
    }
  } finally {
    delete globalThis.localStorage;
    delete globalThis.sessionStorage;
  }
  assert.deepEqual(written, []);
  const src = read("web/js/my-hr.js");
  assert.doesNotMatch(src, /localStorage|sessionStorage|setItem/);
});

test("sign out of My HR: done, or failed with a way to try again (US-6)", async () => {
  assert.equal((await myHr.signOut({ endMyHr: () => Promise.resolve({ ok: true, data: {} }) })).outcome, "done");
  assert.equal((await myHr.signOut({ endMyHr: () => Promise.resolve({ ok: false, code: "NO_INTERNET" }) })).outcome, "failed");
  assert.equal((await myHr.signOut({ endMyHr: () => Promise.reject(new Error("x")) })).outcome, "failed");
});

test("the refusal screen is the same for every reason and names none (AC-47, AC-76)", () => {
  const s = screens.screenFor("SIGN_IN_IN_PORTAL", {});
  assert.equal(s.heading, "My HR could not sign you in");
  assert.equal(s.footerCode, "PORTAL-NOSIGNIN");
  assert.deepEqual(s.buttons, [], "the bar is the way back; the password button is dropped (decision 1)");
  const text = [s.heading, s.body, ...s.buttons].join(" ");
  assert.doesNotMatch(text, /2FA|two-factor|disabled|no password|@|switched off|joiner/i);
  const f = screens.screenFor("MYHR_OPEN", {});
  assert.equal(f.heading, "My HR could not open");
  assert.equal(f.card.note, "Still not opening? Tell HR this code: MYHR-OPEN");
  assert.deepEqual(f.buttons, ["Try again"]);
});

test("an hour already running shows the page she left: no prompt, no ticket (AC-8)", async () => {
  const w = world({ hourRunning: true });
  const done = await myHr.createOpener().open(w.deps);
  assert.equal(done.outcome, "shown");
  assert.deepEqual(w.log, ["state", "showPortal"]);
});

test("the hour ended a moment before the tap: the full flow runs, with a prompt", async () => {
  const w = world({ hourRunning: true, hourEnded: true });
  const done = await myHr.createOpener().open(w.deps);
  assert.equal(done.outcome, "opened");
  assert.equal(count(w.log, "prompt"), 1);
  assert.equal(count(w.log, "start"), 1);
});

test("a phone that cannot keep the portal apart gets no flow at all (D-2, W-1)", async () => {
  const w = world({ supported: false });
  const done = await myHr.createOpener().open(w.deps);
  assert.equal(done.outcome, "unsupported");
  assert.deepEqual(w.log, ["state"], "no prompt, no ticket");
  const late = world({ unsupportedAtOpen: true });
  assert.equal((await myHr.createOpener().open(late.deps)).outcome, "unsupported");
});

test("My HR is meant for this login only when the server says so with a 1 (AC-1)", () => {
  assert.equal(myHr.meantForYou({ my_hr_for_you: 1 }), true);
  for (const status of [{ my_hr_for_you: 0 }, {}, null, undefined, { my_hr_for_you: "0" }, { my_hr: 1 }]) {
    assert.equal(myHr.meantForYou(status), false, JSON.stringify(status));
  }
});

test("the wiring is there: the bar, the actions, the plugin and no browser plugin (pin)", () => {
  const html = read("web/index.html");
  assert.match(html, /id="bar-myhr"[^>]*data-action="bar-myhr"/);
  assert.match(html, /id="bar-checkin"[^>]*data-action="bar-checkin"/);
  assert.match(html, /data-action="myhr-sign-out"/);
  assert.match(html, /<script src="js\/my-hr\.js"><\/script>/);
  const checkin = read("web/js/checkin.js");
  for (const a of ["myhr-open", "myhr-nolock-go", "myhr-sign-out", "bar-myhr", "bar-checkin"]) {
    assert.match(checkin, new RegExp('"' + a + '":'), a);
  }
  assert.match(checkin, /startMyHr\(state\.origin, state\.secret\)/);
  assert.match(checkin, /plugin\("MyHr"\)/);
  assert.doesNotMatch(checkin, /plugin\("Browser"\)/);
  const pkg = JSON.parse(read("package.json"));
  assert.equal(pkg.dependencies["@aparajita/capacitor-biometric-auth"], "10.0.0");
  assert.equal("@capacitor/browser" in pkg.dependencies, false, "OPS-34: the in-app browser is gone");
  assert.equal("server" in JSON.parse(read("capacitor.config.json")), false);
});

test("the Material version is held at 1.12.0 so the lock plugin does not raise it (OPS-22)", () => {
  assert.match(read("android/variables.gradle"), /androidxMaterialVersion = '1\.12\.0'/);
});

test("the two lock permissions are on the reviewed list and background location is not (AC-87)", async () => {
  const { ALLOWED_PERMISSIONS } = await import("../scripts/check_app.mjs");
  assert.ok(ALLOWED_PERMISSIONS.has("android.permission.USE_BIOMETRIC"));
  assert.ok(ALLOWED_PERMISSIONS.has("android.permission.USE_FINGERPRINT"));
  assert.equal(ALLOWED_PERMISSIONS.has("android.permission.ACCESS_BACKGROUND_LOCATION"), false);
  // The source-manifest gate is blind to library permissions, so this list is
  // really proven by `node scripts/check_built_apk.mjs <built apk>`.
});

test("the tab is drawn only for a login My HR is meant for, on a phone that can hold it (ALV-577, D-2)", () => {
  const src = read("web/js/checkin.js");
  assert.match(src, /AlvoraaMyHr\.meantForYou\(state\.status\)/);
  assert.match(src, /state\.portalOk/);
  for (const id of ["app-foot", "app-strip", "app-bar", "bar-checkin", "bar-myhr", "home-myhr-phone",
    "settings-myhr", "myhr-locked-go", "myhr-opening-text"]) {
    assert.match(read("web/index.html"), new RegExp('id="' + id + '"'), id + " exists");
  }
});

test("the no-lock words are true whether the phone has no lock or the check could not run (AC-86)", () => {
  assert.match(myHr.NO_LOCK.heading, /could not find a screen lock/);
  assert.doesNotMatch(myHr.NO_LOCK.heading + " " + myHr.NO_LOCK.warning, /This phone has no lock|Anyone who holds this phone/);
  assert.match(myHr.NO_LOCK.warning, /^If this phone has no lock/);
});

test("the sign-out line, the opening words and the locked screen are the agreed words (01b sections 6 and 14)", () => {
  const strings = fs.readFileSync(path.join(__dirname, "../web/js/strings.js"), "utf8");
  const word = (k) => new RegExp(k + ': "([^"]*)"').exec(strings)[1];
  assert.equal(word("myHrSignOutLine"),
    "Locks My HR on this phone and closes any page you had open in it. Check in is not affected. To open My HR again, use your fingerprint or phone PIN.");
  assert.equal(word("myHrSlow"), "Still opening. Check your internet.");
  assert.equal(JSON.parse('"' + word("stripPreparing") + '"'), "Preparing your payslip\u2026");
  assert.match(word("myHrTryPin"), /PIN/);
  // The locked screen names no cause (W-2): not the hour, not HR, not a sign-out.
  const locked = [word("lockedHeading"), word("lockedLine1"), word("lockedLine2"), word("lockedLine3")].join(" ");
  assert.doesNotMatch(locked, /hour|HR ended|signed out|session|timed out/i);
});

// ── Slice 193 fix round 1 (security ruling 06a) ─────────────────────────────

// Runs the real forgetPhoneLocally from checkin.js with the phone's pieces stubbed.
function runForgetPhoneLocally(plugin) {
  const src = read("web/js/checkin.js");
  const start = src.indexOf("  function forgetPhoneLocally() {");
  const end = src.indexOf("\n  }\n", start) + 4;
  const wStart = src.indexOf("  function wipeMyHr() {");
  const wipeFn = src.slice(wStart, src.indexOf("\n  }\n", wStart) + 4);
  const body = src.slice(start, end) + wipeFn;
  const calls = [];
  const state = { onMyHr: true, company: "X", status: {} };
  const fn = new Function("state", "stopCamera", "myHrPlugin", "window", "localStorage", "COMPANY_NAME_KEY",
    body + "\nreturn forgetPhoneLocally();");
  const win = {
    AlvoraaDeviceSecret: { clear: () => { calls.push("secret"); return Promise.resolve(); } },
    AlvoraaNoticeCache: { clear: () => calls.push("notice") },
    AlvoraaTheme: { reset: () => calls.push("theme") },
  };
  const store = { removeItem: () => {} };
  return fn(state, () => calls.push("camera"), () => plugin(calls), win, store, "k").then(() => ({ calls, state }));
}

test("F-1: a phone that is removed, blocked or left wipes My HR, so the next person cannot be shown the last one's page", async () => {
  const done = await runForgetPhoneLocally((calls) => ({ wipe: () => { calls.push("wipe"); return Promise.resolve(); } }));
  assert.ok(done.calls.includes("wipe"), "My HR is wiped");
  assert.ok(done.calls.includes("secret"), "the phone secret is still cleared");
  assert.equal(done.state.onMyHr, false);
  // No plugin, or a plugin that throws or rejects: the forgetting still finishes.
  for (const bad of [() => null, () => ({ wipe: () => { throw new Error("x"); } }),
    () => ({ wipe: () => Promise.reject(new Error("x")) })]) {
    const d = await runForgetPhoneLocally(() => bad());
    assert.ok(d.calls.includes("secret"), "forgetting finishes even when the wipe fails");
  }
});

test("F-4, F-5 and the cookie timing are in the Java (source pins; the behaviour needs a phone)", () => {
  const java = read("android/app/src/main/java/co/alvoraa/app/PortalView.java");
  // F-5: the address is checked before the view is built.
  const open = java.slice(java.indexOf("void open("), java.indexOf("private void build()"));
  assert.ok(open.indexOf("HostRule.openingAddress") < open.indexOf("build()"), "checked before built");
  // F-4: a download that ends after a wipe is dropped.
  const dl = java.slice(java.indexOf("private void download("), java.indexOf("private String cookieOf"));
  assert.match(dl, /wipes != startedAt/);
  assert.ok(dl.indexOf("wipes != startedAt") < dl.indexOf("onPayslipReady"), "the check comes before the viewer opens");
  // Cookie timing: expired right after each hop's headers, not only in the finally.
  const fetch = java.slice(java.indexOf("private File fetch("), java.indexOf("private static void expireInDefaultStore"));
  assert.ok(fetch.indexOf("expireInDefaultStore") < fetch.indexOf("PayslipRules.redirectOk"), "expired before the redirect is followed");
  assert.ok(fetch.indexOf("expireInDefaultStore") < fetch.indexOf("getInputStream"), "expired before the body is read");
  // F-2: the profile is emptied without a view, first in wipe(), and at a refused delete.
  const wipe = java.slice(java.indexOf("void wipe()"), java.indexOf("// ── the file chooser"));
  assert.ok(wipe.indexOf("emptyProfile()") < wipe.indexOf("w.stopLoading"), "first, before touching the view");
  assert.match(java.slice(java.indexOf("static void wipeAtStart"), java.indexOf("static void emptyProfile") > 0 ? java.indexOf("static void emptyProfile") : undefined), /emptyProfile\(\)/);
  const plugin = read("android/app/src/main/java/co/alvoraa/app/MyHrPlugin.java");
  assert.match(plugin, /protected void handleOnDestroy\(\)[\s\S]*wipeNow\(\)/);
  assert.match(plugin.slice(plugin.indexOf("private void wipeNow")), /PortalView\.emptyProfile\(\)/);
});

// ── Slice 193 review fix round 1 ────────────────────────────────────────────

// Runs the real onResize from checkin.js against a fake window, so the turn of the phone and the keyboard can be told apart.
function resizeWorld(width, height) {
  const src = read("web/js/checkin.js");
  const start = src.indexOf("  var baseWidth = window.innerWidth;");
  const end = src.indexOf('  window.addEventListener("resize", onResize);');
  const body = src.slice(start, end);
  const log = [];
  const win = { innerWidth: width, innerHeight: height };
  const state = { keyboardUp: false, portalOk: true, onMyHr: true };
  const fn = new Function("window", "state", "myHrPlugin", "app", "drawBar", "barHeight",
    body + "\nreturn onResize;");
  const onResize = fn(win, state, () => ({ setBottom: (a) => log.push("setBottom:" + a.bottom) }),
    { querySelector: () => ({ getAttribute: () => "home" }) }, (n) => log.push("drawBar:" + n), () => 56);
  return { win, state, log, onResize };
}

test("M-2: turning the phone sideways is not 'keyboard up': the bar stays and the portal is measured again (AC-47)", () => {
  const w = resizeWorld(360, 780);
  w.win.innerWidth = 780; w.win.innerHeight = 360;       // portrait to landscape
  w.onResize();
  assert.equal(w.state.keyboardUp, false);
  assert.ok(w.log.includes("setBottom:56"), "the portal's bottom is measured again: " + w.log);
  w.log.length = 0;
  w.win.innerWidth = 360; w.win.innerHeight = 780;       // and back
  w.onResize();
  assert.equal(w.state.keyboardUp, false);
  assert.ok(w.log.includes("setBottom:56"));
});

test("M-2: a keyboard (height shrinks, width the same) still steps the bar aside, and brings it back", () => {
  const w = resizeWorld(360, 780);
  w.win.innerHeight = 420; w.onResize();
  assert.equal(w.state.keyboardUp, true);
  assert.ok(w.log.includes("setBottom:0"));
  w.win.innerHeight = 780; w.onResize();
  assert.equal(w.state.keyboardUp, false);
  assert.equal(w.log.pop(), "setBottom:56");
  // and the same in landscape: the keyboard there is judged against the landscape height
  const l = resizeWorld(780, 360);
  l.win.innerHeight = 170; l.onResize();
  assert.equal(l.state.keyboardUp, true);
});

test("review pins in the Java: resume check, locked-screen Back, the page-start check, the layout type (source order; the behaviour is the on-device test)", () => {
  const dir = "android/app/src/main/java/co/alvoraa/app/";
  const plugin = read(dir + "MyHrPlugin.java");
  assert.match(plugin, /protected void handleOnResume\(\)[\s\S]*hourIsOver\(\)[\s\S]*wipeNow\(\)[\s\S]*tell\("ended"\)/);
  assert.match(plugin, /SystemClock\.elapsedRealtime\(\)/);
  assert.doesNotMatch(plugin, /System\.currentTimeMillis|new Date\(/, "the hour is never timed by the wall clock");
  assert.match(plugin, /boolean showing\(\)\s*\{\s*return lockedShown \|\|/);
  assert.match(plugin, /catch \(RuntimeException e\) \{[\s\S]*?wipeNow\(\);[\s\S]*?reject\("FAILED"\)/, "open never lets an error kill the app");
  const view = read(dir + "PortalView.java");
  assert.match(view, /onPageStarted\([^)]*\)[\s\S]*HostRule\.decide\(url, tenantHost\) != HostRule\.LOAD[\s\S]*onEvent\("ended"\)/);
  assert.doesNotMatch(view, /FrameLayout/, "B-1: the parent is a CoordinatorLayout, so no FrameLayout settings");
  assert.match(view, /new ViewGroup\.MarginLayoutParams/);
  assert.match(view, /\(ViewGroup\.MarginLayoutParams\) view\.getLayoutParams\(\)/);
});
