"""Slice 188 (ALV-730), independent QA of the back end. The engineer's own module is test_attendance_waiver_188.

What this file adds, and why the engineer's file could not hold it:

* TestAtTheSameInstant: real operating-system processes with their own database connections, so two people
  really do race for the Attendance row lock and the request row lock. One process in one test cannot do that.
* TestOverRealHttp: every call goes through the real web application (werkzeug test client in a child
  process, token login), so the rate limiter (which only runs on a real request), `/api/resource`,
  `frappe.client.*`, the report view and `/private/files/` are the routes a hostile caller would use.
* TestHowManyQueries: the query count of the engine read and of the approver list, at two sizes.
* TestTheEngineersStatedDifferences, TestTheSlipInterplay: the places the engineer says differ from the spec.

Fixtures are the engineer's (made-up people, the slice 067 company). Nothing here touches a real person.
Every test puts back what it takes: rows, API keys, rate-limit counters, session user, rule-set switch.
"""

import base64
import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock
from urllib.parse import quote

import frappe
from frappe.utils import add_days, flt, nowdate

from alvoraa_portal import attendance_waiver as aw
from alvoraa_portal import held_day, payroll_reprocess, payroll_slip
from alvoraa_portal.payroll_rules_apply import judge, prepare, rule_set_for
from alvoraa_portal.tests import test_attendance_waiver_188 as W
from alvoraa_portal.tests import test_pay_slip_marks_067 as base
from alvoraa_portal.tests.test_pay_slip_marks_067 import COMPANY, END, JUNIOR, START, _employee, _slip, _switch

setUpModule = W.setUpModule
DT = aw.DOCTYPE
REASON = "The road was shut"


# ── real processes and real HTTP ─────────────────────────────────────────────

_CALL = r'''
import json, sys, time, frappe
a = json.loads(sys.stdin.read())
frappe.init(site=a["site"], sites_path=a["sp"]); frappe.connect()
exec(a["brk"])
while time.time() < a["start"]:
    pass
try:
    frappe.set_user(a["user"])
    try:
        r = frappe.get_attr(a["fn"])(**a["kw"]); frappe.db.commit(); out = {"ok": r}
    except Exception as e:
        frappe.db.rollback(); out = {"err": type(e).__name__, "msg": str(e)[:300]}
finally:
    frappe.destroy()
print("@@" + json.dumps(out, default=str))
'''

_HTTP = r'''
import io, json, sys, base64, frappe
a = json.loads(sys.stdin.read())
frappe.init(site=a["site"], sites_path=a["sp"]); frappe.connect()
exec(a["brk"])
from werkzeug.test import Client
from frappe.app import application
client = Client(application)
out = []
for r in a["calls"]:
    h = {"Host": a["site"], "Accept": "application/json"}
    if r.get("token"):
        h["Authorization"] = "token " + r["token"]
    kw = {"headers": h}
    if r.get("query"):
        kw["query_string"] = r["query"]
    if r.get("json") is not None:
        kw["json"] = r["json"]
    form = dict(r.get("form") or {})
    if r.get("file"):
        form["file"] = (io.BytesIO(base64.b64decode(r["file"])), "second.jpg")
    if form:
        kw["data"] = form
    try:
        resp = client.open(r["path"], method=r["method"], **kw)
        out.append({"status": resp.status_code, "body": resp.get_data().decode("utf-8", "replace")[:600000],
                    "headers": dict(resp.headers)})
    except Exception as e:
        out.append({"status": -1, "body": repr(e)[:500], "headers": {}})
print("@@" + json.dumps(out))
'''


# Break-tests: W188_BREAK=<name> switches ONE protection off, in the test process and in every child it starts,
# without touching a repo file. A test is only trusted once it has been seen to fail under its break.
_SLOW = (
	"import time, alvoraa_portal.attendance_waiver as m\n"
	"_ip = m.is_paid\n"
	"def _slow(*a, **k):\n\ttime.sleep(2)\n\treturn _ip(*a, **k)\n"
	"m.is_paid = _slow\n")
_NOLOCK = (
	"import frappe.database.database as d\n"
	"_g = d.Database.get_value\n"
	"def _gv(self, *a, **k):\n\tk.pop('for_update', None)\n\treturn _g(self, *a, **k)\n"
	"d.Database.get_value = _gv\n")
BREAKS = {
	"lock": "import frappe.database.database as d\n_g = d.Database.get_value\n"
	        "def _gv(self, *a, **k):\n\tk.pop('for_update', None)\n\treturn _g(self, *a, **k)\nd.Database.get_value = _gv\n",
	# `is_paid` runs between the row lock and the "is there already one" check, on both paths: slowing it
	# widens the race window so that a missing lock shows. "slow" alone is the control: the lock must hold.
	"slow": _SLOW,
	"lock_slow": _SLOW + _NOLOCK,
	"decide_lock_slow": _SLOW + "import frappe\n_gd = frappe.get_doc\n"
	               "def _g2(*a, **k):\n\tk.pop('for_update', None)\n\treturn _gd(*a, **k)\nfrappe.get_doc = _g2\n",
	"decide_lock": "import frappe\n_gd = frappe.get_doc\n"
	               "def _g2(*a, **k):\n\tk.pop('for_update', None)\n\treturn _gd(*a, **k)\nfrappe.get_doc = _g2\n",
	"ratelimit": "import alvoraa_portal.field_app_limits as m\nm._limited = lambda *a, **k: (lambda fn: fn)\n",
	"read": "import alvoraa_portal.attendance_waiver as m\nm.may_read = lambda *a, **k: True\n"
	        "m.waiver_query_conditions = lambda *a, **k: ''\n",
	"filefreeze": "import alvoraa_portal.attendance_waiver as m\nm.file_has_permission = lambda *a, **k: True\n",
	"waiverquery": "import alvoraa_portal.payroll_rules_apply as m\nm._waivers = lambda ctx: {}\n",
	"perday": "import frappe, alvoraa_portal.payroll_rules_apply as m\n_real = m._waivers\n"
	          "def _w(ctx):\n\tctx.pop('waivers', None)\n\treturn _real(ctx)\nm._waivers = _w\n",
}
BREAK = BREAKS.get(os.environ.get("W188_BREAK", ""), "") or os.environ.get("W188_BREAK_CODE", "")   # raw code: round 2 break-tests
if BREAK:
	exec(BREAK)


def _site_args():
	return {"site": frappe.local.site, "sp": frappe.local.sites_path, "brk": BREAK}


def _spawn(code, payload):
	proc = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
	                        stderr=subprocess.PIPE, text=True, cwd=frappe.local.sites_path)
	proc.payload = json.dumps(payload)
	return proc


def _result(proc):
	out, err = proc.communicate(proc.payload, timeout=240)
	lines = [x for x in out.splitlines() if x.startswith("@@")]
	assert lines, "child gave no result.\nstdout: %s\nstderr: %s" % (out[-800:], err[-1500:])
	return json.loads(lines[-1][2:])


def _race(calls):
	"""Run each (user, dotted function, kwargs) in its own process, all released at the same second."""
	start = time.time() + 6      # the child must start up first; it then spins until this moment
	procs = [_spawn(_CALL, dict(_site_args(), start=start, user=u, fn=fn, kw=kw)) for u, fn, kw in calls]
	got = [_result(p) for p in procs]
	frappe.db.commit()           # leave the old snapshot: the parent now sees what the children committed
	return got


def _tokens(users):
	"""An API key and secret for each of these made-up users, so the child can sign in over HTTP."""
	out = {}
	for u in users:
		doc = frappe.get_doc("User", u)
		doc.api_key = doc.api_key or frappe.generate_hash(length=15)
		secret = frappe.generate_hash(length=15)
		doc.api_secret = secret
		doc.flags.ignore_permissions = True
		doc.save()
		out[u] = "%s:%s" % (doc.api_key, secret)
	frappe.db.commit()
	return out


def _http(calls):
	frappe.db.commit()
	return _result(_spawn(_HTTP, dict(_site_args(), calls=calls)))


def _res(path):
	return "/api/resource/" + quote(path)


class Qa(W.Case):
	def setUp(self):
		super().setUp()
		self.tokens = {}

	def tearDown(self):
		for u in list(self.tokens):
			frappe.db.set_value("User", u, "api_key", None)
			frappe.db.delete("__Auth", {"doctype": "User", "name": u, "fieldname": "api_secret"})
		frappe.db.commit()
		frappe.cache.delete_keys("rl:alvoraa_portal.attendance_waiver.raise_waiver*")
		super().tearDown()

	def token(self, who):
		user = self.p[who]["user"]
		if user not in self.tokens:
			self.tokens.update(_tokens([user]))
		return self.tokens[user]

	def get(self, who, path, **query):
		return {"token": self.token(who) if who else None, "method": "GET", "path": path,
		        "query": {k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in query.items()}}

	def send(self, who, method, path, **body):
		return {"token": self.token(who) if who else None, "method": method, "path": path, "json": body or None}


# ── 1 · the same instant ─────────────────────────────────────────────────────

class TestAtTheSameInstant(Qa):
	def test_four_people_raising_for_one_day_at_once_leave_exactly_one_request(self):
		emp = self.meena["emp"]
		who = [("Meena", "Meena"), ("Meena", "Meena"), ("Anil", "Anil"), ("Sakshi", "Sakshi")]
		files = [W._upload(self.p[w]["user"]) for w, _n in who]      # two sessions of Meena, her manager, HR
		frappe.db.commit()
		calls = [(self.p[w]["user"], "alvoraa_portal.attendance_waiver.raise_waiver",
		          {"employee": emp, "date": str(W.DAY), "reason": REASON, "file_id": f})
		         for (w, _n), f in zip(who, files)]
		got = _race(calls)
		won = [g for g in got if "ok" in g]
		self.assertEqual(len(won), 1, got)
		self.assertTrue(all("already open" in g["msg"] for g in got if "err" in g), got)
		rows = frappe.get_all(DT, filters={"employee": emp, "attendance_date": W.DAY}, fields=["name", "status"])
		self.assertEqual([r.name for r in rows], [won[0]["ok"]["name"]])
		# the winner's file is bound to the winner; no file is bound to a request that does not exist
		bound = frappe.get_all("File", filters={"attached_to_doctype": DT, "attached_to_name": ("is", "set")},
		                       pluck="attached_to_name")
		self.assertEqual(bound, [rows[0].name])
		# exactly one set of "asked" notices, not four
		asked = frappe.get_all("Notification Log", filters={"document_type": DT, "for_user": self.p["Kavita"]["user"]})
		self.assertEqual(len(asked), 1)

	def test_two_approvers_deciding_at_once_store_one_decision(self):
		name = self.raised()
		for who in ("Kavita", "Sunil"):
			W._open(self.p[who]["user"], name)
		frappe.db.commit()
		fn = "alvoraa_portal.attendance_waiver.decide_waiver"
		got = _race([(self.p["Kavita"]["user"], fn, {"name": name, "approve": 1}),
		             (self.p["Sunil"]["user"], fn, {"name": name, "approve": 1})])
		self.assertEqual(sorted("ok" in g for g in got), [False, True], got)
		loser = [g for g in got if "err" in g][0]
		self.assertIn("Already decided", loser["msg"])
		d = frappe.get_doc(DT, name)
		winner = self.p["Kavita"]["user"] if "ok" in got[0] else self.p["Sunil"]["user"]
		self.assertEqual((d.status, d.decided_by), ("Waived", winner))
		self.assertEqual(W._marks(self.att), (0, 0, 0))
		# one "Waived" notice to the person, not two; one status change in the history
		told = frappe.get_all("Notification Log", filters={"for_user": self.meena["user"], "document_name": name,
		                                                   "subject": ("like", "Waived.%")})
		self.assertEqual(len(told), 1)
		moves = [v for v in frappe.get_all("Version", filters={"ref_doctype": DT, "docname": name}, pluck="data")
		         if '"status"' in v]
		self.assertEqual(len(moves), 1, moves)

	def test_an_approve_and_a_decline_at_once_leave_one_answer_and_agree_with_the_marks(self):
		name = self.raised()
		for who in ("Kavita", "Sunil"):
			W._open(self.p[who]["user"], name)
		frappe.db.commit()
		fn = "alvoraa_portal.attendance_waiver.decide_waiver"
		got = _race([(self.p["Kavita"]["user"], fn, {"name": name, "approve": 1}),
		             (self.p["Sunil"]["user"], fn, {"name": name, "approve": 0, "decline_reason": "Photo is unclear"})])
		self.assertEqual(sorted("ok" in g for g in got), [False, True], got)
		d = frappe.get_doc(DT, name)
		self.assertIn(d.status, ("Waived", "Declined"))
		# the marks follow the one decision that stands
		self.assertEqual(W._marks(self.att), (0, 0, 0) if d.status == "Waived" else (1, 2, 0))
		self.assertEqual(bool(d.decline_reason), d.status == "Declined")

	def test_a_withdrawal_and_an_approval_at_once_cannot_both_stand(self):
		name = self.raised()
		W._open(self.p["Kavita"]["user"], name)
		frappe.db.commit()
		got = _race([(self.p["Kavita"]["user"], "alvoraa_portal.attendance_waiver.decide_waiver", {"name": name, "approve": 1}),
		             (self.meena["user"], "alvoraa_portal.attendance_waiver.withdraw_waiver", {"name": name})])
		self.assertEqual(sorted("ok" in g for g in got), [False, True], got)
		d = frappe.get_doc(DT, name)
		self.assertIn(d.status, ("Waived", "Withdrawn"))
		self.assertEqual(W._marks(self.att), (0, 0, 0) if d.status == "Waived" else (1, 2, 0))
		if d.status == "Withdrawn":
			self.assertFalse(d.decided_by)
		else:
			self.assertFalse(d.withdrawn_by)


# ── 2 and 5 · over real HTTP ─────────────────────────────────────────────────

class TestTheRateLimit(Qa):
	def test_the_31st_raise_in_an_hour_is_refused_and_it_is_per_person(self):
		self.assertEqual(aw.raise_waiver.__alvoraa_limit__[2:], (30, 3600))
		path = "/api/method/alvoraa_portal.attendance_waiver.raise_waiver"
		form = {"employee": self.meena["emp"], "date": str(W.DAY), "reason": "x"}     # no file: refused cheaply, but counted
		calls = [dict(self.send("Meena", "POST", path), json=None, form=form) for _i in range(31)]
		calls.append(dict(self.send("Anil", "POST", path), json=None, form=form))
		got = _http(calls)
		first30 = [g["body"] for g in got[:30]]
		self.assertTrue(all("TOO_MANY_TRIES" not in b and "Too many tries" not in b for b in first30), first30[-1])
		self.assertTrue(all("Proof is needed" in b for b in first30), first30[0])
		self.assertTrue("Too many tries" in got[30]["body"] or "TOO_MANY_TRIES" in got[30]["body"], got[30])
		self.assertIn("Proof is needed", got[31]["body"])              # Anil's own count is separate
		self.assertEqual(self.rows(), [])


class TestOverRealHttp(Qa):
	"""Each persona, each generic Frappe route. A leak is the request's id or its reason in the body."""

	READERS = ("Meena", "Kavita", "Sunil", "Sakshi", "Sam")
	OTHERS = ("Anil", "Nisha", "Tara", "Rohit", "Olga")

	def leaked(self, got, name):
		"""The reason anywhere, or the request's id in an answer that says yes. (A refusal that repeats the id
		the caller already typed is Frappe's own wording, and is shown in the report.)"""
		return REASON in got["body"] or (got["status"] < 400 and name in got["body"])

	def test_no_generic_route_shows_the_request_to_a_person_who_may_not_read_it(self):
		name = self.raised()
		routes = []
		for who in self.READERS + self.OTHERS:
			for kind, call in (
				("one", self.get(who, _res(DT + "/" + name))),
				("get", self.get(who, "/api/method/frappe.client.get", doctype=DT, name=name)),
				("value", self.get(who, "/api/method/frappe.client.get_value", doctype=DT, fieldname="reason",
				                   filters={"name": name})),
				("list", self.get(who, _res(DT), fields=["name", "reason"], limit_page_length=0)),
				("getlist", self.get(who, "/api/method/frappe.client.get_list", doctype=DT, fields=["name", "reason"],
				                     limit_page_length=0)),
				("report", self.get(who, "/api/method/frappe.desk.reportview.get", doctype=DT, fields=["name", "reason"],
				                    limit_page_length=0)),
				("getdoc", self.get(who, "/api/method/frappe.desk.form.load.getdoc", doctype=DT, name=name)),
				("count", self.get(who, "/api/method/frappe.client.get_count", doctype=DT)),
			):
				routes.append((who, kind, call))
		routes.append((None, "one", self.get(None, _res(DT + "/" + name))))
		routes.append((None, "list", self.get(None, _res(DT), fields=["name", "reason"])))
		got = _http([c for _w, _k, c in routes])
		for (who, kind, _c), g in zip(routes, got):
			if who in self.OTHERS or who is None:
				self.assertFalse(self.leaked(g, name), "%s via %s leaked: %s" % (who, kind, g["body"][:200]))
				if kind == "count" and g["status"] == 200:
					self.assertEqual(json.loads(g["body"]).get("message"), 0, "%s counted rows" % who)
			elif kind in ("one", "get"):
				self.assertEqual(g["status"], 200, "%s was refused its own route %s: %s" % (who, kind, g["body"][:200]))
				self.assertIn(REASON, g["body"], who)

	def test_nobody_changes_or_deletes_a_request_through_a_generic_route(self):
		name = self.raised()
		path = _res(DT + "/" + name)
		mine = {"employee": self.meena["emp"], "attendance_date": str(W.DAY2), "reason": "mine"}
		calls = [
			self.send("Meena", "PUT", path, status="Waived"),
			self.send("Meena", "PUT", path, reason="changed"),
			self.send("Sakshi", "PUT", path, decided_by="Administrator"),
			self.send("Sam", "PUT", path, charged_reds=0),
			self.send("Kavita", "PUT", path, status="Waived"),                 # a real approver, but no file opened
			self.send("Meena", "DELETE", path),
			self.send("Sakshi", "DELETE", path),
			self.send("Sam", "DELETE", path),
			self.send("Meena", "POST", _res(DT), **mine),
			self.send("Meena", "POST", "/api/method/frappe.client.insert", doc=dict(mine, doctype=DT)),
			self.send("Meena", "POST", "/api/method/frappe.client.set_value", doctype=DT, name=name, fieldname="status",
			          value="Waived"),
			self.send("Sam", "POST", "/api/method/frappe.client.delete", doctype=DT, name=name),
		]
		got = _http(calls)
		for c, g in zip(calls, got):
			self.assertGreaterEqual(g["status"], 400, "%s %s was accepted: %s" % (c["method"], c["path"], g["body"][:200]))
		d = frappe.get_doc(DT, name)
		self.assertEqual((d.status, d.reason, d.charged_reds, d.decided_by), ("Waiting", REASON, 1, None))
		self.assertEqual(self.rows(), [name])

	def test_the_proof_file_cannot_be_deleted_swapped_published_or_added_to_through_any_route(self):
		name = W._raise(self.p["Anil"]["user"], self.meena["emp"])["name"]       # Anil uploaded the file
		fid, url = frappe.db.get_value("File", {"attached_to_doctype": DT, "attached_to_name": name}, ["name", "file_url"])
		second = base64.b64encode(W._jpeg(300, 200)).decode()
		fpath = _res("File/" + fid)
		calls = []
		for who in ("Anil", "Meena", "Sakshi", "Sam"):
			calls += [
				self.send(who, "PUT", fpath, is_private=0),
				self.send(who, "PUT", fpath, attached_to_name="WVR-99999"),
				self.send(who, "PUT", fpath, file_url="/files/other.jpg"),
				self.send(who, "DELETE", fpath),
				self.send(who, "POST", "/api/method/frappe.client.delete", doctype="File", name=fid),
				self.send(who, "POST", "/api/method/frappe.client.set_value", doctype="File", name=fid, fieldname="is_private", value=0),
				dict(self.send(who, "POST", "/api/method/upload_file"), json=None, file=second,
				     form={"doctype": DT, "docname": name, "is_private": "1", "folder": "Home/Attachments"}),
			]
		got = _http(calls)
		for c, g in zip(calls, got):
			if c["path"] == "/api/method/upload_file":
				continue
			self.assertGreaterEqual(g["status"], 400, "%s %s was accepted: %s" % (c["method"], c["path"], g["body"][:200]))
		f = frappe.get_doc("File", fid)
		self.assertEqual((f.is_private, f.attached_to_name, f.file_url), (1, name, url))
		self.assertTrue(os.path.exists(frappe.get_site_path(url.lstrip("/"))), "the file on disk is gone")
		self.assertEqual(frappe.db.count("File", {"attached_to_doctype": DT, "attached_to_name": name}), 1,
		                 "a second file was attached to the request")

	def test_a_second_file_cannot_be_moved_into_a_request_private_or_public(self):
		# B1: Tara uploads her own file, then points it at Meena's request by a plain save of the File.
		name = self.raised()
		mine = W._upload(self.p["Tara"]["user"])
		other = W._upload(self.p["Tara"]["user"])
		frappe.db.commit()
		path = lambda f: _res("File/" + f)
		moves = [
			self.send("Tara", "PUT", path(mine), attached_to_doctype=DT, attached_to_name=name),
			self.send("Tara", "PUT", path(other), attached_to_doctype=DT, attached_to_name=name, is_private=0),
			self.send("Tara", "POST", "/api/method/frappe.client.set_value", doctype="File", name=mine,
			          fieldname="attached_to_doctype", value=DT),
			self.send("Tara", "POST", "/api/method/frappe.client.insert",
			          doc={"doctype": "File", "file_name": "x.jpg", "attached_to_doctype": DT, "attached_to_name": name,
			               "is_private": 1, "content": "abc"}),
		]
		got = _http(moves)
		for c, g in zip(moves, got):
			self.assertGreaterEqual(g["status"], 400, "%s %s was accepted: %s" % (c["method"], c["path"], g["body"][:200]))
		self.assertEqual(frappe.db.count("File", {"attached_to_doctype": DT, "attached_to_name": name}), 1,
		                 "a second file was moved into the request")
		for f in (mine, other):
			self.assertFalse(frappe.db.get_value("File", f, "attached_to_doctype"))
		# the approver can still approve: exactly one private file
		self.assertEqual(W._approve(name)["status"], "Waived")

	def test_another_person_cannot_fetch_the_proof_file_by_its_address(self):
		name = self.raised()
		url = frappe.db.get_value("File", {"attached_to_doctype": DT, "attached_to_name": name}, "file_url")
		self.assertTrue(url.startswith("/private/files/"), url)
		who = ("Meena", "Kavita", "Sakshi", "Anil", "Nisha", "Tara", "Rohit", "Olga", None)
		got = dict(zip(who, _http([self.get(w, url) for w in who])))
		for w in ("Anil", "Nisha", "Tara", "Rohit", "Olga", None):
			self.assertNotEqual(got[w]["status"], 200, "%s fetched the proof file" % w)
		# the control: the person herself may fetch it, so the refusals above are not a broken route
		self.assertEqual(got["Meena"]["status"], 200, got["Meena"]["body"][:200])
		print("\nproof file by address, status per person: %s" % {k: v["status"] for k, v in got.items()})

	def test_the_file_list_follows_the_request_over_http(self):
		name = self.raised()
		who = self.READERS + self.OTHERS
		calls = [self.get(w, _res("File"), fields=["name", "file_name", "file_url"], limit_page_length=0,
		                  filters=[["attached_to_name", "=", name]]) for w in who]
		for w, g in zip(who, _http(calls)):
			rows = json.loads(g["body"]).get("data", []) if g["status"] == 200 else []
			self.assertEqual(bool(rows), w in ("Meena", "Kavita", "Sunil", "Sakshi", "Sam"), w)


# ── 3 · how many queries ─────────────────────────────────────────────────────

class _Queries:
	"""Count every SQL statement, and the ones that name the waiver table."""

	def __enter__(self):
		self.db, self.n, self.waiver = frappe.local.db, 0, 0
		real = self.db.sql

		def counting(query, *a, **k):
			self.n += 1
			if aw.DOCTYPE in str(query):
				self.waiver += 1
			return real(query, *a, **k)
		self.db.sql = counting
		return self

	def __exit__(self, *exc):
		del self.db.sql


class TestHowManyQueries(Qa):
	def _month(self):
		base._work(self.meena["emp"], red_days=3, normal_days=base.DAYS - 4)
		frappe.db.delete("Attendance", {"employee": self.meena["emp"], "attendance_date": W.DAY})
		frappe.db.delete("Employee Checkin", {"employee": self.meena["emp"], "time": ("between", [W.DAY, add_days(W.DAY, 1)])})
		self.att = W._charged_day(self.meena["emp"])
		return frappe.get_all("Attendance", filters={"employee": self.meena["emp"], "docstatus": 1},
		                      fields=["*"], order_by="attendance_date")

	def _judge_all(self, rows):
		ctx = prepare(rule_set_for(COMPANY), START, END, employee=self.meena["emp"])
		return [judge(r, ctx) for r in rows]

	def test_reading_waivers_inside_judge_costs_one_query_for_the_month_not_one_per_day(self):
		rows = self._month()
		self.assertEqual(len(rows), base.DAYS)
		with _Queries() as none:
			self._judge_all(rows)
		name = self.raised()
		W._approve(name)
		with _Queries() as one:
			self._judge_all(rows)
		with _Queries() as off, mock.patch("alvoraa_portal.payroll_rules_apply._apply_waiver", lambda v, *a: v):
			self._judge_all(rows)
		print("\nAC-8 judge over %d days: waiver-table queries %d (no waiver) / %d (one waiver); all queries %d / %d / %d without the read"
		      % (len(rows), none.waiver, one.waiver, none.n, one.n, off.n))
		self.assertEqual((none.waiver, one.waiver), (1, 1))
		self.assertLessEqual(none.n - off.n, 2)
		self.assertLessEqual(one.n - off.n, 2)

	def test_a_reprocess_preview_reads_waivers_once_however_many_people(self):
		people = [self.meena["emp"]] + [_employee("Q%dW188" % i, grade=JUNIOR) for i in range(5)]
		for emp in people[1:]:
			base._work(emp, red_days=1, normal_days=2)
		counts = {}
		for size in (1, 6):
			with _Queries() as q:
				payroll_reprocess.preview(COMPANY, str(START), str(add_days(START, 2)), people[:size])
			counts[size] = (q.waiver, q.n)
		base._wipe(*people[1:])
		print("\nOPS reprocess preview: waiver-table queries / all queries: 1 person %s, 6 people %s" % (counts[1], counts[6]))
		self.assertEqual((counts[1][0], counts[6][0]), (1, 1))


# ── 6 · the engineer's stated differences ────────────────────────────────────

class TestTheEngineersStatedDifferences(Qa):
	def test_a_stored_row_that_is_out_of_step_does_not_stop_an_approval_the_live_judge_agrees_with(self):
		name = self.raised()
		frappe.db.set_value("Attendance", self.att, {"alvoraa_reds": 0, "alvoraa_slab_quarters": 0})   # a stale stored row
		W._open(self.p["Kavita"]["user"], name)
		self.assertEqual(W._decide(self.p["Kavita"]["user"], name)["status"], "Waived")
		self.assertEqual(W._marks(self.att), (0, 0, 0))

	def _failing_save(self):
		real_save = frappe.model.document.Document.save

		def failing(doc, *a, **k):
			if doc.doctype == "Salary Slip":
				raise frappe.ValidationError("simulated slip failure")
			return real_save(doc, *a, **k)
		return mock.patch.object(frappe.model.document.Document, "save", failing)

	def _stale_draft(self, emp=None):
		"""A draft slip saved BEFORE the approval, and an approval whose refresh of that draft failed."""
		emp = emp or self.meena["emp"]
		base._work(emp, red_days=0, normal_days=base.DAYS - 1)
		slip = _slip(emp).name
		before = frappe.db.get_value("Salary Slip", slip, ["payment_days", "net_pay"], as_dict=True)
		name = self.raised()
		W._open(self.p["Kavita"]["user"], name)
		logged = frappe.db.count("Error Log", {"method": ("like", "Slip %not refreshed%")})
		with self._failing_save():
			self.assertEqual(W._decide(self.p["Kavita"]["user"], name)["status"], "Waived")
		self.assertGreater(frappe.db.count("Error Log", {"method": ("like", "Slip %not refreshed%")}), logged)
		self.assertEqual(frappe.db.get_value("Salary Slip", slip, ["payment_days", "net_pay"], as_dict=True), before,
		                 "the failed refresh must leave the draft as it was, not half written")
		return slip, name, before

	def _submit(self, slip):
		doc = frappe.get_doc("Salary Slip", slip)
		doc.flags.ignore_permissions = True
		doc.submit()
		return frappe.db.get_value("Salary Slip", slip, ["docstatus", "payment_days"], as_dict=True)

	def test_a_draft_that_was_not_refreshed_after_an_approval_is_refused_at_submit_with_the_way_out(self):
		slip, name, before = self._stale_draft()
		with self.assertRaises(frappe.ValidationError) as cm:
			self._submit(slip)
		msg = " ".join(m for m in (str(cm.exception), *[frappe.parse_json(x).get("message", "") for x in frappe.local.message_log])
		               if m)
		self.assertIn("waive-off", msg)
		self.assertIn("save", msg.lower())
		self.assertEqual(frappe.db.get_value("Salary Slip", slip, "docstatus"), 0)

	def test_after_hr_saves_the_draft_again_it_submits_and_pays_the_waived_figure(self):
		slip, name, before = self._stale_draft()
		doc = frappe.get_doc("Salary Slip", slip)
		doc.flags.ignore_permissions = True
		doc.save()
		got = self._submit(slip)
		want = payroll_slip.month_summary(self.meena["emp"], COMPANY, START, END).paid_days
		self.assertEqual(got.docstatus, 1)
		self.assertEqual(flt(got.payment_days, 3), flt(want, 3), "slip paid %s, the waived figure is %s" % (got.payment_days, want))
		self.assertNotEqual(flt(got.payment_days, 3), flt(before.payment_days, 3), "the refresh changed nothing: a weak case")

	def test_a_draft_saved_after_the_approval_submits_at_the_waived_figure(self):
		base._work(self.meena["emp"], red_days=0, normal_days=base.DAYS - 1)
		name = self.raised()
		W._approve(name)
		slip = _slip(self.meena["emp"]).name                      # no draft existed at the approval: nothing to refresh
		got = self._submit(slip)
		want = payroll_slip.month_summary(self.meena["emp"], COMPANY, START, END).paid_days
		self.assertEqual((got.docstatus, flt(got.payment_days, 3)), (1, flt(want, 3)))

	def test_no_waiver_or_a_declined_one_leaves_the_submit_untouched(self):
		base._work(self.meena["emp"], red_days=0, normal_days=base.DAYS - 1)
		slip = _slip(self.meena["emp"]).name
		name = self.raised()
		W._open(self.p["Kavita"]["user"], name)
		W._decide(self.p["Kavita"]["user"], name, 0, "The photo does not show the road")
		self.assertEqual(self._submit(slip).docstatus, 1)

	def test_in_a_bulk_run_the_stale_slip_is_refused_and_the_others_still_submit(self):
		from unittest.mock import MagicMock

		from hrms.payroll.doctype.payroll_entry.payroll_entry import submit_salary_slips_for_employees

		tara = self.p["Tara"]["emp"]
		base._work(tara, red_days=0, normal_days=base.DAYS)
		other = _slip(tara).name
		stale, name, before = self._stale_draft()
		submit_salary_slips_for_employees(MagicMock(), [[stale], [other]], publish_progress=False)
		self.assertEqual(frappe.db.get_value("Salary Slip", other, "docstatus"), 1)
		self.assertEqual(frappe.db.get_value("Salary Slip", stale, "docstatus"), 0, "the stale slip stays a draft")

	def test_the_check_costs_one_query_on_the_waiver_table_per_slip_and_none_without_a_rule_set(self):
		base._work(self.meena["emp"], red_days=0, normal_days=base.DAYS - 1)
		slip = _slip(self.meena["emp"]).name
		doc = frappe.get_doc("Salary Slip", slip)
		doc.flags.ignore_permissions = True
		doc.save()                                                  # a saved draft: get_doc_before_save is read from it
		doc = frappe.get_doc("Salary Slip", slip)
		doc._doc_before_save = frappe.get_doc("Salary Slip", slip)     # what a real save sets, so the check reads a draft
		with _Queries() as q:
			payroll_slip.restore_draft_pay_before_submit(doc)
		print("\nslip submit check: waiver-table queries %d, all queries %d" % (q.waiver, q.n))
		self.assertEqual(q.waiver, 1)
		_switch(False)
		with _Queries() as off:
			payroll_slip.restore_draft_pay_before_submit(doc)
		self.assertEqual(off.waiver, 0)

	def test_administrator_passes_the_hook_but_not_the_rules_that_matter(self):
		name = self.raised()
		fid = frappe.db.get_value("File", {"attached_to_doctype": DT, "attached_to_name": name}, "name")
		frappe.set_user("Administrator")
		self.assertTrue(frappe.has_permission(DT, "read", doc=name))                    # the engineer's stated gap
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
			frappe.delete_doc(DT, name)
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
			aw.decide_waiver(name=name, approve=1)
		d = frappe.get_doc(DT, name)
		d.reason = "edited by Administrator"
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
			d.save()
		# a System Manager is a person and is held by the hook
		frappe.set_user(self.p["Sam"]["user"])
		with self.assertRaises(frappe.PermissionError):
			frappe.delete_doc("File", fid)
		frappe.set_user("Administrator")
		self.assertTrue(frappe.db.exists("File", fid))

	def test_administrator_can_still_delete_a_bound_proof_accepted_by_the_owner(self):
		"""Accepted by the owner, 19 Dec 2026. SEC-8 says nobody, but Frappe lets Administrator past every
		has_permission hook, and an on_trash hook is too late (File deletes the disk file first). This pins the
		accepted behaviour: if it changes, this test says so."""
		name = self.raised()
		fid = frappe.db.get_value("File", {"attached_to_doctype": DT, "attached_to_name": name}, "name")
		frappe.set_user("Administrator")
		frappe.delete_doc("File", fid)
		self.assertFalse(frappe.db.exists("File", fid))


# ── 7 · the slip and the cut-off day ─────────────────────────────────────────

class TestTheSlipInterplay(Qa):
	def test_the_last_day_to_ask_is_allowed_and_the_day_after_is_refused(self):
		since = (frappe.utils.getdate(nowdate()) - W.DAY).days            # today is DAY + since
		frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, since)
		name = self.raised()                                              # cut-off is today: allowed
		self.assertEqual(str(frappe.db.get_value(DT, name, "cutoff_date")), nowdate())
		W._open(self.p["Kavita"]["user"], name)
		self.assertEqual(W._decide(self.p["Kavita"]["user"], name)["status"], "Waived")        # and decided today
		frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, max(since - 1, 1))
		other = W._charged_day(self.meena["emp"], W.DAY2)
		self.assertTrue(other)
		frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, since - 2)               # one day too few for DAY2
		self.assertIn("last day to ask", self.refused(W._raise, self.meena["user"], self.meena["emp"], day=W.DAY2))

	def test_the_boundary_of_the_setting_one_and_thirty_one_work_and_a_stored_bad_value_stops_the_raise(self):
		for value, want in ((1, 1), (31, 31), (0, 10)):
			frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, value)
			self.assertEqual(aw.waive_days(COMPANY), want, value)
		for bad in (32, -1, 400):
			frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, bad)
			self.assertIn("not valid", self.refused(W._raise, self.meena["user"], self.meena["emp"]), bad)
		self.assertEqual(self.rows(), [])

	def test_a_cancelled_slip_does_not_make_the_month_paid(self):
		base._work(self.meena["emp"], red_days=0, normal_days=base.DAYS - 1)
		slip = _slip(self.meena["emp"])
		slip.flags.ignore_permissions = True
		slip.submit()
		self.assertIn("already worked out", self.refused(W._raise, self.meena["user"], self.meena["emp"]))
		slip.cancel()
		self.assertTrue(self.raised())

	def test_a_slip_submitted_after_the_ask_makes_the_approval_a_pay_worked_out_answer_and_nothing_is_waived(self):
		base._work(self.meena["emp"], red_days=0, normal_days=base.DAYS - 1)
		name = self.raised()
		W._open(self.p["Kavita"]["user"], name)
		slip = _slip(self.meena["emp"])
		slip.flags.ignore_permissions = True
		slip.submit()
		self.assertEqual(W._decide(self.p["Kavita"]["user"], name)["status"], "Pay Worked Out")
		self.assertEqual(W._marks(self.att), (1, 2, 0))
		self.assertEqual(frappe.db.get_value("Salary Slip", slip.name, "docstatus"), 1)
		# the submitted slip is untouched by the later approval
		self.assertEqual(flt(frappe.db.get_value("Salary Slip", slip.name, "payment_days"), 3), flt(slip.payment_days, 3))


# ── persona gaps the engineer's file does not hold ───────────────────────────

class TestPersonasAndRevocations(Qa):
	def test_an_employee_who_left_with_a_session_open_loses_the_request_he_raised_himself(self):
		name = self.raised()
		frappe.db.set_value("Employee", self.meena["emp"], "status", "Left")
		try:
			frappe.set_user(self.meena["user"])
			readable = frappe.has_permission(DT, "read", doc=name)
			frappe.set_user("Administrator")
			self.assertFalse(readable, "a Left employee can still read the request she raised (SEC-9, A15)")
			self.refused(W._as, self.meena["user"], aw.waivers, name=name)
			self.refused(W._open, self.meena["user"], name)
		finally:
			frappe.set_user("Administrator")
			frappe.db.set_value("Employee", self.meena["emp"], "status", "Active")

	def test_a_manager_who_left_loses_the_request_he_raised_in_the_list_too(self):
		name = W._raise(self.p["Anil"]["user"], self.meena["emp"])["name"]
		self.assertEqual(W._as(self.p["Anil"]["user"], aw.waivers, name=name)["name"], name)    # control: he reads it
		frappe.db.set_value("Employee", self.p["Anil"]["emp"], "status", "Left")
		try:
			frappe.set_user(self.p["Anil"]["user"])
			listed = frappe.get_list(DT, pluck="name")
			readable = frappe.has_permission(DT, "read", doc=name)
			frappe.set_user("Administrator")
			self.assertEqual((listed, readable), ([], False))
			self.refused(W._open, self.p["Anil"]["user"], name)
		finally:
			frappe.set_user("Administrator")
			frappe.db.set_value("Employee", self.p["Anil"]["emp"], "status", "Active")

	def test_approving_a_day_hr_confirmed_does_not_put_it_back_to_held_on_the_stored_row(self):
		# S1: one punch, HR confirmed the out time at 13:00. The day is charged; a waive-off removes the charge.
		out = frappe.get_all("Employee Checkin", filters={"employee": self.meena["emp"]}, order_by="time desc",
		                     pluck="name", limit=1)
		frappe.db.delete("Employee Checkin", {"name": out[0]})
		frappe.db.set_value("Attendance", self.att, {"alvoraa_held_confirmed": 1, "alvoraa_confirmed_out_time": "13:00:00"})
		name = self.raised()
		W._approve(name)
		row = frappe.db.get_value("Attendance", self.att, ["alvoraa_held", "alvoraa_reds", "alvoraa_slab_quarters"], as_dict=True)
		self.assertEqual((row.alvoraa_held, row.alvoraa_reds, row.alvoraa_slab_quarters), (0, 0, 0))

	def test_an_approver_whose_role_is_taken_away_after_opening_the_file_cannot_decide(self):
		name = self.raised()
		kav = self.p["Kavita"]["user"]
		W._open(kav, name)
		user = frappe.get_doc("User", kav)
		user.remove_roles(aw.ROLE)
		frappe.clear_cache(user=kav)
		try:
			self.refused(W._decide, kav, name)
			self.assertEqual(frappe.db.get_value(DT, name, "status"), "Waiting")
		finally:
			user.add_roles(aw.ROLE)
			frappe.clear_cache(user=kav)

	def test_the_raise_is_refused_to_each_of_the_three_raisers_when_the_company_has_no_enabled_rule_set(self):
		_switch(False)
		for who, emp in (("Meena", self.meena["emp"]), ("Anil", self.meena["emp"]), ("Sakshi", self.meena["emp"])):
			self.refused(W._raise, self.p[who]["user"], emp)
		self.assertEqual(self.rows(), [])

	def test_a_manager_with_no_company_users_holding_the_role_cannot_raise(self):
		holders = [self.p[w]["user"] for w in ("Kavita", "Sunil")]
		users = [frappe.get_doc("User", u) for u in holders]
		for u in users:
			u.remove_roles(aw.ROLE)
			frappe.clear_cache(user=u.name)
		try:
			for who in ("Meena", "Anil", "Sakshi"):
				self.refused(W._raise, self.p[who]["user"], self.meena["emp"])
			self.assertEqual(self.rows(), [])
		finally:
			for u in users:
				u.add_roles(aw.ROLE)
				frappe.clear_cache(user=u.name)

	def test_the_approver_list_costs_the_same_with_one_row_and_with_sixty(self):
		"""AC-43. The list is now the Inbox part `waiver_requests` (the screen asks for 5 rows, then more)."""
		from alvoraa_portal import inbox_api

		def part():
			frappe.set_user(self.p["Kavita"]["user"])
			try:
				return [p for p in inbox_api.get_inbox()["parts"] if p["key"] == "waiver_requests"][0]
			finally:
				frappe.set_user("Administrator")
		deadline = add_days(nowdate(), 5)
		W._stored_request(employee=self.meena["emp"], attendance_date=add_days(W.DAY, -40), cutoff_date=deadline,
		                  raised_by=self.p["Anil"]["user"], raised_as="Manager")
		part()                                           # warm the caches: the first call of a session pays for roles and meta
		with _Queries() as one:
			small = part()
		for i in range(59):
			W._stored_request(employee=self.meena["emp"], attendance_date=add_days(W.DAY, -41 - i), cutoff_date=deadline,
			                  raised_by=self.p["Anil"]["user"], raised_as="Manager")
		part()
		with _Queries() as many:
			big = part()
		size = len(json.dumps(big, default=str))
		print("\nAC-43 approver list: 1 row = %d queries, %d bytes; 60 rows = %d queries, %d bytes, %d rows sent, count %s, capped %s"
		      % (one.n, len(json.dumps(small, default=str)), many.n, size, len(big["rows"]), big["count"], big["capped"]))
		self.assertEqual(one.n, many.n)
		self.assertEqual(big["count"], 60)                     # the number is the whole list ...
		self.assertLessEqual(len(big["rows"]), 50)             # ... the rows sent are one page of at most 50
		self.assertLess(size, 16000)

	def test_the_approver_list_never_shows_another_company_and_a_non_approver_gets_no_rows(self):
		from alvoraa_portal import inbox_api

		name = self.raised()

		def rows(who):
			frappe.set_user(self.p[who]["user"])
			try:
				return [r["name"] for p in inbox_api.get_inbox()["parts"] if p["key"] == "waiver_requests" for r in p["rows"]]
			finally:
				frappe.set_user("Administrator")

		self.assertEqual(rows("Kavita"), [name])
		self.assertEqual(rows("Olga"), [])          # an approver of ANOTHER company sees none of it
		for who in ("Sakshi", "Sam", "Anil", "Tara", "Meena"):
			self.assertEqual(rows(who), [])


class TestNoLeakInLogsAndErrors(Qa):
	def test_a_refused_raise_and_a_refused_decision_carry_no_reason_file_name_or_file_address(self):
		name = self.raised()
		messages = [self.refused(W._decide, self.p["Kavita"]["user"], name),            # file not opened
		            self.refused(W._decide, self.p["Tara"]["user"], name),
		            self.refused(W._raise, self.meena["user"], self.meena["emp"])]       # a second request
		fname = frappe.db.get_value("File", {"attached_to_doctype": DT, "attached_to_name": name}, "file_name")
		for m in messages:
			self.assertNotIn(REASON, m)
			self.assertNotIn("/private/files", m)
			self.assertNotIn(fname or "no-file", m)

	def test_the_log_lines_of_every_move_hold_no_reason_name_or_file(self):
		lines = []
		real = aw.log_line

		def spy(op, name, outcome="ok"):
			lines.append((op, name, outcome))
			return real(op, name, outcome)
		with mock.patch.object(aw, "log_line", spy):
			name = self.raised()
			W._approve(name)
		self.assertTrue(lines)
		for op, nm, outcome in lines:
			self.assertRegex(" ".join((op, nm, outcome)), r"^[a-z\- ]+ WVR-\d+ [a-z\-]+$")


class TestRetentionAndMoves(Qa):
	def test_the_orphan_sweep_takes_an_old_unbound_waiver_upload_and_never_a_bound_proof(self):
		from frappe.utils import add_to_date, now

		from alvoraa_portal import expense_evidence

		name = self.raised()
		bound = frappe.db.get_value("File", {"attached_to_doctype": DT, "attached_to_name": name}, "name")
		old = W._upload(self.meena["user"])
		young = W._upload(self.meena["user"])
		for f in (old, bound):
			frappe.db.set_value("File", f, "creation", add_to_date(now(), hours=-30), update_modified=False)
		expense_evidence.sweep_orphans()
		self.assertFalse(frappe.db.exists("File", old))
		self.assertTrue(frappe.db.exists("File", young), "a file younger than two hours must survive")
		self.assertTrue(frappe.db.exists("File", bound), "a bound proof must never be swept")

	def test_a_person_who_moves_to_another_company_closes_the_request_for_the_old_approver(self):
		name = self.raised()
		W._open(self.p["Kavita"]["user"], name)
		frappe.db.set_value("Employee", self.meena["emp"], "company", W.OTHER_COMPANY)
		try:
			self.assertIn("closed on", self.refused(W._decide, self.p["Kavita"]["user"], name))
			self.assertEqual(frappe.db.get_value(DT, name, "status"), "Waiting")
		finally:
			frappe.db.set_value("Employee", self.meena["emp"], "company", COMPANY)
