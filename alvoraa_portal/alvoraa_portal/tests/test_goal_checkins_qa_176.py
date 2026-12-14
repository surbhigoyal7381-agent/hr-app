"""Slice 176 (test step): the gaps the engineer's own file left, and the doors over real HTTP.

Two kinds of test live here:
  * TestOverHttp: every request goes through Frappe's WSGI application as a signed-in browser would send it
    (SEC-1, SEC-2, SEC-6, PRIV-2, OPS-9, AC-71, AC-75). An in-process call skips the method check, the CSRF check,
    the hooks and the response headers, so a missing `methods=["POST"]` or a lost header would pass every in-process test.
  * TestStories: acceptance criteria that had no test of their own (named in each test).

Synthetic people only, from the engineer's Base fixture (two Companies, a chain, HR of each company, a CXO with no HR
role, a leaver). Passwords are generated per run. Nothing here depends on `throttle_user_limit` in test_site's config
(it is only needed so the many User fixtures are not throttled; see the test report).
"""

import json
import os
import re
import unittest
from unittest import mock

from werkzeug.test import Client

import frappe
from frappe.app import application
from frappe.utils import add_days, getdate, nowdate
from frappe.utils.password import update_password

from alvoraa_portal import goal_checkins as gc
from alvoraa_portal.tests import test_goal_checkins as t
from alvoraa_portal.tests.test_portal_security_010 import _employee, _user

DT = t.DT
HERE = t.HERE
M = "/api/method/alvoraa_portal.goal_checkins."
WORDS = "ZZ-176-QA private words"
SENDER = "frappe.desk.doctype.notification_log.notification_log.send_notification_email"


def _endpoints():
	"""Every whitelisted function in goal_checkins.py, read from the source so a new one cannot hide."""
	import ast

	tree = ast.parse(open(os.path.join(HERE, "..", "goal_checkins.py")).read())
	out = {}
	for node in tree.body:
		if isinstance(node, ast.FunctionDef):
			for d in node.decorator_list:
				if "whitelist" in ast.unparse(d):
					out[node.name] = ast.unparse(d)
	return out


class TestOverHttp(t.Base):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.u["nobody"] = _user("gci.nobody", ("Employee",))  # a login with no Employee record
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		self.site = frappe.local.site
		self.host = {"Host": self.site}
		self.pw = frappe.generate_hash(length=16)
		for login in self.u.values():
			update_password(login, self.pw)
			frappe.db.set_value("User", login, "last_password_reset_date", nowdate())
		frappe.db.commit()
		self.send(rows=[dict(r, note=WORDS) for r in t._rows(self.goals)])
		self.note = self.rows()[0].name
		self.log = frappe.get_site_path("logs", "security.log")

	def tearDown(self):
		frappe.init(site=self.site)
		frappe.connect()
		frappe.set_user("Administrator")
		super().tearDown()

	# --- helpers -------------------------------------------------------------
	def back(self):
		"""The WSGI application tears the request down; put this test's state back and see what it committed."""
		frappe.init(site=self.site)
		frappe.connect()
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def client_for(self, who):
		client = Client(application)
		if who:
			r = client.post("/api/method/login", headers=self.host, data={"usr": self.u[who], "pwd": self.pw})
			self.assertEqual(
				r.status_code, 200, "the login must work or every refusal below is meaningless: " + who
			)
		return client

	def token(self, client):
		def live_token():
			frappe.local.session.data.csrf_token = frappe.generate_hash()
			frappe.local.session_obj.update(force=True)

		with mock.patch("frappe.sessions.generate_csrf_token", live_token):
			html = client.get("/hrms-employee", headers=self.host).get_data(as_text=True)
		found = re.search(r'csrf_token\s*=\s*"([^"]+)"', html)
		self.assertTrue(
			found and found.group(1) not in ("None", "fetch"), "the page must hand out a real token"
		)
		return found.group(1)

	def post(self, who, fn, **data):
		"""A POST the way the portal sends it (gpFetch posts every call that has arguments), with the CSRF token."""
		client = self.client_for(who)
		return client.post(
			M + fn, headers=dict(self.host, **{"X-Frappe-CSRF-Token": self.token(client)}), data=data
		)

	def get(self, who, fn, **q):
		return self.client_for(who).get(M + fn, headers=self.host, query_string=q)

	def body(self, r):
		return r.get_data(as_text=True)

	def log_size(self):
		return os.path.getsize(self.log) if os.path.exists(self.log) else 0

	def log_since(self, size):
		"""What was written to security.log after `size`. The log rotates at about 100 KB: if it is now shorter than it was,
		the lines written before the turn-over are at the end of security.log.1 and the rest is in the new file."""
		rotated = (
			os.path.exists(self.log) and os.path.getsize(self.log) < size and os.path.exists(self.log + ".1")
		)
		text = ""
		if rotated:
			with open(self.log + ".1") as fh:
				fh.seek(size)
				text = fh.read()
			size = 0
		with open(self.log) as fh:
			fh.seek(size)
			return text + fh.read()

	# --- AC-75 / SEC-6: no session, no guest door ------------------------------
	def test_ac75_every_endpoint_refuses_a_request_with_no_session_and_none_is_allow_guest(self):
		names = _endpoints()
		self.assertGreaterEqual(len(names), 10, "the endpoint list must be read from the source, not empty")
		for name, deco in names.items():
			self.assertNotIn("allow_guest", deco, name)
			self.assertNotIn(
				"alvoraa_portal.goal_checkins." + name,
				[
					getattr(f, "__module__", "") + "." + getattr(f, "__name__", "")
					for f in (frappe.guest_methods or [])
				],
			)
		client = Client(application)
		for name, deco in names.items():
			r = (client.post if "POST" in deco else client.get)(M + name, headers=self.host)
			self.assertEqual(r.status_code, 403, name + " without a session: " + self.body(r)[:120])
		# control: the same URL works for a signed-in person, so 403 above was the missing session
		self.assertEqual(self.get("asha", "get_checkin_form").status_code, 200)
		self.back()

	# --- AC-71 / SEC-2: the matrix, over HTTP, on the payload -------------------
	def test_ac71_the_history_matrix_over_http_asserts_the_payload(self):
		may = {"asha": True, "ravi": True, "hra": True, "hru": True}
		never = ["skip", "imran", "sunil", "hrb", "sm", "bnoman", "leaver", "nobody"]
		for who in list(may) + never:
			size = self.log_size()
			r = self.post(who, "get_history", employee=self.e["asha"])
			if may.get(who):
				self.assertEqual(r.status_code, 200, who)
				self.assertIn(WORDS, self.body(r), who)
			else:
				self.assertEqual(r.status_code, 403, who)
				self.assertNotIn(WORDS, self.body(r), who)
				logged = self.log_since(size)
				self.assertIn(
					"goal_checkins.get_history", logged, who + ": a refusal is a line in the log file"
				)
				self.assertNotIn(WORDS, logged, who + ": a log line never carries the words (OPS-10)")
		self.assertEqual(
			Client(application)
			.post(M + "get_history", headers=self.host, data={"employee": self.e["asha"]})
			.status_code,
			403,
		)  # Guest
		self.back()

	def test_ac71_a_leaver_and_a_leavers_manager_over_http(self):
		self.assertEqual(
			self.post("ravi", "get_history", employee=self.e["asha"]).status_code, 200
		)  # control
		frappe.db.set_value("Employee", self.e["asha"], "status", "Left")
		frappe.db.commit()
		self.assertEqual(self.post("ravi", "get_history", employee=self.e["asha"]).status_code, 403)
		self.assertEqual(self.post("asha", "get_history", employee=self.e["asha"]).status_code, 403)
		r = self.post("hra", "get_history", employee=self.e["asha"])
		self.assertEqual(r.status_code, 200)  # HR in scope can still read a leaver (AC-89)
		self.assertIn(WORDS, self.body(r))
		self.back()
		frappe.db.set_value("Employee", self.e["asha"], "status", "Active")
		frappe.db.commit()

	def test_ac48_nobody_but_the_current_manager_can_reply_over_http(self):
		client_for = {}
		for who in ("asha", "hra", "hru", "skip", "imran", "sunil", "hrb", "sm", "nobody"):
			client_for[who] = self.client_for(who)
		for who, client in client_for.items():
			size = self.log_size()
			r = client.post(
				M + "send_reply",
				headers=dict(self.host, **{"X-Frappe-CSRF-Token": self.token(client)}),
				data={"checkin": self.note, "text": "from " + who},
			)
			self.assertNotEqual(r.status_code, 200, who)
			self.assertIn(
				"goal_checkins.send_reply", self.log_since(size), who + ": the refusal is in the log file"
			) if who != "nobody" else None
		self.back()
		self.assertIsNone(frappe.db.get_value(DT, self.note, "replied_on"), "nobody stamped the note")
		# control: the current manager, same URL, same payload shape
		ravi = self.client_for("ravi")
		r = ravi.post(
			M + "send_reply",
			headers=dict(self.host, **{"X-Frappe-CSRF-Token": self.token(ravi)}),
			data={
				"checkin": self.note,
				"text": "Well done",
				"replied_by": self.u["asha"],
				"replied_on": "2001-01-01",
			},
		)
		self.assertEqual(r.status_code, 200, self.body(r)[:200])
		self.back()
		row = frappe.db.get_value(DT, self.note, ["reply_text", "replied_by", "replied_on"], as_dict=True)
		self.assertEqual((row.reply_text, row.replied_by), ("Well done", self.u["ravi"]))  # AC-49
		self.assertGreater(str(row.replied_on)[:4], "2001")

	def test_ac75_a_get_cannot_send_or_reply(self):
		for who, fn, q in (
			("asha", "send_checkin", {"rows": "[]", "client_key": "abcdefgh12"}),
			("ravi", "send_reply", {"checkin": self.note, "seen": 1}),
			("hra", "save_checkin_settings", {"company": self.co_a, "rhythm": "Weekly"}),
			("asha", "mark_replies_read", {"goal": self.goals[0]}),
		):
			r = self.get(who, fn, **q)
			self.assertIn(r.status_code, (403, 405), fn)
		self.back()
		self.assertIsNone(frappe.db.get_value(DT, self.note, "replied_on"))
		self.assertEqual(frappe.db.get_value("Company", self.co_a, gc.RHYTHM), "Monthly")

	def test_ac75_a_post_without_the_csrf_token_is_refused(self):
		client = self.client_for("ravi")
		self.token(client)
		r = client.post(M + "send_reply", headers=self.host, data={"checkin": self.note, "seen": 1})
		self.assertNotEqual(r.status_code, 200)
		self.back()
		self.assertIsNone(frappe.db.get_value(DT, self.note, "replied_on"))

	# --- PRIV-2 / SEC-2: the HR page, over HTTP --------------------------------
	def test_priv2_the_hr_page_over_http_carries_names_only(self):
		for who in ("hra", "hru"):
			r = self.get(who, "hr_checkins", company=self.co_a, filter="waiting")
			self.assertEqual(r.status_code, 200, who)
			text = self.body(r)
			self.assertNotIn(WORDS, text)
			msg = json.loads(text)["message"]
			self.assertEqual(set(msg["list"]["rows"][0]), {"employee", "employee_name", "notes", "days"})
			for card in msg["cards"]:
				self.assertEqual(set(card), {"company", "label", "rhythm", "due_date", "people", "counts"})
				self.assertTrue(set(card["counts"]) <= {"not_checked", "waiting", "no_manager", "checked_in"})
			for banned in ('"note"', "completion_pct", "trajectory", "reply_text", "outlook"):
				self.assertNotIn(banned, text)
		for who in ("sm", "asha", "ravi", "skip", "nobody"):
			size = self.log_size()
			r = self.get(who, "hr_checkins")
			self.assertEqual(r.status_code, 403, who + " must be refused the HR page (AC-67)")
			if who != "nobody":
				self.assertIn("goal_checkins.hr_checkins", self.log_since(size), who)
		# HR of B must not read A's people, and sees none of A's counts
		r = self.get("hrb", "hr_checkins", company=self.co_a, filter="waiting")
		self.assertEqual(r.status_code, 403)
		r = self.get("hrb", "hr_checkins")
		self.assertEqual([c["company"] for c in json.loads(self.body(r))["message"]["cards"]], [self.co_b])
		self.back()

	def test_ac64_ac66_an_hr_open_writes_one_log_row_a_peer_hr_cannot_list_it_and_a_manager_writes_none(self):
		self.assertEqual(self.post("ravi", "get_history", employee=self.e["asha"]).status_code, 200)
		self.assertEqual(self.post("asha", "get_history", employee=self.e["asha"]).status_code, 200)
		self.back()
		self.assertEqual(frappe.db.count(gc.LOG, {"source": gc.LOG_SOURCE}), 0)
		for _ in range(2):
			self.assertEqual(self.post("hra", "get_history", employee=self.e["asha"]).status_code, 200)
		self.back()
		rows = frappe.get_all(gc.LOG, filters={"source": gc.LOG_SOURCE}, fields=["*"])
		self.assertEqual(len(rows), 1)
		r = rows[0]
		self.assertEqual(
			(r.employee, r.employee_name, r.company, r.viewed_by, r.viewed_on_date.isoformat()),
			(
				self.e["asha"],
				frappe.db.get_value("Employee", self.e["asha"], "employee_name"),
				self.co_a,
				self.u["hra"],
				nowdate(),
			),
		)
		self.assertTrue(r.viewed_at)
		self.assertNotIn(WORDS, json.dumps(rows, default=str))
		# HR of company B opens a company B person's history; HR of A must not be able to list that row (AC-66)
		g = t._goal(self.e["bnoman"], "GCI b goal")
		frappe.db.commit()
		self.assertEqual(self.post("hrb", "get_history", employee=self.e["bnoman"]).status_code, 200)
		self.back()
		self.assertEqual(
			frappe.db.count(gc.LOG, {"source": gc.LOG_SOURCE, "company": self.co_b}),
			1,
			"control: B's row exists",
		)
		client = self.client_for("hra")
		r = client.get(
			"/api/resource/Alvoraa Photo Access Log",
			headers=self.host,
			query_string={
				"fields": '["name","company","employee"]',
				"filters": json.dumps([["source", "=", gc.LOG_SOURCE]]),
			},
		)
		text = self.body(r)
		self.assertNotIn(
			self.e["bnoman"], text, "HR of A listed a row about a company B person: " + text[:300]
		)
		self.back()
		frappe.db.delete("Individual Goal", {"name": g})
		frappe.db.commit()

	def test_priv1_an_hr_read_by_get_is_logged_too_or_refused(self):
		# the endpoint is POST-only, so a GET cannot read notes and lose the audit row to Frappe's GET rollback
		r = self.get("hra", "get_history", employee=self.e["asha"])
		self.back()
		self.assertIn(r.status_code, (403, 405))  # Frappe answers a wrong method with 403
		self.assertNotIn(WORDS, self.body(r))
		self.assertEqual(frappe.db.count(gc.LOG, {"source": gc.LOG_SOURCE, "employee": self.e["asha"]}), 0)

	# --- SEC-1 / ALV-663: Desk and REST stay closed ----------------------------
	def test_sec1_desk_and_rest_stay_closed_to_every_role_over_http(self):
		self.assertTrue(frappe.db.exists(DT, self.note), "control: the row exists")
		doors = [
			("GET", "/api/resource/Goal Check-In", {}),
			("GET", "/api/resource/Goal Check-In/" + self.note, {}),
			("GET", "/api/method/frappe.client.get_list", {"doctype": DT, "fields": '["name","note"]'}),
			("GET", "/api/method/frappe.client.get", {"doctype": DT, "name": self.note}),
			("GET", "/api/method/frappe.client.get_count", {"doctype": DT}),
			(
				"GET",
				"/api/method/frappe.desk.reportview.get",
				{"doctype": DT, "fields": '["`tabGoal Check-In`.`note`"]'},
			),
			("GET", "/api/method/frappe.desk.form.load.getdoc", {"doctype": DT, "name": self.note}),
		]
		for who in ("asha", "ravi", "imran", "hra", "hru", "sm"):
			client = self.client_for(who)
			control = client.get("/api/method/frappe.auth.get_logged_user", headers=self.host)
			self.assertEqual(control.status_code, 200, who + ": control, REST itself works for this person")
			for _verb, url, q in doors:
				r = client.get(url, headers=self.host, query_string=q)
				text = self.body(r)
				self.assertNotIn(WORDS, text, f"{who} read a note through {url}")
				try:
					data = json.loads(text)
				except ValueError:
					data = {}
				payload = data.get("data", data.get("message"))
				self.assertTrue(
					r.status_code in (403, 404) or payload in (None, [], 0, {}, {"keys": [], "values": []}),
					f"{who} got {r.status_code} from {url}: {text[:200]}",
				)
			token = self.token(client)
			w = client.post(
				"/api/resource/Goal Check-In",
				headers=dict(self.host, **{"X-Frappe-CSRF-Token": token}),
				data=json.dumps({"goal": self.goals[0], "employee": self.e["asha"], "note": "forged"}),
			)
			self.assertEqual(w.status_code, 403, who + " created a Goal Check-In over REST")
			d = client.delete(
				"/api/resource/Goal Check-In/" + self.note,
				headers=dict(self.host, **{"X-Frappe-CSRF-Token": token}),
			)
			self.assertNotEqual(d.status_code, 202, who)
		self.back()
		self.assertEqual(
			frappe.db.get_value(DT, self.note, "note"), WORDS, "nobody changed or deleted the note"
		)
		self.assertEqual(frappe.db.count(DT, {"note": "forged"}), 0)

	# --- OPS-9 / PRIV-3: a bell never carries words; "Alert" never emails -------
	def test_priv3_no_bell_carries_the_words_and_no_mail_is_queued_over_http(self):
		mails = frappe.db.count("Email Queue")
		ravi = self.client_for("ravi")
		r = ravi.post(
			M + "send_reply",
			headers=dict(self.host, **{"X-Frappe-CSRF-Token": self.token(ravi)}),
			data={"checkin": self.note, "text": WORDS + " reply"},
		)
		self.assertEqual(r.status_code, 200)
		self.back()
		for row in frappe.get_all(
			"Notification Log",
			filters={"document_type": DT},
			fields=["subject", "email_content", "description", "type", "document_name"],
		):
			self.assertNotIn("ZZ-176-QA", json.dumps(row, default=str))
			self.assertEqual(row.type, "Alert")
		self.assertTrue(
			frappe.db.count("Notification Log", {"document_type": DT}), "control: the send wrote a bell"
		)
		self.assertEqual(frappe.db.count("Email Queue"), mails)


class TestStories(t.Base):
	"""Acceptance criteria that had no test of their own."""

	def test_alert_bell_control_a_mailing_bell_would_reach_the_sender(self):
		"""The oracle behind 'no mail': Frappe's own sender is patched, and a bell of a mailing type DOES reach it, so
		'not called' for our bells means something. (Counting Email Queue alone was blind: a Mention bell added no row here.)"""
		frappe.db.delete(
			"Notification Settings", {"name": self.u["ravi"]}
		)  # no settings row: Frappe emails by default
		frappe.clear_document_cache("Notification Settings", self.u["ravi"])
		with mock.patch(SENDER) as sender:
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"type": "Mention",
					"for_user": self.u["ravi"],
					"subject": "control",
					"document_type": "User",
					"document_name": self.u["ravi"],
				}
			).insert(ignore_permissions=True)
		self.assertTrue(sender.called, "the oracle is blind: even a Mention bell did not reach the sender")
		frappe.db.rollback()

	def test_ac77_a_check_in_a_reply_and_the_job_queue_no_mail(self):
		before = frappe.db.count("Email Queue")
		with mock.patch(SENDER) as sender:
			self.send(rows=[dict(r, note="w") for r in t._rows(self.goals)])
			self.as_("ravi")
			gc.send_reply(self.rows()[0].name, text="ok")
			frappe.set_user("Administrator")
			due = getdate(nowdate()).replace(day=1)
			gc.run_company(self.co_a, today=due)
			frappe.db.sql(
				"update `tabGoal Check-In` set checkin_date = %s where employee = %s",
				(add_days(nowdate(), -9), self.e["asha"]),
			)
			gc.run_company(self.co_a, today=getdate(nowdate()))
		self.assertGreaterEqual(
			frappe.db.count("Notification Log", {"document_type": DT}), 2, "control: bells were written"
		)
		self.assertFalse(sender.called, "a check-in bell reached Frappe's mail sender")
		self.assertEqual(frappe.db.count("Email Queue"), before)

	def test_ac86_a_needs_help_check_in_gives_the_daily_at_risk_email_nothing_to_find(self):
		from alvoraa_goals import scheduled_jobs

		frappe.db.set_value("Employee", self.e["asha"], "company_email", "asha.qa176@example.com")
		for g in self.goals:  # a new goal starts "Off Track", which the daily job already mails about; start from a clean baseline
			frappe.db.set_value("Individual Goal", g, "trajectory", "On Track")
		frappe.db.commit()
		self.send(outlook="Needs Help", note="help")
		with mock.patch("frappe.sendmail") as sm:
			scheduled_jobs.send_progress_reminders()
		self.assertFalse([c for c in sm.call_args_list if "asha.qa176@example.com" in str(c)])
		# control: a goal that really is At Risk is found by the same job
		frappe.db.set_value("Individual Goal", self.goals[0], "trajectory", "At Risk")
		with mock.patch("frappe.sendmail") as sm:
			scheduled_jobs.send_progress_reminders()
		self.assertTrue([c for c in sm.call_args_list if "asha.qa176@example.com" in str(c)])
		frappe.db.set_value("Employee", self.e["asha"], "company_email", None)
		frappe.db.commit()

	def test_ac84_progress_and_trajectory_and_the_appraisal_stay_put_across_a_whole_send_and_reply(self):
		"""Rule D-A over the whole path: send, reply, history, bells, the job. The goal row is byte-for-byte the same."""
		frappe.db.set_value("Individual Goal", self.goals[0], {"progress_pct": 30, "trajectory": "On Track"})
		frappe.db.commit()
		cols = [
			"progress_pct",
			"trajectory",
			"actual_progress",
			"modified",
			"status",
			"docstatus",
			"target_value",
		]
		before = [frappe.db.get_value("Individual Goal", g, cols) for g in self.goals]
		self.send(pct=95, outlook="Needs Help", note="stuck")
		self.as_("ravi")
		gc.send_reply(self.rows()[0].name, text="ok")
		gc.get_history(self.e["asha"])
		frappe.set_user("Administrator")
		gc.run_company(self.co_a, today=getdate(nowdate()).replace(day=1))
		self.assertEqual([frappe.db.get_value("Individual Goal", g, cols) for g in self.goals], before)

	def test_ac2_old_rows_without_percent_or_outlook_load_as_blank(self):
		old = frappe.get_doc(
			{
				"doctype": DT,
				"goal": self.goals[0],
				"employee": self.e["asha"],
				"checkin_date": nowdate(),
				"note": "old one",
			}
		)
		old.insert(ignore_permissions=True)
		frappe.db.sql(
			"update `tabGoal Check-In` set trajectory = null, reply_owed = 0 where name = %s", old.name
		)  # a row from before the columns: completion_pct cannot be NULL, so it holds the column default 0 and no outlook
		frappe.db.commit()
		self.as_("asha")
		rows = gc.get_history(self.e["asha"])["rows"]
		self.assertEqual(
			[(r["completion_pct"], r["trajectory"], r["reply_owed"]) for r in rows if r["note"] == "old one"],
			[(None, "", 0)],
		)
		self.as_("hrb")
		self.refusal(gc.get_history, self.e["asha"])

	def test_ac17_ac20_ac56_no_manager_the_form_says_so_the_row_is_kept_and_history_names_nobody(self):
		frappe.db.set_value("Employee", self.e["asha"], "reports_to", None)
		frappe.db.commit()
		self.as_("asha")
		self.assertIsNone(gc.get_checkin_form()["manager"])
		res = self.send(note="needs a person")
		self.assertTrue(res["ok"])
		self.assertIsNone(res["manager"])
		rows = self.rows()
		self.assertEqual({(r.manager_at_write, r.reply_owed) for r in rows}, {(None, 1)})
		self.as_("asha")
		self.assertEqual({r["manager_then"] for r in gc.get_history(self.e["asha"])["rows"]}, {""})
		self.as_("hra")
		self.assertEqual(len(gc.get_history(self.e["asha"])["rows"]), 2)  # HR can read it
		self.as_("ravi")
		self.refusal(gc.get_history, self.e["asha"])

	def test_ac21_a_person_with_no_open_goals_has_no_form_no_card_and_no_bell(self):
		self.as_("imran")
		form = gc.get_checkin_form()
		self.assertEqual((form["goals"], form["due"]), ([], False))
		self.assertFalse(gc.get_checkin_home()["due"])
		frappe.set_user("Administrator")
		gc.run_company(self.co_a, today=getdate(nowdate()).replace(day=1))
		self.assertEqual(
			frappe.db.count("Notification Log", {"for_user": self.u["imran"], "document_type": DT}), 0
		)

	def test_ac22_ac27_the_home_card_follows_the_period_and_a_second_send_saves_a_second_set(self):
		self.as_("asha")
		home = gc.get_checkin_home()
		self.assertEqual((home["due"], home["checked_in"]), (True, False))
		self.assertEqual(home["next_due"], str(gc.next_due("Monthly")))
		self.send(note="first")
		self.as_("asha")
		home = gc.get_checkin_home()
		self.assertEqual((home["due"], home["checked_in"]), (False, True))
		self.assertTrue(gc.get_checkin_form()["checked_in"])
		self.send(note="second")
		self.assertEqual(len(self.rows()), 4)
		self.assertEqual({r.note for r in self.rows()}, {"first", "second"})

	def test_ac43_ac58_the_waiting_list_counts_the_covered_goals_and_flags_older_notes(self):
		third = t._goal(self.e["asha"], "GCI goal three")
		goals = [*self.goals, third]
		self.send(
			rows=[dict(r, note=("a real note" if i == 0 else "")) for i, r in enumerate(t._rows(goals))]
		)
		self.as_("ravi")
		w = gc.get_waiting()
		self.assertEqual(
			(w["notes"], w["people"], w["list"][0]["covered"], len(w["list"][0]["notes"])), (1, 1, 2, 1)
		)
		self.assertFalse(w["list"][0]["notes"][0]["before_you"])
		frappe.db.set_value("Employee", self.e["asha"], "reports_to", self.e["sunil"])  # manager changes
		self.assertEqual(gc.get_waiting()["notes"], 0, "the old manager's list drops her notes at once")
		self.as_("sunil")
		w = gc.get_waiting()
		self.assertEqual(w["notes"], 1)
		self.assertTrue(
			w["list"][0]["notes"][0]["before_you"], "the chip 'Written before you were her manager'"
		)
		gc.send_reply(w["list"][0]["notes"][0]["name"], text="I see it")  # may reply to older notes (AC-58)
		self.assertEqual(gc.get_waiting()["notes"], 0)

	def test_ac52_ac57_ac59_a_reply_reads_you_for_its_writer_and_the_change_of_manager_comes_from_the_rows_not_version(
		self,
	):
		self.send(note="note one")
		first = self.rows()
		frappe.db.sql(
			"update `tabGoal Check-In` set checkin_date = %s where employee = %s",
			(add_days(nowdate(), -40), self.e["asha"]),
		)
		self.as_("ravi")
		gc.send_reply(first[0].name, text="from Ravi")
		frappe.db.set_value("Employee", self.e["asha"], "reports_to", self.e["sunil"])
		self.send(note="note two")
		self.as_("sunil")
		calls = []
		real = frappe.db.sql
		with mock.patch.object(
			frappe.db, "sql", side_effect=lambda *a, **k: (calls.append(str(a[0])), real(*a, **k))[1]
		):
			h = gc.get_history(self.e["asha"])
		self.assertFalse([c for c in calls if "tabVersion" in c], "AC-59: no Version row is read")
		self.assertEqual(
			[m["name"] for m in h["managers"]],
			[
				frappe.db.get_value("Employee", self.e["ravi"], "employee_name"),
				frappe.db.get_value("Employee", self.e["sunil"], "employee_name"),
			],
		)
		self.assertLess(h["managers"][0]["first"], h["managers"][1]["first"])
		self.assertEqual(
			{r["replied_by"] for r in h["rows"] if r["reply_text"]},
			{frappe.db.get_value("Employee", self.e["ravi"], "employee_name")},
		)
		self.as_("ravi")
		self.refusal(gc.get_history, self.e["asha"])
		frappe.db.set_value("Employee", self.e["asha"], "reports_to", self.e["ravi"])
		self.assertEqual(
			{r["replied_by"] for r in gc.get_history(self.e["asha"])["rows"] if r["reply_text"]}, {"You"}
		)  # AC-57

	def test_ac59_the_marker_names_the_new_manager_before_they_have_written_anything(self):
		self.send(note="note one")
		frappe.db.set_value("Employee", self.e["asha"], "reports_to", self.e["sunil"])
		frappe.db.commit()
		self.as_("sunil")
		ravi = frappe.db.get_value("Employee", self.e["ravi"], "employee_name")
		sunil = frappe.db.get_value("Employee", self.e["sunil"], "employee_name")
		h = gc.get_history(self.e["asha"])
		self.assertEqual(
			[m["name"] for m in h["managers"]],
			[ravi, sunil],
			"the marker shows at once, with no note under the new manager",
		)
		self.assertEqual(h["managers"][1]["first"], "", "no date is invented for the new manager")
		gc.send_reply(h["rows"][0]["name"], text="seen, thanks")
		h = gc.get_history(self.e["asha"])
		self.assertEqual(
			h["managers"][1]["first"], nowdate(), "once they reply, the day of the first reply is on record"
		)
		frappe.db.set_value("Employee", self.e["asha"], "reports_to", self.e["ravi"])
		frappe.db.commit()

	def test_ac70_hr_home_carries_the_no_manager_count_for_the_hr_in_scope_only(self):
		g = t._goal(self.e["bnoman"], "GCI b goal 70")
		frappe.db.set_value("Employee", self.e["bnoman"], "reports_to", None)
		frappe.get_doc(
			{
				"doctype": DT,
				"goal": g,
				"employee": self.e["bnoman"],
				"checkin_date": nowdate(),
				"note": "hi",
				"completion_pct": 5,
				"trajectory": "On Track",
			}
		).insert(ignore_permissions=True)
		frappe.db.commit()
		try:
			self.as_("hrb")
			cards = gc.hr_checkins()["cards"]
			self.assertEqual([c["company"] for c in cards], [self.co_b])
			self.assertGreaterEqual(gc.get_checkin_home()["hr_no_manager"], 1)
			self.assertEqual(
				gc.get_checkin_home()["hr_no_manager"], sum(c["counts"]["no_manager"] for c in cards)
			)
			self.as_("hra")
			self.assertEqual(
				gc.get_checkin_home()["hr_no_manager"],
				sum(c["counts"]["no_manager"] for c in gc.hr_checkins()["cards"]),
			)
			self.as_("asha")
			self.assertEqual(gc.get_checkin_home()["hr_no_manager"], 0)
		finally:
			frappe.set_user("Administrator")
			frappe.db.delete(DT, {"employee": self.e["bnoman"]})
			frappe.db.delete("Individual Goal", {"employee": self.e["bnoman"]})
			frappe.db.commit()

	def test_ac91_a_closed_goal_is_skipped_the_rest_save_and_the_person_is_told(self):
		gone = [t._goal(self.e["asha"], "GCI closed %d" % i, docstatus=2) for i in (1, 2)]
		res = self.send(rows=t._rows(self.goals + gone[:1]))
		self.assertEqual((res["ok"], res["saved"], res["skipped"]), (True, 2, 1))
		self.assertEqual(res["skipped_message"], "1 goal was closed, so it was not sent")
		frappe.db.delete(DT, {"employee": self.e["asha"]})
		res = self.send(rows=t._rows(self.goals + gone))
		self.assertEqual(
			(res["saved"], res["skipped"], res["skipped_message"]),
			(2, 2, "2 goals were closed, so they were not sent"),
		)
		frappe.db.delete(DT, {"employee": self.e["asha"]})
		self.assertEqual(self.send()["skipped_message"], "", "nothing closed, nothing said")
		# a colleague's goal is still a refusal, not a skip
		self.as_("asha")
		with self.assertRaises(frappe.PermissionError):
			gc.send_checkin(
				rows=t._rows([*self.goals, t._goal(self.e["imran"], "GCI imran goal")]), client_key=t._key()
			)
		frappe.set_user("Administrator")

	def test_hr_with_no_employee_record_gets_the_link_and_only_their_companies(self):
		hr = _user("gci.hrnoemp", ("HR Manager",))
		nobody = _user("gci.neither", ("Employee",))
		bare_hr = _user("gci.hrnoperm", ("HR Manager",))
		frappe.get_doc(
			{"doctype": "User Permission", "user": hr, "allow": "Company", "for_value": self.co_a}
		).insert(ignore_permissions=True)
		frappe.db.commit()
		try:
			frappe.set_user(hr)
			home = gc.get_checkin_home()
			self.assertEqual(
				(home["hr"], home["employee"], home["due"], home["replies"]), (True, None, False, [])
			)
			self.assertEqual(
				[c["company"] for c in gc.hr_checkins()["cards"]],
				[self.co_a],
				"only the company they are permitted",
			)
			self.assertRaises(frappe.PermissionError, gc.hr_checkins, self.co_b, "waiting")
			for who in (
				nobody,
				bare_hr,
			):  # no role or no company scope and no Employee: nothing, and a refusal
				frappe.set_user(who)
				with self.assertRaises(frappe.PermissionError, msg=who):
					gc.get_checkin_home()
		finally:
			frappe.set_user("Administrator")
			frappe.db.delete("User Permission", {"user": hr})
			frappe.db.commit()

	def test_n1_hr_with_no_employee_record_can_open_history_inside_their_company_only(self):
		hr = _user("gci.hrnoemp2", ("HR Manager",))
		nobody = _user("gci.neither2", ("Employee",))
		frappe.get_doc(
			{"doctype": "User Permission", "user": hr, "allow": "Company", "for_value": self.co_a}
		).insert(ignore_permissions=True)
		t._goal(self.e["bnoman"], "GCI b goal n1")
		frappe.db.commit()
		try:
			frappe.set_user(hr)
			h = gc.get_history(self.e["asha"])
			self.assertEqual(h["viewer"], "hr")
			self.assertEqual(
				frappe.db.count(
					gc.LOG, {"source": gc.LOG_SOURCE, "employee": self.e["asha"], "viewed_by": hr}
				),
				1,
				"the opening is logged",
			)
			self.assertRaises(
				frappe.PermissionError, gc.get_history, self.e["bnoman"]
			)  # Company B: outside their scope
			self.assertEqual(
				frappe.db.count(
					gc.LOG, {"source": gc.LOG_SOURCE, "employee": self.e["bnoman"], "viewed_by": hr}
				),
				0,
			)
			frappe.set_user(nobody)
			self.assertRaises(
				frappe.PermissionError, gc.get_history, self.e["asha"]
			)  # no Employee, no HR role
		finally:
			frappe.set_user("Administrator")
			frappe.db.delete("User Permission", {"user": hr})
			frappe.db.delete(gc.LOG, {"viewed_by": hr})
			frappe.db.commit()

	def test_b1_a_leaver_with_an_hr_role_is_refused_on_all_three_endpoints_and_gets_no_bell(self):
		"""B-1: ERPNext keeps a leaver's login on and gives them a Company permission. 'No Employee record at all' (S-3)
		is allowed; 'an Employee record that is not Active' is not."""
		hr = _user("gci.hrleft", ("Employee", "HR Manager"))
		emp = _employee("GciHrleft", company=self.co_a, user=hr)
		frappe.get_doc(
			{"doctype": "User Permission", "user": hr, "allow": "Company", "for_value": self.co_a}
		).insert(ignore_permissions=True)
		self.send(note="x")
		frappe.db.set_value(
			"Employee", self.e["ravi"], "status", "Left"
		)  # Asha now has no usable manager: HR gets a bell
		frappe.db.set_value("Employee", emp, "status", "Left")
		frappe.db.commit()
		try:
			frappe.set_user(hr)
			for call in (lambda: gc.get_history(self.e["asha"]), gc.hr_checkins, gc.get_checkin_home):
				self.assertRaises(frappe.PermissionError, call)
			self.assertEqual(
				frappe.db.count(gc.LOG, {"viewed_by": hr}), 0, "a refused leaver leaves no read row"
			)
			frappe.set_user("Administrator")
			gc.run_company(self.co_a, today=getdate(nowdate()))
			told = {
				b.for_user
				for b in frappe.get_all(
					"Notification Log",
					filters={"document_name": ["like", gc.MARK_NOMANAGER + "%"]},
					fields=["for_user"],
				)
			}
			self.assertIn(self.u["hra"], told, "the bell still reaches HR who is still here")
			self.assertNotIn(hr, told, "and does not reach the leaver")
			# the control: the same person, Active, is let in, so the refusal above is the status and nothing else
			frappe.db.set_value("Employee", emp, "status", "Active")
			frappe.db.commit()
			frappe.set_user(hr)
			self.assertEqual(gc.get_history(self.e["asha"])["viewer"], "hr")
		finally:
			frappe.set_user("Administrator")
			frappe.db.set_value("Employee", self.e["ravi"], "status", "Active")
			frappe.db.set_value("Employee", emp, "status", "Left")
			frappe.db.delete("User Permission", {"user": hr})
			frappe.db.delete(gc.LOG, {"viewed_by": hr})
			frappe.db.commit()

	def test_m1_a_system_manager_with_an_hr_role_is_held_to_their_company_permissions(self):
		"""M-1, option (a), decided by Surbhi: a System Manager with an HR role reads only the companies in their own Company
		permissions. With none, nothing. An ordinary HR Manager is unchanged."""
		sm_b = _user("gci.smhr.b", ("System Manager", "HR Manager"))
		sm_a = _user("gci.smhr.a", ("System Manager", "HR User"))
		sm_none = _user("gci.smhr.none", ("System Manager", "HR Manager"))
		for who, co in ((sm_b, self.co_b), (sm_a, self.co_a)):
			frappe.get_doc(
				{"doctype": "User Permission", "user": who, "allow": "Company", "for_value": co}
			).insert(ignore_permissions=True)
		self.send(note="x")
		frappe.db.set_value(
			"Employee", self.e["ravi"], "status", "Left"
		)  # Asha has no usable manager: HR gets a bell
		frappe.db.commit()

		def logged(who, emp):
			return frappe.db.count(gc.LOG, {"source": gc.LOG_SOURCE, "employee": emp, "viewed_by": who})

		try:
			frappe.set_user(sm_b)  # Company B permission only
			self.assertRaises(frappe.PermissionError, gc.get_history, self.e["asha"])  # Company A person
			self.assertEqual(logged(sm_b, self.e["asha"]), 0, "a refused read leaves no log row")
			self.assertEqual(gc.get_history(self.e["bnoman"])["viewer"], "hr")
			self.assertEqual(logged(sm_b, self.e["bnoman"]), 1)
			self.assertEqual(
				[c["company"] for c in gc.hr_checkins()["cards"]], [self.co_b], "not every company"
			)
			self.assertRaises(frappe.PermissionError, gc.hr_checkins, self.co_a, "waiting")
			self.assertTrue(gc.get_checkin_home()["hr"])
			frappe.set_user(sm_none)  # no Company permission at all
			self.assertRaises(frappe.PermissionError, gc.get_history, self.e["asha"])
			self.assertRaises(frappe.PermissionError, gc.get_history, self.e["bnoman"])
			self.assertRaises(frappe.PermissionError, gc.hr_checkins)
			self.assertRaises(frappe.PermissionError, gc.get_checkin_home)
			self.assertEqual(frappe.db.count(gc.LOG, {"viewed_by": sm_none}), 0)
			self.assertIsNone(
				gc.who_may_read(self.e["asha"], "Administrator"),
				"Administrator with no Company permission reads nothing",
			)
			frappe.set_user(self.u["hra"])  # an ordinary HR Manager of Company A: unchanged
			self.assertEqual(gc.get_history(self.e["asha"])["viewer"], "hr")
			self.assertEqual([c["company"] for c in gc.hr_checkins()["cards"]], [self.co_a])
			self.assertRaises(frappe.PermissionError, gc.get_history, self.e["bnoman"])
			frappe.set_user("Administrator")
			gc.run_company(self.co_a, today=getdate(nowdate()))
			told = {
				b.for_user
				for b in frappe.get_all(
					"Notification Log",
					filters={"document_name": ["like", gc.MARK_NOMANAGER + "%"]},
					fields=["for_user"],
				)
			}
			self.assertIn(self.u["hra"], told)
			self.assertIn(
				sm_a, told, "a System Manager with a Company A permission still gets the Company A bell"
			)
			self.assertNotIn(sm_b, told, "and one with only Company B does not")
			self.assertNotIn(sm_none, told, "and one with no Company permission gets no bell")
		finally:
			frappe.set_user("Administrator")
			frappe.db.set_value("Employee", self.e["ravi"], "status", "Active")
			frappe.db.delete("User Permission", {"user": ["in", [sm_a, sm_b]]})
			frappe.db.delete(gc.LOG, {"viewed_by": ["in", [sm_a, sm_b, sm_none]]})
			frappe.db.commit()

	def test_m2_the_no_manager_number_is_one_number_in_the_bell_home_and_the_hr_card(self):
		"""m2, decided by Surbhi: everyone Active in scope with no manager on record, whatever their goals or notes. A leaver is not
		counted. The bell is once per HR user AND per company, so HR over two companies hears about both."""
		stray = _employee("GciNomgrm2", company=self.co_a)  # no manager, no goal, no note
		stray_b = _employee("GciNomgrm2b", company=self.co_b)
		hr2 = _user("gci.hrtwo", ("HR Manager",))
		for co in (self.co_a, self.co_b):
			frappe.get_doc(
				{"doctype": "User Permission", "user": hr2, "allow": "Company", "for_value": co}
			).insert(ignore_permissions=True)
		frappe.db.delete("Notification Log", {"document_type": DT})
		frappe.db.commit()

		def bell_counts(user):
			return sorted(
				int(re.match(r"(\d+|1) ", b.subject).group(1)) if not b.subject.startswith("1 person") else 1
				for b in frappe.get_all(
					"Notification Log",
					filters={"for_user": user, "document_name": ["like", gc.MARK_NOMANAGER + "%"]},
					fields=["subject"],
				)
			)

		try:
			self.assertEqual(frappe.db.count("Individual Goal", {"employee": stray}), 0)
			self.as_("hra")
			card = gc.hr_checkins(self.co_a, "no_manager")
			home = gc.get_checkin_home()["hr_no_manager"]
			count = card["cards"][0]["counts"]["no_manager"]
			self.assertEqual(home, count, "Home row and HR card carry one number")
			self.assertIn(
				stray,
				[r["employee"] for r in card["list"]["rows"]],
				"a person with no manager and no goal is counted and listed",
			)
			self.assertEqual(len(card["list"]["rows"]), count, "the list is the count")
			frappe.set_user("Administrator")
			gc.run_company(self.co_a, today=getdate(nowdate()))
			self.assertEqual(
				bell_counts(self.u["hra"]),
				[],
				"n1: the bell stays silent while nobody without a manager has a note waiting, though the number is not 0",
			)
			self.send(
				note="x"
			)  # Asha writes a note, then loses her manager: a note is now waiting with no one to answer it
			frappe.db.set_value("Employee", self.e["asha"], "reports_to", None)
			frappe.db.commit()
			count += 1
			self.as_("hra")
			self.assertEqual(gc.hr_checkins()["cards"][0]["counts"]["no_manager"], count)
			frappe.set_user("Administrator")
			gc.run_company(self.co_a, today=getdate(nowdate()))
			self.assertEqual(
				bell_counts(self.u["hra"]),
				[count],
				"n1: it fires with the full number, the one Home and the card show",
			)
			# a leaver is not counted
			frappe.db.set_value("Employee", stray, "status", "Left")
			frappe.db.commit()
			self.as_("hra")
			self.assertEqual(gc.hr_checkins()["cards"][0]["counts"]["no_manager"], count - 1)
			# HR over two companies: one bell for each, once only
			frappe.set_user("Administrator")
			frappe.db.set_value("Employee", stray, "status", "Active")
			frappe.db.commit()
			frappe.db.delete("Notification Log", {"document_type": DT})
			self.send(
				who="bnoman", goals=[t._goal(self.e["bnoman"], "GCI b goal m2")], note="y"
			)  # a waiting note in B too
			gc.run_company(self.co_a, today=getdate(nowdate()))
			gc.run_company(self.co_b, today=getdate(nowdate()))
			gc.run_company(self.co_a, today=getdate(nowdate()))  # a rerun tells nobody twice
			frappe.set_user(hr2)
			per_company = sorted(c["counts"]["no_manager"] for c in gc.hr_checkins()["cards"])
			self.assertEqual(len(per_company), 2)
			self.assertEqual(
				bell_counts(hr2), per_company, "told about both companies, once each, with the card's numbers"
			)
			self.assertEqual(gc.get_checkin_home()["hr_no_manager"], sum(per_company))
		finally:
			frappe.set_user("Administrator")
			frappe.db.set_value("Employee", stray, "status", "Left")
			frappe.db.set_value("Employee", stray_b, "status", "Left")
			frappe.db.delete("User Permission", {"user": hr2})
			frappe.db.commit()

	def test_the_rhythm_card_follows_hr_companies(self):
		"""A System Manager sees and saves only the companies in their Company permissions, none with none; ordinary HR unchanged."""
		sm_b = _user("gci.rhy.b", ("System Manager", "HR Manager"))
		sm_none = _user("gci.rhy.none", ("System Manager", "HR Manager"))
		frappe.get_doc(
			{"doctype": "User Permission", "user": sm_b, "allow": "Company", "for_value": self.co_b}
		).insert(ignore_permissions=True)
		frappe.db.commit()
		try:
			frappe.set_user(sm_b)
			self.assertEqual([r["company"] for r in gc.checkin_settings()], [self.co_b])
			self.assertRaises(frappe.PermissionError, gc.save_checkin_settings, self.co_a, "Weekly")
			self.assertEqual(gc.rhythm_of(self.co_a), "Monthly", "the refused save changed nothing")
			self.assertEqual(gc.save_checkin_settings(self.co_b, "Weekly")["rhythm"], "Weekly")
			frappe.set_user(sm_none)
			self.assertEqual(gc.checkin_settings(), [])
			self.assertRaises(frappe.PermissionError, gc.save_checkin_settings, self.co_b, "Monthly")
			self.as_("hra")
			self.assertEqual([r["company"] for r in gc.checkin_settings()], [self.co_a])
			self.assertEqual(gc.save_checkin_settings(self.co_a, "Weekly")["rhythm"], "Weekly")
		finally:
			frappe.set_user("Administrator")
			frappe.db.set_value("Company", self.co_b, gc.RHYTHM, "Monthly")
			frappe.db.delete("User Permission", {"user": sm_b})
			frappe.db.commit()

	def test_a_leaver_hr_manager_is_refused_on_both_rhythm_endpoints(self):
		hr = _user("gci.rhyleft", ("Employee", "HR Manager"))
		emp = _employee("GciRhyleft", company=self.co_a, user=hr)
		frappe.get_doc(
			{"doctype": "User Permission", "user": hr, "allow": "Company", "for_value": self.co_a}
		).insert(ignore_permissions=True)
		frappe.db.set_value("Employee", emp, "status", "Left")
		frappe.db.commit()
		try:
			frappe.set_user(hr)
			self.assertRaises(frappe.PermissionError, gc.checkin_settings)
			self.assertRaises(frappe.PermissionError, gc.save_checkin_settings, self.co_a, "Weekly")
			self.assertEqual(gc.rhythm_of(self.co_a), "Monthly", "the refused save changed nothing")
		finally:
			frappe.set_user("Administrator")
			frappe.db.delete("User Permission", {"user": hr})
			frappe.db.commit()

	def test_system_manager_with_hr_company_and_branch_permissions_sees_one_number_in_bell_home_and_card(
		self,
	):
		"""N-2: the bell used to ignore a System Manager's Branch permission, so it said more than Home and the card."""
		branch_x = "GCI Branch X"
		if not frappe.db.exists("Branch", branch_x):
			frappe.get_doc({"doctype": "Branch", "branch": branch_x}).insert(ignore_permissions=True)
		sm = _user("gci.smbranch", ("System Manager", "HR Manager"))
		for allow, value in (("Company", self.co_a), ("Branch", branch_x)):
			frappe.get_doc(
				{"doctype": "User Permission", "user": sm, "allow": allow, "for_value": value}
			).insert(ignore_permissions=True)
		# Asha (no manager, a note waiting) is in Branch X; Imran (no manager) is not
		frappe.db.set_value("Employee", self.e["asha"], {"branch": branch_x, "reports_to": None})
		frappe.db.set_value("Employee", self.e["imran"], {"branch": None, "reports_to": None})
		self.send(note="x")
		frappe.db.delete("Notification Log", {"document_type": DT})
		frappe.db.commit()
		try:
			frappe.set_user(sm)
			card = gc.hr_checkins()["cards"][0]["counts"]["no_manager"]
			home = gc.get_checkin_home()["hr_no_manager"]
			frappe.set_user("Administrator")
			gc.run_company(self.co_a, today=getdate(nowdate()))
			told = frappe.get_all(
				"Notification Log",
				filters={"for_user": sm, "document_name": ["like", gc.MARK_NOMANAGER + "%"]},
				fields=["subject"],
			)
			self.assertEqual((card, home), (1, 1), "only the Branch X person")
			self.assertEqual(len(told), 1)
			self.assertTrue(told[0].subject.startswith("1 person has no manager"), told[0].subject)
		finally:
			frappe.set_user("Administrator")
			frappe.db.set_value("Employee", self.e["asha"], "branch", None)
			frappe.db.set_value("Employee", self.e["imran"], "reports_to", self.e["ravi"])
			frappe.db.delete("User Permission", {"user": sm})
			frappe.db.commit()

	def test_ac53_history_pages_at_fifty_newest_first(self):
		for i in range(55):
			frappe.get_doc(
				{
					"doctype": DT,
					"goal": self.goals[0],
					"employee": self.e["asha"],
					"checkin_date": add_days(nowdate(), -i % 20),
					"note": "n%d" % i,
					"completion_pct": i % 100,
					"trajectory": "On Track",
				}
			).insert(ignore_permissions=True)
		frappe.db.commit()
		self.as_("asha")
		p0, p1 = gc.get_history(self.e["asha"]), gc.get_history(self.e["asha"], page=1)
		self.assertEqual((len(p0["rows"]), p0["more"], len(p1["rows"]), p1["more"]), (50, True, 5, False))
		self.assertEqual({r["note"] for r in p0["rows"]} & {r["note"] for r in p1["rows"]}, set())

	def test_ac56_ac54_the_words_in_history_carry_no_late_wording_in_the_payload(self):
		self.send(note="x")
		self.as_("asha")
		text = json.dumps(gc.get_history(self.e["asha"]))
		for banned in ("overdue", "late", "penalty"):
			self.assertNotIn(banned, text.lower().replace("completion", ""))

	def test_ac89_a_leaver_drops_out_of_the_waiting_list_and_the_inbox_count_and_gets_no_bell(self):
		self.send(note="x")
		self.as_("ravi")
		self.assertEqual(gc.waiting_count(self.e["ravi"]), 2)
		frappe.db.set_value("Employee", self.e["asha"], "status", "Left")
		frappe.db.commit()
		self.assertEqual((gc.waiting_count(self.e["ravi"]), gc.get_waiting()["notes"]), (0, 0))
		frappe.set_user("Administrator")
		frappe.db.delete("Notification Log", {"document_type": DT})
		gc.run_company(self.co_a, today=getdate(nowdate()).replace(day=1))
		self.assertEqual(
			frappe.db.count("Notification Log", {"for_user": self.u["asha"], "document_type": DT}), 0
		)
		frappe.db.set_value("Employee", self.e["asha"], "status", "Active")
		frappe.db.commit()

	def test_ac90_a_manager_who_leaves_leaves_the_notes_waiting_for_hr_and_nobody_can_reply(self):
		self.send(note="x")
		note = self.rows()[0].name
		frappe.db.set_value("Employee", self.e["ravi"], "status", "Left")
		frappe.db.commit()
		self.assertIsNone(gc.usable_manager(self.e["asha"]))
		for who in ("ravi", "skip", "hra", "asha", "sunil"):
			self.as_(who)
			self.refusal(gc.send_reply, note, text="no")
		self.assertIsNone(frappe.db.get_value(DT, note, "replied_on"))
		frappe.set_user("Administrator")
		gc.run_company(self.co_a, today=getdate(nowdate()))
		told = frappe.get_all(
			"Notification Log",
			filters={"document_name": ["like", gc.MARK_NOMANAGER + "%"]},
			fields=["for_user", "subject"],
		)
		self.assertIn(self.u["hra"], {b.for_user for b in told})
		self.assertTrue(all("no manager on record" in b.subject for b in told))
		self.as_("asha")
		self.assertEqual(len(gc.get_history(self.e["asha"])["rows"]), 2)  # still readable by the person
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.e["ravi"], "status", "Active")
		frappe.db.commit()

	def test_ac92_ac93_a_rhythm_switch_or_a_late_joiner_never_makes_a_bell_outside_days_zero_to_two(self):
		"""Due is read through `due_people`, the rule the daily job bells from, and through `get_checkin_home`, the rule the
		Home card shows. Neither is read through a helper no screen calls."""
		wed, thu = getdate("2026-12-16"), getdate("2026-12-17")

		def due_on(day):
			return {p.name for p in gc.due_people(self.co_a, gc.period_start(gc.rhythm_of(self.co_a), day))}

		self.send(note="early")
		frappe.db.sql(
			"update `tabGoal Check-In` set checkin_date = '2026-12-02' where employee = %s", self.e["asha"]
		)
		frappe.db.set_value("Company", self.co_a, gc.RHYTHM, "Weekly")
		frappe.db.commit()
		self.assertIn(
			self.e["asha"], due_on(wed), "AC-92: due live after the switch, no row since Mon 14 Dec"
		)
		frappe.db.delete("Notification Log", {"document_type": DT})
		self.assertEqual(gc.run_company(self.co_a, today=thu)["belled"], 0, "Thu is day 3: no bell")
		self.assertEqual(gc.run_company(self.co_a, today=wed)["belled"], 1, "Wed is day 2: one bell")
		frappe.db.set_value("Company", self.co_a, gc.RHYTHM, "Monthly")
		frappe.db.commit()
		self.assertNotIn(
			self.e["asha"],
			due_on(getdate("2026-12-20")),
			"AC-92: a row on 2 Dec is inside the month, so not due",
		)
		frappe.db.delete(DT, {"employee": self.e["asha"]})
		frappe.db.delete("Notification Log", {"document_type": DT})
		self.assertIn(
			self.e["asha"], due_on(getdate("2026-12-10")), "AC-93: a joiner on day 10 is due at once"
		)
		self.assertEqual(
			gc.run_company(self.co_a, today=getdate("2026-12-10"))["belled"],
			0,
			"and no bell outside day 0 to 2",
		)
		self.as_("asha")
		with mock.patch.object(gc, "nowdate", return_value="2026-12-10"):
			self.assertTrue(gc.get_checkin_home()["due"], "AC-93: Home says Check in at once, on day 10")

	def test_ops22_a_send_is_capped_and_a_repeated_goal_is_refused(self):
		self.as_("asha")
		many = [{"goal": self.goals[0], "completion_pct": 1, "trajectory": "On Track", "note": ""}] * 51
		with self.assertRaises(frappe.ValidationError):
			gc.send_checkin(rows=many, client_key=t._key())
		twice = t._rows(self.goals) + t._rows(self.goals[:1])
		with self.assertRaises(frappe.ValidationError):
			gc.send_checkin(rows=twice, client_key=t._key())
		self.assertEqual(self.rows(), [])

	def test_ac26_a_company_created_now_reads_monthly(self):
		self.assertEqual(frappe.new_doc("Company").get(gc.RHYTHM), "Monthly")

	def test_ac34_the_job_asks_the_same_number_of_questions_for_few_and_many_due_people(self):
		def statements():
			calls = []
			real = frappe.db.sql
			with (
				mock.patch.object(gc, "_tell"),
				mock.patch.object(
					frappe.db,
					"sql",
					side_effect=lambda *a, **k: (
						calls.append(re.sub(r"\s+", " ", str(a[0]))[:110]),
						real(*a, **k),
					)[1],
				),
			):
				gc.run_company(self.co_a, today=getdate(nowdate()).replace(day=1))
			self.calls = calls
			return len(calls)

		statements()  # warm-up: the first run loads DocType meta, which is not what is being counted
		few = statements()
		few_calls = list(self.calls)
		extra = []
		try:
			for i in range(30):
				e = _employee(
					"GciJob%02d" % i,
					company=self.co_a,
					reports_to=self.e["ravi"],
					user=_user("gci.job%02d" % i, ("Employee",)),
				)
				extra.append(e)
				t._goal(e, "GCI job goal %d" % i)
			frappe.db.commit()
			statements()
			many = statements()
			from collections import Counter

			grown = dict(Counter(self.calls) - Counter(few_calls))
			self.assertEqual(
				many,
				few,
				f"AC-34: same statement count for few and many due people (inserts mocked); extra: {grown}",
			)
		finally:
			frappe.db.delete("Individual Goal", {"employee": ["in", extra]})
			frappe.db.delete("Employee", {"name": ["in", extra]})
			frappe.db.commit()

	def test_ac87_deleting_a_persons_rows_leaves_no_copy_of_their_words(self):
		self.send(rows=[dict(r, note=t.SENTINEL) for r in t._rows(self.goals)])
		self.as_("ravi")
		gc.send_reply(self.rows()[0].name, text=t.SENTINEL)
		frappe.set_user("Administrator")
		gc.run_company(self.co_a, today=getdate(nowdate()).replace(day=1))
		frappe.db.delete(DT, {"employee": self.e["asha"]})
		for table, col in (
			("tabGoal Check-In", "concat(ifnull(note,''), ifnull(reply_text,''))"),
			("tabNotification Log", "concat(ifnull(subject,''), ifnull(email_content,''))"),
			("tabError Log", "ifnull(error,'')"),
			("tabVersion", "data"),
			("tabComment", "ifnull(content,'')"),
			("`tabEmail Queue`", "message"),
		):
			table = table.strip("`")
			self.assertFalse(
				frappe.db.sql(
					f"select name from `{table}` where {col} like %s limit 1", "%" + t.SENTINEL + "%"
				),
				table,
			)

	def test_ac94_every_sentence_in_the_check_in_block_goes_through_drT(self):
		"""Static, heuristic: a quoted string of two or more words in the check-in block of portal.js that is not
		the argument of drT( and is not a CSS class or markup. The four HR filter names are passed to drT( one line
		later (drT(f[1])), so they are allowed by name."""
		js = open(os.path.join(HERE, "..", "public", "js", "ess", "portal.js")).read()
		start = js.index("/* \u2500\u2500 Goal check-ins (ALV-662")
		block = js[start : js.index("window.orgCiSave", start)]
		allowed = {
			"Needs Help",
			"Not checked in yet",
			"Notes waiting for a reply",
			"No manager on record",
			"Checked in",
		}
		bad = set()
		for q in ('"', "'"):
			for m in re.finditer(q + r"((?:[^" + q + r"\\\n]|\\.)*)" + q, block):
				s = m.group(1)
				if (
					re.search(r"[A-Za-z]{3,} [A-Za-z]{2,}", s)
					and not re.search(r"<|class=|style|px |rgba|\.\w+\(|^(btn|ci-|gp-)", s)
					and "drT(" not in block[max(0, m.start() - 10) : m.start()]
					and s not in allowed
				):
					bad.add(s)
		self.assertEqual(sorted(bad), [], "sentences not passed through drT")
