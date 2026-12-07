/* Slice 098, wave B: the joiner's one-page form, driven in jsdom against the
   REAL www/joining.html (OPS-44). The server is a stub; the markup, the script
   and the rules are real. Made-up people only.

   Pin tests (a bad merge that drops the feature fails by name):
     - the built page is at most 48 KB and loads with no script error
     - the page's verdict equals the server's for every row of the shared fixture
     - one page: no Next, no Skip, no step list, no summary card, no "bring it"
     - muted Send makes no request; the bar counts what is outstanding
     - one save in flight; a 429 is never retried; a non-JSON 200 is not "Saved"
     - Send posts no `bringing`

   Run: NODE_PATH=<dir with jsdom> node alvoraa_portal/tests/joiner_page_098b_test.js */
const fs = require("fs");
const path = require("path");
const { JSDOM, VirtualConsole } = require("jsdom");

const APP = path.join(__dirname, "..", "alvoraa_portal");
const PAGE = path.join(APP, "www", "joining.html");
const FIXTURE = JSON.parse(fs.readFileSync(
  path.join(APP, "tests", "joiner_098b_format_fixture.json"), "utf8"));
const raw = fs.readFileSync(PAGE, "utf8");

let pass = 0, fail = 0;
const ok = m => { pass++; console.log("  PASS  " + m); };
const bad = m => { fail++; console.log("  FAIL  " + m); };
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want)
  ? ok(m) : bad(m + ": got <" + JSON.stringify(got) + "> want <" + JSON.stringify(want) + ">"));
const yes = (cond, m) => (cond ? ok(m) : bad(m));

/* Render the Jinja the way the server would, closely enough for the page. */
function render(src) {
  return src
    .replace(/\{%-?\s*if one_page\s*%\}[\s\S]*?\{%-?\s*endif\s*%\}/g, "")
    .replace(/\{\{\s*_\("((?:[^"\\]|\\.)*)"\)\s*\|\s*tojson\s*\}\}/g, (_m, t) => JSON.stringify(t))
    .replace(/\{\{\s*_\("((?:[^"\\]|\\.)*)"\)\s*\}\}/g, (_m, t) => t)
    .replace(/\{\{\s*tenant_name or "Alvora"\s*\}\}/g, "Alvora")
    .replace(/\{\{\s*brand_colour or "([^"]*)"\s*\}\}/g, "$1")
    .replace(/\{\{\s*lang or "en"\s*\}\}/g, "en");
}
const html = render(raw);

yes(Buffer.byteLength(raw) <= 48 * 1024, "the page is at most 48 KB raw (" + Buffer.byteLength(raw) + " bytes)");
yes(!/\{\{|\{%/.test(html), "the render left no template tag behind");

const OPEN = {
  fields: [
    { name: "full_name", value: "Asha Test", required: false },
    { name: "cell_number", value: "", required: true },
    { name: "personal_email", value: "", required: false },
    { name: "current_address", value: "", required: false },
  ],
  documents: [{ name: "PAN card", required: true, description: "" },
              { name: "Degree", required: false, description: "" }],
  promised: [], sent: [], submitted: false, expires_on: null,
  contact: { phone: "011 5550100" }, help_line: "Cannot find it, or cannot upload it? Ring 011 5550100.",
  brand: { name: "Test Co" }, notice: "A made-up notice.", not_hired_days: 180, document_days: 45,
  answers_done: 0, answers_total: 4, documents_done: 0, documents_total: 2,
};

async function boot(opts) {
  opts = opts || {};
  const errors = [], calls = [], timers = [], holds = [];
  const vc = new VirtualConsole();
  vc.on("jsdomError", e => errors.push(String(e.message || e)));
  const routes = Object.assign({
    open_invite: () => ({ ok: true, status: 200, body: { message: JSON.parse(JSON.stringify(opts.open || OPEN)) } }),
    save_draft: () => ({ ok: true, status: 200, body: { message: { saved: 1 } } }),
    submit_invite: () => ({ ok: true, status: 200, body: { message: { sent: true } } }),
    upload_invite_file: () => ({ ok: true, status: 200, body: { message: { stored: true } } }),
  }, opts.routes || {});
  const dom = new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true, url: "https://x.test/joining",
    virtualConsole: vc,
    beforeParse(w) {
      w.HTMLElement.prototype.scrollIntoView = function () {};
      w.setTimeout = (fn, ms) => { timers.push({ fn, ms }); return timers.length; };
      w.clearTimeout = () => {};
      w.fetch = (url, init) => {
        const m = String(url).split(".").pop();
        const body = init && init.body ? JSON.parse(init.body) : {};
        calls.push({ m, body });
        const r = routes[m](calls.filter(c => c.m === m).length);
        /* r.reject: the signal is gone (fetch itself fails). r.hold: the answer
           arrives only when the test calls t.release(), so a test can look at
           the page while a call is in flight. */
        if (r.reject) return Promise.reject(new TypeError("Failed to fetch"));
        const answer = x => ({
          ok: x.ok, status: x.status,
          json: () => (x.text ? Promise.reject(new Error("not json")) : Promise.resolve(x.body)),
        });
        if (r.hold) return new Promise(res => holds.push(() => res(answer(r.hold))));
        return Promise.resolve(answer(r));
      };
    },
  });
  const tick = async () => { for (let i = 0; i < 6; i++) await new Promise(r => setImmediate(r)); };
  await tick();
  return { w: dom.window, d: dom.window.document, errors, calls, timers, tick,
           release: async () => { holds.splice(0).forEach(f => f()); await tick(); },
           by: m => calls.filter(c => c.m === m) };
}
const $ = (t, id) => t.d.getElementById(id);
async function start(t) { $(t, "start").click(); await t.tick(); }
async function typeIn(t, id, value) {
  const el = $(t, id);
  el.value = value;
  el.dispatchEvent(new t.w.Event("input", { bubbles: true }));
  el.dispatchEvent(new t.w.Event("change", { bubbles: true }));
  await t.tick();
}

(async () => {
  /* The shared fixture: the page's verdict equals the server's (AC-73). */
  let t = await boot();
  eq(t.errors, [], "the page loads with no script error");
  const rules = t.w.JOINER_RULES;
  yes(rules && typeof rules.problem === "function", "the page exposes its rule function to the test");
  let rows = 0, wrong = [];
  for (const [tick, v] of Object.entries(FIXTURE)) {
    if (tick.startsWith("_")) continue;
    for (const s of v.accepted) { rows++; if (rules.problem(tick, s) !== "") wrong.push("accepted " + tick + " " + s); }
    for (const s of v.refused) { rows++; if (rules.problem(tick, s) === "") wrong.push("refused " + tick + " " + s); }
  }
  eq(wrong, [], "the page agrees with every row of the shared fixture (" + rows + " rows)");
  yes(rows > 50, "the fixture is not empty");

  /* One page. */
  eq(t.d.querySelectorAll("input[type=text],textarea").length, 0, "no input box exists before Start (AC-35)");
  await start(t);
  const text = t.d.body.textContent;
  yes(!/Skip this|Check and send|I will bring it/.test(text), "no Skip, no Check and send, no bring-it button");
  eq(t.d.querySelectorAll("[data-bring]").length, 0, "no data-bring in the DOM");
  yes(![...t.d.querySelectorAll("button")].some(b => /^Next$/.test(b.textContent.trim())), "no Next button");
  yes($(t, "form") && !$(t, "form").classList.contains("hide"), "the one page is showing");
  eq($(t, "f-cell_number").getAttribute("aria-required"), "true", "a Needed field has aria-required");
  eq($(t, "f-cell_number").getAttribute("type"), "text", "fields are type=text (AC-78)");
  eq($(t, "f-cell_number").getAttribute("inputmode"), "tel", "mobile has inputmode tel");
  eq($(t, "f-personal_email").getAttribute("autocapitalize"), "none", "email is not capitalised");

  /* The bar and the muted Send (AC-42, 43, 46). */
  eq($(t, "bar-h").textContent, "Still needed (2)", "the bar counts the Needed field and the Needed document");
  const send = $(t, "send");
  eq(send.getAttribute("aria-disabled"), "true", "Send is aria-disabled while anything is outstanding");
  yes(!send.disabled, "Send is not the disabled attribute, so it can explain itself");
  yes([...t.d.querySelectorAll("#bar-first button, #bar-list button")].length >= 1, "outstanding items are buttons");
  eq(t.d.getElementById("bar-help").classList.contains("hide"), false, "a Needed document outstanding shows the contact line once");
  eq($(t, "bar-help").textContent, OPEN.help_line, "the contact line is the server's own sentence");
  send.click(); await t.tick();
  eq(t.by("submit_invite").length, 0, "muted Send makes no submit_invite call");
  eq($(t, "bar-alert").textContent, "Not sent yet. 2 still need an answer. Nothing has been sent and you are still signed in.",
     "muted Send says what is wrong in the server's words");

  /* Wrong value: line shows on blur, the draft still saves (AC-74, 76). */
  await typeIn(t, "f-cell_number", "98100");
  yes(/Does not look right\./.test($(t, "l-cell_number").textContent), "a wrong mobile gets its line");
  eq($(t, "f-cell_number").getAttribute("aria-invalid"), "true", "the box is aria-invalid");
  eq($(t, "bar-h").textContent, "Still needed (1), to check (1)", "the bar now lists one wrong and one missing");
  eq($(t, "bar-save").textContent, "✓ Saved", "the draft saved even though the value is wrong");
  eq(t.by("save_draft").length, 1, "one change sends one save");
  eq(JSON.parse(t.by("save_draft")[0].body.values).cell_number, "98100", "the save carries the typed value");
  await typeIn(t, "f-cell_number", "98100 00000");
  eq($(t, "l-cell_number").textContent, "", "the line clears when the value is fixed");

  /* Send posts no `bringing` (AC-84/86), and the thank-you has no promise sentence. */
  const t2 = await boot();
  await start(t2);
  await typeIn(t2, "f-cell_number", "98100 00000");
  const pdf = new t2.w.File(["%PDF-1.4 x"], "pan.pdf", { type: "application/pdf" });
  const inp = $(t2, "d-f-0");
  Object.defineProperty(inp, "files", { value: [pdf], configurable: true });
  inp.dispatchEvent(new t2.w.Event("change", { bubbles: true }));
  await t2.tick(); await t2.tick();
  eq(t2.by("upload_invite_file").length, 1, "choosing a file sends it once");
  eq(t2.by("upload_invite_file")[0].body.document_type, "PAN card", "it names the document type");
  eq($(t2, "bar-h").textContent, "✓ Everything needed is in", "nothing outstanding once the Needed field and document are in");
  eq($(t2, "send").getAttribute("aria-disabled"), "false", "Send is live");
  $(t2, "send").click(); await t2.tick();
  eq(t2.by("submit_invite").length, 1, "exactly one submit_invite call");
  yes(!("bringing" in t2.by("submit_invite")[0].body), "the call carries no `bringing`");
  yes(/Thank you\. There is nothing else to do\./.test($(t2, "j5").textContent) && !$(t2, "j5").classList.contains("hide"), "the thank-you shows");
  yes(!/promised|come back and send/.test($(t2, "j5").textContent), "no 'document you promised' sentence");

  /* Autosave: one in flight, all values, at most two calls for ten changes (AC-54). */
  const t3 = await boot({ routes: { save_draft: () => ({ ok: true, status: 200, body: { message: {} } }) } });
  await start(t3);
  for (const id of ["f-full_name", "f-cell_number", "f-personal_email", "f-current_address"]) {
    const el = $(t3, id); el.value = "Value for " + id;
    el.dispatchEvent(new t3.w.Event("change", { bubbles: true }));
  }
  await t3.tick();
  yes(t3.by("save_draft").length <= 2, "four quick changes make at most two saves (" + t3.by("save_draft").length + ")");
  const last = JSON.parse(t3.by("save_draft").pop().body.values);
  eq(Object.keys(last).sort(), ["cell_number", "current_address", "full_name", "personal_email"], "each save carries all the values");

  /* 429 is never retried (AC-57); a lost signal retries 5, 15, 30 then stops (AC-56). */
  const t4 = await boot({ routes: { save_draft: () => ({ ok: false, status: 429, body: { exc_type: "TooManyRequestsError", code: "TOO_MANY_TRIES", values: { retry_after_s: 1800 } } }) } });
  await start(t4);
  await typeIn(t4, "f-personal_email", "asha@example.com");
  eq(t4.by("save_draft").length, 1, "a 429 makes exactly one call");
  yes(!t4.timers.some(x => [5000, 15000, 30000].includes(x.ms)), "no retry timer exists after a 429");
  yes(/Wait 30 minutes/.test($(t4, "bar-save").textContent), "the wait is said in minutes");
  eq($(t4, "try-again").getAttribute("aria-disabled"), "true", "Try again is disabled until the wait passes");

  const t5 = await boot({ routes: { save_draft: () => ({ ok: false, status: 503, body: { exc_type: "x" } }) } });
  await start(t5);
  await typeIn(t5, "f-personal_email", "asha@example.com");
  const gaps = [];
  for (let i = 0; i < 5; i++) {
    const r = t5.timers.filter(x => [5000, 15000, 30000].includes(x.ms) && !x.ran)[0];
    if (!r) break;
    r.ran = true; gaps.push(r.ms); r.fn(); await t5.tick();
  }
  eq(gaps, [5000, 15000, 30000], "retries wait 5, 15 and 30 seconds, and then stop");
  yes(/Not saved\./.test($(t5, "bar-save").textContent), "after three failures the bar says Not saved, with Try again");
  yes(!!$(t5, "try-again"), "and offers Try again");

  /* A lapsed session answers 200 with a login page: never "Saved" (AC-58). */
  const t6 = await boot({ routes: { save_draft: () => ({ ok: true, status: 200, text: true }) } });
  await start(t6);
  await typeIn(t6, "f-personal_email", "asha@example.com");
  yes(!/Saved/.test($(t6, "bar-save").textContent), "a non-JSON 200 is not shown as Saved");

  /* The leave prompt fires only when something is unsaved (AC-59). */
  const t7 = await boot({ routes: { save_draft: () => ({ ok: false, status: 503, body: { exc_type: "x" } }) } });
  await start(t7);
  await typeIn(t7, "f-personal_email", "asha@example.com");
  let ev = new t7.w.Event("beforeunload", { cancelable: true }); t7.w.dispatchEvent(ev);
  yes(ev.defaultPrevented, "leaving with a failed save asks first");
  const t8 = await boot();
  await start(t8);
  await typeIn(t8, "f-personal_email", "asha@example.com");
  ev = new t8.w.Event("beforeunload", { cancelable: true }); t8.w.dispatchEvent(ev);
  yes(!ev.defaultPrevented, "leaving with everything saved does not ask");

  /* Three or more outstanding: first item and a count, with aria-expanded (AC-44). */
  const many = JSON.parse(JSON.stringify(OPEN));
  many.fields.forEach(f => { f.required = true; });
  const t9 = await boot({ open: many });
  await start(t9);
  eq($(t9, "bar-more").getAttribute("aria-expanded"), "false", "the list is closed at first");
  $(t9, "bar-more").click();
  eq($(t9, "bar-more").getAttribute("aria-expanded"), "true", "the count button opens the list");
  yes($(t9, "bar-list").querySelectorAll("button").length >= 3, "every outstanding item is a button in the list");

  /* 01b 5.1: the open list has a Hide button, and tapping a name closes it and jumps. */
  eq($(t9, "bar-more").textContent, "Hide", "01b 5.1 the open list's button reads Hide");
  $(t9, "bar-list").querySelector("button").click(); await t9.tick();
  eq($(t9, "bar-more").getAttribute("aria-expanded"), "false", "01b 5.1 tapping a name closes the list");
  yes($(t9, "bar-list").classList.contains("hide"), "01b 5.1 and hides it");
  yes(/^\+ \d+ more$/.test($(t9, "bar-more").textContent), "01b 5.1 and the button reads + N more again");
  $(t9, "bar-more").click(); $(t9, "bar-more").click();
  eq($(t9, "bar-more").getAttribute("aria-expanded"), "false", "01b 5.1 Hide closes it");

  /* A Needed document gets its Needed line when jumped to or after a muted Send (prototype v2). */
  eq($(t9, "d-need-0").textContent, "", "a fresh page shows no Needed line under a document");
  $(t9, "send").click(); await t9.tick();
  eq($(t9, "d-need-0").textContent, "! Needed - add this to send", "after a muted Send the Needed document says so");
  eq($(t9, "d-need-1").textContent, "", "an Optional document never says it");

  /* Optional only: the bar asks for one answer (AC-40). */
  const none = JSON.parse(JSON.stringify(OPEN));
  none.fields.forEach(f => { f.required = false; });
  none.documents = [{ name: "Degree", required: false, description: "" }];
  const t10 = await boot({ open: none });
  await start(t10);
  eq($(t10, "bar-h").textContent, "Still needed (1)", "nothing Needed still wants one answer or one document");
  yes(/At least one answer, or one document/.test($(t10, "bar-first").textContent), "and names it");
  yes($(t10, "bar-help").classList.contains("hide"), "no Needed document means no contact line");

  /* ───────────────── Test engineer's additions (QA round, 7 Dec 2026) ─────────────────
     What the page SENDS and what a person SEES on the journeys at 360 px width
     (jsdom has no layout, so pixel heights are measured separately and said so). */
  const TEN = ["full_name", "cell_number", "personal_email", "current_address",
    "person_to_be_contacted", "relation", "emergency_phone_number",
    "alvoraa_second_person_to_be_contacted", "alvoraa_second_relation",
    "alvoraa_second_emergency_phone_number"];
  const tenOpen = (required) => {
    const o = JSON.parse(JSON.stringify(OPEN));
    o.documents = [];
    o.fields = TEN.map(n => ({ name: n, value: "", required: !!(required && required.includes(n)) }));
    return o;
  };
  const refusal = msg => ({ ok: false, status: 417, body: { exc_type: "ValidationError",
    _server_messages: JSON.stringify([JSON.stringify({ message: msg })]) } });

  /* AC-78: the browser attributes of all ten boxes, one table. */
  const tt = await boot({ open: tenOpen() });
  await start(tt);
  const attrs = id => { const e = $(tt, "f-" + id); return [e.tagName === "TEXTAREA" ? "textarea" : e.getAttribute("type"),
    e.getAttribute("inputmode"), e.getAttribute("autocomplete"), e.getAttribute("enterkeyhint")]; };
  eq(attrs("full_name"), ["text", "text", "name", "next"], "AC-78 full name: text / name");
  eq(attrs("cell_number"), ["text", "tel", "tel", "next"], "AC-78 mobile: tel / tel");
  eq(attrs("personal_email"), ["text", "email", "email", "next"], "AC-78 email: email / email");
  eq($(tt, "f-personal_email").getAttribute("spellcheck"), "false", "AC-78 email has spellcheck off");
  const addr = attrs("current_address");
  eq([addr[0], addr[1], addr[2], addr[3]], ["textarea", null, "street-address", "next"],
     "AC-78 address: a <textarea> (no type, no inputmode attribute; a textarea defaults to text input) with street-address and enterkeyhint next. AC-78 says type=text: P4 deviation");
  for (const n of ["person_to_be_contacted", "relation", "alvoraa_second_person_to_be_contacted", "alvoraa_second_relation"])
    eq(attrs(n), ["text", "text", "off", "next"], "AC-78 " + n + ": text / off");
  for (const n of ["emergency_phone_number", "alvoraa_second_emergency_phone_number"])
    eq(attrs(n), ["text", "tel", "off", "next"], "AC-78 " + n + ": tel / off");

  /* AC-39 and AC-70: the second-contact labels are the approved words. */
  const lab = id => tt.d.querySelector("label[for=f-" + id + "]").textContent;
  yes(lab("alvoraa_second_person_to_be_contacted").startsWith("Second emergency contact"), "AC-39 label: Second emergency contact");
  yes(lab("alvoraa_second_relation").startsWith("Second contact: how they are related to you"), "AC-39 label: second relation");
  yes(lab("alvoraa_second_emergency_phone_number").startsWith("Second contact: their phone number"), "AC-39 label: second phone");

  /* AC-37, 38: legend only when something is Needed; photo card is Optional with no Skip. */
  yes($(tt, "j1-needed").textContent === "", "AC-37 no legend when nothing is Needed");
  yes(!tt.d.querySelector("#j1-fields .chip"), "AC-37 no Needed chip when nothing is Needed");
  yes(/Optional/.test($(tt, "j3").querySelector(".chip").textContent), "AC-38 the photo card carries Optional");
  yes([...$(tt, "j3").querySelectorAll("button")].map(b => b.textContent).join("|") === "Take a photo|Choose a file",
      "AC-38 photo card has exactly Take a photo and Choose a file, no Skip");
  const tn = await boot({ open: tenOpen(["cell_number"]) });
  await start(tn);
  yes(/Anything marked Needed/.test($(tn, "j1-needed").textContent), "AC-37 the legend shows when something is Needed");
  yes(!!tn.d.querySelector("label[for=f-cell_number] .chip"), "AC-37 and the Needed chip is on the box");

  /* AC-47: a fresh form shows no "Needed - add this to send" line. */
  yes(![...tn.d.querySelectorAll(".line")].some(l => l.textContent.trim()), "AC-47 no per-field line on a fresh form");
  /* AC-45: a bar item is a button; tapping it focuses the field, shows its line, adds no history. */
  const hist = tn.w.history.length;
  const item = $(tn, "bar-first").querySelector("button");
  eq(item.tagName, "BUTTON", "AC-45 the bar item is a <button>");
  item.click(); await tn.tick();
  eq(tn.d.activeElement && tn.d.activeElement.id, "f-cell_number", "AC-45 tapping it focuses the field");
  yes(/Needed - add this to send/.test($(tn, "l-cell_number").textContent), "AC-47 the line appears once the person has jumped to it");
  eq(tn.w.history.length, hist, "AC-45 no history entry was added");

  /* AC-42: the four heading cases (the existing test saw three of them). */
  const hOnly = await boot({ open: tenOpen() });
  await start(hOnly);
  await typeIn(hOnly, "f-cell_number", "98100");
  eq($(hOnly, "bar-h").textContent, "To check (1)", "AC-42 only wrong: 'To check (1)'");
  eq($(hOnly, "bar-help").classList.contains("hide"), true, "AC-48 no contact line when no Needed document is outstanding");
  /* AC-77: the wrong item's words and accessible name. */
  const wrongBtn = $(hOnly, "bar-first").querySelector("button");
  eq(wrongBtn.textContent, "Your mobile number (check it)", "AC-77 wrong item reads '(check it)'");
  eq(wrongBtn.getAttribute("aria-label"), "Your mobile number, does not look right, go to it", "AC-77 its accessible name");
  /* AC-79: muted Send with only wrong values says so, and calls nothing. */
  $(hOnly, "send").click(); await hOnly.tick();
  eq($(hOnly, "bar-alert").textContent, "Not sent yet. 1 do not look right. Nothing has been sent and you are still signed in.",
     "AC-79 the muted message names only what does not look right");
  eq(hOnly.by("submit_invite").length, 0, "AC-79 zero submit_invite calls");
  eq($(hOnly, "live").textContent, $(hOnly, "bar-alert").textContent, "AC-46 the same message is in the status region");

  /* AC-80: a marker typed in every box appears in no message the page shows. */
  const mk = await boot({ open: tenOpen(["cell_number"]) });
  await start(mk);
  for (const n of TEN) await typeIn(mk, "f-" + n, "ZQMARKER77");
  $(mk, "send").click(); await mk.tick();
  const shown = mk.d.body.textContent + [...mk.d.querySelectorAll("[aria-label]")].map(e => e.getAttribute("aria-label")).join(" ");
  yes(!/ZQMARKER77/.test(shown), "AC-80 a typed value is in no line, no bar word and no alert");

  /* AC-61: a returning joiner whose draft holds a wrong value. */
  const back = tenOpen();
  back.fields[1].value = "98100";
  const tr = await boot({ open: back });
  await start(tr);
  eq($(tr, "bar-h").textContent, "To check (1)", "AC-61 the wrong draft value counts in the bar at once");
  eq($(tr, "l-cell_number").textContent, "", "AC-61 and its line stays hidden until the person goes to it");
  eq(tr.by("save_draft").length, 0, "AC-61 opening a draft sends no save");

  /* AC-49, 50, 51: the three things Send can do. */
  const sendable = async (routes) => { const t = await boot({ open: tenOpen(), routes }); await start(t);
    await typeIn(t, "f-cell_number", "98100 00000"); return t; };
  const tw = await sendable({ submit_invite: () => ({ hold: { ok: true, status: 200, body: { message: { sent: true } } } }) });
  yes(!!(tw.by("save_draft").length), "setup: the draft saved before Send");
  $(tw, "send").click(); await tw.tick();
  eq($(tw, "send").textContent, "Sending…", "AC-49 the button says Sending… while the call is in flight");
  $(tw, "send").click(); await tw.tick();
  eq(tw.by("submit_invite").length, 1, "AC-49 a second press during the call makes no second call");
  await tw.release();
  yes(!$(tw, "j5").classList.contains("hide"), "AC-49 the thank-you shows after the answer");
  eq(tw.by("submit_invite").length, 1, "AC-49 exactly one submit_invite call in all");
  const SAID = "Not sent yet. These do not look right: Your mobile number. Nothing has been sent and you are still signed in - fix them and press Send again.";
  const tx = await sendable({ submit_invite: () => refusal(SAID) });
  $(tx, "send").click(); await tx.tick();
  eq($(tx, "bar-alert").textContent, SAID, "AC-50 the server's own sentence shows in the bar's alert");
  yes($(tx, "j5").classList.contains("hide") && !$(tx, "form").classList.contains("hide"), "AC-50 nothing is marked sent; the form is still there");
  yes($(tx, "send").getAttribute("aria-disabled") === "false", "AC-50 the person can press Send again");
  const ty = await sendable({ submit_invite: () => ({ reject: true }) });
  $(ty, "send").click(); await ty.tick();
  eq($(ty, "bar-alert").textContent, "That did not reach us. Nothing is lost - try again in a moment.", "AC-51 signal lost on Send");
  eq($(ty, "f-cell_number").value, "98100 00000", "AC-51 the typed value is still in the box");

  /* AC-55, 56: after three failed retries the words and the typed text. */
  const tf = await boot({ open: tenOpen(), routes: { save_draft: () => ({ reject: true }) } });
  await start(tf);
  await typeIn(tf, "f-personal_email", "asha@example.com");
  for (let i = 0; i < 4; i++) { const r = tf.timers.filter(x => [5000, 15000, 30000].includes(x.ms) && !x.ran)[0]; if (!r) break; r.ran = true; r.fn(); await tf.tick(); }
  eq($(tf, "bar-save").textContent, "Not saved. Your answers are still here - keep this page open.Try again", "AC-55 the failed-save words, and a Try again button");
  eq($(tf, "f-personal_email").value, "asha@example.com", "AC-56 typed text is never cleared");
  eq(tf.by("save_draft").length, 4, "AC-56 one try and exactly three retries");
  yes(tf.w.document.getElementById("live").textContent.startsWith("Not saved."), "AC-55 the failure is in the status region");
  eq($(tf, "try-again").getAttribute("aria-disabled"), null, "AC-55 Try again is live after a plain failure");
  $(tf, "try-again").click(); await tf.tick();
  eq(tf.by("save_draft").length, 5, "AC-55 Try again makes a fresh call");

  /* AC-57: the exact sentence, and Try again stays dead until the wait passes. */
  const t429 = await boot({ open: tenOpen(), routes: { save_draft: () => ({ ok: false, status: 429, body: { exc_type: "TooManyRequestsError", code: "TOO_MANY_TRIES", values: { retry_after_s: 1800 } } }) } });
  await start(t429);
  await typeIn(t429, "f-personal_email", "asha@example.com");
  eq($(t429, "bar-save").textContent, "Not saved yet. Too many saves in a short time. Wait 30 minutes, then press Try again. Your answers are still on this page, so keep it open.Try again",
     "AC-57 the exact 429 sentence");
  $(t429, "try-again").click(); await t429.tick();
  eq(t429.by("save_draft").length, 1, "AC-57 pressing the dead Try again makes no call");
  const release = t429.timers.filter(x => x.ms === 1800000)[0];
  yes(!!release, "AC-57 one timer exists, for the wait itself (1,800,000 ms), and none for a retry");
  release.fn(); await t429.tick();
  eq($(t429, "try-again").getAttribute("aria-disabled"), null, "AC-57 Try again is live once the wait has passed");
  eq($(t429, "f-personal_email").value, "asha@example.com", "AC-57 typed text unchanged");
  yes(t429.w.document.getElementById("live").textContent.startsWith("Not saved yet. Too many saves"), "AC-57 the wait is announced");

  /* AC-60: a ten-field run, each box changed once, is far under 120 saves. */
  const t60 = await boot({ open: tenOpen() });
  await start(t60);
  for (const n of TEN) await typeIn(t60, "f-" + n, n === "cell_number" ? "98100 00000" : "Some value");
  yes(t60.by("save_draft").length <= 20, "AC-60 ten fields changed once each make at most 20 saves (" + t60.by("save_draft").length + ")");
  yes(t60.by("save_draft").length >= 1, "AC-60 and at least one save was made");

  /* AC-53: typing sends nothing; only the change (the person leaving the box) does. */
  const tk = await boot({ open: tenOpen() });
  await start(tk);
  for (const v of ["9", "98", "981", "9810"]) {
    $(tk, "f-cell_number").value = v;
    $(tk, "f-cell_number").dispatchEvent(new tk.w.Event("input", { bubbles: true }));
  }
  await tk.tick();
  eq(tk.by("save_draft").length, 0, "AC-53 four keystrokes send no save");

  /* AC-52: on a phone with a box focused the bar collapses (class only; the pixel height is a manual check). */
  const tp = await boot({ open: tenOpen(["cell_number"]) });
  Object.defineProperty(tp.w, "innerWidth", { value: 360, configurable: true });
  await start(tp);
  $(tp, "f-cell_number").dispatchEvent(new tp.w.Event("focusin", { bubbles: true }));
  yes($(tp, "bar").classList.contains("typing"), "AC-52 on a 360 px phone a focused box collapses the bar");
  $(tp, "f-cell_number").dispatchEvent(new tp.w.Event("focusout", { bubbles: true }));
  yes(!$(tp, "bar").classList.contains("typing"), "AC-52 and it comes back when focus leaves");
  const tw2 = await boot({ open: tenOpen(["cell_number"]) });
  await start(tw2);
  $(tw2, "f-cell_number").dispatchEvent(new tw2.w.Event("focusin", { bubbles: true }));
  yes(!$(tw2, "bar").classList.contains("typing"), "AC-52 on a wide screen the bar does not collapse");
  eq($(tp, "send").getAttribute("aria-describedby"), "bar-h", "AC-52 Send is described by the bar's label");

  /* AC-89 and AC-88: the notice lists optional documents, and the legacy line shows only for an old row. */
  const tm = await boot({ open: OPEN });
  yes(/PAN card, Degree \(optional\)|PAN card and Degree \(optional\)/.test($(tm, "j0-asks").textContent), "AC-89 the notice marks only the optional document: " + $(tm, "j0-asks").textContent);
  const old = JSON.parse(JSON.stringify(OPEN)); old.submitted = true; old.promised = ["Degree"];
  const tl = await boot({ open: old });
  yes(/Bring on your first day: Degree\./.test($(tl, "j5-bring").textContent) && !$(tl, "j5-bring").classList.contains("hide"), "AC-88 a legacy row shows the old line");
  const clean = JSON.parse(JSON.stringify(OPEN)); clean.submitted = true;
  const tc = await boot({ open: clean });
  yes($(tc, "j5-bring").classList.contains("hide"), "AC-88 a clean row shows no bring-it line");

  /* Journey: the sign-in ended, at open or mid-form: the one finished-its-job panel. */
  const tg = await boot({ routes: { open_invite: () => ({ ok: false, status: 403, body: { exc_type: "PermissionError" } }) } });
  yes(!$(tg, "gone").classList.contains("hide") && $(tg, "form").classList.contains("hide"), "sign-in ended at open: the 'gone' panel shows, not the form");
  const t403 = await boot({ open: tenOpen(), routes: { save_draft: () => ({ ok: false, status: 403, body: { exc_type: "PermissionError" } }) } });
  await start(t403);
  await typeIn(t403, "f-personal_email", "asha@example.com");
  eq(t403.timers.filter(x => [5000, 15000, 30000].includes(x.ms)).length, 0,
     "sign-in ended mid-form: a 403 on save is not retried on the 5-15-30 timers (no retry can work)");
  yes(!$(t403, "gone").classList.contains("hide"), "sign-in ended mid-form: the same 'finished its job' panel as at open, not 'try again'");
  const tlapse = await boot({ open: tenOpen(), routes: { save_draft: () => ({ ok: false, status: 403, body: { exc_type: "PermissionError", _server_messages: JSON.stringify([JSON.stringify({ message: "Please sign in." })]) } }) } });
  await start(tlapse);
  await typeIn(tlapse, "f-personal_email", "asha@example.com");
  eq($(tlapse, "gone-why").textContent, "Please sign in.", "a lapsed session shows the server's sentence, not 'your employer has closed it'");

  const tsend = await boot({ open: tenOpen(["cell_number"]), routes: { submit_invite: () => ({ ok: false, status: 403, body: { exc_type: "PermissionError" } }) } });
  await start(tsend);
  await typeIn(tsend, "f-cell_number", "98100 00000");
  $(tsend, "send").click(); await tsend.tick(); await tsend.tick();
  yes(tsend.by("submit_invite").length === 1 && !$(tsend, "gone").classList.contains("hide"), "sign-in ended at Send: the 'finished its job' panel, not 'try again in a moment'");

  /* ── US-15, AC-106 to AC-111: a held file, the swap, and an honest failure.
     THESE FAIL TODAY: none of the page's words exist (the engineer's wave B notes
     do not mention US-15). They are the contract; the build makes them pass. ── */
  const chooseFile = async (t, id, name) => {
    const f = new t.w.File(["%PDF-1.4 x"], name, { type: "application/pdf" });
    const inp = $(t, id);
    Object.defineProperty(inp, "files", { value: [f], configurable: true });
    inp.dispatchEvent(new t.w.Event("change", { bubbles: true }));
    await t.tick(); await t.tick();
  };
  const heldOpen = JSON.parse(JSON.stringify(OPEN)); heldOpen.sent = ["PAN card", "__photo__"];
  const th = await boot({ open: heldOpen });
  await start(th);
  eq($(th, "d-say-0").textContent, "Sent: PAN card. Sending another one replaces it.", "AC-106/107 a held document says what is held, by the document's name");
  yes([...$(th, "doc-0").querySelectorAll("button")].map(b => b.textContent).includes("Choose another file"), "AC-106 the held document's buttons read 'Choose another file'");
  yes([...$(th, "j3").querySelectorAll("button")].map(b => b.textContent).includes("Take a new photo"), "AC-106 the held photo's buttons read 'Take a new photo'");
  yes(![...$(th, "j3").querySelectorAll("button")].map(b => b.textContent).includes("Take a photo"), "AC-106 and no longer 'Take a photo'");
  const REFUSED = { ok: false, status: 417, body: { exc_type: "ValidationError" } };
  const tu = await boot({ open: heldOpen, routes: { upload_invite_file: () => REFUSED } });
  await start(tu); await chooseFile(tu, "d-f-0", "new-pan.pdf");
  eq($(tu, "d-say-0").textContent, "That did not reach us. Your earlier file is still held. Try again in a moment.", "AC-108 a refusal with an earlier file says the earlier file is held");
  const fresh = JSON.parse(JSON.stringify(OPEN));
  const tv = await boot({ open: fresh, routes: { upload_invite_file: () => REFUSED } });
  await start(tv); await chooseFile(tv, "d-f-0", "pan.pdf");
  eq($(tv, "d-say-0").textContent.replace(/—/g, "-"), "That did not reach us. Nothing is lost - try again in a moment.", "AC-108 a refusal with no earlier file says nothing is lost (the page's long dash read as a hyphen, as the spec's 13 note allows)");
  yes(/Ring 011 5550100/.test($(tv, "doc-0").textContent), "AC-111 a failed upload for a Needed document shows the contact line under it");
  const tup = await boot({ open: fresh, routes: { upload_invite_file: () => ({ ok: false, status: 403, body: { exc_type: "PermissionError" } }) } });
  await start(tup); await chooseFile(tup, "d-f-0", "pan.pdf");
  yes(!$(tup, "gone").classList.contains("hide"), "sign-in ended at a file upload: the 'finished its job' panel, not 'try again'");

  /* AC-106/107 in the same visit: the joiner's own file name, never the stored one; the buttons swap. */
  const ts = await boot({ open: fresh, routes: { upload_invite_file: () => ({ ok: true, status: 200, body: { message: { stored: true, file: "joiner-a1b2c3.pdf" } } }) } });
  await start(ts); await chooseFile(ts, "d-f-0", "my-pan.pdf");
  eq($(ts, "d-say-0").textContent, "Sent: my-pan.pdf. Sending another one replaces it.", "AC-106/107 after a send in this visit the line carries the joiner's own file name");
  yes(![...$(ts, "doc-0").querySelectorAll("button")].map(b => b.textContent).includes("Choose a file") && [...$(ts, "doc-0").querySelectorAll("button")].map(b => b.textContent).includes("Choose another file"), "AC-106 after a send the buttons swap at once");
  yes(!/joiner-a1b2c3/.test(ts.w.document.body.innerHTML), "AC-107 the server's stored file name is nowhere in the page");
  /* AC-113 to 115, OPS-25: the browser shrink. jsdom has no canvas, so the canvas is
     a stand-in that records what the page asked of it; the page's own decisions
     (which files, what size, what quality, what if the browser cannot) are real. */
  const shrunk = async (file, bitmap) => {
    const tk = await boot({ open: fresh });
    const asked = [];
    tk.w.HTMLCanvasElement.prototype.getContext = () => ({ drawImage() {} });
    tk.w.HTMLCanvasElement.prototype.toBlob = function (cb, type, q) { asked.push({ w: this.width, h: this.height, type, q }); cb(new tk.w.Blob(["s"], { type })); };
    tk.w.createImageBitmap = bitmap;
    await start(tk);
    const inp = $(tk, "d-f-0");
    Object.defineProperty(inp, "files", { value: [file], configurable: true });
    inp.dispatchEvent(new tk.w.Event("change", { bubbles: true }));
    for (let i = 0; i < 8; i++) await tk.tick();
    return { sent: tk.by("upload_invite_file"), asked };
  };
  const dataOf = c => Buffer.from(String(c.body.data).split(",")[1] || "", "base64").length;
  const bigPhoto = new (new JSDOM("").window.File)([new Uint8Array(200000)], "big.png", { type: "image/png" });
  const r1 = await shrunk(bigPhoto, () => Promise.resolve({ width: 4000, height: 3000 }));
  eq(r1.asked.map(a => [a.w, a.h, a.type, a.q]), [[1600, 1200, "image/jpeg", 0.82]], "AC-113 a big photograph is drawn at 1600 px on its long side and saved as JPEG at 0.82");
  yes(r1.sent.length === 1 && dataOf(r1.sent[0]) < 200000, "AC-113 and the smaller copy is what is sent");
  const r2 = await shrunk(new (new JSDOM("").window.File)([new Uint8Array(5000)], "a.pdf", { type: "application/pdf" }), () => Promise.resolve({ width: 4000, height: 3000 }));
  yes(r2.asked.length === 0 && r2.sent.length === 1 && dataOf(r2.sent[0]) === 5000, "AC-114 a PDF goes as it is, never drawn");
  const r3 = await shrunk(bigPhoto, () => Promise.reject(new Error("cannot decode")));
  yes(r3.asked.length === 0 && r3.sent.length === 1 && dataOf(r3.sent[0]) === 200000, "AC-115 a photograph the browser cannot read goes as it is, with no error");
  const tz = await boot({ open: fresh, routes: { upload_invite_file: () => ({ reject: true }) } });
  await start(tz); await chooseFile(tz, "d-f-0", "pan.pdf");
  eq($(tz, "d-say-0").textContent, "We could not tell whether this arrived. Press the button again. It will replace the file, not add another.", "AC-109 no answer at all");
  eq(tz.by("upload_invite_file").length, 1, "AC-110 and no automatic retry: exactly one call");

  /* Journey "wrong values at Send" on a 360 px phone. Pressing muted Send jumps to
     the first outstanding box and focuses it; on a phone, focus in a box collapses
     the bar and the CSS hides `.alert`, so the person never SEES "Not sent yet..."
     (AC-46 asks for the message; AC-52 asks for the collapse; together they
     contradict). THIS FAILS TODAY. */
  const tj = await boot({ open: tenOpen(["cell_number"]) });
  Object.defineProperty(tj.w, "innerWidth", { value: 360, configurable: true });
  await start(tj);
  await typeIn(tj, "f-cell_number", "98100");
  $(tj, "send").click(); await tj.tick();
  const hidden = tj.w.getComputedStyle($(tj, "bar-alert")).display === "none" || $(tj, "bar-alert").classList.contains("hide");
  yes(!hidden, "AC-46 on a 360 px phone the 'Not sent yet' message is visible after muted Send, not hidden by the collapsed bar");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.log("CRASH " + (e && e.stack || e)); process.exit(1); });
