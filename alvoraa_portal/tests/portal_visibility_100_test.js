/* Slice 100, Part B: the two visibility cards on Organisation settings, the Private
   tag, the warning panel, and what Save actually posts.

   Drives the real page in jsdom with a stubbed server. It proves the SCREEN: a new
   private tick opens the panel and posts nothing until Save; Save sends the version
   the server gave; an un-tick or an everyday tick skips the panel; Go back keeps the
   ticks; a server refusal is shown with its reason. The Python suite proves the rules. */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const check = (c, m) => { if (c) { pass++; console.log("  PASS  " + m); } else { fail++; console.log("  FAIL  " + m); } };

const posts = [];
let SAVE_REPLY = "ok", REFUSAL = "", POS_NOW = 7;
let DOC_SUMMARY = "1 received";
let DOC_ROWS = [{ name: "ED-1", document_type: "Aadhaar card", category: "Identity", status: "Received", has_file: 1, can_upload: 0, collect_from: "Employee" },
                { name: "ED-2", document_type: "Appointment letter", category: "Employment", status: "Verified", has_file: 1, can_upload: 0, collect_from: "HR" }];
const MINE = { types: [], manager: { fields: ["date_of_birth"], on: "2027-01-12" }, positions: { fields: ["personal_email"], on: "2027-01-12" },
               years: 5, hr_roles: ["HR Manager", "System Manager"] };
const KEY_M = "alvoraa_manager_sees_team_details", KEY_P = "alvoraa_positions_profile_fields";

function settings(over) {
  return Object.assign({
    profile_fields: ["designation", "branch"], profile_choices: ["designation", "department", "branch", "company",
      "reports_to", "grade", "employment_type", "date_of_joining", "default_shift", "company_email",
      "alvoraa_alternative_number", "date_of_birth", "personal_email", "permanent_address"],
    manager_sees_fields: ["cell_number"], manager_sees_choices: [], manager_sees_people: 45,
    my_profile_fields: [], my_profile_choices: [], document_types: [], sensitive: [],
    audience_count: 7, audience_roles: ["HR Manager", "System Manager"],
    visibility_standing: {}, leaver_confirm_role: "HR Manager", leaver_confirm_roles: ["HR Manager"],
    leaver_confirm_holders: 1, last_changed: { by: "Neha Rao", on: "2027-01-12" },
  }, over || {});
}
function reply(u) {
  if (/get_visibility_warning/.test(u)) return { warning_version: "100-1", private_fields: [],
    audience: /manager_sees/.test(u) ? { managers: 41, reports: 312 } : { people: 7, roles: ["HR Manager", "System Manager"] } };
  if (/get_portal_context/.test(u)) return { employee_id: "HR-EMP-00003", employee_name: "Neha", is_manager: false, team: [], dashboard: {}, cycle: null };
  if (/get_available_features/.test(u)) return {};
  if (/get_my_documents/.test(u)) return { employee: "E1", rows: DOC_ROWS, copied_on: "2027-01-12", summary: DOC_SUMMARY };
  if (/what_is_shown_about_me/.test(u)) return MINE;
  if (/get_document_type_choices/.test(u)) return { types: [
    { name: "Aadhaar card", category: "Identity", collect_from: "Employee", given: 3 },
    { name: "Passport", category: "Identity", collect_from: "Employee", given: 1 }], sensitive_categories: ["Identity"] };
  return [];
}
const dom = new JSDOM(html, {
  runScripts: "dangerously", pretendToBeVisual: true, url: "http://grace.localhost/hrms-employee",
  beforeParse(w) {
    w.fetch = (url, opts) => {
      const u = String(url), body = opts && opts.body ? JSON.parse(opts.body) : null;
      posts.push({ url: u, body });
      if (/get_visibility_warning/.test(u)) {
        const m = body && body.key === KEY_M;
        return Promise.resolve({ ok: true, status: 200, text: () => Promise.resolve(""), json: () => Promise.resolve({ message: {
          warning_version: "100-1", private_fields: [],
          audience: m ? { managers: 41, reports: 312 } : { people: POS_NOW, roles: ["HR Manager", "System Manager"], reach: 312 } } }) });
      }
      if (/set_people_setting/.test(u) && SAVE_REPLY === "refuse")
        return Promise.resolve({ ok: false, status: 417, text: () => Promise.resolve(""), json: () => Promise.resolve({
          exc_type: "ValidationError", _server_messages: JSON.stringify([JSON.stringify({ message: REFUSAL })]) }) });
      return Promise.resolve({ ok: true, status: 200, text: () => Promise.resolve(""), json: () => Promise.resolve({ message: /set_people_setting/.test(u) ? { ok: true } : reply(u) }) });
    };
    w.frappe = { call: (o) => Promise.resolve({ message: reply(String(o.method || "")) }), csrf_token: "x", boot: {}, ui: {}, _messages: {} };
  },
});
const { window } = dom, doc = window.document;
const settle = ms => new Promise(r => setTimeout(r, ms));
const $ = id => doc.getElementById(id);
const tick = (el, on) => { el.checked = on; el.dispatchEvent(new window.Event("change", { bubbles: true })); };
const saves = () => posts.filter(p => /set_people_setting/.test(p.url));

function paint(d) { window.OCS.data = d; window.ocsPaint(); window.lvAdminPaint(d); }

(async () => {
  await settle(400);
  if (typeof window.visPanel !== "function") { console.log("  FAIL  visPanel is not reachable"); process.exit(1); }
  // The host elements the page template normally gives.
  if (!$("ocs-body")) { const b = doc.createElement("div"); b.id = "ocs-body"; doc.body.appendChild(b); }
  if (!$("ocs-changed")) { const b = doc.createElement("div"); b.id = "ocs-changed"; doc.body.appendChild(b); }
  if (!$("lv-admin-body")) { const b = doc.createElement("div"); b.id = "lv-admin-body"; doc.body.appendChild(b); }
  if (!$("lv-admin-changed")) { const b = doc.createElement("div"); b.id = "lv-admin-changed"; doc.body.appendChild(b); }

  /* 1. day one: two cards, each with its own badge, no warning line */
  paint(settings());
  const mgrCard = $("lv-admin-body").textContent, posCard = $("ocs-body").textContent;
  check(/Who Direct managers Sees Their own team/.test(mgrCard.replace(/\s+/g, " ")), "the managers card has its scope badge");
  check(/Who Positions readers Sees Everyone in their company and branch/.test(posCard.replace(/\s+/g, " ")), "the Positions card has its own scope badge");
  check(!/not a lock/.test(mgrCard) && !/not a lock/.test(posCard), "nothing private shown: no standing warning on either card");

  /* 2. standing line: who, when, and growth, each card from its own record */
  paint(settings({
    manager_sees_fields: ["cell_number", "date_of_birth"], profile_fields: ["designation", "personal_email", "permanent_address"],
    visibility_standing: {
      [KEY_M]: { private: ["date_of_birth"], by: "Neha Rao", on: "2027-01-12", then: { managers: 41, reports: 300 }, now: { managers: 44, reports: 312 } },
      [KEY_P]: { private: ["permanent_address", "personal_email"], by: "Neha Rao", on: "2027-01-12", then: { people: 7 }, now: { people: 7 } },
    } }));
  const m2 = $("lv-admin-body").textContent.replace(/\s+/g, " "), p2 = $("ocs-body").textContent.replace(/\s+/g, " ");
  check(/Managers can see 1 private detail: Date of birth\./.test(m2) && /Chosen by Neha Rao on/.test(m2), "managers card: names the private detail, who chose it");
  check(/This has grown since it was chosen: it was 41, today it is 44\./.test(m2), "managers card: says when the audience has grown, with both figures");
  check(/Positions readers can see 2 private details: Permanent address, Personal email\./.test(p2) && !/has grown/.test(p2), "Positions card: its own line, no growth line when it has not grown");
  check(/This is not a lock\./.test(m2) && /This is not a lock\./.test(p2), "both standing lines say it is not a lock");
  check($("lv-admin-body").querySelectorAll(".vis-priv").length === 1 && /Date of birth · Private/.test(m2), "a private chip carries the word Private, not only a colour");

  /* 3. Positions picker: tags, groups, no pay/PAN/bank, the refusal reason up front */
  paint(settings());
  doc.querySelector('[data-ocs="pick-profile"]').click(); await settle(30);
  const dlg = doc.querySelector(".ocs-dlg"), dtxt = dlg.textContent.replace(/\s+/g, " ");
  check(dlg.querySelectorAll(".vis-tag").length === 3, "exactly the three private rows carry the word Private");
  check(/Work details/.test(dtxt) && /Private details/.test(dtxt), "the rows are grouped: work details, then private details");
  check(/Cost to company \(CTC\), PAN number and Bank account number are not offered\. This cannot be shown yet\. The page that would show it does not yet respect your own pay locks\./.test(dtxt), "the three that cannot be shown say why, and CTC is not called Salary");
  check(!dlg.querySelector('[data-ocs-v="ctc"],[data-ocs-v="pan_number"],[data-ocs-v="bank_ac_no"]'), "pay, PAN and bank have no tick");

  /* 4. an everyday tick: plain Save, no panel */
  tick(dlg.querySelector('[data-ocs-v="company"]'), true);
  check(/^Save — 3 details, seen by 7 people$/.test($("ocs-ok").textContent), "an everyday-only change keeps the plain Save wording");
  $("ocs-ok").click(); await settle(80);
  check(!$("vis-panel") && saves().length === 1 && saves()[0].body.warning_version === undefined, "no panel, and no warning_version posted");

  /* 5. a NEW private tick: the button says Review, the panel opens, nothing is posted yet */
  posts.length = 0; paint(settings());
  doc.querySelector('[data-ocs="pick-profile"]').click(); await settle(30);
  tick(doc.querySelector('[data-ocs-v="date_of_birth"]'), true);
  check(/^Review and save — 1 new private detail$/.test($("ocs-ok").textContent), "the button names the review step and the count");
  $("ocs-ok").click(); await settle(80);
  const panel = $("vis-panel");
  check(!!panel && panel.querySelector('[role="dialog"]').getAttribute("aria-modal") === "true", "the warning is a modal dialog");
  check(saves().length === 0, "NOTHING is saved when the panel opens");
  const pt = panel.textContent.replace(/\s+/g, " ");
  check(doc.activeElement && doc.activeElement.id === "vis-h", "focus starts on the heading");
  check(/You are about to show Positions readers 1 private detail/.test(pt), "the heading names the audience and the count");
  check(/Date of birth\s*shows Positions readers how old each person is\./.test(pt) && /e\.g\. 14 March 1996 Sample/.test(pt), "each row says what it shows, with a fixed example marked Sample");
  check(/7 people who can open the Positions page \(HR Manager, System Manager\), each for everyone in their company and branch\./.test(pt), "the audience figure is the server's, with the roles");
  check(/The widest of them can open up to 312 active people\./.test(pt), "Positions: the largest reader scope is printed as up to N, never all N");
  check(/This shows it for every person in the branch, not only for people on one team\./.test(pt), "the every-person-in-the-branch line is there for Positions");
  check(/This is not a lock\./.test(pt) && /We also keep a record of this choice/.test(pt), "it says it is not a lock, and that the choice is recorded");
  check(!/consent|informed|your responsibility|answer for|hidden|protected|secure/i.test(pt.replace("This is not consent. It is a record of your choice.", "")), "no consent, hidden, protected or secure wording");
  const back = $("vis-back"), save = $("vis-save");
  check(back.classList.contains("ocs-b") && save.classList.contains("ocs-b"), "Go back and Save share one size rule (ocs-b)");
  check(save.textContent === "Save — 1 private detail for 7 people", "Save names the count and the people");

  /* 6. Go back keeps the ticks; Save posts the version the SERVER gave */
  back.click(); await settle(20);
  check(!$("vis-panel") && !!doc.querySelector(".ocs-dlg") && doc.querySelector('[data-ocs-v="date_of_birth"]').checked, "Go back returns to the picker with the tick kept");
  $("ocs-ok").click(); await settle(80);
  $("vis-save").click(); await settle(100);
  const s5 = saves().pop();
  check(s5 && s5.body.key === KEY_P && s5.body.warning_version === "100-1" && /date_of_birth/.test(s5.body.value), "Save posts the key, the value and warning_version 100-1");
  check(!$("vis-panel") && !doc.querySelector(".ocs-dlg"), "both close after a good save");
  check(s5 && s5.body.audience_shown === 7, "Save sends the number the panel printed (7)");

  /* 7. a refusal is shown with its reason and nothing closes */
  posts.length = 0; paint(settings());
  doc.querySelector('[data-ocs="pick-profile"]').click(); await settle(30);
  tick(doc.querySelector('[data-ocs-v="personal_email"]'), true);
  $("ocs-ok").click(); await settle(80);
  SAVE_REPLY = "refuse"; REFUSAL = "This cannot be shown yet. The page that would show it does not yet respect your own pay locks. Nothing was saved.";
  $("vis-save").click(); await settle(100);
  check(/does not yet respect your own pay locks\. Nothing was saved\./.test($("vis-err").textContent), "the server's refusal is shown, with its reason");
  check(!$("vis-save").disabled, "Save can be pressed again after a refusal");
  /* AC-51: the number moved while she read. The refusal says so, the panel is drawn again with the new number. */
  REFUSAL = "The number of people who would see this changed while you were reading. The warning now shows the new number. Nothing was saved.";
  POS_NOW = 9;
  $("vis-save").click(); await settle(150);
  check($("vis-save").textContent === "Save — 1 private detail for 9 people" && /changed while you were reading/.test($("vis-err").textContent),
        "AC-51: a moved number redraws the panel with the new figure and keeps the reason on it");
  POS_NOW = 7;
  SAVE_REPLY = "ok"; window.visPanelClose(false); window.ocsClose();

  /* 7b. F: the endpoint behind "See who" is System Manager only, so the warning panel shows the button
     to a System Manager and never to an HR Manager (who would press it and see nothing happen). */
  for (const [label, s0, want] of [["HR Manager", settings({ visibility_only: 1 }), false], ["System Manager", settings(), true]]) {
    posts.length = 0; paint(s0);
    doc.querySelector('[data-ocs="pick-profile"]').click(); await settle(30);
    tick(doc.querySelector('[data-ocs-v="personal_email"]'), true);
    $("ocs-ok").click(); await settle(80);
    check(!!doc.querySelector('#vis-panel [data-vis="who"]') === want, label + ": the warning panel " + (want ? "has" : "has no") + " See who button");
    window.visPanelClose(false); window.ocsClose();
  }

  /* 8. an un-tick of a private detail needs no panel */
  posts.length = 0; paint(settings({ profile_fields: ["designation", "date_of_birth"] }));
  doc.querySelector('[data-ocs="pick-profile"]').click(); await settle(30);
  tick(doc.querySelector('[data-ocs-v="date_of_birth"]'), false);
  $("ocs-ok").click(); await settle(80);
  check(!$("vis-panel") && saves().length === 1, "removing a private detail saves straight away, with no panel");

  /* 9. the managers dialog */
  posts.length = 0; paint(settings());
  $("lv-see-btn").click(); await settle(30);
  const md = $("lv-dlg").textContent.replace(/\s+/g, " ");
  check(/Everyday details/.test(md) && /Private details/.test(md) && $("lv-dlg").querySelectorAll(".vis-tag").length === 3, "the managers dialog is grouped and tags its three private rows");
  check(/Cost to company \(CTC\)/.test(md) && !/Salary/.test(md), "it says Cost to company (CTC), never Salary");
  const boxes = $("lv-dlg").querySelectorAll("input[type=checkbox]");
  tick(boxes[boxes.length - 1], true);
  check(/^Review and save — 1 new private detail$/.test($("lv-save").textContent), "the managers button also says Review and save");
  $("lv-save").click(); await settle(80);
  const mp = $("vis-panel");
  check(!!mp && saves().length === 0, "the managers panel opens and nothing is saved");
  const mt = mp.textContent.replace(/\s+/g, " ");
  check(/You are about to show managers 1 private detail/.test(mt) && /41 managers on their team card, each for the people who report to them: about 8 people each, 312 in all\./.test(mt), "managers panel: the server's counts, rounded up to about 8 each");
  check(!/every person in the branch/.test(mt) && /It only changes what the team card shows\./.test(mt), "managers panel: the team-card wording, no branch paragraph");
  $("vis-save").click(); await settle(100);
  const s9 = saves().pop();
  check(s9 && s9.body.key === KEY_M && s9.body.warning_version === "100-1" && /permanent_address/.test(s9.body.value), "managers Save posts its own key with the version");

  /* 10. the employee's own card and sheet (US-12, W7, W8) */
  window._features = { plan_employee_documents: true };
  const realCall = window.frappe.call;
  window.frappe.call = (o) => { setTimeout(() => o.callback({ message: reply(String(o.method || "")) }), 0); return {}; };
  const host = doc.createElement("div"); host.id = "my-docs-card";
  host.innerHTML = '<div id="my-docs-summary"></div><div id="my-docs-list"></div>'; doc.body.appendChild(host);
  window.loadMyDocuments(); await settle(150);
  const card = $("my-docs-card").textContent.replace(/\s+/g, " ");
  check(/HR added your joining documents on/.test(card), "her card says when HR added her documents");
  check(/Kept for at least 5 years after you leave\./.test(card) && !/Then deleted/.test(card), "it says the floor, from the server's number, and promises no deletion (D40.1)");
  check(/Who can open them: HR\. Each opening through this portal is recorded\./.test(card) && !/Your manager: not shown/.test(card), "it says who can open them, in W7's words, and does not say 'manager: not shown' while a manager field is ticked");
  check(/Your manager can see: date of birth\. Chosen on/.test(card) && /Anyone who can open the Positions page can see: personal email, for everyone in their company and branch\. Chosen on/.test(card), "amber lines name the fields and the date, only when ticked");
  check(!/Neha|Administrator/.test(card), "no person is named on her card");
  $("my-docs-who").click(); await settle(30);
  const sheet = (doc.getElementById("hm-sheet") || { textContent: "" }).textContent.replace(/\s+/g, " ");
  check(/can open all of them\. Today that is people with the HR Manager or System Manager role\./.test(sheet) && !/HR User/.test(sheet), "the sheet's role line is HR Manager or System Manager, from the server's list (W8)");
  check(/Your manager: can see your date of birth, for the people who report to them/.test(sheet) && /can see your personal email, for everyone in their company and branch/.test(sheet), "the sheet names what each audience can see");
  check(/Not covered by this page\./.test(sheet) && /Not yourself\. The law asks employers to keep identity and tax papers for 5 years after you leave\./.test(sheet), "it says what it does not cover and that she cannot delete them");
  check(!/consent|informed|your responsibility|answer for|hidden|protected|secure/i.test(card + sheet), "no consent, hidden, protected or secure wording on her screens");
  window.hmCloseSheet(true);
  MINE.manager = { fields: [], on: "" }; MINE.positions = { fields: [], on: "" };
  window.loadMyDocuments(); await settle(150);
  check(/Who can open them: HR\. Each opening through this portal is recorded\. Your manager: not shown\./.test($("my-docs-card").textContent.replace(/\s+/g, " ")) && !/can see:/.test($("my-docs-card").textContent), "nothing ticked: 'Your manager: not shown.' and no amber line");
  check(/Appointment letter/.test($("my-docs-list").textContent) && $("my-docs-list").querySelectorAll("button").length === 2 && !/collected by/.test($("my-docs-list").textContent),
        "a document HR holds, with a file, still shows with its View button, and no 'collected by' line");
  /* ALV-633 and ALV-634: the two faults found on screen while filming the slice 100
     video. A name can sit in BOTH the chosen fields and the chosen document types,
     because `chosen_private` folds the document-types key into the profile key for
     the Positions card - so the duplicate below is a real state, not a contrived one.
     An undated choice is real too: the date comes from a Version row, and a setting
     never saved through the page has none. */
  MINE.manager = { fields: ["date_of_birth"], on: "" };
  MINE.positions = { fields: ["personal_email", "Aadhaar card"], on: "" };
  MINE.types = ["Aadhaar card", "Bank passbook"];
  window.loadMyDocuments(); await settle(150);
  const warns = Array.prototype.slice.call(doc.querySelectorAll("#my-docs-card p.ocs-warn"))
    .map(function (n) { return n.textContent.replace(/\s+/g, " ").trim(); });
  const mgrLine = warns.filter(function (t) { return /Your manager can see/.test(t); })[0] || "";
  const posLine = warns.filter(function (t) { return /Positions page can see/.test(t); })[0] || "";
  check(/date of birth\.$/.test(mgrLine) && !/Chosen on/.test(mgrLine),
        "ALV-634: an undated manager choice ends at the field and says nothing about a date");
  check(posLine !== "" && !/Chosen on/.test(posLine) && !/\.\s*\.$/.test(posLine),
        "ALV-634: an undated Positions choice leaves no empty 'Chosen on .' behind");
  check((posLine.match(/Aadhaar card/g) || []).length === 1,
        "ALV-633: a name in both the chosen fields and the chosen document types is listed once");
  $("my-docs-who").click(); await settle(30);
  const dupSheet = (doc.getElementById("hm-sheet") || { textContent: "" }).textContent.replace(/\s+/g, " ");
  check((dupSheet.match(/Aadhaar card/g) || []).length === 1,
        "ALV-633: the 'Who can open these?' sheet lists that name once too");
  window.hmCloseSheet(true);
  MINE.types = [];
  check($("my-docs-summary").textContent === "1 received", "the line under the heading is the server's summary of the rows shown, nothing else");
  DOC_ROWS = []; DOC_SUMMARY = "";
  window.loadMyDocuments(); await settle(150);
  const empty = $("my-docs-card").textContent.replace(/\s+/g, " ");
  check(/You have no documents to send\./.test(empty) && !/Kept for/.test(empty), "no documents: the empty state, and no retention line about nothing");
  window.frappe.call = realCall;

  /* 11. the team card footer (AC-66, W11) */
  const withPriv = window.lvPersonal({ employee: { status: "Active" }, personal: { cell_number: "9", date_of_birth: "1996-03-14" } });
  const noPriv = window.lvPersonal({ employee: { status: "Active" }, personal: { cell_number: "9" } });
  check(/Opening private details is recorded\./.test(withPriv) && /Need something not shown here\? Ask HR\./.test(withPriv), "a team card with a private detail says opening it is recorded, and where to ask");
  check(!/Opening private details is recorded/.test(noPriv) && /Need something not shown here\? Ask HR\./.test(noPriv), "a card without one carries only the ask-HR line");

  /* 12. D25: an HR Manager who is not a System Manager gets the two cards and nothing else */
  const hrOnly = settings({ visibility_only: 1, manager_sees_fields: ["cell_number"] });
  paint(hrOnly);
  const posTxt = $("ocs-body").textContent, mgrTxt = $("lv-admin-body").textContent;
  check(/Details a Positions reader may see/.test(posTxt) && !/Document types shown|Leaver|joiner|See who/i.test(posTxt), "HR Manager: the Positions card only, no document, joiner or See-who parts");
  check(/Managers can see/.test(mgrTxt) && !/Leaver notices are confirmed by/.test(mgrTxt) && !$("lv-role"), "HR Manager: the managers card, without the leaver-role setting");
  paint(settings());
  check(/Leaver notices are confirmed by/.test($("lv-admin-body").textContent) && /See who/.test($("ocs-body").textContent), "System Manager still gets everything");

  /* 13. D26: the Private documents group in the Positions dialog, and the picker as the second door */
  const PD = { private_document_types: ["Aadhaar card", "PAN card"],
               document_types: [{ name: "Passport", category: "Identity", known: true }] };
  posts.length = 0; paint(settings(PD));
  doc.querySelector('[data-ocs="pick-profile"]').click(); await settle(30);
  let gd = doc.querySelector(".ocs-dlg"), gt = gd.textContent.replace(/\s+/g, " ");
  check(/Private documents/.test(gt) && gd.querySelectorAll(".vis-tag").length === 5, "the dialog has a Private documents group; its two images carry the word Private");
  check(/Nothing is masked\. A reader given one of these opens the whole document image, not a masked number\./.test(gt), "the Nothing is masked paragraph is in the group and says whole image");
  check(!!gd.querySelector('[data-ocs-v="doc:Aadhaar card"]') && !gd.querySelector('[data-ocs-v="doc:Passport"]'), "only the Aadhaar and PAN types are offered there");
  tick(gd.querySelector('[data-ocs-v="doc:Aadhaar card"]'), true);
  check(/^Review and save — 1 new private detail$/.test($("ocs-ok").textContent), "ticking an image is a new private tick: the button says Review");
  $("ocs-ok").click(); await settle(80);
  const dp = $("vis-panel") && $("vis-panel").textContent.replace(/\s+/g, " ");
  check(!!dp && saves().length === 0 && /Aadhaar card\s*shows Positions readers the whole document image, not a masked number\./.test(dp), "the SAME panel opens, and nothing is saved yet");
  $("vis-save").click(); await settle(120);
  const sv = saves();
  check(sv.length === 2 && sv[0].body.key === KEY_P && sv[1].body.key === "alvoraa_positions_document_types", "Save writes the profile key, then the document-types key");
  check(sv[1].body.value === "Passport,Aadhaar card" && sv[1].body.warning_version === "100-1" && sv[1].body.audience_shown === 7, "the images go into the one stored list with the version and the recount");

  /* already ticked: the dialog shows it, and an un-tick needs no panel */
  posts.length = 0; paint(settings({ private_document_types: ["Aadhaar card"], document_types: [{ name: "Aadhaar card", category: "Identity", known: true }, { name: "Passport", category: "Identity", known: true }] }));
  doc.querySelector('[data-ocs="pick-profile"]').click(); await settle(30);
  check(doc.querySelector('[data-ocs-v="doc:Aadhaar card"]').checked, "an image ticked in the document picker shows as ticked in the Positions dialog");
  tick(doc.querySelector('[data-ocs-v="doc:Aadhaar card"]'), false);
  $("ocs-ok").click(); await settle(120);
  check(!$("vis-panel") && saves().length === 2 && saves()[1].body.value === "Passport", "un-ticking removes it from the same list, with no panel");

  /* the document picker is the second door, and gets the same panel */
  posts.length = 0; paint(settings(PD));
  doc.querySelector('[data-ocs="pick-docs"]').click(); await settle(80);
  const pk = doc.querySelector(".ocs-dlg");
  tick(pk.querySelector('[data-ocs-v="Aadhaar card"]'), true);
  $("ocs-ok").click(); await settle(80);
  check(!!$("vis-panel") && saves().length === 0, "ticking Aadhaar in the document picker opens the same warning panel");
  $("vis-save").click(); await settle(120);
  const sd = saves().pop();
  check(sd && sd.body.key === "alvoraa_positions_document_types" && sd.body.warning_version === "100-1" && sd.body.audience_shown === 7, "and saves with the version and the recount");

  /* D39/D40.2: ANY newly ticked type gets a warning: the named sentence first, then the generic one naming the rest */
  const GENERIC = /You have not told us what these hold, so check before you turn this on\./;
  const NONE_SAVED = { private_document_types: ["Aadhaar card", "PAN card"], document_types: [] };
  posts.length = 0; paint(settings(NONE_SAVED));
  doc.querySelector('[data-ocs="pick-docs"]').click(); await settle(80);
  tick(doc.querySelector(".ocs-dlg").querySelector('[data-ocs-v="Aadhaar card"]'), true);
  $("ocs-ok").click(); await settle(80);
  const np1 = $("vis-panel") && $("vis-panel").textContent.replace(/\s+/g, " ");
  check(!!np1 && !GENERIC.test(np1), "recognised types alone: the named panel, no generic sentence");
  window.visPanelClose(false); window.ocsClose();
  posts.length = 0; paint(settings(NONE_SAVED));
  doc.querySelector('[data-ocs="pick-docs"]').click(); await settle(80);
  tick(doc.querySelector(".ocs-dlg").querySelector('[data-ocs-v="Aadhaar card"]'), true);
  tick(doc.querySelector(".ocs-dlg").querySelector('[data-ocs-v="Passport"]'), true);
  $("ocs-ok").click(); await settle(80);
  const gp = $("vis-panel") && $("vis-panel").textContent.replace(/\s+/g, " ");
  check(!!gp && saves().length === 0 && GENERIC.test(gp), "a type we do not recognise also opens the panel, with the generic sentence");
  const iN = gp.indexOf("whole document image"), iG = gp.search(GENERIC), iC = gp.indexOf("This is not consent. It is a record of your choice.");
  check(iN > 0 && iN < iG && iG < iC && /Passport\s*You have not told us/.test(gp), "order: named sentence, then the generic sentence naming Passport, then the unchanged consent line last");
  $("vis-save").click(); await settle(120);
  const sg = saves().pop();
  check(sg && sg.body.key === "alvoraa_positions_document_types" && /Passport/.test(sg.body.value) && sg.body.warning_version === "100-1" && sg.body.audience_shown === 7, "Save posts both types with the card's version and the recount");
  window.visPanelClose(false); window.ocsClose();
  posts.length = 0; paint(settings({ private_document_types: ["Aadhaar card"], document_types: [] }));
  doc.querySelector('[data-ocs="pick-docs"]').click(); await settle(80);
  tick(doc.querySelector(".ocs-dlg").querySelector('[data-ocs-v="Passport"]'), true);
  $("ocs-ok").click(); await settle(80);
  const go = $("vis-panel") && $("vis-panel").textContent.replace(/\s+/g, " ");
  check(!!go && GENERIC.test(go) && !/whole document image/.test(go), "a type alone, with nothing recognised, gets only the generic sentence");
  window.visPanelClose(false); window.ocsClose();

  /* standing line names the image */
  paint(settings({ private_document_types: ["Aadhaar card"], visibility_standing: { [KEY_P]: { private: ["Aadhaar card"], by: "Neha Rao", on: "2027-01-12", then: { people: 7 }, now: { people: 7 } } } }));
  check(/Aadhaar card \(whole image\)/.test($("ocs-body").textContent), "the standing line names the image as a whole image");

  /* D26 + her later answer: an HR Manager who is not a System Manager gets the group too (the server limits her to the images) */
  posts.length = 0; paint(settings({ visibility_only: 1, private_document_types: ["Aadhaar card"], document_types: [{ name: "Passport", category: "Identity", known: true }] }));
  doc.querySelector('[data-ocs="pick-profile"]').click(); await settle(30);
  check(/Private documents/.test(doc.querySelector(".ocs-dlg").textContent) && !!doc.querySelector('[data-ocs-v="doc:Aadhaar card"]'), "HR Manager: the Private documents group is drawn");
  tick(doc.querySelector('[data-ocs-v="doc:Aadhaar card"]'), true);
  $("ocs-ok").click(); await settle(80);
  $("vis-save").click(); await settle(120);
  const hv = saves();
  check(hv.length === 2 && hv[1].body.key === "alvoraa_positions_document_types" && hv[1].body.value === "Passport,Aadhaar card" && hv[1].body.warning_version === "100-1",
        "HR Manager: the image goes through the same panel and the same version, and the other ticked types are kept");
  window.ocsClose();

  /* 14. D27, for HR: the settings card tells the same three facts, every number from settings */
  for (const [y, n, dd] of [[5, 180, 30], [7, 90, 20], [8, 60, 10]]) {
    paint(settings({ employee_document_years: y, not_hired_days: n, document_days: dd, joiner_not_ready_keys: [] }));
    const hr3 = $("ocs-body").textContent.replace(/\s+/g, " ");
    check(hr3.indexOf("until " + y + " years after they leave.") > 0 && hr3.indexOf("kept for " + n + " days and then deleted.") > 0 && hr3.indexOf("deleted after " + dd + " days.") > 0,
          "HR card: all three retention facts with " + y + " years, " + n + " days, " + dd + " days");
  }
  check(!/deleted sooner/.test($("ocs-body").textContent), "HR card: the old half-true sentence is gone");

  console.log("### 100 visibility cards DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
