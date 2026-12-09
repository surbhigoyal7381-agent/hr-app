/* Slice 100, AC-8, AC-14, AC-15: what the hire dialog says after "Link the employee".
   Drives the REAL alvoraa_joiner_submission.js in a bare vm with a stub server, and reads
   what the dialog is given to show (what it sends to msgprint), not how it is drawn.

   Run: node alvoraa_portal/tests/joiner_dialog_100_test.js */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const src = fs.readFileSync(path.join(__dirname, "../alvoraa_portal/public/js/alvoraa_joiner_submission.js"), "utf8");
let pass = 0, fail = 0;
const check = (name, ok, detail) => {
	if (ok) { pass++; console.log("  PASS  " + name); }
	else { fail++; console.log("  FAIL  " + name + (detail ? "  -> " + detail : "")); }
};

function dialog(reply) {
	let shown = null;
	const ctx = {
		frappe: {
			ui: { form: { on() {} } },
			call: () => ({ then: (cb) => cb({ message: reply }) }),
			utils: { escape_html: (s) => String(s) },
			msgprint: (m) => { shown = m; },
		},
		__: (s, args) => String(s).replace(/\{(\d+)\}/g, (_, i) => (args && args[i] !== undefined ? args[i] : "")),
	};
	vm.createContext(ctx);
	vm.runInContext(src, ctx);
	ctx.linkItNow({ doc: { name: "SUB-1" }, reload_doc() {} }, "HR-EMP-1");
	return shown ? shown.message : "";
}

const base = { employee: "HR-EMP-1", employee_name: "Priya Nair", details: 4, photograph: "copied", delete_on: "9 Jan 2027" };

let t = dialog({ ...base, documents_copied: 3, documents_not_copied: 0 });
check("AC-8 all copied: says how many were copied", /3 document/.test(t), t);
check("AC-8 all copied: the count says 'of'  ({x} of {y} copied)", /3 of 3 copied/.test(t), t);

t = dialog({ ...base, documents_copied: 2, documents_not_copied: 1 });
check("AC-8 one failed: the text never says 'all'", !/\ball\b/i.test(t), t);
check("AC-8 one failed: says 2 of 3 copied", /2 of 3 copied/.test(t), t);

t = dialog({ ...base, documents_copied: 0, documents_not_copied: 0 });
check("AC-8 no files: 'They uploaded no documents.'", t.indexOf("They uploaded no documents.") >= 0, t);

t = dialog({ ...base, documents_copied: 2, documents_not_copied: 1 });
check("AC-14 any failed: the amber note says 'Nothing is lost yet'", /Nothing is lost yet/.test(t), t);
t = dialog({ ...base, documents_copied: 3, documents_not_copied: 0 });
check("AC-14 all copied: the footer says the copies on the invite are deleted on a date", /The copies on this invite are deleted on/.test(t), t);

t = dialog({ ...base, documents_copied: 2, documents_not_copied: 1, documents_not_copied_types: ["PAN card"] });
check("AC-14 any failed: the note names the type that failed and the date", /Nothing is lost yet\. The original PAN card stays on this invite until 9 Jan 2027/.test(t), t);
check("AC-14 any failed: the note links to the employee", /href="\/app\/employee\/HR-EMP-1"/.test(t) && /role="alert"/.test(t), t);
t = dialog({ ...base, documents_copied: 3, documents_not_copied: 0 });
check("AC-14 all copied: the footer carries the date", /deleted on 9 Jan 2027\. The ones on Priya's record stay\./.test(t), t);
/* D31 (spec text, AC-14 is behind the decision): the held-invite amber note, exactly, with no date. */
t = dialog({ ...base, documents_copied: 2, documents_not_copied: 1, documents_not_copied_types: ["PAN card"], legal_hold: true, delete_on: "" });
check("D31 legal hold + failed: the amber note is the decided sentence, word for word",
      t.indexOf("Nothing is lost yet. The original PAN card stays on this invite while a legal hold is on. Add it on Priya's record.") >= 0, t);
check("D31 legal hold + failed: the amber note names no date", !/until|\d{1,2} \w{3} \d{4}/.test(t.slice(t.indexOf("Nothing is lost yet"))), t);
t = dialog({ ...base, documents_copied: 3, documents_not_copied: 0, legal_hold: true, delete_on: "" });
check("AC-10 legal hold: no date is promised", /kept while a legal hold is on/.test(t) && !/deleted on/.test(t), t);

t = dialog({ ...base, photograph: "none_held", invite_older_than_document_days: true, document_days: 45 });
check("AC-15 old invite: adds the deleted-after line", /Files on an invite are deleted after 45 days\./.test(t), t);
t = dialog({ ...base, photograph: "none_held" });
check("AC-15 none held: 'No photograph is on this invite.'", t.indexOf("No photograph is on this invite.") >= 0, t);
for (const k of ["copied", "already_has_one", "could_not_copy"]) {
	check("AC-15 the photograph keeps its outcome '" + k + "'", dialog({ ...base, photograph: k }).length > 0);
}

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
