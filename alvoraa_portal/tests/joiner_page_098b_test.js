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
  const errors = [], calls = [], timers = [];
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
        return Promise.resolve({
          ok: r.ok, status: r.status,
          json: () => (r.text ? Promise.reject(new Error("not json")) : Promise.resolve(r.body)),
        });
      };
    },
  });
  const tick = async () => { for (let i = 0; i < 6; i++) await new Promise(r => setImmediate(r)); };
  await tick();
  return { w: dom.window, d: dom.window.document, errors, calls, timers, tick,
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
  const t4 = await boot({ routes: { save_draft: () => ({ ok: false, status: 429, body: { exc_type: "x", retry_after_s: 1800 } }) } });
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

  /* Optional only: the bar asks for one answer (AC-40). */
  const none = JSON.parse(JSON.stringify(OPEN));
  none.fields.forEach(f => { f.required = false; });
  none.documents = [{ name: "Degree", required: false, description: "" }];
  const t10 = await boot({ open: none });
  await start(t10);
  eq($(t10, "bar-h").textContent, "Still needed (1)", "nothing Needed still wants one answer or one document");
  yes(/At least one answer, or one document/.test($(t10, "bar-first").textContent), "and names it");
  yes($(t10, "bar-help").classList.contains("hide"), "no Needed document means no contact line");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})().catch(e => { console.log("CRASH " + (e && e.stack || e)); process.exit(1); });
