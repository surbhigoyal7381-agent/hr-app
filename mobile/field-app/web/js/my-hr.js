/*
 * "My HR" inside the app (slice 187, rebuilt in slice 193): the decisions, and
 * nothing else.
 *
 * Tapping the My HR tab does, in this order:
 *   0. if the phone cannot keep the portal apart from the app, stop (no portal
 *      view is ever built there);
 *   1. if an hour is already running, show the page she left. No prompt, no ticket;
 *   2. otherwise ask the phone whether it has a screen lock;
 *   3. if it has, show the phone's OWN unlock prompt, and stop quietly if the
 *      worker cancels or is locked out (no ticket is asked for before it passes);
 *   4. if it has none, or the app cannot tell, show one warning and carry on
 *      (SEC-18: a guard, not a gate);
 *   5. ask the server for a 60-second ticket (the phone secret is the ONLY thing
 *      sent, PRIV-7), build the address in the app, hand it to the My HR view.
 *
 * The hour itself is kept by the app's Java, in memory, on a clock the worker
 * cannot change (SEC-11). This file asks it and never keeps a time.
 *
 * DOM-free, and every outside thing (the lock, the server, the My HR view, the
 * warning screen) is handed in, so a test can prove each branch without a phone.
 */
(function (root) {
  "use strict";

  var TICKET_SHAPE = /^[A-Za-z0-9_-]{43}$/;
  var OPEN_PATH = "/api/method/alvoraa_portal.field_app_portal_bridge.open_my_hr";

  // What the server can answer that means "could not open", as opposed to a gate
  // screen the app already has (blocked, too old, notice changed, ...).
  // TOO_MANY_TRIES is NOT here any more: the internet is fine then, so it gets its
  // own screen and its own words (W-6, MYHR-WAIT).
  var COULD_NOT_OPEN = { NO_INTERNET: 1, SERVER_ERROR: 1, INVALID_REQUEST: 1 };

  // What the phone's prompt says when the worker backs out or is stopped: not an
  // error, so nothing is shown. Any other answer means the check itself did not
  // work, which is treated as "no lock" (AC-86).
  var BACKED_OUT = { userCancel: 1, systemCancel: 1 };
  // The finger did not work (wet or cut hands) or the sensor is locked out: the
  // worker is told to use the phone's PIN, not left tapping a button that does
  // nothing. Names read from the library's BiometryErrorType.
  var FINGER_FAILED = { authenticationFailed: 1, biometryLockout: 1 };

  // The two lines the phone's own prompt carries (the app's only words there).
  var PROMPT = {
    androidTitle: "Open My HR",
    reason: "Use your fingerprint or phone PIN. My HR then stays open for 1 hour.",
    allowDeviceCredential: true,
  };

  // The address of the tenant's own site, or null. The stored origin was checked
  // at join; it is checked again here, because this is the address a secret-backed
  // ticket is sent to.
  function tenantOrigin(origin, buildType) {
    var hostCheck = root.AlvoraaHostCheck || (typeof require === "function" ? require("./host-check.js") : null);
    if (typeof origin !== "string" || origin.indexOf("https://") !== 0 || !hostCheck) return null;
    var host = origin.slice("https://".length);
    if (host.indexOf("/") !== -1 || !hostCheck.hostIsAllowed(host, buildType)) return null;
    return origin;
  }

  // Only the ticket is read from the server's answer; any other key is ignored.
  function addressFor(origin, answer, buildType) {
    var base = tenantOrigin(origin, buildType);
    var ticket = answer && answer.ticket;
    if (!base || typeof ticket !== "string" || !TICKET_SHAPE.test(ticket)) return null;
    return base + OPEN_PATH + "?t=" + ticket;
  }

  function resolved(fn) {
    return new Promise(function (resolve) { resolve(fn()); });
  }

  // "set" when the phone says it has a screen lock; anything else is "none".
  function lockState(deps) {
    return resolved(function () { return deps.hasScreenLock(); }).then(
      function (has) { return has === true ? "set" : "none"; },
      function () { return "none"; }
    );
  }

  // "go" (it passed), "stop" (backed out), or "none" (the prompt could not run).
  function askForLock(deps) {
    return resolved(function () { return deps.promptForLock(); }).then(
      function () { return "go"; },
      function (err) {
        if (err && FINGER_FAILED[err.code]) return "pin";
        return err && BACKED_OUT[err.code] ? "stop" : "none";
      }
    );
  }

  function mint(deps) {
    return resolved(function () { return deps.startMyHr(); }).then(function (result) {
      if (!result || !result.ok) {
        var code = result && result.code;
        if (code === "SIGN_IN_IN_PORTAL") return { outcome: "refused" };
        if (code === "TOO_MANY_TRIES") return { outcome: "wait", values: result.values || {} };
        if (!code || COULD_NOT_OPEN[code]) return { outcome: "failed" };
        return { outcome: "gate", code: code, values: result.values || {} };
      }
      var url = addressFor(deps.origin, result.data, deps.buildType);
      if (!url) return { outcome: "failed" };
      return resolved(function () { return deps.openPortal(url); }).then(
        function () { return { outcome: "opened" }; },
        function (err) { return { outcome: err && err.code === "UNSUPPORTED" ? "unsupported" : "failed" }; }
      );
    });
  }

  /*
   * One opener per screen. A second tap while one is running does nothing, so a
   * second ticket can never kill the first.
   *
   * deps: { origin, buildType, portalState(), showPortal(), hasScreenLock(),
   *         promptForLock(), showNoLockWarning(), startMyHr(), openPortal(url) }
   * - each may return a promise.
   * Resolves { outcome: "unsupported" | "shown" | "opened" | "cancelled" | "tryPin"
   *   | "refused" | "wait" | "failed" | "gate" | "busy" }.
   */
  function createOpener() {
    var busy = false;

    function fresh(deps) {
      return lockState(deps)
        .then(function (state) { return state === "set" ? askForLock(deps) : "none"; })
        .then(function (step) {
          if (step === "stop") return { outcome: "cancelled" };
          if (step === "pin") return { outcome: "tryPin" };
          var warned = step === "none"
            ? resolved(function () { return deps.showNoLockWarning(); })
            : Promise.resolve();
          return warned.then(function () { return mint(deps); });
        });
    }

    return {
      open: function (deps) {
        if (busy) return Promise.resolve({ outcome: "busy" });
        busy = true;
        return resolved(function () { return deps.portalState(); })
          .then(function (st) {
            if (!st || st.supported !== true) return { outcome: "unsupported" };
            if (st.open !== true) return fresh(deps);
            // An hour is running: the page she left, no prompt and no ticket.
            return resolved(function () { return deps.showPortal(); }).then(
              function () { return { outcome: "shown" }; },
              function () { return fresh(deps); }   // the hour had just ended
            );
          })
          .then(function (done) { busy = false; return done; },
                function () { busy = false; return { outcome: "failed" }; });
      },
    };
  }

  // "Sign out of My HR": the server ends this phone's own sessions. { outcome: "done" | "failed" }.
  function signOut(deps) {
    return resolved(function () { return deps.endMyHr(); }).then(
      function (result) { return { outcome: result && result.ok ? "done" : "failed" }; },
      function () { return { outcome: "failed" }; }
    );
  }

  // The words of the no-lock warning (screen 9b). The Hindi is a machine draft
  // and shows with a visible "draft" chip until a native reader has seen it.
  var NO_LOCK = {
    heading: "We could not find a screen lock on this phone",
    warning: "If this phone has no lock, anyone who holds it can open My HR and read your pay.",
    line: "To keep your pay private, set a PIN or fingerprint in your phone\u2019s Settings. My HR will open now.",
    button: "Open My HR",
    hindiChip: "Hindi draft",
    hindiHeading: "हमें इस फ़ोन में स्क्रीन लॉक नहीं मिला",
    hindiWarning: "अगर इस फ़ोन में लॉक नहीं है, तो जिसके हाथ में यह फ़ोन होगा, वह My HR खोलकर आपकी तनख़्वाह देख सकता है।",
    hindiLine: "अपनी तनख़्वाह की जानकारी सुरक्षित रखने के लिए फ़ोन की Settings में PIN या फ़िंगरप्रिंट लगाएँ। My HR अभी खुल जाएगा।",
  };

  // The start screen's answer says whether My HR is meant for THIS login
  // (`my_hr_for_you`, 1 or 0, never the reason). Only a 1 draws the tab; a missing
  // key (an older server) or anything else leaves the plain Check In app. The old
  // `my_hr` key is the tenant's switch and is not read here any more.
  function meantForYou(status) {
    return !!status && Number(status.my_hr_for_you) === 1;
  }

  var api = {
    meantForYou: meantForYou,
    createOpener: createOpener,
    signOut: signOut,
    addressFor: addressFor,
    NO_LOCK: NO_LOCK,
    PROMPT: PROMPT,
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    root.AlvoraaMyHr = api;
  }
})(typeof window !== "undefined" ? window : this);
