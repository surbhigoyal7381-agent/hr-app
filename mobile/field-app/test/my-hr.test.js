// Slice 187: My HR inside the app, and the phone's own lock before it.
// Pure logic (my-hr.js) with the phone's lock, the server and the in-app browser
// all stubbed. These prove the app's decisions; AC-90 / HW-9 repeat the lock on a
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

// A world for one tap: the lock, the server and the browser, with a log of what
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
    openBrowser: (url) => {
      log.push("browser:" + url);
      return opts.browserFails ? Promise.reject(new Error("no browser")) : Promise.resolve();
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
  assert.deepEqual(w.log.slice(0, 3), ["hasScreenLock", "prompt", "start"]);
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

test("the prompt comes on EVERY tap, not once (AC-81)", async () => {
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
  const section = html.slice(html.indexOf('data-screen="myHrNoLock"'), html.indexOf('data-screen="locExplain"'));
  assert.equal((section.match(/<button/g) || []).length, 1, "exactly one control, and it only moves forward");
  assert.match(section, /data-action="myhr-nolock-go"/);
  assert.match(section, /lang="hi"/);
});

test("what the server says: refused, could not open, or an existing gate screen (AC-5, AC-47, AC-49)", async () => {
  const cases = [
    [{ ok: false, code: "SIGN_IN_IN_PORTAL", values: {} }, "refused"],
    [{ ok: false, code: "NO_INTERNET", values: {} }, "failed"],
    [{ ok: false, code: "INVALID_REQUEST", values: {} }, "failed"],
    [{ ok: false, code: "TOO_MANY_TRIES", values: {} }, "failed"],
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
  assert.deepEqual(s.buttons, ["Back to Check In", "I have a password from HR"]);
  const text = [s.heading, s.body, ...s.buttons].join(" ");
  assert.doesNotMatch(text, /2FA|two-factor|disabled|no password|@|switched off|joiner/i);
  const f = screens.screenFor("MYHR_OPEN", {});
  assert.equal(f.heading, "My HR could not open");
  assert.equal(f.card.note, "Still not opening? Tell HR this code: MYHR-OPEN");
  assert.deepEqual(f.buttons, ["Try again", "Back to Check In"]);
});

test("the small link opens the plain sign-in page, with no ticket (AC-75)", () => {
  assert.equal(myHr.signInAddress(ORIGIN, "release"), ORIGIN + "/login");
  assert.equal(myHr.signInAddress("https://evil.example", "release"), null);
});

test("the wiring is there: the row, the actions, the two plugins and no server block (pin)", () => {
  const html = read("web/index.html");
  assert.match(html, /id="home-myhr-button"[^>]*data-action="myhr-open"/);
  assert.match(html, /data-action="myhr-sign-out"/);
  assert.match(html, /<script src="js\/my-hr\.js"><\/script>/);
  const checkin = read("web/js/checkin.js");
  for (const a of ["myhr-open", "myhr-nolock-go", "myhr-sign-out", "myhr-open-signin"]) {
    assert.match(checkin, new RegExp('"' + a + '":'), a);
  }
  assert.match(checkin, /startMyHr\(state\.origin, state\.secret\)/);
  const pkg = JSON.parse(read("package.json"));
  assert.equal(pkg.dependencies["@aparajita/capacitor-biometric-auth"], "10.0.0");
  assert.equal(pkg.dependencies["@capacitor/browser"], "8.0.5");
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

test("the My HR row is drawn only where the tenant's switch is on (ALV-577 again)", () => {
  assert.equal(myHr.rowIsOn({ my_hr: 1 }), true);
  for (const status of [{ my_hr: 0 }, {}, null, undefined, { my_hr: "0" }, { my_hr: null }]) {
    assert.equal(myHr.rowIsOn(status), false, JSON.stringify(status));
  }
  const src = read("web/js/checkin.js");
  assert.match(src, /AlvoraaMyHr\.rowIsOn\(state\.status\)/, "the Home draw asks it");
  for (const id of ["home-myhr-list", "home-myhr-note", "home-myhr-signout", "home-myhr-signout-line", "home-myhr-signout-status"]) {
    assert.match(src, new RegExp('"' + id + '"'), id + " is hidden with the row");
    assert.match(read("web/index.html"), new RegExp('id="' + id + '"'), id + " exists");
  }
});

test("the no-lock words are true whether the phone has no lock or the check could not run (AC-86)", () => {
  assert.match(myHr.NO_LOCK.heading, /could not find a screen lock/);
  assert.doesNotMatch(myHr.NO_LOCK.heading + " " + myHr.NO_LOCK.warning, /This phone has no lock|Anyone who holds this phone/);
  assert.match(myHr.NO_LOCK.warning, /^If this phone has no lock/);
});

test("the sign-out line says what signing out ends, and no more than the code does (PM finding 1, security C-2)", () => {
  const strings = fs.readFileSync(path.join(__dirname, "../web/js/strings.js"), "utf8");
  const line = /myHrSignOutLine: "([^"]*)"/.exec(strings)[1];
  assert.match(line, /Closing My HR does not sign you out/);
  assert.match(line, /ends My HR and any portal page you opened through it on this phone/);
  assert.match(line, /open My HR again with your fingerprint/);
  // Two claims the code does not back: a sign-in started outside My HR survives,
  // and nothing asks for a password after a sign-out.
  assert.doesNotMatch(line, /every portal sign-in|portal password|Home Screen icon/);
  assert.match(strings, /myHrTryPin: "[^"]*PIN/);
});
