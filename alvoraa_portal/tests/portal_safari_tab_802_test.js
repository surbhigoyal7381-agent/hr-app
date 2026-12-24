/* ALV-802: Safari's Tab skips buttons, so a popup's Tab trap that only wraps at the last button never fired and focus
   walked out to the page behind (where Escape no longer closed the popup). jsdom moves no focus on Tab, so this test
   plays Safari's part: it sends the Tab key to the popup, then moves focus outside by hand, the way Safari does. It pins:
   focus comes back to the first control (Tab) or the last (Shift+Tab); focus that stays inside is left alone (a date
   field's parts); a popup already closed is left alone; and Escape still closes the Mark left form after a Tab.

   Run: node alvoraa_portal/tests/portal_safari_tab_802_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const yes = (cond, m) => (cond ? ok(m) : bad(m));

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = () => Promise.resolve({ok: true, status: 200, json: () => Promise.resolve({message: {}})});
    w.frappe = {call: () => ({status: 200}), csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint: () => {}};
  },
});
const {window} = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));

/* A popup wired exactly as the Mark left form is: an inline onkeydown that calls lvKeys. */
let closed = 0;
window.t802Close = () => { closed++; const b = doc.getElementById("t802"); if (b) b.remove(); };
function popup() {
  const host = doc.createElement("div");
  host.innerHTML = '<button id="t802-out" type="button">behind</button>'
    + '<div id="t802" role="dialog" aria-modal="true" onkeydown="lvKeys(event,t802Close)">'
    + '<button id="t802-close" type="button">Close</button>'
    + '<input id="t802-date" type="date"><input id="t802-tick" type="checkbox">'
    + '<button id="t802-cancel" type="button">Cancel</button><button id="t802-go" type="button">Mark left</button></div>';
  doc.body.appendChild(host);
  return host;
}
const $ = id => doc.getElementById(id);
const key = (el, k, shift) => el.dispatchEvent(new window.KeyboardEvent("keydown", {key: k, shiftKey: !!shift, bubbles: true}));

(async () => {
  await settle(50);
  yes(typeof window.keepTabInside === "function" && typeof window.lvKeys === "function", "keepTabInside and lvKeys are on the page");

  /* 1. Tab from the date field (the last control Safari stops on) walks out: focus comes back to Close. */
  let host = popup();
  $("t802-date").focus();
  key($("t802-date"), "Tab");
  $("t802-out").focus();                       /* what Safari does next */
  await settle(5);
  yes(doc.activeElement === $("t802-close"), "Tab out of the popup: focus comes back to the first control");

  /* 2. Escape now closes the form, because focus is inside again. */
  key(doc.activeElement, "Escape");
  yes(closed === 1 && !$("t802"), "after the Tab, Escape closes the form");
  host.remove();

  /* 3. Shift+Tab out: focus comes back to the last control. */
  host = popup();
  $("t802-date").focus();
  key($("t802-date"), "Tab", true);
  $("t802-out").focus();
  await settle(5);
  yes(doc.activeElement === $("t802-go"), "Shift+Tab out of the popup: focus comes back to the last control");

  /* 4. Focus that stays inside is left alone (Safari's Tab between a date field's parts, or date to tick). */
  $("t802-date").focus();
  key($("t802-date"), "Tab");
  $("t802-tick").focus();
  await settle(5);
  yes(doc.activeElement === $("t802-tick"), "Tab that stays inside the popup is not moved");

  /* 5. A popup that closed in the meantime does not pull focus back. */
  $("t802-date").focus();
  key($("t802-date"), "Tab");
  $("t802").remove();
  $("t802-out").focus();
  await settle(5);
  yes(doc.activeElement === $("t802-out"), "a closed popup does not take focus back");
  host.remove();

  /* 6. The old wrap still works where the browser does stop on buttons (Chrome, Firefox). */
  host = popup();
  $("t802-go").focus();
  key($("t802-go"), "Tab");
  await settle(5);
  yes(doc.activeElement === $("t802-close"), "Tab on the last button still wraps to the first");
  host.remove();

  /* 7. Every Tab trap on the page has the pull-back (six traps when this test was written). */
  const src = html;
  const wraps = (src.match(/document\.activeElement === last\) \{ e\.preventDefault\(\);/g) || []).length;
  const backs = (src.match(/else keepTabInside\(e, /g) || []).length;
  yes(wraps >= 6 && wraps === backs, "each Tab trap has its pull-back: " + wraps + " traps, " + backs + " pull-backs");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
