/* Slice 197 (ALV-756): "Left?" and "Mark left" on the Absent without leave tile, driven in jsdom against the real page
   and the real portal.js. The server is a stub, so this proves what the screen ASKS and SAYS, not what the server does
   (that is test_absent_197_*.py). Pins: a row is a name control plus a button or chip, never a button in a button; the
   words and spoken names; "Waiting for HR" after a report with no reload; the manager's empty date; HR's sheet words,
   its three client refusals, its payload (person, date, tick: nothing else), the in-flight state, success with no Undo
   button, and a failure that never claims "Nothing was changed" when the answer was lost; a refusal and a hostile name
   are text; the store is hidden on a phone's tile only (a class the stylesheet keys on).

   Run: node alvoraa_portal/tests/portal_absent_197_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want) ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));
const yes = (cond, m) => (cond ? ok(m) : bad(m));

const method = s => String(s).split(".").pop();
const BASE = {get_checkin_status: {ok: {no_employee: 1}}, get_portal_context: {ok: {}}, get_employee_dashboard: {ok: {no_employee: true}}};
let ROUTES = Object.assign({}, BASE);
const CALLS = [];
const HOSTILE = "<img src=x onerror=alert(1)>";

const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true,
  url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const name = method(url);
      const args = opts && opts.body ? JSON.parse(opts.body) : {};
      CALLS.push({name, args, method: opts && opts.method});
      const h = ROUTES[name] === undefined ? {ok: {}} : ROUTES[name];
      if (h === "drop") return Promise.reject(new TypeError("Failed to fetch"));
      if (h === "hang") return new Promise(() => {});
      if (h.status) {
        const body = {exc_type: h.exc || "ValidationError"};
        if (h.say) body._server_messages = JSON.stringify([JSON.stringify({message: h.say})]);
        return Promise.resolve({ok: false, status: h.status, json: () => Promise.resolve(body)});
      }
      const v = typeof h.ok === "function" ? h.ok(args) : h.ok;
      return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve({message: v})});
    };
    const call = (o) => {
      const name = method(o.method);
      CALLS.push({name, args: o.args || {}});
      const h = ROUTES[name] === undefined ? {ok: {}} : ROUTES[name];
      setTimeout(() => { if (h !== "drop" && h.ok !== undefined) o.callback && o.callback({message: typeof h.ok === "function" ? h.ok(o.args) : h.ok}); }, 0);
      return {status: 200};
    };
    w.frappe = {call, csrf_token: "x", boot: {}, ui: {}, _messages: {}, utils: {escape_html: s => s}, msgprint: () => {}};
  },
});
const {window} = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const $ = id => doc.getElementById(id);
const click = el => el.dispatchEvent(new window.MouseEvent("click", {bubbles: true}));
const asks = () => CALLS.filter(c => c.name === "absent_without_leave");
const text = id => $(id).textContent.replace(/\s+/g, " ").trim();
window.alert = () => {};

const rowA = (id, name, extra) => Object.assign({employee: id, employee_name: name, days: 8, first: "2026-12-08", last: "2026-12-15"}, extra || {});
const answer = (rows, hr) => Object.assign({checked_up_to: "2026-12-15", a: {total: rows.length, rows, error: false},
                                            b: {total: 0, rows: [], error: false}}, hr === undefined ? {} : {can_mark_left: hr});
const anil = () => rowA("E1", "Anil Kumar", {branch: "Noida store"});
const yday = () => window.lvAdd(window.lvIso(new Date()), -1);

async function home(roles, routes) {
  ROUTES = Object.assign({}, BASE, routes || {});
  CALLS.length = 0;
  window._roles = Object.assign({known: true}, roles);
  window.loadHome();
  await settle(150);
}
const card = () => $("home-absent-card");
const sheetText = () => ($("lv-sheet") ? $("lv-sheet").textContent.replace(/\s+/g, " ").trim() : "");

(async () => {
  await settle(400);
  window.hmCloseSheet(true);

  /* ── manager: two controls, the words, the spoken name ── */
  await home({is_manager: true}, {absent_without_leave: {ok: answer([anil(), rowA("E2", "Pooja Rao")])}});
  const r1 = card().querySelector(".aw-row");
  yes(!!r1 && !!r1.querySelector("button.aw-main") && !!r1.querySelector("button.aw-btn"), "a row holds a name control and a separate button");
  yes(!card().querySelector("button button"), "no button holds another button");
  eq(r1.querySelector(".aw-btn").textContent, "Left?", "the manager's button says Left?");
  eq(r1.querySelector(".aw-btn").getAttribute("aria-label"), "Left? Report that Anil Kumar left", "its spoken name starts with the visible words");
  eq(r1.querySelector(".aw-main").getAttribute("data-hm"), "aw-open", "the name control keeps its old destination");
  yes(!r1.querySelector(".aw-main .hm-go"), "no chevron on a row that has a button");
  yes(!!r1.querySelector(".aw-st") && /Noida store/.test(r1.querySelector(".aw-st").textContent), "store text sits in .aw-st, which a phone hides on the tile");

  /* ── manager: Left? opens the form, date empty, no min, nothing sent when empty ── */
  const left = r1.querySelector(".aw-btn");
  left.focus(); click(left); await settle(30);
  yes(!!$("lv-sheet") && /Anil Kumar left\?/.test($("lv-t").textContent), "Left? opens the existing report form titled Anil Kumar left?");
  eq($("lv-date").value, "", "the date starts empty");
  yes(!$("lv-date").hasAttribute("min") && $("lv-date").hasAttribute("max"), "no earliest day; the latest stays");
  eq($("lv-prev").textContent, "You are reporting: Anil Kumar.", "the line names the person until a day is chosen");
  yes(doc.activeElement === $("lv-date"), "focus is on the date");
  click($("lv-send")); await settle(30);
  eq(CALLS.filter(c => c.name === "send_leaver_report").length, 0, "an empty date sends nothing");
  eq($("lv-err").textContent, "Give the last working day as a date.", "and says the existing sentence");
  yes(doc.activeElement === $("lv-date"), "focus goes back to the date");
  $("lv-date").value = yday(); window.lvDate($("lv-date").value);
  ROUTES.send_leaver_report = {ok: {ok: true, last_working_day: yday(), reported_on: "2026-12-22"}};
  const before = asks().length;
  click($("lv-send")); await settle(60);
  eq(CALLS.filter(c => c.name === "send_leaver_report")[0].args, {employee: "E1", last_working_day: yday()}, "Send posts the person and the date, nothing else");
  yes(/Sent for confirmation/.test(sheetText()), "the existing sent message");
  click($("lv-first")); await settle(30);
  yes(!$("lv-sheet"), "Done closes the form");
  const rows = card().querySelectorAll(".aw-row");
  yes(/Waiting for HR/.test(rows[0].textContent) && !rows[0].querySelector("button.aw-btn"), "Anil's row turns to the chip, no button");
  yes(!!rows[1].querySelector("button.aw-btn"), "the other row keeps its button");
  eq(asks().length, before, "no reload of the tile (the row was changed in place)");
  yes(!doc.getElementById("sc-body") || !/Reported, not yet confirmed/.test(doc.getElementById("sc-body").textContent), "nothing written into the Scorecard from Home");

  /* ── manager: the server's refusal for an old date is text ── */
  await home({is_manager: true}, {absent_without_leave: {ok: answer([anil()])}});
  click(card().querySelector(".aw-btn")); await settle(30);
  $("lv-date").value = "2026-10-01"; window.lvDate("2026-10-01");
  ROUTES.send_leaver_report = {status: 403, exc: "PermissionError", say: "That day is more than 31 days ago, so it cannot be reported here. Ask HR to mark Anil as left."};
  click($("lv-send")); await settle(60);
  eq($("lv-err").textContent, "That day is more than 31 days ago, so it cannot be reported here. Ask HR to mark Anil as left.", "the 31-day refusal says Ask HR");
  click(doc.querySelector("#lv-sheet .btn:not(.btn-primary)")); await settle(20);

  /* ── manager: an already reported row ── */
  await home({is_manager: true}, {absent_without_leave: {ok: answer([anil(), rowA("E2", "Pooja Rao")].map((r, i) => i ? r : Object.assign(r, {reported: true})))}});
  const chip = card().querySelector(".aw-row .aw-chip");
  yes(!!chip && chip.textContent === "Waiting for HR", "a reported row shows the grey chip Waiting for HR");

  /* ── HR who confirm leavers ── */
  const reported = anil(); Object.assign(reported, {reported_by: "Ritu Sharma", reported_on: "2026-12-18", reported_day: "2026-12-09"});
  const POOJA = rowA("E2", "Pooja Rao");
  await home({is_hr: true}, {absent_without_leave: {ok: answer([reported, POOJA], true)}});
  const hrRows = card().querySelectorAll(".aw-row");
  eq(hrRows[0].querySelector(".aw-btn").textContent, "Mark left", "HR's button says Mark left");
  eq(hrRows[0].querySelector(".aw-btn").getAttribute("aria-label"), "Mark left: Anil Kumar", "its spoken name");
  yes(/Reported left by Ritu Sharma on 18 Dec · last day Wed 9 Dec/.test(hrRows[0].textContent), "the reporter line on the reported row");
  yes(!/Reported left by/.test(hrRows[1].textContent), "and on no other row");
  yes(!/waiting \d|\d+ days waiting|pending reports/i.test(card().textContent), "no ageing and no count of waiting reports");
  /* HR who are not confirmers: same rows, no button, the chevron stays */
  await home({is_hr: true}, {absent_without_leave: {ok: answer([anil()], false)}});
  yes(!card().querySelector(".aw-btn") && !!card().querySelector(".aw-main .hm-go"), "an HR User who is not a confirmer sees no button");
  /* a person who is HR and a manager sees the HR view */
  await home({is_hr: true, is_manager: true}, {absent_without_leave: {ok: answer([anil()], true)}});
  eq(card().querySelector(".aw-btn").textContent, "Mark left", "HR view wins over the manager's button");

  /* ── the Mark left sheet ── */
  await home({is_hr: true}, {absent_without_leave: {ok: answer([reported, POOJA], true)}});
  const mark = card().querySelector(".aw-btn");
  mark.focus(); click(mark); await settle(30);
  yes(!!$("lv-sheet") && $("lv-sheet").getAttribute("role") === "dialog" && $("lv-sheet").getAttribute("aria-modal") === "true", "a dialog");
  eq($("awm-t").textContent, "Mark Anil Kumar as left?", "the title");
  const t0 = sheetText();
  yes(/Reported left by Ritu Sharma on 18 Dec\. The last working day Ritu Sharma gave: Wed 9 Dec\. It is a guide only\./.test(t0), "the reporter's words on a reported row");
  eq($("awm-date").value, "", "the date is empty even though a manager gave one");
  yes(!$("awm-date").hasAttribute("min") && $("awm-date").hasAttribute("max"), "no earliest day, not after today");
  yes(/The last day Anil actually worked\./.test(t0), "the hint");
  yes($("awm-tick").checked === false && /I confirm the written notices were sent and the waiting time is over\./.test(doc.querySelector("label.aw-tick").textContent), "the tick is not pre-ticked");
  yes(!!doc.querySelector('label.aw-tick input#awm-tick'), "the whole line is the tick's label");
  yes(/After you press Mark left, final settlement is due within 2 working days\. Anil can no longer sign in, and phone check-in stops\./.test(t0), "the one merged sentence");
  yes(doc.activeElement === $("awm-date"), "focus on the date");
  eq(Array.from(doc.querySelectorAll("#lv-sheet .pfx-acts .btn")).map(b => b.textContent), ["Cancel", "Mark left"], "Cancel and Mark left");
  /* three client refusals, never greyed, nothing posted */
  const press = async () => { click($("awm-send")); await settle(30); };
  await press();
  eq($("awm-err").textContent, "Choose the last day Anil actually worked.", "empty date");
  yes(doc.activeElement === $("awm-date") && !$("awm-send").disabled, "focus on the date; the button is not greyed");
  $("awm-date").value = window.lvAdd(window.lvIso(new Date()), 1); window.awMarkSet("date", $("awm-date").value);
  await press();
  eq($("awm-err").textContent, "The last working day cannot be in the future.", "a date after today");
  $("awm-date").value = yday(); window.awMarkSet("date", yday());
  await press();
  eq($("awm-err").textContent, "Tick the box to confirm the written notices were sent and the waiting time is over.", "no tick");
  yes(doc.activeElement === $("awm-tick"), "focus on the tick");
  eq(CALLS.filter(c => c.name === "mark_left_from_absent_list").length, 0, "nothing was posted");
  $("awm-tick").checked = true; window.awMarkSet("tick", true);
  /* in flight, then success */
  ROUTES.mark_left_from_absent_list = "hang";
  click($("awm-send")); await settle(30);
  yes($("awm-send").disabled && $("awm-send").textContent === "Marking left…", "in flight: the button says Marking left… and is disabled");
  const post = CALLS.filter(c => c.name === "mark_left_from_absent_list")[0];
  eq(Object.keys(post.args).sort(), ["confirmed", "employee", "last_working_day"], "the body is the person, the date and the tick, nothing else");
  eq([post.args.employee, post.args.last_working_day, post.method], ["E1", yday(), "POST"], "the right person, the date shown, a POST");
  window.awMarkClose(); await settle(10);

  /* success */
  await home({is_hr: true}, {absent_without_leave: {ok: answer([anil(), POOJA], true)}});
  click(card().querySelector(".aw-btn")); await settle(30);
  $("awm-date").value = yday(); window.awMarkSet("date", yday()); $("awm-tick").checked = true; window.awMarkSet("tick", true);
  ROUTES.mark_left_from_absent_list = {ok: {ok: true, last_working_day: "2026-12-09", marked_on: "2026-12-22"}};
  const loadsBefore = asks().length;
  click($("awm-send")); await settle(60);
  const done = sheetText();
  yes(/^Anil Kumar is marked as left\u2713 Done Last working day Wed 9 Dec\. Final settlement is due within 2 working days\.\s*Marked by you on 22 Dec 2026\./.test(done), "success: heading, a Done tick label, the day, settlement, the date");
  yes(!/is marked as left\./.test(done), "the heading's sentence is not said a second time in the body");
  yes(!!doc.querySelector("#lv-sheet.aw-form"), "the form carries aw-form, which the stylesheet keys its compact right-aligned buttons on");
  yes(/Wrong person\? In Desk, open Anil Kumar's employee record, set Status to Active and clear the Relieving Date\. Phone check-in may need to be set up again\./.test(done), "how to change back in Desk");
  eq($("awm-t").textContent, "Anil Kumar is marked as left", "the heading no longer asks the question it has answered");
  yes(!/undo/i.test(doc.querySelector("#lv-sheet").innerHTML.replace(/undo_the_press/g, "")), "no Undo button");
  eq(Array.from(doc.querySelectorAll("#lv-sheet .btn")).map(b => b.textContent), ["Done"], "one button: Done");
  ROUTES.absent_without_leave = {ok: answer([POOJA], true)};
  click($("awm-first")); await settle(80);
  yes(!$("lv-sheet"), "Done closes the sheet");
  eq(asks().length, loadsBefore + 1, "and reloads the tile once");
  yes(!/Anil Kumar/.test(card().textContent), "Anil is on no list");

  /* failures: the server's sentence is text; a lost answer never says Nothing was changed */
  const attempt = async (route, setup) => {
    await home({is_hr: true}, {absent_without_leave: {ok: answer([rowA("E9", setup || "Meena Rao")], true)}});
    click(card().querySelector(".aw-btn")); await settle(30);
    $("awm-date").value = yday(); window.awMarkSet("date", yday()); $("awm-tick").checked = true; window.awMarkSet("tick", true);
    ROUTES.mark_left_from_absent_list = route;
    click($("awm-send")); await settle(80);
    return $("awm-err").textContent;
  };
  let e = await attempt({status: 403, exc: "PermissionError", say: "2 people still report to Meena. Move them to another manager first, then try again. Nothing was changed."});
  eq(e, "2 people still report to Meena. Move them to another manager first, then try again. Nothing was changed.", "our own refusal: its sentence, which says Nothing was changed");
  eq(Array.from(doc.querySelectorAll("#awm-err *")).length, 0, "and it is text, not markup");
  e = await attempt({status: 500});
  eq(e, "It may already have been saved. Check the list before trying again.", "a crash says it may already have been saved");
  yes(!/Nothing was changed/.test(e), "and never claims Nothing was changed");
  e = await attempt("drop");
  eq(e, "It may already have been saved. Check the list before trying again.", "a lost connection says the same");
  e = await attempt({status: 417, exc: "ValidationError", say: "Please enter relieving date."});
  eq(e, "Please enter relieving date. It may already have been saved. Check the list before trying again.", "another server sentence gets the second sentence too");
  e = await attempt({status: 403, exc: "PermissionError", say: HOSTILE});
  yes(e === HOSTILE && !doc.querySelector("#lv-sheet img"), "a hostile sentence is shown as characters");
  window.awMarkClose();
  await home({is_hr: true}, {absent_without_leave: {ok: answer([rowA("E8", HOSTILE)], true)}});
  yes(!card().querySelector("img") && card().textContent.indexOf(HOSTILE) >= 0, "a hostile name is text on the row");
  click(card().querySelector(".aw-btn")); await settle(30);
  yes(!doc.querySelector("#lv-sheet img") && /Mark <img/.test($("awm-t").textContent), "and in the sheet's title");
  window.awMarkClose();

  /* the 10-second limit */
  await home({is_hr: true}, {absent_without_leave: {ok: answer([anil()], true)}});
  click(card().querySelector(".aw-btn")); await settle(30);
  $("awm-date").value = yday(); window.awMarkSet("date", yday()); $("awm-tick").checked = true; window.awMarkSet("tick", true);
  ROUTES.mark_left_from_absent_list = "hang";
  click($("awm-send")); await settle(10300);
  eq($("awm-err").textContent, "It may already have been saved. Check the list before trying again.", "after 10 seconds the browser gives up and says so");
  yes(!$("awm-send").disabled && $("awm-send").textContent === "Mark left", "and the button is back");
  window.awMarkClose();

  /* See all: rows have the same controls and the store is not hidden */
  const manyRows = Array.from({length: 30}, (_, i) => rowA("S" + i, "Person " + i, {branch: "Noida store"}));
  await home({is_hr: true}, {absent_without_leave: {ok: a => a.which ? {checked_up_to: "2026-12-15", a: {total: 30, rows: manyRows.slice(a.start || 0, (a.start || 0) + 25), error: false}, can_mark_left: true} : answer(manyRows.slice(0, 3), true).a && Object.assign(answer(manyRows.slice(0, 3), true), {a: {total: 30, rows: manyRows.slice(0, 3), error: false}})}});
  click(card().querySelector('[data-hm="aw-all"]')); await settle(120);
  const sh = $("hm-sheet");
  eq(sh.querySelectorAll(".aw-row").length, 25, "See all: 25 rows, each with its own button");
  yes(sh.querySelectorAll(".aw-btn").length === 25 && !sh.querySelector(".aw-st"), "and the store stays on them (no phone-hiding class)");
  /* P3: opening See all puts focus inside the sheet, not on the page behind it (the redraw removes the focused button) */
  yes(sh.contains(doc.activeElement), "See all: focus is inside the sheet");
  eq(doc.activeElement.textContent, "Close", "on its Close button");

  /* P1: Mark left from the See all sheet; Escape closes only the form, the sheet under it stays and keeps focus in it */
  const inSheet = sh.querySelector(".aw-btn");
  inSheet.focus(); click(inSheet); await settle(30);
  yes(!!$("lv-sheet") && !!$("hm-sheet"), "the form opens while See all is open");
  $("lv-sheet").dispatchEvent(new window.KeyboardEvent("keydown", {key: "Escape", bubbles: true}));
  await settle(10);
  yes(!$("lv-sheet") && !!$("hm-sheet"), "Escape in the form closes the form only, not See all");
  yes(doc.activeElement === inSheet, "and focus returns to the button that opened it");
  window.hmCloseSheet(true);

  /* P1 and P2/P3: what the stylesheet must say (jsdom has no layout, so the source text is what can be pinned) */
  const css = require("fs").readFileSync(require("path").join(__dirname, "../alvoraa_portal/public/css/ess/panels.css"), "utf8");
  const z = re => { const m = re.exec(css); return m ? +m[1] : 0; };
  yes(z(/#lv-host \.pfx-scrim\{z-index:(\d+)\}/) > z(/\.hm-ov\{[^}]*z-index:(\d+)/), "the leaver form's backdrop sits above the See all sheet");
  yes(z(/#lv-host \.pfx-scrim\{z-index:(\d+)\}/) < 1400, "and below the document viewer");
  yes(/\.pfx-sheet\{[^}]*color:var\(--text\)/.test(css) && /\.pfx-sheet h2\{[^}]*color:var\(--text\)/.test(css), "the sheet and its title set their own text colour, so the title reads in the dark theme");
  yes(/\.pfx-sheet input\[type=date\]/.test(css), "the date box takes the theme colours");
  yes(/\.aw-form \.pfx-acts\{justify-content:flex-end\}/.test(css) && /\.aw-form \.pfx-acts \.btn\{flex:none/.test(css), "Cancel and Mark left are two compact right-aligned buttons");
  yes(/#lv-host \.pfx-acts \.btn:not\(\.btn-primary\)[^{]*\{[^}]*color:var\(--text\)/.test(css), "every plain button on a leaver sheet, 089's Not now too, takes the theme text colour");
  yes(/\.aw-form \.pfx-acts \.btn:only-child\{flex:1\}/.test(css), "the success sheet's lone Done button runs full width, as drawn");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
