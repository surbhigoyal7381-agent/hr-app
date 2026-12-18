/* Slice 180 in the browser: the grooming card on a person's card. Driven in jsdom against the real
   rendered page and the real portal.js (read from this checkout). The server is a stub, so this proves
   the SCREEN: which person the card is for, what it says, what each button sends, and that nothing is
   run as markup. The server's own rules are in test_grooming_066.py and test_grooming_card_180.py.

   Pin tests (a bad merge that drops one fails here by name):
     AC-14  the scorecard, today and the month calls all start before any answer
     AC-15..25, AC-72  one state each
     AC-26, AC-38, AC-47  no card unless the reply names THIS person's id (an old reply with names gives none)
     AC-39  two people with one name each get their own card
     AC-40  a late reply for another person is thrown away
     AC-41  names and words are shown as text, never run
     AC-28, AC-29  a lost load says so with Try again; a lost month call draws no error
     AC-30, AC-33, AC-35  what Mark, Undo and Raise send, and where the keyboard goes next
     AC-45  nothing stored in the browser, nothing in the console
     AC-58  words go through the translator

   Run: node alvoraa_portal/tests/portal_grooming_card_180_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const yes = (cond, m, detail) => (cond ? ok(m) : bad(m + (detail ? ": " + detail : "")));
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want)
  ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));

const method = s => String(s).split(".").pop().split("?")[0];
const CALLS = [];
const ANS = { get_checkin_status: { no_employee: 1 }, get_portal_context: {}, get_employee_dashboard: { no_employee: true },
              birthdays_this_month: { on: 0 } };                // method name -> value, function(args) -> value, or "drop" / "hold"
let HELD = [];                 // [{name, args, release()}]
const STORED = [], LOGGED = [];

const reply = v => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message: v }), text: () => Promise.resolve("") });
function route(name, args) {
  let a = ANS[name];
  if (typeof a === "function") a = a(args);
  if (a === "drop") return Promise.reject(new TypeError("Failed to fetch"));
  if (a === "hold") return new Promise(r => HELD.push({ name, args, release: v => r({ ok: true, status: 200, json: () => Promise.resolve({ message: v }), text: () => Promise.resolve("") }) }));
  if (a && a.__refuse) return Promise.resolve({ ok: false, status: 417, json: () => Promise.resolve({ exc_type: "ValidationError", _server_messages: JSON.stringify([JSON.stringify({ message: a.__refuse })]) }), text: () => Promise.resolve("") });
  return reply(a === undefined ? {} : a);
}

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const name = method(url), args = opts && opts.body ? JSON.parse(opts.body) : {};
      CALLS.push({ name, args });
      return route(name, args);
    };
    w.frappe = {
      call: (o) => { const name = method(o.method); CALLS.push({ name, args: o.args || {} });
        return route(name, o.args || {}).then(r => r.json()).then(j => { o.callback && o.callback(j); return j; }); },
      csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: { escape_html: s => s }, msgprint: () => {},
    };
    /* Storage is an exotic object: its methods must be wrapped on the prototype, or the wrap is just stored as an item. */
    const proto = w.Storage.prototype, orig = proto.setItem;
    proto.setItem = function (a, b) { STORED.push("storage:" + a + "=" + b); return orig.call(this, a, b); };
    for (const k of ["pushState", "replaceState"]) {
      const real = w.history[k].bind(w.history);
      w.history[k] = (...x) => { STORED.push("history:" + x.map(String).join(" ")); return real(...x); };
    }
    for (const k of ["log", "info", "warn", "error"]) {
      const real = w.console[k];
      w.console[k] = (...x) => { LOGGED.push(x.map(String).join(" ")); };
    }
  },
});
const { window } = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const $ = id => doc.getElementById(id);
const click = el => el.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
const text = el => (el ? el.textContent.replace(/\s+/g, " ").trim() : "");
const callsTo = n => CALLS.filter(c => c.name === n);
const card = () => $("gc-card");
const alerts = [];
window.alert = m => alerts.push(m);

const SC = (id, name) => ({ employee: { name: id, employee_name: name, designation: "Store Clerk", department: "Retail",
                            date_of_joining: "2025-01-01", status: "Active" },
                            personal: {}, can_report: false, open_report: null, month_att_summary: {}, avg_hours: 0,
                            monthly_att: [], leave_balances: [], pending_leaves: [], goals: [], goals_available: false,
                            appraisal_history: [] });
const REASONS = ["Not in uniform", "Uniform incomplete", "No name badge", "Wrong footwear", "Other"];
const row = (id, name, extra) => Object.assign({ employee: id, employee_name: name, first: name.split(" ")[0],
  designation: "Store Clerk", in_at: "2026-12-15 09:12:00", half_day: false, can_mark: true, why_not: null,
  why_code: null, has_login: true, needs_told_tick: false }, extra || {});
const TODAY = rows => ({ show: true, day: "Tue 15 Dec", rows, not_in: [], count: 0, reasons: REASONS, other_max: 100,
                         other_hint: "", raise_reasons: REASONS.slice(0, 4) });
const MONTH = (days, review, first) => ({ grooming: { first: first || "Rohit", name: (first || "Rohit") + " Khan", viewer: "manager", has_login: true,
                                                has_manager: true, days: days || {}, review: review || [] } });
const mk = (date, reason, by_me) => ({ [date]: { mark: { name: "GM-" + date, reason, by_me: by_me !== false, by: "Sanjay", marked_as: "Manager", on: "x", at: "10:02" } } });

async function open(id, name, today, month) {
  CALLS.length = 0; HELD = [];
  ANS.get_employee_scorecard = SC(id, name);
  ANS.today = today; ANS.month = month === undefined ? MONTH() : month;
  window.openEmpScorecard(id, "#123");
  await settle(150);
}

(async () => {
  await settle(400);
  for (const fn of ["gcOpen", "gcFind", "openEmpScorecard", "gmOpen"]) {
    if (typeof window[fn] !== "function" && typeof window.eval("typeof " + fn) === "undefined") { bad(fn + " is not on the page"); process.exit(1); }
  }

  // ── Employee persona: a person with no team loads the portal and nothing grooming is asked or drawn (PRIV-2) ──
  eq(callsTo("today").length + callsTo("month").length, 0, "PRIV-2/employee: loading the portal makes no grooming.today and no month call");
  yes(!card() && !$("gm-today") && $("tv-find").style.display === "none", "employee: no grooming card, no old grooming list, no Find a person box");

  // ── AC-1, AC-2, AC-3: Whole team has no grooming and asks for none ──
  yes(!$("gm-today"), "AC-1: the page has no element with id gm-today");
  yes(!!($("tr-chips").compareDocumentPosition($("tr-bar")) & window.Node.DOCUMENT_POSITION_FOLLOWING), "AC-3: #tr-chips comes before #tr-bar");
  CALLS.length = 0;
  ANS.team_days = { days: [], total: 0, rows: [] };
  await window.trOpen(); await settle(150);
  eq(callsTo("today").length, 0, "AC-1/AC-2/PRIV-2: opening Whole team makes no grooming.today call");
  yes(!/Mark someone|You have marked|have not clocked in today, so they cannot be marked yet|Grooming red/.test(text($("ac-team"))), "AC-1: no grooming words on Whole team");

  // ── AC-8..13, AC-69, AC-70: Find a person on Team View ──
  const TEAM = n => ({ team: ["Rohit Khan", "Rohit Verma", "Meena Gill"].slice(0, n).map((x, i) => ({ name: "E" + i, employee_name: x, designation: "Cashier" })),
                       today_att: {}, on_leave_today: [], pending_approvals: [], month_leaves: [], reported: [] });
  const type = v => { $("tv-q").value = v; $("tv-q").dispatchEvent(new window.Event("input", { bubbles: true })); };
  const shownTiles = () => [...doc.querySelectorAll("#team-grid .team-card")].filter(x => x.style.display !== "none").map(x => text(x.querySelector(".team-card-name")));
  const chipsOn = () => doc.querySelector("#tv-attendance-panel .stat-chips").style.display !== "none";
  CALLS.length = 0;
  window.renderTeamData(TEAM(3)); await settle(30);
  eq(callsTo("today").length, 0, "AC-13/AC-48/PRIV-2: drawing Team View makes no grooming.today call");
  yes($("tv-find").style.display !== "none" && text($("tv-find-l")) === "Find a person" && $("tv-q").placeholder === "Type a name",
      "AC-8: a labelled box, Find a person, with the placeholder Type a name");
  yes($("tv-q").getAttribute("aria-describedby") === null && $("tv-q-h").style.display === "none", "AC-69: a manager whose list is not capped has no capped line");
  CALLS.length = 0;
  type("rohit");
  eq(shownTiles(), ["Rohit Khan", "Rohit Verma"], "AC-9: any case, only the tiles that hold the typed name remain");
  yes(!chipsOn(), "AC-9: the four count tiles are hidden while the box has text");
  eq(CALLS.length, 0, "AC-9/AC-13/PRIV-2: typing makes no network call, and no grooming call");
  type("zzzz");
  yes(shownTiles().length === 0 && $("tv-nomatch").style.display !== "none" && text($("tv-nomatch")) === "Nobody in your team has that name. Check the spelling, or clear the box.",
      "AC-10: no tile, and the exact words");
  yes($("tv-nomatch").parentNode.id === "team-grid", "AC-71: the no-match message is inside the tile grid (the CSS makes it span the row)");
  type(""); yes(shownTiles().length === 3 && chipsOn() && $("tv-nomatch").style.display === "none", "AC-9: empty box brings everything back");
  type("meena");
  window.renderTeamData(TEAM(3)); await settle(30);
  yes($("tv-q").value === "" && chipsOn() && shownTiles().length === 3, "AC-11: drawing the list again empties the box and brings the tiles back");
  yes(STORED.filter(x => /meena|zzzz|rohit/i.test(x)).length === 0 && !/meena|zzzz/i.test(window.location.href + doc.title), "AC-11: the typed text is in no storage, address or title");
  yes(!/grooming/i.test(text($("team-grid"))), "AC-13: no tile carries the word grooming");
  const cap = TEAM(3); cap.team_total = 480; cap.team_capped = true; cap.is_hr_scope = true;
  window.renderTeamData(cap); await settle(30);
  yes(text($("tv-q-h")) === "This box searches the 3 people shown, not all 480." && $("tv-q").getAttribute("aria-describedby") === "tv-q-h" && $("tv-q-h").style.display !== "none",
      "AC-69: HR's capped list says what the box searches, and the box points at it");
  type("zzzz");
  eq(text($("tv-nomatch")), "No one among the 3 people shown has that name. This box searches only those 3, not all 480.", "AC-70: the capped no-match words");
  window.renderTeamData(TEAM(0)); await settle(30);
  yes($("tv-find").style.display === "none" && /No direct reports\./.test(text($("team-grid"))), "AC-12: no reports, no box");

  // ── AC-14: three calls start before any answer; the stats row does not wait ──
  ANS.get_employee_scorecard = "hold"; ANS.today = "hold"; ANS.month = "hold";
  CALLS.length = 0; HELD = [];
  window.openEmpScorecard("E1", "#123");
  await settle(60);
  eq([callsTo("get_employee_scorecard").length, callsTo("today").length, callsTo("month").length], [1, 1, 1],
     "AC-14/AC-48: opening a card makes one scorecard call, one today call and one month call, all before an answer");
  eq(callsTo("month")[0].args, { employee: "E1" }, "the month call is for this person only");
  eq(callsTo("today")[0].args, {}, "SEC-1: the today call sends nothing");
  HELD.forEach(h => h.release(h.name === "get_employee_scorecard" ? SC("E1", "Rohit Khan")
                              : h.name === "today" ? TODAY([row("E1", "Rohit Khan")]) : MONTH()));
  await settle(120);
  yes(!!card(), "the card is drawn once the answers arrive (a reply that came before the page was ready is not lost)");
  yes($("sc-grooming").previousElementSibling.classList.contains("sc-stat-row"), "D1: the card comes straight after the stats row");

  // ── AC-15, 16, 17: can mark ──
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan")]));
  let c = card();
  yes(/Clocked in/.test(text(c)) && /You have not marked Rohit this month\./.test(text(c)), "AC-15: clock-in line and 'You have not marked Rohit this month.'");
  yes(/Off unless you mark it/.test(text(c)), "AC-15: the help paragraph");
  const mb = $("gc-mark");
  yes(!!mb && text(mb) === "Mark grooming red" && mb.getAttribute("aria-label") === "Mark a grooming red for Rohit Khan",
      "AC-15: one Mark grooming red button with its spoken name");
  eq(c.querySelectorAll("button").length, 1, "AC-15: that is the only button");
  await open("E2", "Tara Rao", TODAY([row("E2", "Tara Rao")]), MONTH(Object.assign({}, mk("2026-12-03", "No name badge"), mk("2026-12-09", "Not in uniform"), mk("2026-12-07", "Wrong footwear", false))));
  yes(/You marked Tara on Thu 3 Dec \(No name badge\) and Wed 9 Dec \(Not in uniform\)\./.test(text(card())),
      "AC-16: earlier marks by you are listed; a mark by someone else is not");
  yes(!/of 3|left|remaining/.test(text(card())), "AC-16/AC-65: no total, no 'of 3', no 'left'");
  await open("E3", "Meena Gill", TODAY([row("E3", "Meena Gill", { half_day: true })]));
  yes(/Clocked in .* · Half-day leave this afternoon/.test(text(card())) && !!$("gc-mark"), "AC-17: half-day line and the button");

  // ── AC-18, 19, 72: no button, the server's sentence ──
  const t = TODAY([row("E5", "Geeta Nair", { can_mark: false, why_code: "R4", why_not: "Contract staff are not given grooming reds." }),
                   row("E6", "Dev Verma", { can_mark: false, why_code: "R5", why_not: "Dev was on leave all day, so there is nothing to mark." })]);
  t.not_in = [{ employee: "E4", employee_name: "Asha Joshi" }];
  await open("E4", "Asha Joshi", t);
  yes(/Asha has not clocked in today, so cannot be marked yet\./.test(text(card())) && !card().querySelector("button"), "AC-18: not clocked in, no button");
  await open("E5", "Geeta Nair", t);
  yes(text(card()).indexOf("Contract staff are not given grooming reds.") >= 0 && !card().querySelector("button"), "AC-19: contract staff, no button");
  await open("E6", "Dev Verma", t);
  yes(text(card().querySelector(".gm-muted")) === "Dev was on leave all day, so there is nothing to mark." && !card().querySelector("button"),
      "AC-72: another refusal prints the server's sentence in the quiet grey style, no button");

  // ── AC-20, 21, 22, 23 ──
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan", { can_mark: false, mark: { name: "GM-9", mine: true, reason: "Not in uniform", at: "10:02", has_login: true, by: "Sanjay", marked_as: "Manager" } })]));
  yes(/Grooming red/.test(text(card().querySelector(".gm-tag"))) && /Marked by you at .*10:02.*Rohit has been told\. You can undo this until midnight\./.test(text(card())) && /You marked Rohit today\./.test(text(card())),
      "AC-20: tag, reason, the told line and the month line");
  yes(!!$("gc-undo") && $("gc-undo").getAttribute("aria-label") === "Undo the grooming red for Rohit Khan", "AC-20: Undo with its spoken name");
  await open("E1", "Imran Gill", TODAY([row("E1", "Imran Gill", { can_mark: false, mark: { name: "GM-9", mine: true, reason: "Not in uniform", at: "10:02", has_login: false, by: "Sanjay", marked_as: "Manager" } })]));
  yes(/Imran has no login and will not get a notice\. You confirmed you told them in person today\./.test(text(card())), "AC-20: no-login wording");
  await open("E1", "Kiran Rao", TODAY([row("E1", "Kiran Rao", { can_mark: false, mark: { name: "GM-9", mine: false, reason: "Uniform incomplete", at: "10:05", has_login: true, by: "Neha Rao", marked_as: "HR" } })]));
  yes(/Marked by Neha Rao \(HR\) at .*10:05.*Only HR can remove it\./.test(text(card())) && !$("gc-undo"), "AC-21: marked by HR, no Undo");
  const lim = { can_mark: false, why_code: "R12", why_not: "Dev has had 3 grooming reds this month, the most allowed.", raise: { can: true } };
  await open("E1", "Dev Verma", TODAY([row("E1", "Dev Verma", lim)]));
  yes(/most allowed/.test(text(card())) && text($("gc-raise")) === "Raise it with HR" && !$("gc-mark") && $("gc-raise").getAttribute("aria-label") === "Raise Dev Verma’s grooming with HR",
      "AC-22: the limit sentence and Raise it with HR, no Mark button");
  await open("E1", "Pooja Nair", TODAY([row("E1", "Pooja Nair", Object.assign({}, lim, { raise: { can: false, raised_on: "Tue 15 Dec" } }))]));
  yes(/Raised with HR on Tue 15 Dec\. HR will talk to Pooja\./.test(text(card())) && !card().querySelector("button"), "AC-23: already raised, no button");

  // ── AC-22..25, AC-66: review blocks, fed the way the server really sends them ──
  // The server sends a review TOGETHER with the limit state, and carries an open review into next month.
  // This month's review replaces only the limit sentence; Mark, Undo and Raise stay; a carried review is a short note.
  const pend = [{ state: "pending", month: "December", month_start: "2026-12-01", carried: false, live: 3, why: "max", raised_on: "x", amount: "₹300", limit: "₹450", base: "₹15,000" }];
  const raisedRv = [{ state: "pending", month: "December", month_start: "2026-12-01", carried: false, live: 3, why: "raised", raise_by: "Sanjay Mehta", raise_by_me: true, raise_on: "Tue 15 Dec" }];
  await open("E1", "Dev Verma", TODAY([row("E1", "Dev Verma", lim)]), MONTH({}, pend, "Dev"));
  let rv = card();
  yes(/Grooming review pending/.test(text(rv)) && /Dev has had 3 grooming reds in December, the most allowed, so HR will talk to Dev about it\. You do not need to do anything\./.test(text(rv)),
      "AC-24: the manager wording");
  yes(!!rv.closest("#gc-card") && !/Dev Verma has had 3 grooming reds this month/.test(text(card())),
      "AC-24: this month's review replaces the limit sentence");
  yes(text($("gc-raise")) === "Raise it with HR", "AC-24: Raise it with HR is still there beside the review");
  yes(!/Record the review/.test(text(rv)) && text(rv).indexOf("₹") < 0 && text(card()).indexOf("₹") < 0, "AC-66: no Record the review button, no rupee figure");
  const hrMonth = MONTH({}, [{ state: "pending", month: "December", month_start: "2026-12-01", carried: false, live: 3, why: "max", amount: "₹300", limit: "₹450", base: "₹15,000" }], "Dev");
  hrMonth.grooming.viewer = "hr";
  await open("E1", "Dev Verma", TODAY([row("E1", "Dev Verma", lim)]), hrMonth);
  yes(/so HR will talk to Dev about it/.test(text($("gc-card"))) && !/Record the review|₹|Talk to Dev about dress/.test(text($("gc-card"))),
      "AC-66: an HR Manager who is also the manager (month says hr) still gets the manager card");
  await open("E1", "Dev Verma", TODAY([row("E1", "Dev Verma", Object.assign({}, lim, { raise: { can: false, raised_on: "Tue 15 Dec" } }))]), MONTH({}, raisedRv, "Dev"));
  yes(/Grooming review pending/.test(text($("gc-card"))) && /Raised with HR on Tue 15 Dec\. HR will talk to Dev\./.test(text($("gc-raised"))) && !$("gc-raise"),
      "AC-23/AC-24: raised, with its review: the review and the raised line both show, no second button");
  await open("E1", "Dev Verma", TODAY([row("E1", "Dev Verma", lim)]), MONTH({}, [{ state: "cleared", month: "December", month_start: "2026-12-01", on: "Mon 14 Dec", note: "Spoke about uniform.", by: "Neha Rao", by_me: false }]));
  yes(/Grooming review recorded/.test(text(card())) && /Recorded by Neha Rao \(HR\) on Mon 14 Dec\./.test(text(card())) && /Spoke about uniform\./.test(text(card())),
      "AC-25: the recorded review and HR's note");
  yes(text($("gc-raise")) === "Raise it with HR", "AC-25: Raise it with HR is still there beside the recorded review");
  // A review carried from last month: one short note, and the card keeps every button.
  const carriedRv = [{ state: "pending", month: "November", month_start: "2026-11-01", carried: true, live: 3, why: "max", raised_on: "x" }];
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan")]), MONTH({}, carriedRv));
  yes(!!$("gc-mark") && /A grooming review from November is still open with HR\./.test(text($("gc-r"))) && !/review pending/i.test(text(card())),
      "AC-24: a carried review is a short note and Mark grooming red stays");
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan", { can_mark: false, mark: { name: "GM-9", mine: true, reason: "Not in uniform", at: "10:02", has_login: true, by: "Sanjay", marked_as: "Manager" } })]), MONTH({}, carriedRv));
  yes(!!$("gc-undo") && /still open with HR/.test(text($("gc-r"))), "AC-24: a carried review and Undo together");
  await open("E1", "Dev Verma", TODAY([row("E1", "Dev Verma", lim)]), MONTH({}, carriedRv.concat(pend), "Dev"));
  yes(!!$("gc-raise") && /most allowed, so HR will talk to Dev/.test(text($("gc-card"))) && /November is still open/.test(text($("gc-card"))),
      "AC-24: a carried review and this month's together, Raise stays");

  // ── AC-26, AC-38, AC-47: no card unless the reply names THIS person's id ──
  await open("E9", "Lata Joshi", TODAY([row("E1", "Rohit Khan")]));
  yes(!card() && $("sc-grooming").innerHTML === "", "AC-26/AC-38: a person who is in neither rows nor not_in gets no card and no grey box");
  await open("E1", "Rohit Khan", { show: false });
  yes(!card() && !/Grooming red/.test(text($("sc-body"))), "AC-26: show false draws nothing");
  const old = TODAY([]); old.not_in = ["Asha Joshi"];
  await open("E4", "Asha Joshi", old);
  yes(!card(), "AC-47: an old server's reply (names, no ids) draws no card, and nothing throws");
  await open("E1", "Rohit Khan", { show: "yes", rows: [row("E1", "Rohit Khan")], not_in: [] });
  yes(!card(), "SEC-1: only show === true counts");

  // ── AC-39: two people, one name ──
  const twin = TODAY([row("E7", "Rohit Khan")]); twin.not_in = [{ employee: "E8", employee_name: "Rohit Khan" }];
  await open("E7", "Rohit Khan", twin);
  yes(!!$("gc-mark"), "AC-39: the Rohit with a punch gets the Mark button");
  await open("E8", "Rohit Khan", twin);
  yes(!$("gc-mark") && /has not clocked in today/.test(text(card())), "AC-39: the other Rohit gets the not-clocked-in sentence, by id");

  // ── AC-40: a late reply for the person before ──
  ANS.get_employee_scorecard = SC("EA", "Asha Joshi"); ANS.today = "hold"; ANS.month = MONTH();
  CALLS.length = 0; HELD = [];
  window.openEmpScorecard("EA", "#123");
  await settle(60);
  const heldA = HELD.find(h => h.name === "today");
  ANS.get_employee_scorecard = SC("EB", "Meena Gill"); ANS.today = TODAY([row("EB", "Meena Gill")]);
  window.scGoBack(); window.openEmpScorecard("EB", "#123");
  await settle(150);
  heldA.release(TODAY([row("EA", "Asha Joshi")]));
  await settle(100);
  yes(!!$("gc-mark") && /Meena/.test($("gc-mark").getAttribute("aria-label")) && !/Asha/.test(text($("sc-body"))),
      "AC-40/SEC-4: Asha's late reply is thrown away; Meena's card stays Meena's");
  yes(window.eval("gmState.today.rows[0].employee") === "EB", "AC-40: the reply the sheet reads from is still Meena's, not Asha's");
  click($("gc-mark")); await settle(30);
  click(doc.querySelector('input[name="gm-r"]')); await settle(30);
  CALLS.length = 0;
  click(doc.querySelector(".gm-sheet .btn-primary")); await settle(150);
  eq(callsTo("mark")[0] && callsTo("mark")[0].args.employee, "EB", "AC-40: Mark on Meena's card sends Meena's id");
  window.gmClose && window.gmClose();

  // ── the same card asked twice: the newest answer wins, an older one that comes late is dropped ──
  ANS.get_employee_scorecard = SC("E1", "Rohit Khan"); ANS.today = "hold"; ANS.month = MONTH();
  CALLS.length = 0; HELD = [];
  window.openEmpScorecard("E1", "#123");
  await settle(100);
  const first = HELD.find(h => h.name === "today");
  ANS.today = TODAY([row("E1", "Rohit Khan")]);
  window.gcRetry(); await settle(100);
  first.release(TODAY([row("E1", "Rohit Khan", { can_mark: false, why_code: "R5", why_not: "STALE" })])); await settle(80);
  yes(!!$("gc-mark") && !/STALE/.test(text(card())), "an older answer that arrives after a newer one is dropped");

  // ── AC-41: nothing is run as markup ──
  const evil = "<img src=x onerror=window.__x=1>";
  await open("E1", evil, TODAY([row("E1", evil, { first: evil, can_mark: false, mark: { name: "GM-9", mine: true, reason: "<b>x</b>", at: "10:02", has_login: true, by: "<i>y</i>", marked_as: "Manager" } })]),
             MONTH(mk("2026-12-03", "<b>z</b>")));
  yes(!card().querySelector("img,b,i") && window.__x === undefined, "AC-41: a name and an Other reason with tags are shown as text, in the mine state");
  await open("E1", evil, TODAY([row("E1", evil, { first: evil })]), MONTH(mk("2026-12-03", "<b>z</b>")));
  yes(!card().querySelector("img,b") && window.__x === undefined && /<b>z<\/b>/.test(text(card())), "AC-41: the same in the can-mark state, and in the month line");
  const nin = TODAY([]); nin.not_in = [{ employee: "E1", employee_name: evil }];
  await open("E1", evil, nin);
  yes(!card().querySelector("img") && window.__x === undefined, "AC-41: the same in the not-clocked-in state");
  await open("E1", evil, TODAY([row("E1", evil, { first: evil, can_mark: false, why_code: "R9", why_not: evil })]));
  yes(!card().querySelector("img") && window.__x === undefined, "AC-41: the same in a refusal line");

  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan", { can_mark: false, mark: { name: "GM-9", mine: false, reason: "Not in uniform", at: "10:02", has_login: true, by: evil, marked_as: "HR" } })]));
  yes(!card().querySelector("img") && window.__x === undefined && text(card()).indexOf(evil) >= 0, "AC-41: the same in the Marked by someone (HR) state");
  await open("E1", "Dev Verma", TODAY([row("E1", "Dev Verma", { can_mark: false, why_code: "R12", why_not: evil, raise: { can: false, raised_on: evil, reviewed_on: null } })]));
  yes(!card().querySelector("img") && window.__x === undefined, "AC-41: the same in the Raised with HR state");

  // ── AC-27, 28, 29: loading, lost, month lost ──
  ANS.get_employee_scorecard = SC("E1", "Rohit Khan"); ANS.today = "hold"; ANS.month = MONTH();
  CALLS.length = 0; HELD = [];
  window.openEmpScorecard("E1", "#123");
  await settle(100);
  yes(card() && card().querySelectorAll(".gm-skel").length === 2 && /Loading Rohit’s grooming…/.test(text(card())) && !card().querySelector("button"),
      "AC-27: two grey blocks and 'Loading Rohit’s grooming…' with no button");
  HELD.forEach(h => h.release(h.name === "today" ? TODAY([row("E1", "Rohit Khan")]) : {})); await settle(50);
  await open("E1", "Rohit Khan", "drop");
  yes(/Could not load grooming for Rohit/.test(text(card())) && /Nothing was changed\. Check your connection and try again\./.test(text(card())) && !!$("gc-retry"),
      "AC-28: a lost load says so, with Try again");
  yes(/Rohit Khan/.test(text($("sc-emp-name"))) && !!doc.querySelector("#sc-body .sc-stat-row"), "AC-28: the rest of the scorecard is unaffected");
  ANS.today = TODAY([row("E1", "Rohit Khan")]); CALLS.length = 0;
  click($("gc-retry")); await settle(100);
  eq(callsTo("today").length, 1, "AC-28: Try again makes one new today call");
  yes(!!$("gc-mark"), "AC-28: and the card appears");
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan")]), "drop");
  yes(!!$("gc-mark") && !/not marked|You marked/.test(text(card())) && !/Could not/.test(text($("sc-body"))),
      "AC-29: the card works on today alone; no month line, no error");

  // ── AC-30: the Mark flow ──
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan")]));
  click($("gc-mark")); await settle(30);
  yes(/Grooming red for Rohit Khan today\?/.test(text(doc.getElementById("gm-sh-t"))) && doc.activeElement.id === "gm-sh-t", "AC-30: the sheet opens with focus on its title");
  click(doc.querySelector(".gm-sheet .btn-primary")); await settle(30);
  yes(/Choose a reason first\./.test(text(doc.querySelector(".gm-err"))), "AC-30: no reason, the sheet says so");
  click(doc.querySelector('input[name="gm-r"][value="No name badge"]')); await settle(30);
  CALLS.length = 0;
  ANS.mark = { name: "GM-NEW" };
  ANS.today = TODAY([row("E1", "Rohit Khan", { can_mark: false, mark: { name: "GM-NEW", mine: true, reason: "No name badge", at: "10:02", has_login: true, by: "Sanjay", marked_as: "Manager" } })]);
  click(doc.querySelector(".gm-sheet .btn-primary")); await settle(200);
  eq(callsTo("mark")[0].args, { employee: "E1", reason: "No name badge", told_in_person: 0, date: null, other_reason: null },
     "AC-30: the mark call carries this person's id, the reason, told 0, date null");
  yes(!!$("gc-undo") && doc.activeElement === $("gc-undo"), "AC-30: the card shows the marked state and the keyboard is on Undo");
  yes(!doc.getElementById("gm-sh-t"), "AC-30: the sheet is gone");

  // ── AC-33: Undo ──
  CALLS.length = 0;
  ANS.undo = {};
  ANS.today = TODAY([row("E1", "Rohit Khan")]);
  const flashEl = $("gc-flash");
  click($("gc-undo")); await settle(200);
  eq(callsTo("undo")[0].args, { name: "GM-NEW" }, "AC-33: undo sends the mark's name");
  yes(text($("gc-flash")) === "Grooming red removed. Rohit has been told.", "AC-33: the status line says it");
  yes($("gc-flash") === flashEl, "AC-33: the status line is the same element, its text changed, so it is announced");
  yes($("gc-flash").getAttribute("role") === "status", "AC-33: it is a status line");
  yes(doc.activeElement === $("gc-mark"), "AC-33: the keyboard is on the Mark button that came back");
  // undo past midnight
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan", { can_mark: false, mark: { name: "GM-9", mine: true, reason: "Not in uniform", at: "10:02", has_login: true, by: "Sanjay", marked_as: "Manager" } })]));
  ANS.undo = { __refuse: "Too late to undo." };
  click($("gc-undo")); await settle(150);
  yes(/The undo closed at midnight\. To remove it now, ask HR\./.test(text(card())) && !$("gc-undo"), "AC-34: after midnight the card says the undo closed");
  ANS.undo = "drop"; alerts.length = 0;
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan", { can_mark: false, mark: { name: "GM-9", mine: true, reason: "Not in uniform", at: "10:02", has_login: true, by: "Sanjay", marked_as: "Manager" } })]));
  click($("gc-undo")); await settle(150);
  yes(/Could not undo the grooming red\. Nothing changed\. Check your connection and try again\./.test(alerts[0] || "") && !!$("gc-undo"), "AC-36: a lost undo says try again and keeps the card as it was");

  // ── AC-32: no login, the tick ──
  await open("E1", "Imran Gill", TODAY([row("E1", "Imran Gill", { has_login: false, needs_told_tick: true })]));
  click($("gc-mark")); await settle(30);
  click(doc.querySelector('input[name="gm-r"]')); await settle(30);
  CALLS.length = 0;
  click(doc.querySelector(".gm-sheet .btn-primary")); await settle(60);
  yes(/Tick the box to confirm you told Imran in person\./.test(text(doc.querySelector(".gm-err"))) && callsTo("mark").length === 0, "AC-32: no tick, nothing sent");
  window.gmClose();

  // ── AC-31: Other needs words ──
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan")]));
  click($("gc-mark")); await settle(30);
  click(doc.querySelector('input[name="gm-r"][value="Other"]')); await settle(30);
  CALLS.length = 0;
  click(doc.querySelector(".gm-sheet .btn-primary")); await settle(60);
  yes(/Write what was wrong first\./.test(text(doc.querySelector(".gm-err"))) && doc.activeElement === $("gm-other") && callsTo("mark").length === 0 && /0 of 100 characters/.test(text($("gm-other-count"))),
      "AC-31: Other with no words says so, keeps the keyboard on the words box, shows the counter, sends nothing");
  window.gmClose();

  // ── AC-37: the server's refusal is shown, nothing is claimed saved ──
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan")]));
  click($("gc-mark")); await settle(30);
  click(doc.querySelector('input[name="gm-r"][value="No name badge"]')); await settle(30);
  ANS.mark = { __refuse: "Only Rohit's current manager or HR can mark Rohit." };
  click(doc.querySelector(".gm-sheet .btn-primary")); await settle(120);
  yes(/Only Rohit's current manager or HR can mark Rohit\./.test(text(doc.querySelector(".gm-sheet"))) && !!doc.getElementById("gm-sh-t") && !$("gc-undo"),
      "AC-37: the server's sentence shows in the sheet, the sheet stays open, no marked state is drawn");
  window.gmClose();
  delete ANS.mark;

  // ── AC-35: Raise ──
  await open("E1", "Dev Verma", TODAY([row("E1", "Dev Verma", lim)]));
  click($("gc-raise")); await settle(30);
  yes(/Raise Dev Verma’s grooming with HR\?/.test(text(doc.getElementById("gm-sh-t"))), "AC-35: the raise sheet");
  click(doc.querySelector('input[name="gm-x"]')); await settle(30);
  CALLS.length = 0; ANS.raise_with_hr = {};
  ANS.today = TODAY([row("E1", "Dev Verma", Object.assign({}, lim, { raise: { can: false, raised_on: "Tue 15 Dec" } }))]);
  click(doc.querySelector(".gm-sheet .btn-primary")); await settle(200);
  eq(callsTo("raise_with_hr")[0].args, { employee: "E1", reason: "Not in uniform" }, "AC-35: raise sends this person's id and the reason");
  yes(/Raised with HR on Tue 15 Dec\. HR will talk to Dev\./.test(text(card())) && doc.activeElement === $("gc-raised"), "AC-35: the raised line takes the keyboard");

  // ── D5, PRIV-4: leaving drops everything; nothing stored; nothing logged ──
  window.switchPanel("team"); await settle(30);
  yes(window.eval("gcState") === null && window.eval("gmState.today") === null && $("sc-grooming").innerHTML === "",
      "D5: leaving the scorecard drops the card state and its reply");
  yes(STORED.filter(s => /Rohit|Dev|Kiran|Imran|grooming|GM-/i.test(s)).length === 0, "AC-45: nothing about a person or a mark went to localStorage or sessionStorage");
  yes(LOGGED.filter(s => /Rohit|Dev Verma|Kiran|Imran|Tara|Meena|Asha/.test(s)).length === 0, "AC-45/PRIV-5: no console line holds a name");

  // ── AC-58: the words go through the translator ──
  window.__ = s => String(s).toUpperCase();
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan")]));
  yes(/GROOMING RED/.test(text(card())) && /MARK GROOMING RED/.test(text($("gc-mark"))), "AC-58: the heading and the button are translated");
  delete window.__;

  /* AC-58, every state: a translator that records what it is asked. Each English sentence the card can show
     must have gone through it (a sentence typed straight into the page would be missing from the record). */
  const ASKED = new Set();
  window.__ = s => { ASKED.add(s); return String(s).toUpperCase(); };
  const needAsked = (state, list) => {
    const missing = list.filter(k => !ASKED.has(k));
    yes(missing.length === 0, "AC-58: " + state + ": every sentence goes through the translator", "not translated: " + JSON.stringify(missing));
  };
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan")]));
  needAsked("can mark", ["Grooming red", "Clocked in {0}", "Mark grooming red", "Mark a grooming red for {0}", "You have not marked {0} this month.",
    "Off unless you mark it. Mark someone only if they are not groomed well today. They are told at once, with your name and the reason."]);
  await open("E1", "Rohit Khan", TODAY([row("E1", "Rohit Khan", { can_mark: false, mark: { name: "GM-9", mine: true, reason: "Not in uniform", at: "10:02", has_login: true, by: "Sanjay", marked_as: "Manager" } })]));
  needAsked("marked by you", ["Undo", "Undo the grooming red for {0}", "Marked by you at {0}. {1} has been told. You can undo this until midnight.", "You marked {0} today."]);
  await open("E1", "Kiran Rao", TODAY([row("E1", "Kiran Rao", { can_mark: false, mark: { name: "GM-9", mine: false, reason: "Uniform incomplete", at: "10:05", has_login: true, by: "Neha Rao", marked_as: "HR" } })]));
  needAsked("marked by HR", ["Marked by {0} (HR) at {1}. Only HR can remove it."]);
  const tn = TODAY([]); tn.not_in = [{ employee: "E4", employee_name: "Asha Joshi" }];
  await open("E4", "Asha Joshi", tn);
  needAsked("not clocked in", ["{0} has not clocked in today, so cannot be marked yet."]);
  await open("E1", "Rohit Khan", "drop");
  needAsked("load failed", ["Could not load grooming for {0}", "Nothing was changed. Check your connection and try again.", "Try again"]);
  window.renderTeamData(TEAM(3)); await settle(30);
  type("zzzz");
  needAsked("Find a person", ["Find a person", "Type a name", "Nobody in your team has that name. Check the spelling, or clear the box."]);
  yes(text($("tv-nomatch")) === "NOBODY IN YOUR TEAM HAS THAT NAME. CHECK THE SPELLING, OR CLEAR THE BOX.", "AC-58: the no-match words show the translated text");
  delete window.__;

  console.log(`\n${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})();
