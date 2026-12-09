/* ALV-632: a Data Import template for NEW records starts with ID and Series unticked.
   Loads the real form script against a stand-in for Frappe's DataExporter that ticks what
   Frappe ticks (every compulsory column, ID and Series included), then reads the boxes. */
const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");

const SRC = fs.readFileSync(path.join(__dirname, "..", "alvoraa_portal", "public", "js",
                                      "data_import_template.js"), "utf8");
let pass = 0, fail = 0;
const yes = (ok, msg) => { if (ok) { pass++; console.log("  PASS  " + msg); } else { fail++; console.log("  FAIL  " + msg); } };

function run(exportingFor) {
  const dom = new JSDOM(`<div id="dlg">${["name", "naming_series", "employee", "amount", "notes"]
    .map((u) => `<input type="checkbox" data-unit="${u}">`).join("")}</div>`, { runScripts: "outside-only" });
  const w = dom.window, doc = w.document;
  const handlers = {};
  const $ = (els) => ({
    find: (sel) => $([...els[0].querySelectorAll(sel)]),
    prop: (k, v) => { els.forEach((e) => { e[k] = v; }); return $(els); },
    trigger: () => $(els),
  });
  w.frappe = {
    ui: { form: { on: (dt, h) => { handlers[dt] = h; } } },
    require: (_b, cb) => cb(),
    data_import: {
      DataExporter: class {
        constructor(kind) { this.exporting_for = kind; this.dialog = { $wrapper: $([doc.getElementById("dlg")]), get_value: () => kind }; }
        /* What Frappe does: tick the compulsory columns - ID and Series among them. */
        select_mandatory() { ["name", "naming_series", "employee", "amount"].forEach((u) => { doc.querySelector(`[data-unit="${u}"]`).checked = true; }); }
      },
    },
  };
  w.eval(SRC);
  handlers["Data Import"].onload();
  handlers["Data Import"].onload();   /* a second form open must not wrap it twice */
  new w.frappe.data_import.DataExporter(exportingFor).select_mandatory();
  const on = (u) => doc.querySelector(`[data-unit="${u}"]`).checked;
  return { on, w };
}

const n = run("Insert New Records");
yes(!n.on("name"), "new records: ID starts unticked");
yes(!n.on("naming_series"), "new records: Series starts unticked");
yes(n.on("employee") && n.on("amount"), "new records: the other compulsory columns stay ticked");
yes(!n.on("notes"), "new records: an optional column is left as Frappe left it");

const u = run("Update Existing Records");
yes(u.on("name"), "update existing: ID stays ticked - it is how a row finds its record");
yes(u.on("naming_series"), "update existing: Series is left as Frappe ticks it");

console.log(`\n### ALV-632 import template test: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
