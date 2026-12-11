"""ALV-625 and ALV-627: what the browser does with the new server replies, run for real in node.

Not a text pin. Each test runs the actual function from the actual file (the Desk script for 625, `lvPersonal`
and its table for 627) against small stand-ins for `frappe` and `window`, and reads what it did: the arguments
it sent, the dialog it built, the sentence it drew. If node is not installed the tests SKIP and say so; they
never pass without running.

Why not the existing jsdom runner: it loads the whole portal page, and `lvPersonal` is reached only through a
manager's scorecard with live data. This loads the one function.
"""

import csv
import inspect
import json
import os
import re
import shutil
import subprocess
import unittest

import frappe
from frappe.tests.utils import FrappeTestCase

NODE = shutil.which("node")
APP = frappe.get_app_path("alvoraa_portal")
PORTAL = os.path.join(APP, "public", "js", "ess", "portal.js")
DESK = os.path.join(APP, "public", "js", "employee_advance_loans.js")
HI = os.path.join(APP, "translations", "hi.csv")


def run_node(script, payload):
	out = subprocess.run([NODE, "-e", script], input=json.dumps(payload), capture_output=True, text=True, timeout=60)
	assert out.returncode == 0, out.stderr[-1500:]
	return json.loads(out.stdout)


def read(path):
	return open(path, encoding="utf-8-sig").read()


# the real `esc`, `LV_GROUPS` and `lvPersonal`, cut out of portal.js by their own first and last lines
def portal_parts():
	src = read(PORTAL)
	esc = re.search(r"function esc\(s\) \{.*?\n\}\n", src, re.S).group(0)
	groups = re.search(r"var LV_GROUPS = \[.*?\n\];\n", src, re.S).group(0)
	fn = re.search(r"function lvPersonal\(d\) \{.*?\n\}\n", src, re.S).group(0)
	drt = re.search(r"function drT\(text, args\) \{.*?\n\}\n", src, re.S).group(0)
	return esc, groups, fn, drt


CARD = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const window = {__: input.hi ? (t) => (input.hi[t] || t) : (t) => t};
const VIS_PRIV = {date_of_birth: {h: ''}, personal_email: {h: ''}, permanent_address: {h: ''}};
const fmtDate = (x) => x;
eval(input.code + "; globalThis.lvPersonal = lvPersonal;");
console.log(JSON.stringify(input.cases.map((d) => lvPersonal(d))));
"""


@unittest.skipUnless(NODE, "node is not installed here, so the browser code was NOT run")
class TestAlv627TheCardSentence(FrappeTestCase):
	def draw(self, cases, hindi=False):
		esc, groups, fn, drt = portal_parts()
		hi = None
		if hindi:
			hi = {row[0]: row[1] for row in csv.reader(open(HI, encoding="utf-8")) if len(row) >= 2}
		return run_node(CARD, {"code": "\n".join((esc, drt, groups, fn)), "cases": cases, "hi": hi})

	def card(self, personal, also="__missing__", status="Active"):
		d = {"employee": {"status": status, "name": "E1"}, "personal": personal}
		if also != "__missing__":
			d["also_on_positions"] = also
		return d

	def test_the_three_sentences_depending_on_what_the_server_says(self):
		some, none_, missing, two = self.draw([
			self.card({"personal_email": "a@b.c", "cell_number": "1"}, ["personal_email"]),
			self.card({"cell_number": "1"}, []),
			self.card({"cell_number": "1"}),
			self.card({"date_of_birth": "1990-01-01", "personal_email": "a@b.c"}, ["personal_email", "date_of_birth"]),
		])
		self.assertIn("Your organisation lets managers see these. Personal email can also be opened by people who can use "
		              "the Positions page, in their own company or branch. Staff can see that you can.", some)
		self.assertIn("Your organisation lets managers see these. The Positions page does not show them. "
		              "Staff can see that you can.", none_)
		self.assertIn("Your organisation lets managers see these. Staff can see that you can.", missing)
		self.assertNotIn("Positions", missing, "an old server must not make a claim about Positions")
		self.assertIn("Date of birth, Personal email can also be opened", two, "labels follow the screen's own order")
		for html in (some, none_, missing, two):
			self.assertNotIn("Only you and HR", html)
			self.assertNotIn("{0}", html)

	def test_a_field_name_the_screen_has_no_label_for_is_never_drawn(self):
		(html,) = self.draw([self.card({"cell_number": "1"}, ["ctc", "<img src=x onerror=alert(1)>"])])
		self.assertNotIn("ctc", html)
		self.assertNotIn("<img", html)
		self.assertIn("The Positions page does not show them", html, "nothing recognised, so the 'none' sentence")

	def test_nothing_is_drawn_for_a_leaver_or_when_no_detail_is_shown(self):
		left, empty = self.draw([self.card({"cell_number": "1"}, [], status="Left"), self.card({}, [])])
		self.assertEqual((left, empty), ("", ""))

	def test_the_hindi_rows_are_the_exact_keys_the_page_asks_for(self):
		some, none_, missing = self.draw([
			self.card({"personal_email": "a@b.c"}, ["personal_email"]),
			self.card({"personal_email": "a@b.c"}, []),
			self.card({"personal_email": "a@b.c"}),
		], hindi=True)
		self.assertIn("को वे लोग भी खोल सकते हैं", some)
		self.assertIn("पोज़िशन्स पेज इन्हें नहीं दिखाता", none_)
		self.assertIn("आपके संगठन ने मैनेजरों को ये देखने दिया है। कर्मचारी देख सकते हैं", missing)
		for html in (some, none_, missing):
			self.assertNotIn("Your organisation lets managers", html, "an untranslated key means the CSV row does not match the code")
			self.assertNotIn("{0}", html)

	def test_the_old_claim_is_gone_from_the_function_itself(self):
		_, _, fn, _ = portal_parts()
		self.assertNotIn("Only you and HR", fn)
		self.assertIn("also_on_positions", fn)


DESK_SCRIPT = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const log = {calls: [], dialogs: [], removed: [], buttons: [], reloads: 0};
let handlers = null;
class Dialog { constructor(cfg) { this.cfg = cfg; this.$body = {find: () => ({text: (t) => { this.shown = t; }})};
  log.dialogs.push(this); } show() {} hide() { this.hidden = true; } }
const frappe = {
  ui: {form: {on: (dt, h) => { handlers = h; }}, Dialog},
  user: {has_role: (r) => input.roles.includes(r), full_name: (u) => u},
  // enough of frappe for the WHOLE refresh handler to run, not just the ALV-625 part. The RULE-F
  // block (9 Dec, dev) reads the company's accept-days and writes an intro, so those exist here
  // too; a stand-in that is missing one of them makes every test in this class die at line 1.
  datetime: {get_today: () => '2026-12-09',
             add_months: (d, n) => '2027-01-09',
             add_days: (d, n) => '2026-12-16',
             str_to_user: (d) => String(d)},
  db: {get_value: () => ({then: (fn) => { fn({message: {}}); return {then: () => {}}; }})},
  utils: {escape_html: (t) => String(t)},
  call: (c) => { log.calls.push({method: c.method, args: c.args, type: c.type}); const r = input.replies.shift();
                 if (c.callback && r !== undefined) c.callback({message: r}); },
  msgprint: () => {}, show_alert: () => {},
};
const __ = (t, args) => (args || []).reduce((a, v, i) => a.split("{" + i + "}").join(v), t);
const format_currency = (v) => String(v);
eval(input.code);
const frm = {doc: input.doc, is_new: () => false, reload_doc: () => { log.reloads++; },
  remove_custom_button: (l, g) => log.removed.push([l, g || null]),
  add_custom_button: (l, fn, g) => log.buttons.push({label: l, fn, group: g || null}),
  set_intro: (html, colour) => { log.intro = [html, colour]; },
  dashboard: {set_headline: () => {}}, page: {set_primary_action: () => {}}};
handlers.refresh(frm);
const out = {removed: log.removed, buttons: log.buttons.map((b) => [b.label, b.group])};
if (input.click) {
  log.buttons.find((b) => b.label === input.click).fn();            // opens the month dialog
  log.dialogs[0].cfg.primary_action({salary_month: '2026-12'});      // HR presses Create
  out.dialogs = log.dialogs.map((d) => ({title: d.cfg.title, primary: d.cfg.primary_action_label,
                                       secondary: d.cfg.secondary_action_label, shown: d.shown || null}));
  if (input.confirm && log.dialogs[1]) { log.dialogs[1].cfg.secondary_action(); }   // "Create anyway"
  if (input.goback && log.dialogs[1]) { log.dialogs[1].cfg.primary_action(); }      // "Go back"
}
out.calls = log.calls; out.reloads = log.reloads; out.intro = log.intro || null;
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(NODE, "node is not installed here, so the browser code was NOT run")
class TestAlv625Alv626TheDeskScript(FrappeTestCase):
	def run_desk(self, doc=None, roles=("HR Manager",), **kw):
		base = {"name": "ACC-ADV-1", "docstatus": 1, "alvoraa_kind": "Advance", "alvoraa_accepted": 1}
		return run_node(DESK_SCRIPT, {"code": read(DESK), "doc": {**base, **(doc or {})}, "roles": list(roles), **kw})

	def test_the_stock_button_is_taken_off_for_an_advance_and_for_a_loan_and_left_alone_with_no_kind(self):
		stock = [["Deduction from Salary", None], ["Deduction from Salary", "Create"]]
		self.assertEqual(self.run_desk()["removed"], stock)
		self.assertEqual(self.run_desk({"alvoraa_kind": "Loan"})["removed"], stock)
		self.assertEqual(self.run_desk({"alvoraa_kind": None})["removed"], [], "a request made on Desk with no kind keeps the stock button")

	def test_create_sends_confirmed_zero_and_a_needs_confirm_reply_opens_go_back_first_and_writes_nothing_more(self):
		out = self.run_desk(click="Create deduction", replies=[{"needs_confirm": 1, "slip": "S1", "message": "WORDS FROM SERVER"}], goback=True)
		(call,) = out["calls"]
		self.assertEqual(call["method"], "alvoraa_portal.hr_api.create_advance_deduction")
		self.assertEqual(call["args"], {"name": "ACC-ADV-1", "salary_month": "2026-12", "confirmed": 0})
		warn = out["dialogs"][1]
		self.assertEqual((warn["title"], warn["primary"], warn["secondary"]),
		                 ("This month's salary slip is already submitted", "Go back", "Create anyway"))
		self.assertEqual(warn["shown"], "WORDS FROM SERVER")
		self.assertEqual(len(out["calls"]), 1, "Go back must send nothing")
		self.assertEqual(out["reloads"], 0)

	def test_create_anyway_is_the_only_thing_that_sends_confirmed_one(self):
		out = self.run_desk(click="Create deduction", replies=[{"needs_confirm": 1, "slip": "S1", "message": "m"}, {"name": "x"}], confirm=True)
		self.assertEqual([c["args"]["confirmed"] for c in out["calls"]], [0, 1])
		self.assertEqual(out["calls"][1]["args"], {"name": "ACC-ADV-1", "salary_month": "2026-12", "confirmed": 1})
		self.assertEqual(out["reloads"], 1)

	def test_a_plain_success_reloads_the_form_and_shows_no_warning(self):
		out = self.run_desk(click="Create deduction", replies=[{"name": "x", "deduction": "HR-ADD-1"}])
		self.assertEqual(len(out["dialogs"]), 1)
		self.assertEqual(out["reloads"], 1)

	def test_the_argument_names_are_the_ones_the_server_declares(self):
		"""Nothing else reads the Desk script's call arguments (test_browser_call_args_045 reads the portal only)."""
		from alvoraa_portal import hr_api
		declared = set(inspect.signature(hr_api.create_advance_deduction.__wrapped__ if hasattr(hr_api.create_advance_deduction, "__wrapped__") else hr_api.create_advance_deduction).parameters)
		out = self.run_desk(click="Create deduction", replies=[{"needs_confirm": 1, "slip": "S1", "message": "m"}, {"name": "x"}], confirm=True)
		for call in out["calls"]:
			self.assertEqual(set(call["args"]) - declared, set(), "the server would drop these without a word")
			self.assertEqual({"name", "salary_month", "confirmed"} - set(call["args"]), set())
