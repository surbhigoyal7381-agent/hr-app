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
let SAVE_REPLY = "ok", REFUSAL = "";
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
          audience: m ? { managers: 41, reports: 312 } : { people: 7, roles: ["HR Manager", "System Manager"] } } }) });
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
  check(/This shows it for every person in the branch, not only for people on one team\./.test(pt), "the every-person-in-the-branch line is there for Positions");
  check(/This is not a lock\./.test(pt) && /We also keep a record of this choice/.test(pt), "it says it is not a lock, and that the choice is recorded");
  check(!/consent|informed|your responsibility|answer for|hidden|protected|secure/i.test(pt), "no consent, hidden, protected or secure wording");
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

  /* 7. a refusal is shown with its reason and nothing closes */
  posts.length = 0; paint(settings());
  doc.querySelector('[data-ocs="pick-profile"]').click(); await settle(30);
  tick(doc.querySelector('[data-ocs-v="personal_email"]'), true);
  $("ocs-ok").click(); await settle(80);
  SAVE_REPLY = "refuse"; REFUSAL = "This cannot be shown yet. The page that would show it does not yet respect your own pay locks. Nothing was saved.";
  $("vis-save").click(); await settle(100);
  check(/does not yet respect your own pay locks\. Nothing was saved\./.test($("vis-err").textContent), "the server's refusal is shown, with its reason");
  check(!$("vis-save").disabled, "Save can be pressed again after a refusal");
  SAVE_REPLY = "ok"; window.visPanelClose(false); window.ocsClose();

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

  console.log("### 100 visibility cards DOM test: " + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
