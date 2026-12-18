/* ALV-727: sending one of my documents from a phone.

   Reported from Android: she chooses a file, the page restarts, she is on Home and
   nothing was sent. What is pinned here is what the page SENDS and what it does when
   it is refused - not what it draws:

     * a photograph is made small first, and the small one is what is sent;
     * a PDF is sent as it is;
     * it goes to send_my_document as JSON, with the row and the file, in the background;
     * a bar under that row moves, and no pop-up box is ever opened;
     * a refusal is said under the row and the button comes back;
     * no answer is "it may have gone through", and the button stays off;
     * a page that starts after its chooser killed it opens My profile and says so.

   Run: node alvoraa_portal/tests/portal_my_documents_upload_alv727_test.js \
          alvoraa_portal/alvoraa_portal/www/hrms-employee.html */
const { JSDOM } = require("jsdom");
const { readPortalSource } = require("../../scripts/lib/portal_source");

const html = readPortalSource(process.argv[2]);
let pass = 0, fail = 0;
const yes = (c, m) => { if (c) { pass++; console.log("  PASS  " + m); } else { fail++; console.log("  FAIL  " + m); } };
const method = s => String(s).split(".").pop().split("?")[0];
const settle = ms => new Promise(r => setTimeout(r, ms));
const MARK = "alv-mydoc-picking";
const ROWS = { rows: [
  { name: "R1", document_type: "Aadhaar Card", status: "Pending", can_upload: 1, has_file: 0, mandatory: 1 },
  { name: "R2", document_type: "PAN Card", status: "Received", can_upload: 1, has_file: 1 },
], summary: "0 of 2" };

function page(before) {
  const seen = { lists: 0, alerts: 0, xhr: [] };
  const done = v => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ message: v }), text: () => Promise.resolve("") });
  const route = name => {
    if (name === "get_my_documents") { seen.lists++; return done(ROWS); }
    if (name === "get_checkin_status") return done({ no_employee: 1 });
    return done({});
  };
  const dom = new JSDOM(html, {
    runScripts: "dangerously", pretendToBeVisual: true, url: "http://grace.localhost/hrms-employee",
    beforeParse(w) {
      w.fetch = (url) => route(method(url));
      w.frappe = { call: (o) => route(method(o.method)).then(r => r.json()).then(j => { o.callback && o.callback(j); return j; }),
        csrf_token: "tok-1", boot: {}, ui: {}, _messages: {}, utils: { escape_html: s => s }, msgprint: () => {} };
      w.alert = () => { seen.alerts++; };
      w.XMLHttpRequest = function () {
        const x = this;
        x.headers = {}; x.upload = {};
        x.open = (m, u) => { x.method = m; x.url = u; };
        x.setRequestHeader = (k, v) => { x.headers[k] = v; };
        x.send = (b) => { x.body = b; seen.xhr.push(x); };
        x.answer = (status, obj) => { x.status = status; x.responseText = JSON.stringify(obj); x.onload(); };
      };
      if (before) before(w);
    },
  });
  return { dom, w: dom.window, doc: dom.window.document, seen };
}

function choose(p, rowName, file) {
  const input = Array.from(p.doc.querySelectorAll("#my-docs-list input[type=file]"))
    .find(i => (i.getAttribute("onchange") || "").indexOf("'" + rowName + "'") >= 0);
  Object.defineProperty(input, "files", { value: [file], configurable: true });
  input.dispatchEvent(new p.w.Event("change"));
  return input;
}

(async () => {
  /* ── a photograph ─────────────────────────────────────────────────────── */
  let p = page();
  await settle(400);
  p.w.loadMyDocuments();
  await settle(100);
  const list = p.doc.getElementById("my-docs-list");
  yes(list.querySelectorAll(".mydoc-row").length === 2, "both rows are drawn, each in its own row box");

  const label = list.querySelector(".mydoc-row label");
  label.dispatchEvent(new p.w.MouseEvent("click", { bubbles: true }));
  yes(!!p.w.sessionStorage.getItem(MARK), "tapping Upload leaves a mark for this tab");

  let shrunk = 0;
  p.w.evShrink = (f) => { shrunk++; return Promise.resolve({ b64: "U01BTEw=", url: "" }); };
  const big = new p.w.File([new Uint8Array(300000)], "IMG_0001.jpg", { type: "image/jpeg" });
  const before = p.seen.lists;
  let input = choose(p, "R1", big);
  await settle(100);
  yes(p.w.sessionStorage.getItem(MARK) === null, "the mark is gone once the page has the file");
  yes(shrunk === 1, "the photograph is made small before it is sent");
  yes(p.seen.xhr.length === 1, "one background request is sent");
  let x = p.seen.xhr[0];
  yes(x.method === "POST" && x.url === "/api/method/alvoraa_portal.hr_api.send_my_document", "it goes to send_my_document");
  yes(x.headers["Content-Type"] === "application/json" && x.headers["X-Frappe-CSRF-Token"] === "tok-1", "as JSON, with this session's token");
  let body = JSON.parse(x.body);
  yes(body.row === "R1" && body.file === "data:image/jpeg;base64,U01BTEw=" && Object.keys(body).sort().join() === "file,row",
    "the body is the row and the SMALL photograph, and nothing else");
  yes(x.body.length < 1000, "the 300 KB original is not what left the phone");
  yes(x.timeout === 120000, "it has two minutes, not fifteen seconds");
  const row1 = input.closest(".mydoc-row");
  yes(input.disabled && /Sending/.test(row1.querySelector(".mydoc-word").textContent), "the button is off and says Sending while it goes");
  x.upload.onprogress({ lengthComputable: true, loaded: 40, total: 100 });
  const bar = row1.querySelector("[role=progressbar]");
  yes(!!bar && bar.getAttribute("aria-valuenow") === "40" && bar.firstChild.style.width === "40%", "the bar under THAT row shows 40%");
  yes(!list.querySelectorAll(".mydoc-row")[1].querySelector("[role=progressbar]"), "the other row has no bar");
  x.answer(200, { message: { name: "R1", status: "Received", message: "Sent. HR will check it." } });
  await settle(100);
  yes(p.seen.lists === before + 1, "after the answer only the list is read again");
  yes(p.w.location.pathname === "/hrms-employee" && p.seen.alerts === 0, "the page is still the page, and no pop-up box was opened");

  /* ── a PDF goes as it is ──────────────────────────────────────────────── */
  shrunk = 0;
  const pdf = new p.w.File(["%PDF-1.4 hello"], "pan.pdf", { type: "application/pdf" });
  input = choose(p, "R2", pdf);
  await settle(150);
  x = p.seen.xhr[1];
  body = x ? JSON.parse(x.body) : {};
  yes(shrunk === 0 && body.row === "R2" && /^data:application\/pdf;base64,/.test(body.file || ""), "a PDF is not redrawn; it is sent as it is");

  /* ── a refusal is said under the row ──────────────────────────────────── */
  x.answer(417, { exc_type: "ValidationError",
    _server_messages: JSON.stringify([JSON.stringify({ message: "Send a photo (JPEG or PNG) or a PDF, <b>up to 5 MB</b>.<img src=x onerror=window.__q=1>" })]) });
  await settle(50);
  const row2 = input.closest(".mydoc-row");
  const said = row2.querySelector(".mydoc-state").textContent;
  yes(said === "Send a photo (JPEG or PNG) or a PDF, up to 5 MB.", "the server's own words are shown under the row, as text");
  yes(!row2.querySelector("img, b") && p.w.__q === undefined, "nothing in the refusal became an element or ran");
  yes(!input.disabled && row2.querySelector(".mydoc-word").textContent === "Replace", "the button comes back so she can choose again");
  yes(!row2.querySelector("[role=progressbar]") && p.seen.alerts === 0, "the bar is gone and there was still no pop-up box");

  /* ── no answer ────────────────────────────────────────────────────────── */
  input = choose(p, "R2", pdf);
  await settle(150);
  x = p.seen.xhr[2];
  x.onerror();
  await settle(50);
  yes(/may have gone through/.test(row2.querySelector(".mydoc-state").textContent), "no answer is said as 'it may have gone through'");
  yes(input.disabled, "and the button stays off, so it is not sent twice blind");

  /* ── a photograph the phone cannot redraw ─────────────────────────────── */
  p.w.evShrink = () => Promise.reject();
  input = choose(p, "R1", new p.w.File(["rawphoto"], "x.heic", { type: "image/heic" }));
  await settle(150);
  body = JSON.parse(p.seen.xhr[3].body);
  yes(/^data:image\/heic;base64,/.test(body.file), "a photograph that cannot be made small is sent as it is, for the server to judge");

  /* ── the phone restarted the page while the chooser was open ──────────── */
  p = page(w => w.sessionStorage.setItem(MARK, String(Date.now() - 20000)));
  await settle(400);
  yes(p.w.location.hash === "#my-profile", "a page that starts with the mark set opens My profile, not Home");
  yes(p.w.sessionStorage.getItem(MARK) === null, "and the mark is used once");
  p.w.loadMyDocuments();
  await settle(100);
  const note = p.doc.querySelector("#my-docs-list .lost-note");
  yes(!!note && /restarted this page/.test(note.textContent) && /choose it again/.test(note.textContent), "it says the file was not sent and to choose it again");
  p.w.loadMyDocuments();
  await settle(100);
  yes(!p.doc.querySelector("#my-docs-list .lost-note"), "the line is said once, not on every redraw");

  p = page(w => w.sessionStorage.setItem(MARK, String(Date.now() - 16 * 60 * 1000)));
  await settle(400);
  yes(p.w.location.hash !== "#my-profile" && p.w.sessionStorage.getItem(MARK) === null, "an old mark moves nobody, and is cleared");

  p = page();
  await settle(400);
  yes(p.w.location.hash !== "#my-profile", "an ordinary start is unchanged");

  console.log("\n" + pass + " passed, " + fail + " failed");
  process.exit(fail ? 1 : 0);
})();
