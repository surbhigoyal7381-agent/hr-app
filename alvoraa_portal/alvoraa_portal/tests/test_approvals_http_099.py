"""Slice 099 (test step): the decide calls over a real HTTP request.

AC-30, AC-72, AC-74, AC-77, SEC-4, SEC-9, SEC-10. Calling a function in process skips
Frappe's own request checks (method, CSRF), so a missing `methods=["POST"]` would
pass every in-process test. Here each request goes through Frappe's WSGI application
as a signed-in browser would send it. Each refusal test has a control that proves the
same URL works, so a refusal cannot be a broken URL.

Synthetic people only (S099), from fixtures_099. Passwords are generated per run.
"""
import json
import re
from unittest.mock import patch

import frappe
from frappe.app import application
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate
from frappe.utils.password import update_password
from werkzeug.test import Client

from alvoraa_portal.tests import fixtures_099 as fx

SHIFT = "/api/method/alvoraa_portal.hr_api.decide_shift_request"
LEAVE = "/api/method/alvoraa_portal.hr_api.action_leave"
EXPENSE = "/api/method/alvoraa_portal.hr_api.decide_expense"
ATT = "/api/method/alvoraa_portal.attendance_correction.decide"
NOT_YOURS = "Only the approver named on this request can decide it."


def setUpModule():
	frappe.set_user("Administrator")


class TestDecideOverHttp(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.w = fx.people()
		fx.shift_type()

	def setUp(self):
		super().setUp()
		fx.clear(self.w)
		self.site = frappe.local.site
		self.host = {"Host": self.site}
		self.pw = frappe.generate_hash(length=16)
		for login in (self.w.boss, self.w.stranger):
			update_password(login, self.pw)
			# without this date Frappe sends a new login to /update-password instead of the page
			frappe.db.set_value("User", login, "last_password_reset_date", nowdate())
		frappe.db.commit()
		self.future = add_days(nowdate(), 5)

	def tearDown(self):
		# The WSGI application tears the request down; put this test's state back.
		frappe.init(site=self.site)
		frappe.connect()
		frappe.set_user("Administrator")
		fx.clear(self.w)
		super().tearDown()

	# --- helpers -------------------------------------------------------------
	def signed_in(self, login):
		client = Client(application)
		r = client.post("/api/method/login", headers=self.host, data={"usr": login, "pwd": self.pw})
		self.assertEqual(r.status_code, 200, "the test login must work or every refusal below is meaningless")
		return client

	def token(self, client):
		"""The portal page hands a signed-in person a CSRF token. Frappe saves it in
		the session only outside tests, so it is saved the live way here, or the
		check this test is about never runs (same method as test_people_trends_http_090)."""
		def live_token():
			frappe.local.session.data.csrf_token = frappe.generate_hash()
			frappe.local.session_obj.update(force=True)

		with patch("frappe.sessions.generate_csrf_token", live_token):
			page = client.get("/hrms-employee", headers=self.host)
			html = page.get_data(as_text=True)
		found = re.search(r'csrf_token\s*=\s*"([^"]+)"', html)
		self.assertTrue(found and found.group(1) not in ("None", "fetch"), "the page carries a real token (status %s: %s)" % (page.status_code, page.headers.get("Location")))
		return found.group(1)

	def post(self, client, url, data, token=None):
		headers = dict(self.host)
		if token:
			headers["X-Frappe-CSRF-Token"] = token
		return client.post(url, headers=headers, data=data)

	def assertRefusedByMethod(self, r):
		"""Frappe's own refusal of a wrong verb, not the function's refusal: it never reaches the code."""
		self.assertIn(r.status_code, (403, 405))
		self.assertIn("PermissionError: Not permitted", r.get_data(as_text=True))

	def shift_state(self, name):
		frappe.db.rollback()   # see what the other connection committed
		return (frappe.db.get_value("Shift Request", name, "docstatus"),
		        frappe.db.count("Shift Assignment", {"shift_request": name, "docstatus": 1}))

	# --- decide_shift_request ------------------------------------------------
	def test_control_a_post_with_the_token_approves_and_replies_with_two_keys(self):
		name = fx.shift_request(self.w, self.future)
		client = self.signed_in(self.w.boss)
		r = self.post(client, SHIFT, {"name": name, "action": "approve"}, self.token(client))
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		body = json.loads(r.get_data(as_text=True))
		self.assertEqual(body["message"], {"name": name, "status": "Approved"})
		self.assertNotIn("Shift Assignment:", r.get_data(as_text=True))   # PRIV-5
		self.assertEqual(self.shift_state(name), (1, 1))

	def test_a_get_cannot_decide_a_shift_request_AC72(self):
		# Break-check: remove `methods=["POST"]` from decide_shift_request.
		name = fx.shift_request(self.w, self.future)
		client = self.signed_in(self.w.boss)
		r = client.get(SHIFT, headers=self.host, query_string={"name": name, "action": "approve"})
		self.assertRefusedByMethod(r)
		self.assertEqual(self.shift_state(name), (0, 0))

	def test_a_post_without_the_csrf_token_is_refused_AC72(self):
		name = fx.shift_request(self.w, self.future)
		client = self.signed_in(self.w.boss)
		self.token(client)   # the session now holds a real token; this post leaves it out
		r = self.post(client, SHIFT, {"name": name, "action": "approve"})
		self.assertNotEqual(r.status_code, 200)
		self.assertEqual(self.shift_state(name), (0, 0))

	def test_a_stranger_posting_a_real_name_gets_the_not_yours_sentence_and_nothing_changes_SEC10(self):
		name = fx.shift_request(self.w, self.future)
		client = self.signed_in(self.w.stranger)
		token = self.token(client)
		real = self.post(client, SHIFT, {"name": name, "action": "approve"}, token)
		unknown = self.post(client, SHIFT, {"name": "SFT-REQ-NO-SUCH", "action": "approve"}, token)
		self.assertEqual(real.status_code, 403)
		self.assertEqual(unknown.status_code, 403)
		self.assertIn(NOT_YOURS, real.get_data(as_text=True))
		# The exception line is the same for a real and an unknown name.
		self.assertEqual(json.loads(real.get_data(as_text=True))["exception"],
		                 json.loads(unknown.get_data(as_text=True))["exception"])
		self.assertNotIn(frappe.db.get_value("User", self.w.boss, "full_name"), real.get_data(as_text=True))
		self.assertEqual(self.shift_state(name), (0, 0))

	def test_D1_an_unknown_shift_name_looks_exactly_like_a_real_one_over_http_AC74(self):
		# AC-74 says an unknown name gets the SAME sentence. In process it does (the in-process
		# tests compare str(exception)). Over HTTP an unknown name also carries a second message,
		# "Shift Request X not found", in `_server_messages`: a stranger can tell which names exist.
		name = fx.shift_request(self.w, self.future)
		client = self.signed_in(self.w.stranger)
		token = self.token(client)
		real = self.post(client, SHIFT, {"name": name, "action": "approve"}, token)
		unknown = self.post(client, SHIFT, {"name": "SFT-REQ-NO-SUCH", "action": "approve"}, token)
		self.assertEqual(self._sentence(real), self._sentence(unknown))

	def test_a_forged_decline_reason_is_refused_by_the_server_AC77(self):
		name = fx.shift_request(self.w, self.future)
		client = self.signed_in(self.w.boss)
		token = self.token(client)
		for reason, words in (("", "Write a short reason first."), ("x" * 141, "140 characters or fewer"),
		                      ("   ", "Write a short reason first.")):
			r = self.post(client, SHIFT, {"name": name, "action": "decline", "reason": reason}, token)
			self.assertEqual(r.status_code, 417, r.get_data(as_text=True)[:200])
			self.assertIn(words, r.get_data(as_text=True))
		# 140 letters is the limit and is accepted: proves the refusals above are about the length.
		ok = self.post(client, SHIFT, {"name": name, "action": "decline", "reason": "y" * 140}, token)
		self.assertEqual(ok.status_code, 200, ok.get_data(as_text=True)[:200])
		self.assertEqual(json.loads(ok.get_data(as_text=True))["message"]["status"], "Rejected")

	def test_a_forged_action_word_is_refused(self):
		name = fx.shift_request(self.w, self.future)
		client = self.signed_in(self.w.boss)
		r = self.post(client, SHIFT, {"name": name, "action": "reject"}, self.token(client))
		self.assertEqual(r.status_code, 417)
		self.assertEqual(self.shift_state(name), (0, 0))

	def test_a_past_start_is_refused_over_http_AC78(self):
		name = fx.shift_request(self.w, self.future)
		frappe.db.set_value("Shift Request", name,
		                    {"from_date": add_days(nowdate(), -2), "to_date": add_days(nowdate(), -2)},
		                    update_modified=False)
		frappe.db.commit()
		client = self.signed_in(self.w.boss)
		r = self.post(client, SHIFT, {"name": name, "action": "approve"}, self.token(client))
		self.assertEqual(r.status_code, 417)
		self.assertIn("starts in the past", r.get_data(as_text=True))
		self.assertEqual(self.shift_state(name), (0, 0))

	# --- action_leave (AC-30, ALV-594 gate) ------------------------------------
	def test_a_get_cannot_decide_a_leave_AC30(self):
		leave = fx.open_leave(self.w, days=1)
		client = self.signed_in(self.w.boss)
		r = client.get(LEAVE, headers=self.host, query_string={"leave_id": leave, "action": "approve"})
		self.assertRefusedByMethod(r)
		frappe.db.rollback()
		self.assertEqual(frappe.db.get_value("Leave Application", leave, "status"), "Open")

	def test_a_leave_post_without_the_token_is_refused_and_with_it_works_AC30(self):
		leave = fx.open_leave(self.w, days=1)
		client = self.signed_in(self.w.boss)
		token = self.token(client)
		bad = self.post(client, LEAVE, {"leave_id": leave, "action": "approve"})
		self.assertNotEqual(bad.status_code, 200)
		frappe.db.rollback()
		self.assertEqual(frappe.db.get_value("Leave Application", leave, "status"), "Open")
		good = self.post(client, LEAVE, {"leave_id": leave, "action": "approve"}, token)
		self.assertEqual(good.status_code, 200, good.get_data(as_text=True)[:300])
		frappe.db.rollback()
		self.assertEqual(frappe.db.get_value("Leave Application", leave, "status"), "Approved")

	def _stranger_sentences(self):
		decided = fx.open_leave(self.w, days=1)
		cancelled = fx.open_leave(self.w, from_date=add_days(nowdate(), 12), days=1)
		client = self.signed_in(self.w.boss)
		token = self.token(client)
		self.assertEqual(self.post(client, LEAVE, {"leave_id": decided, "action": "approve"}, token).status_code, 200)
		frappe.db.set_value("Leave Application", cancelled, "status", "Cancelled")
		frappe.db.commit()
		stranger = self.signed_in(self.w.stranger)
		stoken = self.token(stranger)
		said = {}
		for label, leave in (("decided", decided), ("cancelled", cancelled), ("unknown", "HR-LAP-NO-SUCH")):
			r = self.post(stranger, LEAVE, {"leave_id": leave, "action": "approve"}, stoken)
			self.assertNotEqual(r.status_code, 200)
			said[label] = self._sentence(r)
		return said

	def test_a_stranger_learns_nothing_about_the_state_of_a_leave_AC93(self):
		said = self._stranger_sentences()
		# Decided and cancelled read the same, and neither says "approved by", "Already" or "cancelled".
		self.assertEqual(said["decided"], said["cancelled"])
		for text in (said["decided"], said["cancelled"]):
			for leak in ("Already", "cancelled", "approved by", "declined"):
				self.assertNotIn(leak, text)

	def test_D2_the_not_yours_sentence_for_a_leave_names_nobody_and_matches_an_unknown_name_AC93(self):
		# Today a stranger who knows a leave id is told "Only <approver's login email> can action this
		# request - they are the approver for <employee's full name>.", and an unknown id gets
		# "Leave Application X not found". AC-93 asks for one sentence, with no name in it.
		said = self._stranger_sentences()
		for label in ("decided", "cancelled"):
			self.assertNotIn("@", said[label])
			self.assertNotIn("S099Emp", said[label])
		self.assertEqual(said["decided"], said["unknown"])

	def _probe(self, stranger, stoken, url, key, name):
		"""What the browser gets. Three things are removed first, and only these: `exc` and
		`_exc_source` (the traceback, which Frappe sends only when the site is in developer mode
		or under test), and the random `__frappe_exc_id` Frappe puts on every message."""
		r = self.post(stranger, url, {key: name, "action": "approve"}, stoken)
		body = json.loads(r.get_data(as_text=True))
		body.pop("exc", None)
		body.pop("_exc_source", None)
		body["_server_messages"] = [{k: v for k, v in json.loads(m).items() if k != "__frappe_exc_id"}
		                            for m in json.loads(body.get("_server_messages") or "[]")]
		return r.status_code, r.headers.get("Content-Type"), json.dumps(body, sort_keys=True).replace(name, "<NAME>")

	def test_the_walk_a_missing_id_a_wrong_approver_a_decided_and_a_cancelled_one_answer_byte_for_byte_alike_AC93_AC108(self):
		# Re-test after fix round 1. A signed-in stranger probes four ids of each kind over real HTTP.
		# The whole reply (status, content type, every byte of the body, with only the id itself
		# swapped for a marker) must be identical: anything else lets ids be walked.
		# Break-check: give the wrong-approver branch back its old sentence.
		leave_open = fx.open_leave(self.w, days=1)
		leave_decided = fx.open_leave(self.w, from_date=add_days(nowdate(), 12), days=1)
		leave_cancelled = fx.open_leave(self.w, from_date=add_days(nowdate(), 20), days=1)
		shift_open = fx.shift_request(self.w, self.future)
		shift_decided = fx.shift_request(self.w, add_days(self.future, 9))
		shift_cancelled = fx.shift_request(self.w, add_days(self.future, 18))
		boss = self.signed_in(self.w.boss)
		btoken = self.token(boss)
		self.assertEqual(self.post(boss, LEAVE, {"leave_id": leave_decided, "action": "approve"}, btoken).status_code, 200)
		self.assertEqual(self.post(boss, SHIFT, {"name": shift_decided, "action": "approve"}, btoken).status_code, 200)
		frappe.db.set_value("Leave Application", leave_cancelled, "status", "Cancelled")
		frappe.db.set_value("Shift Request", shift_cancelled, {"docstatus": 2, "status": "Cancelled"})
		frappe.db.commit()
		stranger = self.signed_in(self.w.stranger)
		stoken = self.token(stranger)
		for url, key, names in (
				(LEAVE, "leave_id", (leave_open, leave_decided, leave_cancelled, "HR-LAP-NO-SUCH-099")),
				(SHIFT, "name", (shift_open, shift_decided, shift_cancelled, "SFT-REQ-NO-SUCH-099"))):
			seen = [self._probe(stranger, stoken, url, key, n) for n in names]
			for status, _ctype, body in seen:
				self.assertEqual(status, 403)
			self.assertEqual(len({b for _s, _c, b in seen}), 1,
			                 "the four probes of %s answered differently: %s" % (key, [b[:160] for _s, _c, b in seen]))

	# --- the other three writes are POST only over HTTP too (SEC-4, SEC-9) -------
	def test_a_get_on_the_expense_and_attendance_decisions_is_refused_even_with_a_real_login(self):
		client = self.signed_in(self.w.boss)
		for url, params in ((EXPENSE, {"name": "EXP-NO-SUCH", "action": "approve"}),
		                    (ATT, {"name": "ATT-NO-SUCH", "approve": 1})):
			r = client.get(url, headers=self.host, query_string=params)
			self.assertRefusedByMethod(r)

	# --- the response reaches the browser without extra detail (PRIV-5) ----------
	def _sentence(self, response):
		"""The sentence the browser would show, taken from `_server_messages`."""
		body = json.loads(response.get_data(as_text=True))
		msgs = json.loads(body.get("_server_messages") or "[]")
		return " ".join(json.loads(m).get("message", "") for m in msgs)
