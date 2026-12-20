/* Slice 188 (AC-87), round 3: the Desk Payroll Entry reprocess dialog says which days a waive-off keeps.
   The script payroll_entry_reprocess.js is run against a stub form. Pins:
     - the preview dialog carries "Waive-offs kept: 1 day: Meena S., Thu 3 Dec (1 red, 1 quarter stay removed). ..."
     - the "Nothing has changed" message carries the same line
     - with no waive-off kept there is no such line (an unchanged copy stays unchanged, AC-124)
     - a hostile name is escaped
   Run: node alvoraa_portal/tests/desk_reprocess_waiver_188_test.js */
const fs = require("fs"), path = require("path"), vm = require("vm");
const src = fs.readFileSync(path.join(__dirname, "..", "alvoraa_portal", "public", "js", "payroll_entry_reprocess.js"), "utf8");
let pass = 0, fail = 0;
const eq = (got, want, m) => (JSON.stringify(got) === JSON.stringify(want) ? (pass++, console.log("  PASS  " + m))
  : (fail++, console.log("  FAIL  " + m + ": got " + JSON.stringify(got) + " want " + JSON.stringify(want))));

function run(data) {
  let handlers; const added = [], msgs = [], dialogs = [];
  const frappe = {
    ui: {form: {on: (dt, h) => { handlers = h; }}, Dialog: function (o) { dialogs.push(o); this.show = () => {}; this.hide = () => {}; }},
    dom: {freeze: () => {}, unfreeze: () => {}}, utils: {escape_html: s => String(s).replace(/</g, "&lt;")},
    call: o => o.callback({message: data}), msgprint: m => msgs.push(m), format: v => String(v), model: {}, user: {has_role: () => true},
  };
  const moment = d => ({format: () => ({"2026-12-03": "Thu 3 Dec"}[d] || d)});
  const frm = {doc: {docstatus: 0, company: "C", start_date: "2026-12-01", end_date: "2026-12-31", employees: []},
    add_custom_button: (label, fn) => added.push({label, fn}), set_intro: () => {}, dashboard: {}};
  vm.runInNewContext(src, {frappe, moment, __: (t, a) => (a || []).reduce((x, v, i) => x.replace("{" + i + "}", v), t), flt: Number, cint: Number});
  handlers.refresh(frm);
  added.find(b => b.label === "Reprocess Attendance").fn();
  return {msgs, dialogs};
}
const kept = [{employee: "HR-EMP-1", employee_name: "Meena Sharma", date: "2026-12-03", reds: 1, quarters: 1}];
const base = {ok: true, moved: [], skipped_paid: [],
  totals: {days: 5, changed: 0, money: 0, quarters_before: 0, quarters_after: 0, reds_before: 0, reds_after: 0, held_before: 0, held_after: 0}};
const LINE = "Waive-offs kept: 1 day: Meena S., Thu 3 Dec (1 red, 1 quarter stay removed). A waived mark stays waived when the month is run again.";
const text = h => String(h).replace(/<[^>]*>/g, "").replace(/\s+/g, " ");

let r = run(Object.assign({}, base, {waivers_kept: kept}));
eq(r.msgs.length === 1 && r.msgs[0].title, "Nothing has changed", "AC-87: nothing changed, the message still opens");
eq(text(r.msgs[0].message).includes(LINE), true, "AC-87: the 'Nothing has changed' message carries the waive-offs kept line");
r = run(Object.assign({}, base, {waivers_kept: []}));
eq(text(r.msgs[0].message).includes("Waive-offs kept"), false, "AC-124: no waive-off kept, no such line");
const moved = Object.assign({}, base, {waivers_kept: kept, moved: [{employee: "E", employee_name: "Ravi", date: "2026-12-04", quarters_before: 2, quarters_after: 0, reds_before: 1, reds_after: 0, money: 10}],
  totals: Object.assign({}, base.totals, {changed: 1, money: 10})});
r = run(moved);
eq(r.dialogs.length, 1, "AC-87: a change opens the preview dialog");
eq(text(r.dialogs[0].fields[0].options).includes(LINE), true, "AC-87: the preview dialog carries the waive-offs kept line");
r = run(Object.assign({}, moved, {waivers_kept: [Object.assign({}, kept[0], {employee_name: "<img src=x> Sharma"})]}));
eq(r.dialogs[0].fields[0].options.includes("<img"), false, "a hostile name is escaped, never markup");
console.log(pass + " passed, " + fail + " failed");
process.exit(fail ? 1 : 0);
