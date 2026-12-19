"""Slice 095 · test round: what the build's own three files did not hold.

Each class names the spec items it proves. Fixtures are the build's (`fixtures_095`, `RuleCase`,
`HrCase`): people are made the way the app makes them, and every name is made up.

* TestTheDoorsOverHttp      SEC-6, AC-45, AC-46, AC-135, OPS-9, 10, 15, 44, 45: method, guest, CSRF token, rate limit,
                            no-store header, and the stock REST door, over real HTTP.
* TestTwoAtOnce             AC-140: two sends from one person at the same moment save exactly one.
* TestNothingTellsPay       SEC-7, AC-66, PRIV-1, PRIV-2, AC-130, AC-137: no pay figure in any response, history or log;
                            no extra field; the history rows are not open to a System Manager or a colleague.
* TestTheHistory            SEC-10, AC-121: who asked, approved, ticked and deducted, read back from Version rows.
* TestSetupIsSafeToRepeat   AC-107, AC-126, OPS-48, OPS-50, OPS-56: the migrate step run again changes and deletes nothing.
* TestApproverShapes        E8 / real tenants: a narrow Employee permission does not stop a Loan Approver.
* TestALeaverAndTwoCompanies  AC-133 (PRIV-6), AC-118.
"""

import json
import re
import threading
import unittest
import time
from unittest.mock import patch

import frappe
from frappe.app import application
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate
from frappe.utils.password import update_password
from werkzeug.test import Client

from alvoraa_portal import advance_access as aa
from alvoraa_portal import advance_loans as al
from alvoraa_portal.field_app_limits import _hash
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests import test_advance_access_095 as acc
from alvoraa_portal.tests.test_advance_hr_payroll_095 import HrCase
from alvoraa_portal.tests.test_advance_rules_095 import RuleCase

SEND = "/api/method/alvoraa_portal.hr_api.submit_advance_request"
PAGE = "/api/method/alvoraa_portal.hr_api.get_advance_page"
DOCS = "/api/method/alvoraa_portal.hr_api.set_advance_documents"
DEDUCT = "/api/method/alvoraa_portal.hr_api.create_advance_deduction"
DECLINE = "/api/method/alvoraa_portal.hr_api.decline_advance_request"
SECRET = "PURPLEKITE"


def setUpModule():
	frappe.set_user("Administrator")


class TestTheDoorsOverHttp(HrCase):
	"""Calling a function in process skips Frappe's own request checks (method, CSRF, guest, rate limit)."""

	def setUp(self):
		super().setUp()
		self.site = frappe.local.site
		self.host = {"Host": self.site}
		self.pw = frappe.generate_hash(length=16)
		for user in (self.w.e1_user, self.w.e2_user, self.w.hr_user, self.w.mgr_user, self.w.la_user):
			update_password(user, self.pw)
			frappe.db.set_value("User", user, {"reset_password_key": "", "last_password_reset_date": nowdate()})
		frappe.db.commit()
		self.addCleanup(self._clear_limit)

	def tearDown(self):
		self.reconnect()
		super().tearDown()

	def reconnect(self):
		"""The WSGI application tears the request down; put this test's own state back."""
		frappe.init(site=self.site)
		frappe.connect()
		frappe.set_user("Administrator")

	def _clear_limit(self):
		self.reconnect()
		# A real sign-in writes the "Employee = own record" User Permission (own_record_permission.on_login).
		# Put the fixture's people back as it made them, or the next test runs as somebody else.
		users = (self.w.e1_user, self.w.e2_user, self.w.hr_user, self.w.mgr_user, self.w.la_user)
		frappe.db.delete("User Permission", {"user": ["in", users], "allow": "Employee", "apply_to_all_doctypes": 1})   # the own-record rows, not the approver sync's
		for user in users:
			frappe.clear_cache(user=user)
		frappe.db.commit()
		for fn in ("submit_advance_request", "set_advance_documents", "create_advance_deduction", "decline_advance_request"):
			for user in (self.w.e1_user, self.w.hr_user):
				frappe.cache.delete(frappe.cache.make_key("rl:alvoraa_portal.hr_api.%s:%s:3600" % (fn, _hash(user))))

	def token(self, client):
		"""Frappe saves a CSRF token only when it is not under test, and without one its check passes. Save it the
		live way, or the check these tests are about never runs (same trick as test_bulk_fix_096_qa)."""
		def live_token():
			frappe.local.session.data.csrf_token = frappe.generate_hash()
			frappe.local.session_obj.update(force=True)

		with patch("frappe.sessions.generate_csrf_token", live_token):
			html = client.get("/hrms-employee", headers=self.host).get_data(as_text=True)
		found = re.search(r'csrf_token\s*=\s*"([^"]+)"', html)
		self.assertTrue(found and found.group(1) not in ("None", "fetch"), "the page carries a real token")
		return found.group(1)

	def session(self, user):
		frappe.db.commit()
		client = Client(application)
		r = client.post("/api/method/login", headers=self.host, data={"usr": user, "pwd": self.pw})
		self.assertEqual(r.status_code, 200, "the test login must work or every refusal below is meaningless")
		return client, {**self.host, "X-Frappe-CSRF-Token": self.token(client)}

	def call(self, client, verb, url, headers=None, data=None):
		frappe.db.commit()      # the request runs on its own connection: it must not wait on this test's open rows
		r = getattr(client, verb)(url, headers=headers or self.host, **({"query_string" if verb == "get" else "data": data} if data else {}))
		self.reconnect()
		return r

	def filed(self):
		return frappe.db.count("Employee Advance", {"employee": self.w.e1})

	def test_the_send_refuses_a_guest_a_get_and_a_missing_token_and_a_good_post_is_never_cached(self):
		body = {"kind": "Advance", "reason": "Medical", "amount": 3000}
		self.assertNotEqual(self.call(Client(application), "post", SEND, data=body).status_code, 200)
		client, head = self.session(self.w.e1_user)
		self.assertNotEqual(self.call(client, "get", SEND, head, body).status_code, 200)
		self.assertNotEqual(self.call(client, "post", SEND, None, body).status_code, 200, "no CSRF token")
		self.assertEqual(self.filed(), 0)
		r = self.call(client, "post", SEND, head, body)             # the control: the same URL works
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertEqual(r.headers.get("Cache-Control"), "no-store")
		self.assertEqual(self.filed(), 1)

	def test_the_sixth_send_in_an_hour_is_refused_by_the_limiter_and_files_nothing(self):
		fx.dtc_policy(**{al.P_PER_MONTH: 0})
		client, head = self.session(self.w.e1_user)
		for n in range(5):
			r = self.call(client, "post", SEND, head, {"kind": "Advance", "reason": "Medical", "amount": 500})
			self.assertEqual(r.status_code, 200, "send %d: %s" % (n + 1, r.get_data(as_text=True)[:200]))
		r = self.call(client, "post", SEND, head, {"kind": "Advance", "reason": "Medical", "amount": 500})
		self.assertNotEqual(r.status_code, 200)
		self.assertIn("Try again later", r.get_data(as_text=True))       # AC-45's own words
		self.assertEqual(self.filed(), 5)

	def test_the_page_read_is_a_get_never_cached_and_never_open_to_a_guest(self):
		self.assertNotEqual(self.call(Client(application), "get", PAGE).status_code, 200)
		client, head = self.session(self.w.e1_user)
		r = self.call(client, "get", PAGE, head)
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertEqual(r.headers.get("Cache-Control"), "no-store")
		self.assertEqual(json.loads(r.get_data(as_text=True))["message"]["limit"], 6000)   # the person's OWN limit

	def test_the_hr_steps_are_post_only_not_open_to_a_guest_and_hr_alone_may_use_them(self):
		for fn in (hr_api_fn("set_advance_documents"), hr_api_fn("create_advance_deduction"), hr_api_fn("submit_advance_request")):
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"])
			self.assertNotIn(fn, frappe.guest_methods)
		self.assertNotIn(hr_api_fn("get_advance_page"), frappe.guest_methods)
		name = self.loan()
		self.assertNotEqual(self.call(Client(application), "post", DOCS, data={"name": name, "received": 1}).status_code, 200)
		hr, head = self.session(self.w.hr_user)
		self.assertNotEqual(self.call(hr, "get", DOCS, head, {"name": name, "received": 1}).status_code, 200)
		self.assertNotEqual(self.call(hr, "get", DEDUCT, head, {"name": name, "salary_month": self.month}).status_code, 200)
		e1, e1_head = self.session(self.w.e1_user)
		self.assertNotEqual(self.call(e1, "post", DOCS, e1_head, {"name": name, "received": 1}).status_code, 200, "the borrower")
		self.assertFalse(frappe.db.get_value("Employee Advance", name, al.DOCS))
		r = self.call(hr, "post", DOCS, head, {"name": name, "received": 1})    # control
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertEqual(r.headers.get("Cache-Control"), "no-store")
		self.assertEqual(frappe.db.get_value("Employee Advance", name, al.DOCS), 1)

	def test_the_stock_rest_door_gives_a_colleague_and_a_line_manager_nothing_and_the_owner_the_row(self):
		fx.policy(fx.COMPANY_A)
		req = fx.advance(self.w.e1, fx.COMPANY_A, 5000, SECRET).name
		url = "/api/resource/Employee Advance"
		fields = json.dumps(["name", "purpose", "employee_name"])
		for user, label in ((self.w.e2_user, "colleague"), (self.w.mgr_user, "line manager")):
			client, head = self.session(user)
			listing = self.call(client, "get", url, head, {"fields": fields}).get_data(as_text=True)
			one = self.call(client, "get", "%s/%s" % (url, req), head)
			self.assertNotIn(SECRET, listing + one.get_data(as_text=True), label)
			self.assertNotEqual(one.status_code, 200, label)
		client, head = self.session(self.w.e1_user)                                           # the control
		self.assertIn(SECRET, self.call(client, "get", url, head, {"fields": fields}).get_data(as_text=True), "owner")

	def test_a_loan_approver_who_really_signs_in_can_read_the_requests_of_the_company(self):
		"""P1. The build's fixtures give nobody the "Employee = own record" User Permission that
		own_record_permission.on_login writes for every staff login without an HR role (ALV-249). Over a real
		sign-in the Loan Approver gets one, and Frappe then narrows Employee Advance to that one employee."""
		fx.policy(fx.COMPANY_A)
		req = fx.advance(self.w.e1, fx.COMPANY_A, 5000, SECRET).name
		client, head = self.session(self.w.la_user)
		url = "/api/resource/Employee Advance"
		listing = self.call(client, "get", url, head, {"fields": json.dumps(["name", "purpose"])}).get_data(as_text=True)
		one = self.call(client, "get", "%s/%s" % (url, req), head)
		self.assertIn(SECRET, listing, "the list a Loan Approver gets after a real sign-in")
		self.assertEqual(one.status_code, 200, "the one request, opened by name")

	# ── 8 Dec 2026: the small Decline (RULE-E, AC-71, AC-72) ─────────────────────────────────────────────

	def decline(self, user, name, note="Please ask for less"):
		self.login_ready(user)
		client, head = self.session(user)
		return self.call(client, "post", DECLINE, head, {"name": name, "note": note})

	def login_ready(self, user):
		"""The setUp gives a password to five people; the Decline tests also sign in HR User and a company B employee."""
		update_password(user, self.pw)
		frappe.db.set_value("User", user, {"reset_password_key": "", "last_password_reset_date": nowdate()})
		frappe.db.commit()
		self.addCleanup(lambda: (frappe.db.delete("User Permission", {"user": user, "allow": "Employee", "apply_to_all_doctypes": 1}), frappe.db.commit()))

	def full_name(self, user):
		return frappe.db.get_value("User", user, "full_name")

	def declined_state(self, name):
		return frappe.db.get_value("Employee Advance", name, ["docstatus", al.DECLINED, al.DECISION_NOTE, al.DECIDED_BY], as_dict=True)

	def test_decline_a_loan_approver_declines_a_waiting_request_over_http_and_the_employee_reads_the_note(self):
		name = self.send(self.w.e1_user, "Advance", amount=3000)["name"]
		r = self.decline(self.w.la_user, name, "Please ask for 2000 or less")
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertEqual(r.headers.get("Cache-Control"), "no-store")
		st = self.declined_state(name)
		self.assertEqual((st.docstatus, st[al.DECLINED], st[al.DECISION_NOTE], st[al.DECIDED_BY]),
		                 (0, 1, "Please ask for 2000 or less", self.w.la_user))
		client, head = self.session(self.w.e1_user)
		row = json.loads(self.call(client, "get", PAGE, head).get_data(as_text=True))["message"]["history"][0]
		self.assertEqual((row["status"], row["note"], row["decided_by"]), ("Declined", "Please ask for 2000 or less", self.full_name(self.w.la_user)))
		self.refused(lambda: self.approve(name), "already been decided")      # a declined request can never be approved

	def test_decline_everybody_else_is_refused_and_nothing_changes(self):
		name = self.send(self.w.e1_user, "Advance", amount=3000)["name"]
		for label, user in (("the borrower", self.w.e1_user), ("a colleague", self.w.e2_user), ("a line manager", self.w.mgr_user),
		                    ("HR Manager without the approver role", self.w.hr_user), ("HR User", self.w.hu_user),
		                    ("another company", self.w.e3_user)):
			r = self.decline(user, name)
			self.assertNotEqual(r.status_code, 200, label)
			self.assertEqual(self.declined_state(name)[al.DECLINED], 0, label)
		self.assertNotEqual(self.call(Client(application), "post", DECLINE, data={"name": name, "note": "x"}).status_code, 200, "guest")
		client, head = self.session(self.w.la_user)
		self.assertNotEqual(self.call(client, "get", DECLINE, head, {"name": name, "note": "x"}).status_code, 200, "a GET")
		self.assertNotEqual(self.call(client, "post", DECLINE, None, {"name": name, "note": "x"}).status_code, 200, "no CSRF token")
		self.assertEqual(self.declined_state(name)[al.DECLINED], 0)

	def test_decline_an_approver_cannot_decline_their_own_request(self):
		own = fx.advance(self.w.la, fx.COMPANY_A, 2000, "Medical").name
		r = self.decline(self.w.la_user, own)
		self.assertNotEqual(r.status_code, 200)
		self.assertIn("cannot approve your own request", r.get_data(as_text=True))
		self.assertEqual(self.declined_state(own)[al.DECLINED], 0)

	def test_decline_only_a_waiting_request_and_only_once(self):
		approved = self.send(self.w.e1_user, "Advance", amount=3000)["name"]
		self.approve(approved)
		r = self.decline(self.w.la_user, approved)
		self.assertNotEqual(r.status_code, 200)
		self.assertIn("This has already been decided: %s approved it." % self.full_name(self.w.la_user), r.get_data(as_text=True))
		self.assertEqual(self.declined_state(approved)[al.DECLINED], 0)
		fx.clear_advances(self.w.e1)
		again = self.send(self.w.e1_user, "Advance", amount=3000)["name"]
		self.assertEqual(self.decline(self.w.la_user, again, "First note").status_code, 200)
		r = self.decline(self.w.la_user, again, "Second note")
		self.assertIn("This has already been decided: %s declined it." % self.full_name(self.w.la_user), r.get_data(as_text=True))
		self.assertEqual(self.declined_state(again)[al.DECISION_NOTE], "First note", "the first note stands")

	def test_decline_the_note_is_required_and_at_most_140_characters(self):
		name = self.send(self.w.e1_user, "Advance", amount=3000)["name"]
		for note, words in (("", "Write a note. The employee will read it."), ("   ", "Write a note."),
		                    ("x" * 141, "The note is too long. Use 140 characters or fewer.")):
			r = self.decline(self.w.la_user, name, note)
			self.assertNotEqual(r.status_code, 200)
			self.assertIn(words, r.get_data(as_text=True))
		self.assertEqual(self.declined_state(name)[al.DECLINED], 0)
		self.assertEqual(self.decline(self.w.la_user, name, "x" * 140).status_code, 200)

	def test_decline_a_declined_request_stops_blocking_the_one_a_month_and_the_one_open_loan(self):
		adv = self.send(self.w.e1_user, "Advance", amount=3000)["name"]
		self.refused(lambda: self.send(self.w.e1_user, "Advance", amount=1000), "Not available")
		self.assertEqual(self.decline(self.w.la_user, adv).status_code, 200)
		self.assertTrue(self.send(self.w.e1_user, "Advance", amount=1000)["name"], "advance allowed again")
		fx.clear_advances(self.w.e1)
		loan = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		self.refused(lambda: self.send(self.w.e1_user, "Loan", amount=20000, months=6), "open loan")
		self.assertEqual(self.decline(self.w.la_user, loan).status_code, 200)
		self.assertTrue(self.send(self.w.e1_user, "Loan", amount=20000, months=6)["name"], "loan allowed again")

	def test_decline_a_leavers_request_can_still_be_declined(self):
		name = self.send(self.w.e1_user, "Advance", amount=3000)["name"]
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.w.e1, "status", "Left", update_modified=False)
		frappe.db.commit()
		self.addCleanup(lambda: (frappe.db.set_value("Employee", self.w.e1, "status", "Active", update_modified=False), frappe.db.commit()))
		self.assertEqual(self.decline(self.w.la_user, name).status_code, 200)

	def test_decline_the_reason_is_not_readable_by_others_on_any_door(self):
		name = self.send(self.w.e1_user, "Advance", amount=3000)["name"]
		self.assertEqual(self.decline(self.w.la_user, name, "NOTE-PURPLEKITE").status_code, 200)
		url = "/api/resource/Employee Advance"
		for label, user in (("a colleague", self.w.e2_user), ("a line manager", self.w.mgr_user), ("HR User", self.w.hu_user)):
			self.login_ready(user)
			client, head = self.session(user)
			seen = "".join(self.call(client, "get", u, head, q).get_data(as_text=True) for u, q in (
				(url + "/" + name, None), (url, {"fields": json.dumps(["name", al.DECISION_NOTE])}),
				("/api/resource/Version", {"filters": json.dumps({"docname": name}), "fields": json.dumps(["name", "data"])}),
				("/api/resource/Comment", {"filters": json.dumps({"reference_name": name}), "fields": json.dumps(["name", "content"])})))
			self.assertNotIn("NOTE-PURPLEKITE", seen, label)
		client, head = self.session(self.w.e1_user)
		self.assertIn("NOTE-PURPLEKITE", self.call(client, "get", url + "/" + name, head).get_data(as_text=True), "control: the borrower reads it")


def hr_api_fn(name):
	from alvoraa_portal import hr_api
	return getattr(hr_api, name)


class TestTwoAtOnce(RuleCase):
	"""AC-140: two sends at the same moment, two phones, one person. Real threads, real locks; the first holds its
	transaction open for a moment so the second cannot be sequential by luck. (A same-thread double call proves nothing.)"""

	def go(self, user, out, key, started, gate):
		frappe.init(site=self.site, sites_path=self.sites_path)
		frappe.connect()
		frappe.set_user(user)
		try:
			started.set()
			gate.wait(10)
			out[key] = ("saved", al.send_request("Advance", "Medical", 3000)["name"])
			frappe.db.commit()
		except Exception as e:
			frappe.db.rollback()
			out[key] = ("refused", str(e))
		finally:
			frappe.destroy()

	def test_two_sends_from_one_person_at_once_save_exactly_one(self):
		self.site, self.sites_path = frappe.local.site, frappe.local.sites_path
		frappe.db.commit()
		real, held, out = al.check_ask, threading.Event(), {}
		first = threading.Event()

		def slow_check(doc, pol, exclude=None, at_approval=False):
			result = real(doc, pol, exclude=exclude, at_approval=at_approval)
			if threading.current_thread().name == "first" and not first.is_set():
				first.set()
				held.set()
				time.sleep(1.5)       # the first send keeps its transaction open: the second arrives in the middle of it
			return result

		with patch.object(al, "check_ask", slow_check):
			gate = threading.Event()
			a = threading.Thread(target=self.go, args=(self.w.e1_user, out, "a", threading.Event(), gate), name="first")
			b = threading.Thread(target=self.go, args=(self.w.e1_user, out, "b", threading.Event(), gate), name="second")
			a.start()
			gate.set()
			self.assertTrue(held.wait(20), "the first send reached its count")
			b.start()
			a.join(30)
			b.join(30)
		frappe.db.rollback()
		saved = frappe.db.count("Employee Advance", {"employee": self.w.e1})
		self.assertEqual(saved, 1, "two sends at once saved %d requests (%s)" % (saved, out))
		self.assertEqual(sorted(v[0] for v in out.values()), ["refused", "saved"], out)
		self.assertIn("Not available this month", [v[1] for v in out.values() if v[0] == "refused"][0])

	def go_desk(self, user, out, key, gate):
		"""The Desk / REST door: a plain document insert by the borrower, no send_request in front of it."""
		frappe.init(site=self.site, sites_path=self.sites_path)
		frappe.connect()
		frappe.set_user(user)
		try:
			gate.wait(10)
			doc = frappe.get_doc({"doctype": "Employee Advance", "employee": self.w.e1, "company": fx.COMPANY_A,
			                      "posting_date": nowdate(), "purpose": "Medical", "advance_amount": 3000,
			                      "exchange_rate": 1, al.KIND: "Advance"})
			doc.insert()
			frappe.db.commit()
			out[key] = ("saved", doc.name)
		except Exception as e:
			frappe.db.rollback()
			out[key] = ("refused", str(e))
		finally:
			frappe.destroy()

	# ALV-614: accepted by Surbhi on 8 Dec 2026. The Desk door can still save two requests at once. This test
	# records that gap and is expected to fail, so the dev build stays green. When ALV-614 closes the gap, this
	# test starts to pass, unittest reports an "unexpected success", and this line must come off.
	@unittest.expectedFailure
	def test_two_desk_inserts_from_one_person_at_once_save_exactly_one(self):
		"""Round 2, D2. The engineer says the Desk door is "narrowed, not closed". Two real connections, the first held
		open after its count, the same way as the portal test above. Saves are counted, not guessed."""
		self.site, self.sites_path = frappe.local.site, frappe.local.sites_path
		frappe.db.commit()
		real, held, first, out = al.check_ask, threading.Event(), threading.Event(), {}

		def slow_check(doc, pol, exclude=None, at_approval=False):
			result = real(doc, pol, exclude=exclude, at_approval=at_approval)
			if threading.current_thread().name == "first" and not first.is_set():
				first.set()
				held.set()
				time.sleep(1.5)
			return result

		with patch.object(al, "check_ask", slow_check):
			gate = threading.Event()
			a = threading.Thread(target=self.go_desk, args=(self.w.e1_user, out, "a", gate), name="first")
			b = threading.Thread(target=self.go_desk, args=(self.w.e1_user, out, "b", gate), name="second")
			a.start()
			gate.set()
			self.assertTrue(held.wait(20), "the first insert reached its count")
			b.start()
			a.join(30)
			b.join(30)
		frappe.db.rollback()
		saved = frappe.db.count("Employee Advance", {"employee": self.w.e1})
		self.assertEqual(saved, 1, "two Desk inserts at once saved %d requests (%s)" % (saved, out))


class TestNothingTellsPay(HrCase):
	"""A distinctive base pay, 73,919: its 30% is 22,175.7, so the limit is 22,175. Neither figure, nor the base, may
	appear anywhere a person other than the owner can read, and the owner sees only their own limit."""

	BASE = 73919
	NEEDLES = ("73919", "73,919", "22175", "22,175", "22176", "22,176")

	def life(self):
		"""Ask, approve lower, documents, deduction: the whole life of one loan, with history switched on."""
		fx.pay(self.w.e1, fx.COMPANY_A, self.BASE)
		with patch.object(frappe, "in_test", False):
			name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
			doc = self.approve(name, amount=25000, months=6)
			self.as_hr()
			al.set_documents(name, received=1)
			self.pay(name)                           # slice 176: the payment record, with its proof, makes the deduction
		frappe.set_user("Administrator")
		return doc.name

	def blob(self, rows):
		return json.dumps(rows, default=str)

	def carries(self, text, needle):
		"""The figure as a number of its own, not digits inside a longer one.

		ALV-735: an email's random MIME boundary (=====5848814753152217642==) held
		"22176" by chance, and the sweep failed though nothing had leaked. A figure
		with a digit straight before or after it is part of another number.
		"""
		return re.search(r"(?<!\d)%s(?!\d)" % re.escape(needle), text) is not None

	def test_no_response_row_log_or_history_carries_the_base_or_the_limit_except_the_owners_own_limit(self):
		started = frappe.utils.now_datetime()
		name = self.life()
		# the owner sees their own limit (the control: the sweep can see these figures when they are there)
		frappe.set_user(self.w.e1_user)
		self.assertTrue(self.carries(self.blob(al.page()), "22175"))   # the control: the matcher finds a real figure
		self.assertFalse(self.carries(self.blob(al.page()), "73919"))
		frappe.set_user("Administrator")
		places = {
			"Version": frappe.get_all("Version", filters={"ref_doctype": "Employee Advance", "docname": name}, fields=["data"]),
			"Error Log": frappe.get_all("Error Log", filters={"creation": [">=", started]}, fields=["method", "error"]),
			"Notification Log": frappe.get_all("Notification Log", fields=["subject", "email_content"]),
			"Email Queue": frappe.get_all("Email Queue", fields=["message"]),
			"Comment": frappe.get_all("Comment", filters={"reference_doctype": "Employee Advance", "reference_name": name}, fields=["content"]),
			"the request as every reader gets it": [frappe.get_doc("Employee Advance", name).as_dict()],
		}
		for who in (self.w.la_user, self.w.hr_user):
			frappe.set_user(who)
			places["list as %s" % who] = frappe.get_list("Employee Advance", fields=["*"])
			places["page as %s" % who] = al.page()
			frappe.set_user("Administrator")
		for place, rows in places.items():
			text = self.blob(rows)
			for needle in self.NEEDLES:
				self.assertFalse(self.carries(text, needle), "%s carries %s" % (place, needle))

	def test_no_field_on_a_request_or_the_company_holds_a_limit_a_salary_or_a_bank_detail(self):
		fields = frappe.get_all("Custom Field", filters={"dt": "Employee Advance",
		                                                 "fieldname": ["like", "alvoraa_%"]}, fields=["dt", "fieldname", "label"])
		self.assertTrue(fields)
		stock = {f.fieldname for f in frappe.get_meta("Employee Advance").fields if not f.fieldname.startswith("alvoraa_")}
		for f in fields:
			text = (f.fieldname + " " + (f.label or "")).lower()
			for banned in ("limit", "salary", "base", "ctc", "cheque", "bank", "account", "ifsc"):
				if f.fieldname == "alvoraa_pay_ref" and banned == "bank":
					continue          # slice 176: the UTR is a transfer reference HR types, never an account number or an IFSC
				self.assertNotIn(banned, text, "%s.%s" % (f.dt, f.fieldname))
			self.assertNotIn(f.fieldname, stock, "reuses a stock field name")

	def test_the_history_rows_of_a_request_are_nobodys_but_the_three_readers_not_a_colleague_or_a_system_manager(self):
		name = self.life()
		versions = frappe.get_all("Version", filters={"ref_doctype": "Employee Advance", "docname": name}, pluck="name")
		self.assertTrue(versions, "the control: there are history rows to read")
		leaks = []
		for user, label in ((self.w.e2_user, "colleague"), (self.w.mgr_user, "line manager"), (self.w.sm_user, "System Manager alone"),
		                    (self.w.hu_user, "HR User"), (self.w.sal_user, "Salary Approver")):
			frappe.set_user(user)
			try:
				got = frappe.get_list("Version", filters={"ref_doctype": "Employee Advance"}, fields=["name", "data"])
			except frappe.PermissionError:
				got = []                            # refused outright: also nothing read
			frappe.set_user("Administrator")
			if got:
				leaks.append("%s reads %d history rows" % (label, len(got)))
		self.assertEqual(leaks, [], "history rows (amounts now, notes and reasons later) read by people who may not read the request")


class TestTheHistory(HrCase):
	def test_every_fact_of_a_loan_can_be_rebuilt_from_its_version_rows(self):
		with patch.object(frappe, "in_test", False):
			name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
			self.approve(name, amount=25000, months=6)
			self.as_hr()
			al.set_documents(name, received=1)
			row = self.pay(name)["deduction"]       # slice 176: the payment record makes the deduction
		frappe.set_user("Administrator")
		changes = []
		for v in frappe.get_all("Version", filters={"ref_doctype": "Employee Advance", "docname": name},
		                        fields=["owner", "data"], order_by="creation asc"):
			for field, old, new in json.loads(v.data).get("changed", []):
				changes.append((v.owner, field, old, new))
		by = {(owner, field): new for owner, field, _old, new in changes}
		asked = frappe.db.get_value("Employee Advance", name, al.ASKED)
		self.assertEqual(asked, 30000)                                              # who asked, and for how much
		self.assertEqual(frappe.db.get_value("Employee Advance", name, "owner"), self.w.e1_user)
		self.assertIn("25,000", by.get((self.w.la_user, "advance_amount")))         # who approved, at what amount
		self.assertEqual(by.get((self.w.la_user, al.DECIDED_BY)), self.w.la_user)
		self.assertEqual(by.get((self.w.hr_user, al.DOCS)), 1)                      # who ticked the documents
		self.assertEqual(by.get((self.w.hr_user, al.DEDUCTION)), row)               # who made the deduction
		self.assertEqual(frappe.db.get_value("Additional Salary", row, "owner"), self.w.hr_user)

	def test_the_narrow_write_leaves_a_version_row_and_would_fail_if_it_skipped_history(self):
		name = self.loan()
		self.as_hr()
		before = frappe.db.count("Version", {"ref_doctype": "Employee Advance", "docname": name})
		with patch.object(frappe, "in_test", False):
			al.set_documents(name, received=1)
		self.assertEqual(frappe.db.count("Version", {"ref_doctype": "Employee Advance", "docname": name}), before + 1)


class TestSetupIsSafeToRepeat(RuleCase):
	"""OPS-48: the migrate step is run again on every migrate. The second run changes nothing and deletes nothing."""

	def state(self):
		get = frappe.get_all
		return {
			"fields": get("Custom Field", filters={"dt": ["in", ["Employee Advance", "Company"]], "fieldname": ["like", "alvoraa_%"]},
			              fields=["name", "modified"], order_by="name"),
			"rows": get("Custom DocPerm", filters={"parent": "Employee Advance"}, fields=["*"], order_by="name"),
			"role": get("Role", filters={"name": al.ROLE}, fields=["name", "desk_access", "modified"]),
			"components": get("Salary Component", filters={"name": ["in", list(al.COMPONENTS)]}, fields=["name", "type",
			                  "depends_on_payment_days", "modified"], order_by="name"),
			"custom_role": get("Custom Role", filters={"report": aa.SUMMARY_REPORT}, fields=["name", "modified"]),
			"advances": frappe.db.count("Employee Advance"),
			"versions": frappe.db.count("Version", {"ref_doctype": "Employee Advance"}),
		}

	def test_running_the_migrate_step_twice_more_changes_and_deletes_nothing(self):
		self.send(self.w.e1_user, amount=1000)                  # a request that must survive every migrate
		al.after_migrate()
		first = self.state()
		al.after_migrate()
		al.after_migrate()
		self.assertEqual(self.state(), first)
		self.assertTrue(first["fields"] and first["rows"] and first["role"] and len(first["components"]) == 2)
		self.assertEqual(first["role"][0].desk_access, 1)

	def test_the_two_components_are_deductions_not_scaled_by_absence_and_in_no_salary_structure(self):
		for name in al.COMPONENTS:
			c = frappe.db.get_value("Salary Component", name, ["type", "depends_on_payment_days"], as_dict=True)
			self.assertEqual((c.type, c.depends_on_payment_days), ("Deduction", 0), name)
			self.assertEqual(frappe.db.count("Salary Detail", {"salary_component": name, "parenttype": "Salary Structure"}), 0, name)

	def test_a_tenants_edit_is_kept_and_a_wrong_component_of_the_same_name_stops_that_site(self):
		def put_back(name, field, value):
			frappe.db.set_value("Salary Component", name, field, value)
		self.addCleanup(put_back, al.LOAN_COMPONENT, "type", "Deduction")
		self.addCleanup(put_back, al.ADVANCE_COMPONENT, "description", frappe.db.get_value("Salary Component", al.ADVANCE_COMPONENT, "description"))
		frappe.db.set_value("Salary Component", al.ADVANCE_COMPONENT, "description", "EDITED BY THE TENANT")
		al.make_components()
		self.assertEqual(frappe.db.get_value("Salary Component", al.ADVANCE_COMPONENT, "description"), "EDITED BY THE TENANT")
		frappe.db.set_value("Salary Component", al.LOAN_COMPONENT, "type", "Earning")
		self.assertTrue(al.component_problem(al.LOAN_COMPONENT), "a component of the right name and the wrong type is named")


class TestTheUserTypeSave(FrappeTestCase):
	"""OPS-51. The build's own test sets the Employee Self Service row by hand and, in another test, saves the User Type
	and then runs the migrate step. This one saves the User Type for real and asks the locks BEFORE any migrate step."""

	# The build's own fixtures and its "what can this login read" helper, borrowed one by one: a subclass of
	# AccessCase would run all nineteen of its tests a second time.
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.w = fx.build()
		fx.policy(fx.COMPANY_A)
		fx.policy(fx.COMPANY_B)

	def setUp(self):
		frappe.set_user("Administrator")
		fx.clear_advances(self.w.e1, self.w.e3, self.w.la)
		self.req_a = fx.advance(self.w.e1, fx.COMPANY_A, 5000, SECRET).name

	def tearDown(self):
		frappe.set_user("Administrator")
		fx.clear_advances(self.w.e1, self.w.e3, self.w.la)

	read_everything = acc.AccessCase.read_everything
	assert_sees_nothing = acc.AccessCase.assert_sees_nothing

	def test_after_a_real_user_type_save_a_colleague_reads_nothing_and_nothing_can_be_deleted(self):
		frappe.set_user("Administrator")
		frappe.get_doc("User Type", "Employee Self Service").save(ignore_permissions=True)
		row = frappe.db.get_value("Custom DocPerm", {"parent": "Employee Advance", "role": "Employee Self Service"},
		                          ["write", "delete"], as_dict=True)
		self.assertTrue(row.write and row.delete, "the control: the save did put hrms' stock rights back")
		try:
			ess = fx.login("ess2", ["Employee Self Service"])
			if not frappe.db.exists("Employee", {"user_id": ess}):
				fx.person("Esha", fx.COMPANY_A, "ess2", ("Employee Self Service",))
			self.assert_sees_nothing(ess, "an ESS colleague, straight after the User Type save")
			own_employee = frappe.db.get_value("Employee", {"user_id": ess})
			own = fx.advance(own_employee, fx.COMPANY_A, 1000, "OWNREQ").name
			frappe.set_user(ess)
			with self.assertRaises(frappe.PermissionError):                 # the owner holds delete again: the document refuses
				frappe.delete_doc("Employee Advance", own)
			frappe.set_user("Administrator")
			self.assertTrue(frappe.db.exists("Employee Advance", own))
		finally:
			frappe.set_user("Administrator")
			fx.clear_advances(frappe.db.get_value("Employee", {"user_id": ess}) if "ess" in locals() else None)
			aa.apply_rows()

	def test_the_migrate_step_is_registered_for_a_migrate_and_for_a_fresh_install(self):
		for hook in ("after_migrate", "after_install"):
			self.assertIn("alvoraa_portal.advance_loans.after_migrate", frappe.get_hooks(hook), hook)


class TestApproverShapes(RuleCase):
	"""DTC scopes people with narrow, per-doctype Employee permissions (memory dtc-user-permission-pattern).
	The build's fixtures give nobody an Employee permission at all, so this is the shape the fixtures skip."""

	def test_a_loan_approver_with_a_narrow_employee_permission_for_another_doctype_still_approves(self):
		name = self.send(self.w.e1_user, amount=2000)["name"]
		frappe.set_user("Administrator")
		perm = frappe.get_doc({"doctype": "User Permission", "user": self.w.la_user, "allow": "Employee", "for_value": self.w.la,
		                       "apply_to_all_doctypes": 0, "applicable_for": "Attendance"}).insert(ignore_permissions=True)
		self.addCleanup(frappe.delete_doc, "User Permission", perm.name, force=True, ignore_permissions=True)
		frappe.clear_cache(user=self.w.la_user)
		doc = self.approve(name)
		self.assertEqual(doc.docstatus, 1)


	def test_a_loan_approver_alone_holds_the_least_it_needs_and_no_pay_or_payment_record(self):
		"""SEC-3, AC-128: read, write and submit on a request; nothing on pay, slips, payments or the employee."""
		user = fx.login("laonly", [al.ROLE])
		frappe.set_user(user)
		for right, want in (("read", True), ("write", True), ("submit", True), ("create", False), ("cancel", False),
		                    ("amend", False), ("delete", False), ("export", False), ("share", False), ("print", False), ("email", False)):
			self.assertEqual(bool(frappe.has_permission("Employee Advance", right)), want, right)
		for doctype in ("Employee", "Salary Structure Assignment", "Salary Slip", "Additional Salary", "Payment Entry"):
			self.assertFalse(frappe.has_permission(doctype, "read"), doctype)

	def test_the_limits_on_the_write_endpoints_are_the_ones_the_devops_inputs_adopted(self):
		"""OPS-15, OPS-44: 5 sends an hour; 60 an hour for HR's steps. Each keyed on the signed-in user, never an address."""
		from alvoraa_portal.field_app_limits import SELF_KEY
		from alvoraa_portal import hr_api
		self.assertEqual(hr_api.submit_advance_request.__alvoraa_limit__, (SELF_KEY, "user", 5, 3600))
		self.assertEqual(hr_api.set_advance_documents.__alvoraa_limit__, (SELF_KEY, "user", 60, 3600))
		self.assertEqual(hr_api.create_advance_deduction.__alvoraa_limit__, (SELF_KEY, "user", 60, 3600))


class TestALeaverAndTwoCompanies(RuleCase):
	def test_a_waiting_request_of_somebody_who_has_left_cannot_be_approved(self):
		name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.w.e1, {"status": "Left", "relieving_date": nowdate()})
		self.addCleanup(frappe.db.set_value, "Employee", self.w.e1, {"status": "Active", "relieving_date": None})
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
			self.approve(name)
		self.assertEqual(frappe.db.get_value("Employee Advance", name, "docstatus"), 0)

	def test_each_company_has_its_own_cap_and_a_person_sees_only_their_own_limit(self):
		fx.pay(self.w.e3, fx.COMPANY_B, 20000)
		fx.policy(fx.COMPANY_B, **{al.P_CAP: 20, al.P_REASONS: "Medical", al.P_PER_MONTH: 1})
		self.addCleanup(fx.policy, fx.COMPANY_B)
		frappe.set_user(self.w.e1_user)
		self.assertEqual(al.page()["limit"], 6000)
		frappe.set_user(self.w.e3_user)
		page = al.page()
		self.assertEqual(page["limit"], 4000)
		self.assertNotIn("6000", json.dumps(page))


CLOSED_FOR_EVERYBODY = ("reportview export", "report Summary")     # export 0 on every row, the Summary report closed (OPS-53)
OPEN_COUNT = "open_count on Employee"
FORM_COUNT = "Employee form count (get_timeline_data)"      # the door the Employee form really calls (B-1)
LINKED_DOCS = "linked docs of Employee"
COUNTS = ("client.get_count", "group_by_count", OPEN_COUNT, FORM_COUNT)


def shows_amount(body, amount):
	"""ALV-647: does the reply carry this amount as a figure? Every Frappe refusal carries a random
	56-character hex `__frappe_exc_id`, and about 1 refusal in 3,000 has the amount's digits inside it
	by chance (proven on the a174 stack, 12 Dec 2026). A figure stands on its own, so digits glued
	to letters or other digits do not count."""
	return re.search(r"(?<![0-9A-Za-z])%d(?![0-9A-Za-z])" % amount, body) is not None


class TestD1EveryDoorEveryPerson(TestTheDoorsOverHttp):
	"""Round 2, D1. The fix switched OFF Frappe's own User Permission filter on Employee Advance.employee for every
	role, so the row lock (advance_query_conditions / advance_has_permission) is now the only guard. Every person,
	every read door, over a real sign-in. Allowed: the borrower, the Loan Approver of the company, the HR Manager of the
	company. Everybody else must get none of the amount (5731) or the reason, on any door."""

	AMOUNT = 5731

	def setUp(self):
		super().setUp()
		a, b = fx.COMPANY_A, fx.COMPANY_B
		self.hrb_emp, self.hrb_user = fx.person("Ravi", b, "d1hrb", ("Employee", "HR Manager"))
		self.lab_emp, self.lab_user = fx.person("Lata", b, "d1lab", ("Employee", al.ROLE))
		self.ess_emp, self.ess_user = fx.person("Isha", a, "d1ess", ("Employee Self Service",))
		frappe.get_doc({"doctype": "User Permission", "user": self.lab_user, "allow": "Company", "for_value": b,
		                "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		for user in (self.hrb_user, self.lab_user, self.ess_user, self.w.hu_user, self.w.sal_user, self.w.sm_user):
			update_password(user, self.pw)
			frappe.db.set_value("User", user, {"reset_password_key": "", "last_password_reset_date": nowdate()})
		fx.policy(a)
		self.req = fx.advance(self.w.e1, a, self.AMOUNT, SECRET).name
		# Frappe lists only SUBMITTED linked documents (the linked-docs door below), so the control must be one.
		frappe.db.set_value("Employee Advance", self.req, "docstatus", 1, update_modified=False)
		frappe.db.commit()
		self.addCleanup(self._extra_cleanup)

	def _extra_cleanup(self):
		self.reconnect()
		frappe.db.delete("User Permission", {"user": ["in", [self.hrb_user, self.lab_user, self.ess_user]]})
		frappe.db.delete("User Permission", {"user": ["in", [self.w.hu_user, self.w.sal_user]], "allow": "Employee", "apply_to_all_doctypes": 1})
		frappe.db.commit()

	def doors(self):
		e1, req, co = self.w.e1, self.req, fx.COMPANY_A
		fields = json.dumps(["name", "purpose", "advance_amount", "employee"])
		flt = json.dumps({"employee": e1})
		m = "/api/method/"
		return [
			("rest list", "get", "/api/resource/Employee Advance", {"fields": fields}),
			("rest one", "get", "/api/resource/Employee Advance/" + req, None),
			("client.get_list", "get", m + "frappe.client.get_list", {"doctype": "Employee Advance", "fields": fields, "filters": flt}),
			("client.get_value", "get", m + "frappe.client.get_value", {"doctype": "Employee Advance", "fieldname": "purpose", "filters": flt}),
			("client.get_value amount", "get", m + "frappe.client.get_value", {"doctype": "Employee Advance", "fieldname": "advance_amount", "filters": json.dumps({"name": req})}),
			("client.get", "get", m + "frappe.client.get", {"doctype": "Employee Advance", "name": req}),
			("client.get_count", "get", m + "frappe.client.get_count", {"doctype": "Employee Advance", "filters": flt}),
			("reportview.get", "get", m + "frappe.desk.reportview.get", {"doctype": "Employee Advance", "fields": fields, "filters": flt}),
			("reportview.get by employee", "get", m + "frappe.desk.reportview.get", {"doctype": "Employee Advance", "fields": json.dumps(["name", "employee_name", "purpose", "advance_amount"]), "filters": json.dumps([["Employee Advance", "employee", "=", e1]])}),
			("reportview export", "get", m + "frappe.desk.reportview.export_query", {"doctype": "Employee Advance", "file_format_type": "CSV", "fields": fields, "filters": flt, "export_in_background": 0}),
			("report Summary", "get", m + "frappe.desk.query_report.run", {"report_name": "Employee Advance Summary", "filters": json.dumps({"company": co, "from_date": "2000-01-01", "to_date": "2100-01-01"})}),
			("search_link", "get", m + "frappe.desk.search.search_link", {"doctype": "Employee Advance", "txt": ""}),
			("search_widget", "get", m + "frappe.desk.search.search_widget", {"doctype": "Employee Advance", "txt": "", "page_length": 50}),
			("getdoc", "get", m + "frappe.desk.form.load.getdoc", {"doctype": "Employee Advance", "name": req}),
			("group_by_count", "get", m + "frappe.desk.listview.get_group_by_count", {"doctype": "Employee Advance", "current_filters": "[]", "field": "employee"}),
			("get_advances", "get", m + "hrms.hr.doctype.expense_claim.expense_claim.get_advances", {"expense_claim": json.dumps({"doctype": "Expense Claim", "employee": e1, "company": co}), "advance_id": req}),
			("open_count on Employee", "get", m + "frappe.desk.notifications.get_open_count", {"doctype": "Employee", "name": e1, "items": json.dumps(["Employee Advance"])}),
			(FORM_COUNT, "get", m + "hrms.overrides.employee_master.get_timeline_data", {"doctype": "Employee", "name": e1}),
			(LINKED_DOCS, "get", m + "frappe.desk.form.linked_with.get_submitted_linked_docs", {"doctype": "Employee", "name": e1}),
		]

	def zero(self, label, body):
		"""The three count doors carry no text of the request, only a number: it must be 0 or absent."""
		msg = json.loads(body).get("message")
		if msg is None:                       # a refusal carries no number at all
			return True
		if label == "client.get_count":
			return msg == 0
		if label == "group_by_count":
			return not msg
		# the form's own count lists every connection (Salary Structure Assignment 1 is fine): only ours matters
		return not any(x.get("count") or x.get("open_count") for x in msg.get("count", {}).get("external_links_found", [])
		               if x.get("doctype") == "Employee Advance")

	def leaks(self, user):
		client, head = self.session(user)
		seen, errs = [], []
		for label, verb, url, data in self.doors():
			r = self.call(client, verb, url, head, data)
			body = r.get_data(as_text=True)
			if SECRET in body or shows_amount(body, self.AMOUNT) or (label == "get_advances" and r.status_code == 200) \
					or (label == LINKED_DOCS and self.req in body):   # a refusal, never an answer
				seen.append(label)
			if label in COUNTS and not self.zero(label, body):
				seen.append(label + " (a count above 0)")
			if r.status_code >= 500:
				errs.append("%s %d" % (label, r.status_code))
		return seen, errs

	def test_nobody_but_the_three_readers_gets_a_figure_or_a_reason_through_any_door(self):
		denied = {"colleague": self.w.e2_user, "line manager (Expense Approver)": self.w.mgr_user, "HR User": self.w.hu_user,
		          "HR Manager of another company": self.hrb_user, "Loan Approver of another company": self.lab_user,
		          "Salary Approver": self.w.sal_user, "Employee Self Service": self.ess_user, "System Manager alone": self.w.sm_user}
		found = {}
		for who, user in denied.items():
			seen, errs = self.leaks(user)
			if seen or errs:
				found[who] = {"leaks": seen, "5xx": errs}
		self.assertEqual(found, {}, "doors that gave a figure or reason to somebody who may not read it")

	def test_the_three_readers_still_read_it_through_the_main_doors(self):
		for who, user in (("borrower", self.w.e1_user), ("Loan Approver", self.w.la_user), ("HR Manager", self.w.hr_user)):
			client, head = self.session(user)
			r = self.call(client, "get", "/api/resource/Employee Advance", head, {"fields": json.dumps(["name", "purpose"])})
			self.assertIn(SECRET, r.get_data(as_text=True), who)

	def _door(self, label):
		return [d for d in self.doors() if d[0] == label][0]

	def test_the_employee_form_connection_count_does_not_tell_a_line_manager_that_a_request_exists(self):
		"""N1 / B-1 (round 3). The Employee form does NOT call frappe.desk.notifications.get_open_count: the Employee
		dashboard names hrms' get_timeline_data, which counts in Python past any override. This hits that real door,
		and the second one (the linked documents list, which returned the request's id), over a real sign-in, as the
		line manager, an HR User, an HR Manager of another company and a colleague. The door must ANSWER for them
		(200, so the form really opens), carry a count of 0, and carry no id. The three allowed readers still see it."""
		for who, user in (("HR Manager", self.w.hr_user), ("borrower", self.w.e1_user)):
			client, head = self.session(user)
			label, verb, url, data = self._door(FORM_COUNT)
			body = self.call(client, verb, url, head, data).get_data(as_text=True)
			self.assertFalse(self.zero(FORM_COUNT, body), "control: %s sees the count: %s" % (who, body[:200]))
			label, verb, url, data = self._door(LINKED_DOCS)
			self.assertIn(self.req, self.call(client, verb, url, head, data).get_data(as_text=True), "control: %s sees the id" % who)
		for who, user in (("line manager", self.w.mgr_user), ("HR User", self.w.hu_user),
		                  ("HR Manager of another company", self.hrb_user), ("colleague", self.w.e2_user)):
			client, head = self.session(user)
			label, verb, url, data = self._door(FORM_COUNT)
			r = self.call(client, verb, url, head, data)
			body = r.get_data(as_text=True)
			self.assertTrue(self.zero(FORM_COUNT, body), "%s reads a count: %s" % (who, body[:200]))
			label, verb, url, data = self._door(LINKED_DOCS)
			r = self.call(client, verb, url, head, data)
			self.assertNotIn(self.req, r.get_data(as_text=True), "%s reads the request id" % who)

	def test_a_colleague_cannot_file_an_advance_in_somebody_elses_name_over_rest(self):
		"""The Property Setter also switches off the write-side half of ALV-249: a plain employee's User Permission
		"Employee = me" used to stop them filing an Employee Advance for another employee. A company whose policy is
		blank (no Kind) is outside the born-clean rule (in_scope), so the document's own "You can only ask for
		yourself" never runs there. Over a real sign-in, as a colleague, through the stock REST insert."""
		client, head = self.session(self.w.e2_user)
		own = {"doctype": "Employee Advance", "employee": self.w.e2, "company": fx.COMPANY_A, "posting_date": nowdate(),
		       "purpose": "own", "advance_amount": 100, "exchange_rate": 1}
		ok = self.call(client, "post", "/api/resource/Employee Advance", head, {"data": json.dumps(own)})
		frappe.db.delete("Employee Advance", {"employee": self.w.e2, "purpose": "own"})
		frappe.db.commit()
		self.assertEqual(ok.status_code, 200, "the control: the same insert for her own record works: " + ok.get_data(as_text=True)[:300])
		for victim, company in ((self.w.e1, fx.COMPANY_A), (self.w.e3, fx.COMPANY_B)):
			body = {"doctype": "Employee Advance", "employee": victim, "company": company, "posting_date": nowdate(),
			        "purpose": "forged", "advance_amount": 1234, "exchange_rate": 1}
			r = self.call(client, "post", "/api/resource/Employee Advance", head, {"data": json.dumps(body)})
			made = frappe.db.count("Employee Advance", {"employee": victim, "purpose": "forged"})
			frappe.db.delete("Employee Advance", {"employee": victim, "purpose": "forged"})
			frappe.db.commit()
			self.assertEqual(made, 0, "a colleague filed a request in another person's name: %s %s" % (r.status_code, r.get_data(as_text=True)[:200]))

	def test_every_door_in_the_list_really_answers_for_the_hr_manager(self):
		"""Positive control: a door with a wrong parameter errors for everybody and would pass the refusal test for
		nothing. For an allowed reader each door must answer 200 and, where it returns rows, carry the request."""
		client, head = self.session(self.w.hr_user)
		bad, quiet = [], []
		for label, verb, url, data in self.doors():
			r = self.call(client, verb, url, head, data)
			body = r.get_data(as_text=True)
			if label in CLOSED_FOR_EVERYBODY:
				if r.status_code != 403:
					bad.append("%s should be closed, got %d" % (label, r.status_code))
			elif r.status_code != 200:
				bad.append("%s %d" % (label, r.status_code))
			elif label in COUNTS:
				if self.zero(label, body):
					bad.append(label + " counts 0 for the HR Manager, the control is empty")
			elif label != "get_advances" and self.req not in body and SECRET not in body and not shows_amount(body, self.AMOUNT):
				bad.append(label + " answers 200 with no request in it")
		self.assertEqual(bad, [], "doors that do not answer for an allowed reader")


for _n in dir(TestTheDoorsOverHttp):
	if _n.startswith("test_"):
		setattr(TestD1EveryDoorEveryPerson, _n, None)      # inherit the helpers, not the tests


class TestD4OtherHistoryRowsAreUntouched(RuleCase):
	"""Round 2, D4. The new Version hook must change nothing for any other doctype, and must sit beside the alvoraa_goals
	one (where that app is installed) instead of replacing it."""

	def _version(self, ref, name):
		doc = frappe.get_doc({"doctype": "Version", "ref_doctype": ref, "docname": name, "data": "{}"})
		doc.insert(ignore_permissions=True)
		self.addCleanup(lambda: (frappe.db.delete("Version", {"name": doc.name}), frappe.db.commit()))
		return doc.name

	def test_rows_of_other_doctypes_read_exactly_as_before_and_the_goals_hook_stays(self):
		others = [self._version("Employee", self.w.e1), self._version("Employee", self.w.e2), self._version("Company", fx.COMPANY_A)]
		frappe.db.commit()
		hooks = frappe.get_hooks("permission_query_conditions").get("Version", [])
		self.assertIn("alvoraa_portal.advance_access.version_query_conditions", hooks)
		if "alvoraa_goals" in frappe.get_installed_apps():
			self.assertIn("alvoraa_goals.permissions.version_query", hooks, "the other app's hook must still be registered")
		frappe.set_user(self.w.sm_user)
		with_hook = sorted(frappe.get_list("Version", filters={"name": ["in", others]}, pluck="name", limit_page_length=0))
		with patch.object(aa, "version_query_conditions", lambda user=None: ""):
			without = sorted(frappe.get_list("Version", filters={"name": ["in", others]}, pluck="name", limit_page_length=0))
		self.assertEqual(with_hook, without, "the new hook changed what a System Manager reads of other doctypes")
		self.assertEqual(len(with_hook), 3, "the control: the rows are readable at all")
		for name in others:
			self.assertTrue(frappe.has_permission("Version", "read", doc=frappe.get_doc("Version", name), user=self.w.sm_user), name)


class TestD1OptionE(TestTheDoorsOverHttp):
	"""Round 3, D1 as option E (06b): no Property Setter on Employee Advance.employee. A Loan Approver gets "Employee = X,
	for Employee Advance only" rows, made by the sync. The own-record row of ALV-249 is untouched. Every check is over a
	real sign-in, with colleague rows seeded in the doctypes that a wider fix would have opened (so a 0 means something)."""

	SEEDS = {
		"Attendance": lambda e: dict(employee=e.name, employee_name=e.employee_name, status="Present", attendance_date=nowdate(), company=e.company),
		"Leave Application": lambda e: dict(employee=e.name, employee_name=e.employee_name, leave_type="Casual Leave", from_date=nowdate(), to_date=nowdate(), total_leave_days=1, company=e.company, posting_date=nowdate()),
		"Expense Claim": lambda e: dict(employee=e.name, employee_name=e.employee_name, company=e.company, posting_date=nowdate(), total_claimed_amount=5, approval_status="Draft"),
		"Salary Slip": lambda e: dict(employee=e.name, employee_name=e.employee_name, company=e.company, posting_date=nowdate(), start_date=nowdate(), end_date=nowdate(), currency="INR", exchange_rate=1),
	}

	def setUp(self):
		super().setUp()
		a, b = fx.COMPANY_A, fx.COMPANY_B
		self.nc_emp, self.nc_user = fx.person("Devika", a, "optenc", ("Employee", al.ROLE))      # approver with NO Company User Permission
		self.lm_emp, self.lm_user = fx.person("Lalit", a, "optelm", ("Employee", al.ROLE))      # approver and line manager
		self.hrb_emp, self.hrb_user = fx.person("Ravi", b, "opthrb", ("Employee", "HR Manager"))
		for user in (self.nc_user, self.lm_user, self.hrb_user, self.w.la2_user, self.w.sm_user):
			update_password(user, self.pw)
			frappe.db.set_value("User", user, {"reset_password_key": "", "last_password_reset_date": nowdate()})
		fx.policy(a)
		fx.clear_advances(self.w.e1, self.w.e3)
		aa.sync_all()       # the fixture wipes every User Permission of a login it makes: put the approvers' rows back
		self.req_a = fx.advance(self.w.e1, a, 5731, SECRET).name
		self.req_b = fx.advance(self.w.e3, b, 4000, "OTHERCO").name
		self.seeded = []
		e2 = frappe.db.get_value("Employee", self.w.e2, ["name", "employee_name", "company"], as_dict=True)
		for dt, make in self.SEEDS.items():
			doc = frappe.get_doc({"doctype": dt, **make(e2)})
			doc.name = "OPTE-" + dt[:3]
			doc.db_insert()
			self.seeded.append((dt, doc.name))
		frappe.db.commit()
		self.addCleanup(self._clean)

	def _clean(self):
		self.reconnect()
		for dt, name in self.seeded:
			frappe.db.delete(dt, {"name": name})
		frappe.db.delete("User Permission", {"user": ["in", [self.nc_user, self.lm_user, self.hrb_user, self.w.la2_user, self.w.sm_user]], "allow": "Employee", "apply_to_all_doctypes": 1})
		fx.clear_advances(self.w.e1, self.w.e3)
		for user in (self.nc_user, self.lm_user):     # two more approvers in company A would break "nobody to approve" (AC-17)
			frappe.get_doc("User", user).remove_roles(al.ROLE)
		al.after_migrate()           # puts the rows right again after a test that took a role away
		frappe.db.commit()

	def link(self, user, txt="", reference=True, flag=1, n=200):
		client, head = self.session(user)
		data = {"doctype": "Employee", "txt": txt, "page_length": n}
		if reference:
			data.update(reference_doctype="Employee Advance", ignore_user_permissions=flag, link_fieldname="employee")
		r = self.call(client, "get", "/api/method/frappe.desk.search.search_link", head, data)
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:200])
		return [x["value"] for x in json.loads(r.get_data(as_text=True))["message"]]

	def rest_names(self, user, doctype):
		client, head = self.session(user)
		r = self.call(client, "get", "/api/resource/" + doctype, head, {"fields": json.dumps(["name"]), "limit_page_length": 0})
		self.last_body = r.get_data(as_text=True)[:400]
		return [x["name"] for x in json.loads(r.get_data(as_text=True)).get("data", [])], r.status_code

	def _company_row(self, user, company, applicable_for=None):
		row = {"doctype": "User Permission", "user": user, "allow": "Company", "for_value": company}
		row.update({"applicable_for": applicable_for} if applicable_for else {"apply_to_all_doctypes": 1})
		doc = frappe.get_doc(row).insert(ignore_permissions=True)
		frappe.db.commit()
		self.addCleanup(lambda: (frappe.db.delete("User Permission", {"user": user, "allow": "Company"}), frappe.db.commit()))
		return doc

	def test_round4_m2_over_http_a_company_row_for_attendance_only_gives_no_request_of_that_company(self):
		"""Re-check after round 4. The approver's only Company row is company B "for Attendance only", so the approver
		falls back to their own company A. (With a company A row for everything as well, Frappe's own user-permission
		filter hides company B anyway and this test could not fail.)"""
		self._company_row(self.nc_user, fx.COMPANY_B, "Attendance")
		names, status = self.rest_names(self.nc_user, "Employee Advance")
		self.assertEqual((status, names), (200, [self.req_a]), self.last_body)
		self.assertNotIn(self.w.e3, self.link(self.nc_user), "a company B staff row was given")

	def test_round4_m4_over_http_a_company_row_added_after_a_warm_read_shows_on_the_next_list(self):
		"""Re-check after round 4. The first sign-in and list warm the cache. No manual sync is called."""
		self._company_row(self.nc_user, fx.COMPANY_A)
		self.assertEqual(self.rest_names(self.nc_user, "Employee Advance")[0], [self.req_a], "control: warm, company A only")
		self._company_row(self.nc_user, fx.COMPANY_B)
		self.assertEqual(sorted(self.rest_names(self.nc_user, "Employee Advance")[0]), sorted([self.req_a, self.req_b]))

	def test_round4_m4_over_http_an_edited_company_row_shows_on_the_next_list(self):
		self._company_row(self.nc_user, fx.COMPANY_A)
		row = self._company_row(self.nc_user, fx.COMPANY_B, "Attendance")
		self.assertEqual(self.rest_names(self.nc_user, "Employee Advance")[0], [self.req_a], "control: warm, B is Attendance only")
		row.apply_to_all_doctypes, row.applicable_for = 1, None
		row.save(ignore_permissions=True)
		frappe.db.commit()
		self.assertEqual(sorted(self.rest_names(self.nc_user, "Employee Advance")[0]), sorted([self.req_a, self.req_b]))

	def test_1_a_plain_employee_finds_only_themselves_in_the_employee_search_for_an_advance(self):
		"""The architect's door. With the Property Setter gone, Frappe's own narrowing holds: 1 row, not the company.
		Over HTTP the ALV-249 request guard (`request_guard.drop_permission_skips`) strips `ignore_user_permissions`
		before Frappe sees it, so the plain call below would answer 1 row even with the Property Setter back (proven,
		re-test round 3). That is why the first two calls cannot fail on their own. The third call switches the guard
		off for one request, so it reaches the field itself: with the Property Setter back it answers every employee."""
		self.assertEqual(self.link(self.w.e2_user), [self.w.e2])
		self.assertEqual(self.link(self.w.e2_user, flag=0), [self.w.e2])
		client, head = self.session(self.w.e2_user)
		with patch("alvoraa_portal.request_guard.drop_permission_skips", lambda: None):
			r = self.call(client, "get", "/api/method/frappe.desk.search.search_link", head, {
				"doctype": "Employee", "txt": "", "page_length": 200, "reference_doctype": "Employee Advance",
				"ignore_user_permissions": 1, "link_fieldname": "employee"})
		if r.status_code == 200:       # Frappe refuses the flag outright (417) when the field no longer allows it: also safe
			seen = [x["value"] for x in json.loads(r.get_data(as_text=True))["message"]]
			self.assertLessEqual(set(seen), {self.w.e2}, "the Employee search opened to every employee (the D1 Property Setter)")
		else:
			self.assertEqual(r.status_code, 417, r.get_data(as_text=True)[:200])
		frappe.set_user(self.w.e2_user)
		try:
			from frappe.desk.search import search_link
			inside = [x["value"] for x in search_link("Employee", "", reference_doctype="Employee Advance",
			                                          ignore_user_permissions=1, link_fieldname="employee", page_length=200)]
		except frappe.ValidationError:      # Frappe refuses the flag when the field no longer allows it: also safe
			inside = []
		finally:
			frappe.set_user("Administrator")
		self.assertLessEqual(set(inside), {self.w.e2}, "the Employee search opened to every employee (in process)")
		self.assertFalse(frappe.db.exists("Property Setter", {"doc_type": "Employee Advance", "field_name": "employee", "property": "ignore_user_permissions"}))

	def test_2_the_approver_finds_own_company_staff_and_nobody_from_another_company(self):
		for flag in (1, 0):
			found = self.link(self.w.la_user, flag=flag)
			self.assertIn(self.w.e1, found, flag)
			self.assertIn(self.w.e2, found, flag)
			self.assertNotIn(self.w.e3, found, "a company B employee turned up in the approver's search")
			self.assertNotIn(self.hrb_emp, found)

	def test_3_the_approver_still_reads_one_employee_record_on_every_other_door(self):
		names, _ = self.rest_names(self.w.la_user, "Employee")
		self.assertEqual(names, [self.w.la], "Employee list")
		client, head = self.session(self.w.la_user)
		for who in (self.w.e3, self.w.e2):
			r = self.call(client, "get", "/api/resource/Employee/" + who, head)
			self.assertIn(r.status_code, (403, 404), who)
		self.assertEqual(self.link(self.w.la_user, reference=False), [self.w.la], "search with no reference doctype")

	def test_4_the_approver_reads_none_of_a_colleagues_pay_attendance_leave_or_expense_rows(self):
		for dt in ("Salary Structure Assignment", "Salary Slip", "Attendance", "Leave Application", "Expense Claim"):
			names, status = self.rest_names(self.w.la_user, dt)
			bad = [n for n in names if n.startswith("OPTE-")]
			self.assertEqual(bad, [], dt)
			if dt == "Salary Structure Assignment":
				mine = frappe.get_all(dt, filters={"employee": self.w.la}, pluck="name")
				self.assertEqual(sorted(names), sorted(mine), "only the approver's own assignment")

	def test_5_the_approver_reads_and_approves_the_request_of_their_company_not_the_other(self):
		names, _ = self.rest_names(self.w.la_user, "Employee Advance")
		self.assertIn(self.req_a, names)
		self.assertNotIn(self.req_b, names)
		client, head = self.session(self.w.la_user)
		got = self.call(client, "get", "/api/method/frappe.desk.form.load.getdoc", head, {"doctype": "Employee Advance", "name": self.req_a})
		self.assertEqual(got.status_code, 200, "the approver opens the request in the Desk form")
		doc = json.loads(got.get_data(as_text=True))["docs"][0]
		r = self.call(client, "post", "/api/method/frappe.desk.form.save.savedocs", head, {"doc": json.dumps(doc), "action": "Submit"})
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertEqual(frappe.db.get_value("Employee Advance", self.req_a, "docstatus"), 1)

	def test_6_an_approver_with_no_company_permission_reads_own_company_only(self):
		names, _ = self.rest_names(self.nc_user, "Employee Advance")
		self.assertIn(self.req_a, names, self.last_body)
		self.assertNotIn(self.req_b, names)
		found = self.link(self.nc_user)
		self.assertIn(self.w.e1, found)
		self.assertNotIn(self.w.e3, found)
		self.assertEqual(self.rest_names(self.nc_user, "Employee")[0], [self.nc_emp])

	def test_7_an_approver_who_is_a_line_manager_keeps_the_manager_rows_through_a_migrate(self):
		from alvoraa_portal import manager_scope
		frappe.db.set_value("Employee", self.w.e2, "reports_to", self.lm_emp)
		self.addCleanup(lambda: (frappe.db.set_value("Employee", self.w.e2, "reports_to", None), frappe.db.commit()))
		manager_scope.sync_for_manager(self.lm_emp)
		rows = lambda: sorted(frappe.get_all("User Permission", filters={"user": self.lm_user, "for_value": self.w.e2, "applicable_for": ["in", manager_scope.SCOPED_DOCTYPES]}, pluck="applicable_for"))
		self.assertEqual(rows(), sorted(manager_scope.SCOPED_DOCTYPES), "control: the manager rows are made")
		al.after_migrate()
		manager_scope.after_migrate()
		self.assertEqual(rows(), sorted(manager_scope.SCOPED_DOCTYPES), "a migrate removed the manager rows")
		self.assertTrue(frappe.db.exists("User Permission", {"user": self.lm_user, "for_value": self.w.e1, "applicable_for": "Employee Advance"}), "the loan rows survive too")
		frappe.db.commit()
		client, head = self.session(self.lm_user)
		r = self.call(client, "get", "/api/resource/Attendance", head, {"fields": json.dumps(["name", "employee"]), "limit_page_length": 0})
		self.assertEqual(r.status_code, 200)
		self.assertEqual([x["employee"] for x in json.loads(r.get_data(as_text=True))["data"] if x["employee"] != self.w.e2 and x["employee"] != self.lm_emp], [], "a non-report's attendance is readable")

	def test_8_a_migrate_removes_the_property_setter_from_a_site_that_has_it(self):
		from frappe.custom.doctype.property_setter.property_setter import make_property_setter
		make_property_setter("Employee Advance", "employee", "ignore_user_permissions", 1, "Check", validate_fields_for_doctype=False)
		self.assertTrue(frappe.db.exists("Property Setter", {"doc_type": "Employee Advance", "field_name": "employee", "property": "ignore_user_permissions"}), "control")
		al.after_migrate()
		self.assertFalse(frappe.db.exists("Property Setter", {"doc_type": "Employee Advance", "field_name": "employee", "property": "ignore_user_permissions"}))

	def test_9_the_rows_follow_the_role_the_login_and_a_new_joiner(self):
		la = self.w.la2_user
		have = lambda u: frappe.db.count("User Permission", {"user": u, "allow": "Employee", "applicable_for": "Employee Advance"})
		self.assertGreater(have(la), 0, "control: the approver has rows")
		joiner, _ = fx.person("Newman", fx.COMPANY_A, False)
		self.addCleanup(lambda: (frappe.delete_doc("Employee", joiner, force=True, ignore_permissions=True), frappe.db.commit()))
		self.assertTrue(frappe.db.exists("User Permission", {"user": la, "for_value": joiner, "applicable_for": "Employee Advance"}), "a new joiner is covered")
		user = frappe.get_doc("User", la)
		user.remove_roles(al.ROLE)
		self.assertEqual(have(la), 0, "the role was taken away")
		user.add_roles(al.ROLE)
		self.assertGreater(have(la), 0, "the role came back")
		user = frappe.get_doc("User", la)
		user.enabled = 0
		user.save(ignore_permissions=True)
		self.assertEqual(have(la), 0, "a disabled login")
		user.enabled = 1
		user.save(ignore_permissions=True)
		self.assertGreater(have(la), 0)

	def test_10_hr_manager_and_system_manager_read_what_they_read_before(self):
		names, _ = self.rest_names(self.w.hr_user, "Employee Advance")
		self.assertIn(self.req_a, names)
		self.assertNotIn(self.req_b, names)
		self.assertEqual(self.rest_names(self.w.sm_user, "Employee Advance")[0], [], "System Manager alone")
		self.assertEqual(self.rest_names(self.hrb_user, "Employee Advance")[0], [self.req_b])

	def test_11_a_hand_made_row_is_never_touched_by_the_sync(self):
		la = self.w.la2_user
		doc = frappe.get_doc({"doctype": "User Permission", "user": la, "allow": "Employee", "for_value": self.w.e3,
		                      "apply_to_all_doctypes": 0, "applicable_for": "Employee Advance"}).insert(ignore_permissions=True)
		self.addCleanup(lambda: (frappe.delete_doc("User Permission", doc.name, force=True, ignore_permissions=True), frappe.db.commit()))
		al.after_migrate()
		self.assertTrue(frappe.db.exists("User Permission", doc.name), "the sync deleted a row HR made by hand")


for _n in dir(TestTheDoorsOverHttp):
	if _n.startswith("test_"):
		setattr(TestD1OptionE, _n, None)
