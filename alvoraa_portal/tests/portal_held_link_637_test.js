/* ALV-637: /hrms-employee?held=team opens Attendance on Whole team with Held chosen.

   Pins, by name, so a bad merge that drops one fails here:
     - ?held=team opens Attendance Record, asks the server for held days once, draws the Held view
     - the query is removed from the address, so a refresh or Back does not run it again
     - a manager with no team gets the server's "Nobody reports to you" sentence, no list
     - held feature off and no rows: the ordinary empty view, nothing thrown
     - ?held=xyz, ?held=, ?held=team&held=x, no query: Home, held_days never asked
     - the neighbours still work: ?grooming= opens Attendance Record, ?advance= opens its panel

   Run: node alvoraa_portal/tests/portal_held_link_637_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const yes = (c, m, d) => (c ? ok(m) : bad(m + (d ? ": " + d : "")));
const settle = ms => new Promise(r => setTimeout(r, ms));

const ROW = { employee: "HR-EMP-00011", employee_name: "Sunita Devi", date: "2026-11-20",
  shift: { start: "09:00", end: "18:00" }, punches: [{ time: "09:33", m: 573, source: "Machine" }],
  single_is_out: false };

function boot(query, mode) {
  const calls = [];
  const shown = [];
  const dom = new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true,
    url: "http://dtc.localhost/hrms-employee" + query,
    beforeParse(w) {
      w.fetch = (url, opts) => {
        const fn = String(url).split("/").pop().split("?")[0].split(".").pop();
        const full = String(url);
        calls.push(full);
        let message = {};
        if (/held_team\.held_days/.test(full)) {
          message = mode === "nobody" ? { nobody: true, rows: [], days: [], total: 0, hold_on: true }
            : mode === "off" ? { nobody: false, hold_on: false, day: null, days: [], total: 0, start: 0, page_length: 50, rows: [], from: "2026-08-21", to: "2026-11-21" }
            : { nobody: false, hold_on: true, day: "2026-11-20", days: [{ date: "2026-11-20", count: 1 }],
                total: 1, start: 0, page_length: 50, rows: [ROW], from: "2026-08-21", to: "2026-11-21" };
        } else if (/attendance_correction\.team_days/.test(full)) {
          message = { rows: [], counts: {}, people: [], total: 0 };
        }
        return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message }), text: () => Promise.resolve("") });
      };
      w.frappe = { call: () => Promise.resolve({ message: {} }), csrf_token: "x", boot: { user: { full_name: "Mgr" } },
                   session: { user: "mgr@example.com" }, ui: {}, _messages: {},
                   msgprint: m => shown.push(String(m)) };
    },
  });
  dom.window.addEventListener("error", e => shown.push("ERROR " + e.message));
  return { window: dom.window, doc: dom.window.document, calls, shown };
}
const active = doc => { const el = doc.querySelector(".panel.active"); return el ? el.id.replace(/^panel-/, "") : null; };
const heldAsked = calls => calls.filter(c => /held_team\.held_days/.test(c)).length;

(async () => {
  {
    const { window, doc, calls, shown } = boot("?held=team", "manager");
    await settle(400);
    yes(active(doc) === "att-record", "?held=team opens Attendance Record", "on screen: " + active(doc));
    yes(heldAsked(calls) === 1, "and asks the server for the held days exactly once", "asked " + heldAsked(calls));
    const body = doc.getElementById("tr-body");
    yes(body && /Sunita Devi/.test(body.textContent), "the Held view lists the manager's held day", body && body.textContent.slice(0, 120));
    yes(window.location.search === "" && window.location.hash === "#att-record",
        "the query is gone from the address, which reads #att-record",
        window.location.pathname + window.location.search + window.location.hash);
    yes(shown.length === 0, "nothing threw", JSON.stringify(shown));
  }
  {
    const { doc } = boot("?held=team", "nobody");
    await settle(400);
    const body = doc.getElementById("tr-body");
    yes(active(doc) === "att-record" && body && /Nobody reports to you/.test(body.textContent),
        "no team: the server's 'Nobody reports to you' sentence and no list", body && body.textContent.slice(0, 120));
  }
  {
    const { doc, shown } = boot("?held=team", "off");
    await settle(400);
    yes(active(doc) === "att-record" && shown.length === 0, "feature off and no rows: the empty view, nothing thrown", JSON.stringify(shown));
  }
  for (const q of ["?held=xyz", "?held=", "?held=team&held=x", "?held=TEAM", ""]) {
    const { doc, calls } = boot(q, "manager");
    await settle(300);
    yes(active(doc) === "home" && heldAsked(calls) === 0,
        "a link of " + JSON.stringify(q) + " opens Home and never asks for held days",
        "on screen " + active(doc) + ", asked " + heldAsked(calls));
  }
  {
    const { doc } = boot("?grooming=2026-11-20", "manager");
    await settle(300);
    yes(active(doc) === "att-record", "neighbour pin: ?grooming= still opens Attendance Record", "on screen: " + active(doc));
  }
  {
    const { doc } = boot("?advance=ADV-1", "manager");
    await settle(300);
    yes(active(doc) === "adv-req", "neighbour pin: ?advance= still opens its panel", "on screen: " + active(doc));
  }
  console.log(`\n${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})();
