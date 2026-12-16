"""Slice 177, test step: the manager endpoints over a real HTTP request.

SEC-3, SEC-4, SEC-12, AC-34, AC-52, AC-78. Calling a function in process skips Frappe's own request checks (the verb, the
sign-in), so the refusals are asserted here through Frappe's WSGI application, as a signed-in browser sends them. Each
refusal has a control: the same URL, signed in as the live manager, works. Synthetic people only (last name S177H).
The people and the request are committed (the WSGI app has its own connection) and removed in `tearDown`.
"""

import json
import re
from unittest.mock import patch

import frappe
from frappe.app import application
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate
from frappe.utils.password import update_password
from werkzeug.test import Client

from alvoraa_goals.tests.utils import ensure_employee
from alvoraa_portal import attendance_levels as lv
from alvoraa_portal import held_day
from alvoraa_portal.tests.leave_fixtures import ensure_user, link_user_to_employee

REQUEST = "Attendance Request"
BASE = "/api/method/alvoraa_portal.attendance_levels."
DECIDE = "/api/method/alvoraa_portal.attendance_correction.decide"
SENTENCE = "You cannot act on that request."
LOGINS = {k: f"s177h.{k}@example.com" for k in ("emp", "mgr", "col", "old", "hr")}


class TestManagerEndpointsOverHttp(FrappeTestCase):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self.site = frappe.local.site
		self.host = {"Host": self.site}
		self.pw = frappe.generate_hash(length=16)
		self.emps, self.requests = {}, []
		for key, login in LOGINS.items():
			roles = ("HR Manager", "Employee") if key == "hr" else ("Employee",)
			ensure_user(login, roles=roles)
			update_password(login, self.pw)
			frappe.db.set_value("User", login, {"last_password_reset_date": nowdate(), "module_profile": None}, update_modified=False)
			self.emps[key] = ensure_employee(f"H{key}", "S177H")
			link_user_to_employee(self.emps[key], login)
			frappe.clear_cache(user=login)
		frappe.db.set_value("Employee", self.emps["emp"], "reports_to", self.emps["mgr"])
		frappe.db.set_value("Employee", self.emps["mgr"], "status", "Active")
		self.was = {k: frappe.db.get_default(k) for k in (lv.RULE_KEY, lv.WAIT_KEY)}
		# Proof is not what this file tests, and a company that asks for it stamps "needs proof" on every request.
		self.company = frappe.db.get_value("Employee", self.emps["emp"], "company")
		self.proof_was = frappe.db.get_value("Company", self.company, [held_day.PROOF_FIX, held_day.PROOF_HELD], as_dict=True)
		frappe.db.set_value("Company", self.company, {held_day.PROOF_FIX: 0, held_day.PROOF_HELD: 0}, update_modified=False)
		frappe.clear_cache(doctype="Company")
		frappe.db.set_default(lv.RULE_KEY, "manager_then_hr")
		frappe.db.set_default(lv.WAIT_KEY, "")
		frappe.db.commit()

	def tearDown(self):
		frappe.init(site=self.site)
		frappe.connect()
		frappe.set_user("Administrator")
		for name in self.requests:
			frappe.db.delete(REQUEST, {"name": name})
		for key, value in self.was.items():
			frappe.db.set_default(key, value or "")
		frappe.db.set_value("Company", self.company, dict(self.proof_was), update_modified=False)
		frappe.clear_cache(doctype="Company")
		frappe.db.set_value("Employee", self.emps["emp"], "reports_to", None)
		frappe.db.set_value("Employee", self.emps["mgr"], "status", "Active")
		for key in ("emp", "mgr", "col", "old", "hr"):
			frappe.db.set_value("Employee", self.emps[key], "user_id", None)
			frappe.db.delete("Employee", {"name": self.emps[key]})
			frappe.db.delete("Has Role", {"parent": LOGINS[key]})
			frappe.db.delete("User Permission", {"user": LOGINS[key]})
			frappe.db.delete("User", {"name": LOGINS[key]})
		frappe.db.commit()
		super().tearDown()

	# --- helpers -------------------------------------------------------------
	def raise_request(self):
		"""The employee's own insert, so the server stamps it the way it does for real."""
		frappe.set_user(LOGINS["emp"])
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emps["emp"], "from_date": nowdate(), "to_date": nowdate(),
			                      "reason": "Work From Home", "explanation": "x", "alvoraa_review_status": "Waiting"})
			doc.flags.ignore_validate = True       # the day's attendance is not what is under test
			doc.insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.requests.append(doc.name)
		frappe.db.commit()
		self.assertEqual(frappe.db.get_value(REQUEST, doc.name, lv.F_RULE), "Manager then HR", "the fixture was stamped by the server")
		return doc.name

	def signed_in(self, login):
		client = Client(application)
		r = client.post("/api/method/login", headers=self.host, data={"usr": login, "pwd": self.pw})
		self.assertEqual(r.status_code, 200, "the test login must work or every refusal below is meaningless")
		return client

	def token(self, client):
		def live_token():
			frappe.local.session.data.csrf_token = frappe.generate_hash()
			frappe.local.session_obj.update(force=True)

		with patch("frappe.sessions.generate_csrf_token", live_token):
			html = client.get("/hrms-employee", headers=self.host).get_data(as_text=True)
		found = re.search(r'csrf_token\s*=\s*"([^"]+)"', html)
		self.assertTrue(found and found.group(1) not in ("None", "fetch"), "the page carries a real token")
		return found.group(1)

	def post(self, login, url, data):
		client = self.signed_in(login)
		headers = {**self.host, "X-Frappe-CSRF-Token": self.token(client)}
		return client.post(url, headers=headers, data=data)

	def stored(self, name):
		frappe.db.rollback()       # see what the other connection committed
		return frappe.db.get_value(REQUEST, name, ["docstatus", "alvoraa_review_status", *lv.FIELDS], as_dict=True)

	def refused_untouched(self, login, url, name, **extra):
		before = self.stored(name)
		r = self.post(login, url, {"name": name, **extra})
		body = r.get_data(as_text=True)
		self.assertIn(r.status_code, (403, 417), f"{login}: {r.status_code} {body[:200]}")
		self.assertNotEqual(r.status_code, 200)
		self.assertEqual(self.stored(name), before, f"{login} changed the request")
		return body

	# --- the control, then the refusals ---------------------------------------
	def test_control_the_live_manager_clears_over_http_and_the_reply_has_two_keys(self):
		name = self.raise_request()
		r = self.post(LOGINS["mgr"], BASE + "clear", {"name": name})
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertEqual(json.loads(r.get_data(as_text=True))["message"],
		                 {"ok": True, "message": "Cleared. It is now with HR."})
		row = self.stored(name)
		self.assertEqual((row[lv.STEP], row[lv.STEP_BY], row.docstatus), ("Cleared", LOGINS["mgr"], 0))

	def test_a_get_cannot_clear_decline_approve_or_verify(self):
		name = self.raise_request()
		client = self.signed_in(LOGINS["mgr"])
		for endpoint in ("clear", "decline", "approve", "verify_manager_proof"):
			r = client.get(BASE + endpoint, headers=self.host, query_string={"name": name, "reason": "x"})
			self.assertIn(r.status_code, (403, 405), endpoint)
			self.assertIn("PermissionError", r.get_data(as_text=True), endpoint)
		self.assertFalse(self.stored(name)[lv.STEP])

	def test_nobody_but_the_live_manager_can_clear_or_decline_and_each_gets_the_same_sentence(self):
		name = self.raise_request()
		for who in ("col", "emp", "hr"):
			for endpoint, extra in (("clear", {}), ("decline", {"reason": "x"}), ("approve", {}), ("verify_manager_proof", {})):
				body = self.refused_untouched(LOGINS[who], BASE + endpoint, name, **extra)
				self.assertIn(SENTENCE, body, f"{who} {endpoint}")
		# a name that does not exist reads the same, so names cannot be walked
		r = self.post(LOGINS["col"], BASE + "clear", {"name": "NOPE-0001"})
		self.assertIn(SENTENCE, r.get_data(as_text=True))

	def test_a_former_manager_is_refused_after_reports_to_moves_and_the_new_one_is_not(self):
		name = self.raise_request()
		frappe.db.set_value("Employee", self.emps["emp"], "reports_to", self.emps["col"])
		frappe.db.commit()
		self.assertIn(SENTENCE, self.refused_untouched(LOGINS["mgr"], BASE + "clear", name))
		self.assertEqual(self.post(LOGINS["col"], BASE + "clear", {"name": name}).status_code, 200)

	def test_a_manager_who_has_left_is_refused_even_with_a_live_login(self):
		name = self.raise_request()
		frappe.db.set_value("Employee", self.emps["mgr"], "status", "Left")
		frappe.db.commit()
		self.assertIn(SENTENCE, self.refused_untouched(LOGINS["mgr"], BASE + "clear", name))

	def test_a_manager_who_raised_the_request_for_themselves_cannot_clear_it(self):
		"""SEC-12: the manager's own request goes to their own manager, never back to them."""
		frappe.db.set_value("Employee", self.emps["mgr"], "reports_to", self.emps["mgr"])
		frappe.db.commit()
		frappe.set_user(LOGINS["mgr"])
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emps["mgr"], "from_date": nowdate(), "to_date": nowdate(),
			                      "reason": "Work From Home", "explanation": "x", "alvoraa_review_status": "Waiting"})
			doc.flags.ignore_validate = True
			doc.insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.requests.append(doc.name)
		frappe.db.commit()
		self.assertIn(SENTENCE, self.refused_untouched(LOGINS["mgr"], BASE + "clear", doc.name))
		frappe.db.set_value("Employee", self.emps["mgr"], "reports_to", None)
		frappe.db.commit()

	def test_hr_cannot_decide_a_stamped_request_before_the_manager_acts_or_the_wait_ends(self):
		name = self.raise_request()
		before = self.stored(name)
		body = self.post(LOGINS["hr"], DECIDE, {"name": name, "approve": 1}).get_data(as_text=True)
		self.assertEqual(self.stored(name), before)
		self.assertNotEqual(self.stored(name).docstatus, 1)
		# the refusal came from the turn rule (it names the manager and the date), not from a wrong URL or a missing role
		self.assertIn("This is still with Hmgr S177H until", body)
		self.assertNotIn("Not permitted", body)
