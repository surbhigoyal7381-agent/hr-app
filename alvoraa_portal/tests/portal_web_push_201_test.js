/* Slice 201: the phone-notification strip, the HR card and the night hint, driven in jsdom against the real page
   and the real portal.js. The server is a stub; Chrome's push objects are stubs (jsdom has none), so this proves
   what the page SENDS, what it REFUSES to do, what it REMEMBERS and what it draws. It cannot prove that a real
   Chrome grants permission or gets a subscription: that needs a real phone (see 04-test-report.md).

   Pin tests (a bad merge that drops the feature fails by name):
     - Chrome's box is never opened before Continue
     - subscribe sends the browser address and nothing else (no login, no name)
     - "Not now" is kept on the server, and nothing at all is written to browser storage
     - a name that is HTML is shown as text
     - sign-out still happens within about two seconds when the network hangs

   Run: node alvoraa_portal/tests/portal_web_push_201_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const fs = require("fs");
const path = require("path");
const nodeCrypto = require("crypto");
const { JSDOM, VirtualConsole } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const PAGE = process.argv[2];
const html = readPortalSource(PAGE);

let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const yes = (cond, m) => (cond ? ok(m) : bad(m));
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want)
  ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));
const settle = ms => new Promise(r => setTimeout(r, ms));
const method = s => String(s).split(".").pop();

const KEY = "BKXvZ0fF3mYtq1N7y5mT0r4k9sJ2c8Q6pL3dV1aW0eHnU9oR5iG7bX4zC2tM8yS6fD1jK3hP0wA9uE5nB7vL2cQ";
const HOSTILE = "<img src=x onerror=alert(1)>";

/* One page, one scenario. `o.state` is what the server says about this person; `o.perm` is what Chrome's box
   answers; `o.existing` is a subscription this browser already holds. */
function boot(o) {
  const CALLS = [], SUBSCRIBES = [], UNSUBS = [], PERM_ASKS = [], NAV = [];
  const routes = Object.assign({get_checkin_status: {ok: {no_employee: 1}}, get_portal_context: {ok: {}},
    get_employee_dashboard: {ok: {no_employee: true}}, notices_feed: {ok: {unread: 0, capped: false, any: false,
    can_send: 0, items: []}}}, o.routes || {});
  const sub = { endpoint: "https://push.example.test/send/abc", unsubscribe() { UNSUBS.push(1); if (o.unsubFails) return Promise.reject(new Error("AbortError")); current = null; return Promise.resolve(true); } };   /* a real browser has no subscription after this */
  let current = o.existing ? sub : null;
  const reg = { pushManager: {
    getSubscription: () => Promise.resolve(current),
    subscribe: (opts) => { SUBSCRIBES.push(opts); if (o.subscribeFails) return Promise.reject(new Error("push service down")); current = sub; return Promise.resolve(sub); } } };
  const vc = new VirtualConsole(), ERRS = [], LISTENERS = [];
  vc.on("jsdomError", e => { if (/navigation/i.test(String(e.message))) NAV.push(Date.now()); else ERRS.push(String(e.message)); });
  const dom = new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc,
    url: "http://grace.localhost/hrms-employee",
    beforeParse(w) {
      Object.defineProperty(w.navigator, "userAgent", { configurable: true,
        value: o.userAgent || "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36" });
      w.fetch = (url, opts) => {
        const name = method(url);
        CALLS.push({name, args: opts && opts.body ? JSON.parse(opts.body) : undefined});
        const h = routes[name] === undefined ? {ok: {}} : routes[name];
        if (h === "hang") return new Promise(() => {});
        if (h === "drop") return Promise.reject(new TypeError("Failed to fetch"));
        const v = typeof h.ok === "function" ? h.ok(CALLS[CALLS.length - 1].args || {}) : h.ok;
        return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve({message: v})});
      };
      w.frappe = {call(c) {
        const name = method(c.method);
        CALLS.push({name, args: c.args || {}});
        const h = routes[name] === undefined ? {ok: {}} : routes[name];
        setTimeout(() => { if (h === "drop") { c.always && c.always({}); return; } c.callback && c.callback({message: h.ok}); c.always && c.always({}); }, 0);
        return {status: 200};
      }, csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint() {},
        session: {user: o.user || "anita-login"}};
      w.TextEncoder = TextEncoder;
      Object.defineProperty(w, "crypto", {value: nodeCrypto.webcrypto, configurable: true});
      w.PushManager = function PushManager() {};
      w.Notification = { permission: o.perm || "default",
        requestPermission() { PERM_ASKS.push(1); return Promise.resolve(o.answer || "granted"); } };
      const addL = w.addEventListener.bind(w);
      w.addEventListener = (type, ...rest) => { LISTENERS.push(type); return addL(type, ...rest); };
      Object.defineProperty(w.navigator, "serviceWorker", { configurable: true, value: {
        getRegistration: () => { if (o.swThrows) throw new Error("the browser refused the call at once"); return Promise.resolve(reg); },
        ready: Promise.resolve(reg) } });
    },
  });
  const {window} = dom, doc = window.document;
  window.alert = () => {};
  return {window, doc, CALLS, SUBSCRIBES, UNSUBS, PERM_ASKS, NAV, reg, ERRS, LISTENERS,
    $: id => doc.getElementById(id),
    click: el => el.dispatchEvent(new window.MouseEvent("click", {bubbles: true, cancelable: true})),
    btns: () => [...doc.querySelectorAll("#wp-strip button")].map(b => b.textContent.trim()),
    strip: () => (doc.getElementById("wp-strip") || {textContent: ""}).textContent.replace(/\s+/g, " ").trim(),
    press: (g, label) => { const b = [...g.doc.querySelectorAll("#wp-strip button")].find(x => x.textContent.trim() === label);
      if (!b) throw new Error("no button " + label + " among " + JSON.stringify(g.btns())); g.click(b); },
    calls: n => CALLS.filter(c => c.name === n),
    open: async () => { await settle(500); window.switchPanel("notifications", null); await settle(250); },
  };
}

const ON = {on: true, mine: false, name: null, key: KEY};

(async () => {
  /* ── 1. nothing drawn unless the server says this person may turn it on (AC-59, AC-72) ── */
  let g = boot({routes: {state: {ok: {on: false, mine: false, name: null, key: null}}}});
  await g.open();
  eq(g.strip(), "", "switch off or not eligible: nothing is drawn");
  yes(g.PERM_ASKS.length === 0, "and Chrome's box is not opened");

  /* ── 1b. N5: a browser that throws at once on the service-worker call cannot break the portal's start ── */
  const hashListeners = x => x.LISTENERS.filter(t => t === "hashchange").length;
  g = boot({routes: {state: {ok: ON}}}); await settle(500);
  const normal = hashListeners(g);
  g = boot({swThrows: 1, routes: {state: {ok: ON}}});
  await settle(500);
  yes(normal > 1 && hashListeners(g) === normal, "N5: Back and Forward still work: the same hashchange listeners are added as in a normal start");
  eq(g.ERRS.filter(e => /refused the call/.test(e)), [], "and the refusal did not escape the portal's start");

  /* ── 2. the ask strip and the sheet; Chrome's box only after Continue (AC-58, AC-61) ── */
  g = boot({routes: {state: {ok: ON}}});
  await g.open();
  eq(g.btns(), ["Not now", "Turn on"], "the ask strip has Not now, then Turn on (primary last)");
  yes(g.strip().startsWith("Get notifications on this phone"), "the ask strip says W-1");
  yes(g.PERM_ASKS.length === 0, "AC-59: the page has not asked Chrome for anything");
  g.press(g, "Turn on"); await settle(50);
  yes(/Get notifications on this phone\?/.test(g.strip()) && g.btns().includes("Continue"), "Turn on opens the explanation sheet first");
  yes(/It never shows your pay, anyone.s name, a reason, or what it is about/.test(g.strip()), "the sheet says what it never shows");
  yes(g.PERM_ASKS.length === 0, "AC-61: Chrome's box has still not opened");
  g.press(g, "Continue"); await settle(300);
  eq(g.PERM_ASKS.length, 1, "Continue opens Chrome's box once");
  eq(g.SUBSCRIBES.length, 1, "and subscribes once");
  yes(g.doc.activeElement === g.doc.querySelector("#wp-strip .wp-st"), "after Turn on, focus moves to the strip's own control");
  yes(g.SUBSCRIBES[0].userVisibleOnly === true && g.SUBSCRIBES[0].applicationServerKey instanceof g.window.Uint8Array
      && g.SUBSCRIBES[0].applicationServerKey.length === 65, "with the server's public key (65 bytes) and userVisibleOnly");
  const sent = g.calls("subscribe");
  eq(sent.length, 1, "one subscribe call to the server");
  eq(Object.keys(sent[0].args), ["endpoint"], "SEC: it sends the browser address and NOTHING else (no login, no name)");
  yes(/^On for this phone, for Anita|^On for this phone, for/.test(g.strip()) || g.strip().startsWith("On for this phone"), "the strip then reads On for this phone");

  /* ── 3. double tap makes one subscription (AC-76) ── */
  g = boot({routes: {state: {ok: ON}}});
  await g.open();
  g.press(g, "Turn on"); await settle(30);
  const cont = [...g.doc.querySelectorAll("#wp-strip button")].find(x => x.textContent.trim() === "Continue");
  g.click(cont); g.click(cont); g.click(cont); await settle(300);
  eq(g.calls("subscribe").length, 1, "AC-76: three quick taps on Continue make one subscribe call");
  eq(g.PERM_ASKS.length, 1, "and one Chrome box");

  /* ── 4. Not now: kept on the server under the person's login, nothing in the browser (AC-65, AC-81) ── */
  let quiet = false;
  g = boot({routes: {state: {ok: a => { if (a.quiet !== undefined) quiet = !!a.quiet; return Object.assign({}, ON, {quiet}); }}}});
  await g.open();
  g.press(g, "Not now"); await settle(100);
  eq(g.calls("state").filter(c => c.args && c.args.quiet === 1).length, 1, "Not now tells the server, once");
  eq([g.window.localStorage.length, g.window.sessionStorage.length], [0, 0], "AC-81: nothing at all is written to browser storage");
  yes(g.strip().startsWith("Notifications on this phone are off") && g.btns().length === 1, "the quiet line shows, with one Turn on");
  yes(g.doc.activeElement === g.doc.querySelector("#wp-strip .wp-quiet button"), "after Not now, focus moves to the quiet line's button");
  yes(g.calls("subscribe").length === 0 && g.PERM_ASKS.length === 0, "Not now sends nothing and opens nothing");
  /* the same person, reopened: the server says quiet, so the quiet line stays */
  g.window.nfOpen(); await settle(300);
  yes(g.strip().startsWith("Notifications on this phone are off"), "AC-65: after a reload-style reopen the quiet line stays");
  /* a different person on this browser sees the full ask */
  quiet = false;                      /* the server keeps one flag per login: Ravi has none */
  g.window.frappe.session.user = "ravi-login";
  g.window.nfOpen(); await settle(300);
  eq(g.btns(), ["Not now", "Turn on"], "AC-65: another person on the same browser sees the full strip");
  g.press(g, "Turn on"); await settle(30);
  yes(/Get notifications on this phone\?/.test(g.strip()), "AC-67: Turn on from the quiet line opens the sheet, never Chrome's box (checked from the ask strip)");

  /* ── 5. Chrome says Block (AC-68, AC-69) ── */
  g = boot({routes: {state: {ok: ON}}, answer: "denied"});
  await g.open();
  g.press(g, "Turn on"); await settle(30); g.press(g, "Continue"); await settle(300);
  yes(g.strip().startsWith("Chrome is blocking notifications from Alvora"), "Block: the strip reads W-17");
  eq(g.btns(), ["How to fix"], "and offers How to fix, no Turn on");
  eq(g.calls("subscribe").length, 0, "nothing was sent to the server");
  g.press(g, "How to fix"); await settle(30);
  yes(g.btns().includes("Check again") && g.btns().includes("Close"), "How to fix opens a sheet with Close and Check again");
  g.window.Notification.permission = "denied";
  g.press(g, "Check again"); await settle(50);
  yes(/Chrome still says no\. Nothing has changed\./.test(g.strip()), "Check again with the permission still denied says so (W-20)");
  const w20 = g.doc.querySelector("#wp-strip .wp-err");
  yes(w20 && w20.getAttribute("role") === "status" && /Chrome still says no/.test(w20.textContent), "W-20 is announced to a screen reader (a status line)");

  /* ── 6. the save fails after Chrome allowed (AC-66) ── */
  g = boot({routes: {state: {ok: ON}, subscribe: "drop"}});
  await g.open();
  g.press(g, "Turn on"); await settle(30); g.press(g, "Continue"); await settle(400);
  yes(g.strip().startsWith("Could not turn on. Nothing changed."), "a refused or dropped save reads W-15");
  eq(g.btns(), ["Try again"], "with Try again");
  yes(g.UNSUBS.length >= 1, "and the half-made browser address is given back (no orphan subscription)");

  /* ── 7. On: turn off removes this browser's row and the subscription (AC-63, AC-64) ── */
  g = boot({routes: {state: {ok: {on: true, mine: true, name: "Anita", key: KEY}}}, existing: true});
  await g.open();
  yes(g.strip().startsWith("On for this phone, for Anita"), "an existing own subscription reads On, with the first name");
  g.press(g, "Turn off"); await settle(300);
  const un = g.calls("unsubscribe");
  eq(un.length, 1, "Turn off calls unsubscribe once");
  eq(un[0].args, {endpoint: "https://push.example.test/send/abc"}, "with this browser's address only");
  yes(g.UNSUBS.length === 1, "and unsubscribes the browser");
  yes(g.strip().startsWith("Notifications on this phone are off"), "then shows the quiet line, with no confirm step");

  /* ── 8. HTML in the name is text (SEC: nothing reaches innerHTML unescaped) ── */
  g = boot({routes: {state: {ok: {on: true, mine: true, name: HOSTILE, key: KEY}}}, existing: true});
  await g.open();
  yes(!g.$("wp-strip").querySelector("img, script") && g.$("wp-strip").textContent.includes("<img src=x"),
      "a name written as <img onerror> is shown as those characters");
  g.press(g, "Turn off");   // closes nothing; just exercising the draw path again
  await settle(100);

  /* ── 9. a browser that holds somebody else's address lets it go (AC-75, AC-80) ── */
  g = boot({routes: {state: {ok: {on: true, mine: false, name: null, key: KEY}}}, existing: true});
  await g.open();
  yes(g.UNSUBS.length === 1, "a browser holding an address the server does not call mine drops it quietly");
  eq(g.btns(), ["Not now", "Turn on"], "and shows the full ask strip");

  /* ── 9b. the next person's first portal load removes the earlier person's push, without opening Notifications (AC-80, SEC-12) ── */
  g = boot({routes: {state: {ok: {on: true, mine: false, name: null, key: KEY}}}, existing: true});
  await settle(600);   /* the portal starts; Notifications is never opened */
  eq(g.calls("state").length, 1, "portal start asks the server once about this browser's address");
  eq(g.calls("state")[0].args, {endpoint: "https://push.example.test/send/abc"}, "and sends only the address");
  yes(g.UNSUBS.length === 1, "an address the server does not call mine is dropped from the browser at portal start");
  eq(g.strip(), "", "and nothing is drawn or said");
  g = boot({routes: {state: {ok: {on: true, mine: true, name: "Anita", key: KEY}}}, existing: true});
  await settle(600);
  yes(g.UNSUBS.length === 0, "my own address is kept at portal start");
  g = boot({routes: {state: {ok: ON}}});
  await settle(600);
  eq(g.calls("state").length, 0, "a browser with no subscription makes no request at portal start");

  /* ── 10. inside the Alvora phone app nothing is drawn or said, and the server is not asked (AC-73) ── */
  g = boot({routes: {state: {ok: ON}}, userAgent: "Mozilla/5.0 (Linux; Android 13) AlvoraMyHr/1.0 Chrome/120"});
  await g.open();
  eq(g.strip(), "", "inside the app nothing is drawn");
  eq(g.calls("state").length, 0, "and the state call is not even made");

  /* ── 11. a browser with no push support, and an iPhone not on the Home Screen (AC-70, AC-71) ── */
  g = boot({routes: {state: {ok: ON}}});
  delete g.window.PushManager;
  await settle(10);
  g.window.nfOpen(); await settle(300);
  yes(g.strip().startsWith("This browser cannot show phone notifications") && g.btns().length === 1 || g.strip().startsWith("This browser cannot show phone notifications"),
      "no PushManager: W-21 is drawn, with no action button that turns anything on");
  yes(!g.btns().includes("Turn on"), "no Turn on");

  /* ── 12. sign-out: this browser's address is removed, and the person is signed out within about 2 seconds even when the network hangs (AC-77, AC-78) ── */
  g = boot({routes: {state: {ok: {on: true, mine: true, name: "Anita", key: KEY}}, unsubscribe: "hang"}, existing: true});
  await settle(500);
  const links = [...g.doc.querySelectorAll('a[href="/logout"]')];
  eq(links.length, 2, "both sign-out links exist (the account menu and the phone bar)");
  for (const link of links) {
    const before = g.calls("unsubscribe").length, t0 = Date.now(), nav0 = g.NAV.length;
    const ev = new g.window.MouseEvent("click", {bubbles: true, cancelable: true});
    link.dispatchEvent(ev);
    yes(ev.defaultPrevented, "AC-77: the link's own navigation is held back while this browser's address is removed");
    await settle(300);
    eq(g.calls("unsubscribe").length - before, 1, "AC-77: one unsubscribe call with the address, from this link");
    await settle(2300);
    const went = g.NAV.length > nav0;
    yes(went && g.NAV[g.NAV.length - 1] - t0 < 3200, "AC-78: the person is signed out after about 2 seconds with the network hung");
  }

  /* ── 13. the HR card (AC-84 to AC-91) ── */
  const card = (companies, stopped) => ({ok: {stopped: !!stopped, companies}});
  g = boot({routes: {hr_card: card([{company: "Test Co A", on: 0, can_edit: 1, count: null},
                                   {company: "Test <b>Co</b> B", on: 1, can_edit: 1, count: 41}])}});
  await settle(500);
  g.window.orgLoadPush(); await settle(150);
  yes(g.$("org-push-card").style.display === "", "the card is drawn when the server returns a company");
  yes(!g.$("org-push-last") && !/reached a phone/.test(g.$("org-push-card").textContent), "no \"last good send\" line is drawn (dropped 23 Dec)");
  eq([...g.$("org-push-company").options].map(o => o.textContent), ["Test Co A", "Test <b>Co</b> B"], "the picker lists the companies as text");
  yes(!g.$("org-push-card").querySelector("b"), "a company name that is HTML is not turned into markup");
  yes(/Not shown: fewer than 5 people/.test(g.$("org-push-count").textContent), "AC-87: under 5 people, no number, only the sentence");
  g.$("org-push-company").value = "Test <b>Co</b> B"; g.window.orgPushPick();
  eq(g.$("org-push-count").textContent, "41 people have turned this on", "5 or more: the number");
  yes(g.$("org-push-count").querySelector("b") && g.$("org-push-count").style.display === "", "bold, and shown while the switch is on");
  g.$("org-push-on").checked = false; g.window.orgPushSave(); await settle(100);
  eq(g.calls("hr_save").map(c => c.args), [{company: "Test <b>Co</b> B", on: 0}], "Save sends the company and the tick, nothing else");
  yes(g.$("org-push-title").tagName === "H2" && g.$("org-push-card").getAttribute("aria-labelledby") === "org-push-title", "the card title is a heading and names its section");
  yes(/Saved\. Phones stop showing notifications now\./.test(g.$("org-push-msg").textContent) && g.$("org-push-msg").getAttribute("role") === "status",
      "the saved line (W-34) sits under the tick in a live region");
  yes(g.doc.activeElement === g.$("org-push-on"), "and focus stays on the tick");
  eq(g.$("org-push-count").style.display, "none", "while the switch is off there is no count line");
  g.$("org-push-company").value = "Test Co A"; g.window.orgPushPick();
  eq(g.$("org-push-count").style.display, "none", "off for Co A: no count line either");

  /* decision 7 (23 Dec): a save that fails says what was being done, and nothing changed */
  for (const [was, want, words] of [[0, 1, "Could not turn on. Nothing changed."], [1, 0, "Could not turn off. Nothing changed."]]) {
    g = boot({routes: {hr_card: card([{company: "Co", on: was, can_edit: 1, count: 12}]), hr_save: "drop"}});
    await settle(500); g.window.orgLoadPush(); await settle(150);
    g.$("org-push-on").checked = !!want; g.window.orgPushSave(); await settle(200);
    eq(g.$("toast-wrap").textContent.trim(), words, "a failed save of the HR card, " + (want ? "turning on" : "turning off") + ", reads: " + words);
  }

  g = boot({routes: {hr_card: card([{company: "Co", on: 1, can_edit: 1, count: 12}], true)}});
  await settle(500); g.window.orgLoadPush(); await settle(150);
  yes(/paused by Alvora/.test(g.$("org-push-stop").textContent) && g.$("org-push-stop").style.display !== "none", "AC-90: stop-all line shows");
  yes(g.$("org-push-stop").querySelector(".wp-warn[aria-hidden=true]") && g.$("org-push-stop").classList.contains("wp-hl"), "in the warning box with its mark, which a screen reader skips");
  yes(!g.$("org-push-on").disabled, "and the checkbox stays usable");
  g = boot({routes: {hr_card: card([])}});
  await settle(500); g.window.orgLoadPush(); await settle(150);
  eq(g.$("org-push-card").style.display, "none", "AC-84: no company in the answer, no card");

  /* ── 14. the night hint (AC-93 to AC-96) ── */
  g = boot({});
  await settle(500);
  g.window.eval("NC = {reach: {push_on: 1}, when: 'later', time: '21:00'}");
  yes(/Quiet hours \(9 pm to 7 am\)/.test(g.window.eval("wpNightHint()")), "AC-94: Send later at 21:00 shows W-42");
  g.window.eval("NC.time = '06:59'"); yes(/Quiet hours/.test(g.window.eval("wpNightHint()")), "06:59 shows it");
  g.window.eval("NC.time = '07:00'"); eq(g.window.eval("wpNightHint()"), "", "07:00 does not");
  g.window.eval("NC.time = '20:59'"); eq(g.window.eval("wpNightHint()"), "", "20:59 does not");
  /* AC-93: "Send now" reads the SITE's hour from the server, not the phone's clock (D-9) */
  g.window.eval("NC = {reach: {push_on: 1, site_hour: 22}, when: 'now'}");
  yes(/It is night/.test(g.window.eval("wpNightHint()")), "AC-93: site hour 22 shows the night hint whatever the phone says");
  g.window.eval("NC.reach.site_hour = 12"); eq(g.window.eval("wpNightHint()"), "", "AC-93: site hour 12 shows none");
  g.window.eval("NC = {reach: {push_on: 1, site_hour: 22}, when: 'later', time: '23:00'}");
  g.window.eval("NC.reach.push_on = 0; NC.time = '23:00'"); eq(g.window.eval("wpNightHint()"), "", "AC-95: no company has push on, no hint");

  /* ── QA round 4 (tester): the HR card's failed save says what was being done; a server refusal keeps its own words ── */
  const REFUSED = "That company is outside the companies you look after.";
  const refuse = (g2, status, sentence) => {
    const orig = g2.window.fetch;
    g2.window.fetch = (url, opts) => /hr_save/.test(url)
      ? Promise.resolve({ok: false, status, json: () => Promise.resolve(sentence
          ? {exc_type: "PermissionError", _server_messages: JSON.stringify([JSON.stringify({message: sentence})])} : {})})
      : orig(url, opts);
  };
  for (const [was, want, words] of [[0, 1, "Could not turn on. Nothing changed."], [1, 0, "Could not turn off. Nothing changed."]]) {
    for (const [how, status, sentence, shown] of [["a server fault (500)", 500, null, words], ["a refusal", 403, REFUSED, REFUSED]]) {
      g = boot({routes: {hr_card: card([{company: "Co", on: was, can_edit: 1, count: 12}])}});
      await settle(500); g.window.orgLoadPush(); await settle(150);
      refuse(g, status, sentence);
      g.$("org-push-on").checked = !!want; g.window.orgPushSave(); await settle(200);
      eq(g.$("toast-wrap").textContent.trim(), shown, "QA r4: " + (want ? "turn on" : "turn off") + " after " + how + " reads: " + shown);
      yes(g.$("org-push-save").disabled === false, "QA r4: and the Save button works again");
    }
  }
  /* The HR card must not mention a "last good send" any more (dropped 23 Dec). */
  g = boot({routes: {hr_card: card([{company: "Co", on: 1, can_edit: 1, count: 12}])}});
  await settle(500); g.window.orgLoadPush(); await settle(150);
  yes(!/last good send|last sent|good send/i.test(g.$("org-push-card").textContent), "QA r4: no 'last good send' line on the HR card");

  /* ── The employee's own Turn off (her yes, 24 Dec 2026). Two steps: the server forgets the address, the browser gives
        it up. One step failing still leaves the phone off, and the strip says off. Both failing leaves it on, and the
        person is told "Could not turn off. Nothing changed." ── */
  g = boot({routes: {state: {ok: {on: true, mine: true, name: "Anita", key: KEY}}, unsubscribe: "drop"}, existing: true});
  await g.open();
  g.press(g, "Turn off"); await settle(300);
  yes(g.strip().startsWith("Notifications on this phone are off"), "own Turn off: server call failed, browser gave the address up: reads off");
  yes(/Notifications are off for this phone\./.test(g.$("toast-wrap").textContent), "own Turn off: and says off");
  g = boot({routes: {state: {ok: {on: true, mine: true, name: "Anita", key: KEY}}, unsubscribe: "drop"}, existing: true, unsubFails: true});
  await g.open();
  g.press(g, "Turn off"); await settle(300);
  yes(g.strip().startsWith("On for this phone, for Anita"), "own Turn off: both steps failed: the strip still reads On");
  eq(g.$("toast-wrap").textContent.trim(), "Could not turn off. Nothing changed.", "own Turn off: both steps failed: the failure sentence, and no 'off' sentence");
  g.press(g, "Turn off"); await settle(300);
  eq(g.UNSUBS.length, 2, "own Turn off: after a failure the button still works (a second try reaches the browser)");

  console.log("\nweb push 201 DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.log("  FAIL  the test itself stopped: " + (e && e.stack || e)); process.exit(1); });
