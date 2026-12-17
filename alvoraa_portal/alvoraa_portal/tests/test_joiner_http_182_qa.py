"""Slice 182 (ALV-711), QA: the promoted login, proved over REAL HTTP.

Why this file exists. Our own history (29 Oct 2026) is a sign-in lock that every
function-level test passed and that did nothing on a real request. So nothing
here calls `lock_until_password_chosen` or `refuse_an_expired_starting_password`
by hand. A real Werkzeug server runs Frappe's real WSGI app in a thread of the
test process, and a real HTTP client (`requests`) talks to it. The hooks run
where Frappe runs them.

No credential is written in this file. Every password is read out of the
hand-over message the product itself made, or drawn at run time.
"""

import re
import threading
from types import SimpleNamespace
from unittest import mock

import requests
from werkzeug.serving import make_server

import frappe
from frappe.utils import add_to_date, cint, now

from alvoraa_portal import auth, joiner_login
from alvoraa_portal.tests import fixtures_078 as fx
from alvoraa_portal.tests import fixtures_079 as fx079
from alvoraa_portal.tests.fixtures_045 import own_user
from alvoraa_portal.tests.test_joiner_handover_182 import (
	DOCTYPE,
	LOG,
	_Promote,
	_the_password_in,
	_the_username_in,
)

SITE = "test_site"


class _Http(_Promote):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		from frappe.app import application

		cls.server = make_server("127.0.0.1", 0, application, threaded=True)
		cls.base = f"http://127.0.0.1:{cls.server.server_port}"
		cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
		cls.thread.start()

	@classmethod
	def tearDownClass(cls):
		cls.server.shutdown()
		cls.server.server_close()
		cls.thread.join(5)
		super().tearDownClass()

	def setUp(self):
		super().setUp()
		self.out = self._link()["login"]
		# A web request commits when it ends; a test does not. Without this the
		# server thread would see no password at all.
		frappe.db.commit()
		self.username = _the_username_in(self.out["message"])
		self.starting = _the_password_in(self.out["message"])
		self._clear_the_buckets()
		self.addCleanup(self._clear_the_buckets)

	# -- a browser, in miniature --------------------------------------------
	def _browser(self):
		s = requests.Session()
		s.headers["X-Frappe-Site-Name"] = SITE
		return s

	def _get(self, s, path, **kw):
		return s.get(self.base + path, allow_redirects=False, timeout=60, **kw)

	def _sign_in(self, s, usr, pwd):
		return s.post(self.base + "/api/method/login", data={"usr": usr, "pwd": pwd},
		              allow_redirects=False, timeout=60)

	def _csrf(self, s):
		page = self._get(s, "/update-password")
		token = re.search(r'csrf_token = "([^"]+)"', page.text)
		# Frappe only checks the token when the session holds one
		# (frappe/auth.py validate_csrf_token). A fresh sign-in has none, so send the
		# header only when the page gives one: exactly what a browser does.
		if token and token.group(1) != "None":
			return {"X-Frappe-CSRF-Token": token.group(1)}
		return {}

	def _who(self, s):
		r = self._get(s, "/api/method/frappe.auth.get_logged_user")
		ok = r.status_code == 200 and r.headers.get("content-type", "").startswith("application/json")
		return r.status_code, (r.json().get("message") if ok else None)

	def _sessions(self):
		self._reload()
		return frappe.db.count("Sessions", {"user": self.account})

	def _fresh_password(self):
		return "Zq" + frappe.generate_hash(length=14) + "7!"

	def _hr_token(self, user):
		"""Token auth for an HR desk user, so POSTs need no browser session."""
		doc = frappe.get_doc("User", user)
		secret = frappe.generate_hash(length=24)
		if not doc.api_key:
			doc.api_key = frappe.generate_hash(length=15)
		doc.api_secret = secret
		doc.save(ignore_permissions=True)
		frappe.db.commit()
		return {"Authorization": f"token {doc.api_key}:{secret}", "X-Frappe-Site-Name": SITE}

	def _press(self, endpoint, headers, submission=None):
		return requests.post(f"{self.base}/api/method/alvoraa_portal.joiner_login.{endpoint}",
		                     json={"submission": submission or self.name}, headers=headers,
		                     timeout=60)

	def _clear_the_buckets(self):
		frappe.cache().delete_keys("rl:alvoraa_portal.joiner_login*")
		frappe.db.commit()

	def _reload(self):
		frappe.db.commit()  # drop this connection's old snapshot


class TestTheLockOverHttp182(_Http):
	def test_ac65_the_six_steps(self):
		s = self._browser()
		# 1. username + starting password signs in
		r = self._sign_in(s, self.username, self.starting)
		self.assertEqual(r.status_code, 200, r.text[:300])
		self.assertEqual(r.json()["message"], "Logged In")
		# 2. the portal is a 302 to the password page
		r = self._get(s, "/hrms-employee")
		self.assertEqual((r.status_code, r.headers["Location"]), (302, "/update-password"))
		# 3. an API call is a 403
		self.assertEqual(self._get(s, "/api/method/frappe.auth.get_logged_user").status_code, 403)
		# 4. the Back button: still held
		self.assertEqual(self._get(s, "/hrms-employee").status_code, 302)
		# 5. choose a strong password, with the starting one as the old password
		new = self._fresh_password()
		r = s.post(self.base + "/api/method/alvoraa_portal.auth.update_password",
		           data={"old_password": self.starting, "new_password": new},
		           headers=self._csrf(s), allow_redirects=False, timeout=60)
		self.assertEqual(r.status_code, 200, r.text[:300])
		# 6. the portal opens, and so does the API
		self.assertEqual(self._get(s, "/hrms-employee").status_code, 200)
		code, who = self._who(s)
		self.assertEqual((code, who), (200, self.account))
		# AC-68: the starting password is dead now
		again = self._browser()
		self.assertEqual(self._sign_in(again, self.username, self.starting).status_code, 401)
		self.assertEqual(self._sign_in(again, self.username, new).status_code, 200)

	def test_ac66_the_check_can_fail_so_the_lock_is_the_thing_holding(self):
		# With no Employee row the gate returns early (auth.py), so no redirect to
		# the password page. If this passed with the row present the AC-65 test would
		# be proving nothing.
		frappe.db.set_value("Employee", self.employee, "user_id", None, update_modified=False)
		frappe.db.commit()
		frappe.cache().delete_value("employee_user_id")
		s = self._browser()
		self.assertEqual(self._sign_in(s, self.username, self.starting).status_code, 200)
		r = self._get(s, "/hrms-employee")
		self.assertNotEqual(r.headers.get("Location"), "/update-password")

	def test_ac67_not_sent_to_the_joining_page(self):
		s = self._browser()
		r = self._sign_in(s, self.username, self.starting)
		self.assertEqual(r.status_code, 200)
		self.assertNotIn("/joining", r.text)
		r = self._get(s, "/hrms-employee")
		self.assertNotIn("/joining", r.headers.get("Location", ""))

	def test_ac69_a_weak_new_password_is_refused_and_the_lock_still_holds(self):
		s = self._browser()
		self._sign_in(s, self.username, self.starting)
		r = s.post(self.base + "/api/method/alvoraa_portal.auth.update_password",
		           data={"old_password": self.starting, "new_password": "abc12"},
		           headers=self._csrf(s), allow_redirects=False, timeout=60)
		self.assertNotEqual(r.status_code, 200, r.text[:300])
		self._reload()
		self.assertIsNone(frappe.db.get_value("User", self.account, "last_password_reset_date"))
		self.assertEqual(self._get(s, "/hrms-employee").status_code, 302)

	def test_ac72_username_is_case_insensitive_and_email_works(self):
		for usr in (self.username.upper(), self.account):
			s = self._browser()
			r = self._sign_in(s, usr, self.starting)
			self.assertEqual(r.status_code, 200, (usr, r.text[:200]))
			# The session Frappe opened belongs to THIS account, not another.
			self.assertGreaterEqual(self._sessions(), 1)
			self.assertEqual(self._get(s, "/hrms-employee").headers.get("Location"),
			                 "/update-password")

	def test_ac18_a_mobile_number_signs_in_only_when_frappe_allows_it(self):
		number = "9" + "".join(str(cint(c) % 10) for c in frappe.generate_hash(length=9)
		                       if c.isdigit())[:9].ljust(9, "3")
		frappe.db.set_value("User", self.account, "mobile_no", number, update_modified=False)
		frappe.db.commit()
		was = frappe.db.get_single_value("System Settings", "allow_login_using_mobile_number")
		self.addCleanup(fx079.allow_sign_in_by_mobile, bool(was))
		fx079.allow_sign_in_by_mobile(False)
		self.assertEqual(self._sign_in(self._browser(), number, self.starting).status_code, 401)
		fx079.allow_sign_in_by_mobile(True)
		s = self._browser()
		r = self._sign_in(s, number, self.starting)
		self.assertEqual(r.status_code, 200, r.text[:200])
		self.assertEqual(self._get(s, "/hrms-employee").headers.get("Location"), "/update-password")

	def test_ac71_six_wrong_tries_then_the_right_password_is_refused_as_locked(self):
		was = [frappe.db.get_single_value("System Settings", f)
		       for f in ("allow_consecutive_login_attempts", "allow_login_after_fail")]
		def put_back():
			frappe.db.set_single_value("System Settings", "allow_consecutive_login_attempts", was[0] or 0)
			frappe.db.set_single_value("System Settings", "allow_login_after_fail", was[1] or 0)
			frappe.clear_cache(doctype="System Settings")
			frappe.db.commit()
		self.addCleanup(put_back)
		frappe.db.set_single_value("System Settings", "allow_consecutive_login_attempts", 3)
		frappe.db.set_single_value("System Settings", "allow_login_after_fail", 60)
		frappe.clear_cache(doctype="System Settings")
		frappe.db.commit()
		s = self._browser()
		for _ in range(4):
			self._sign_in(s, self.username, "wrong-" + frappe.generate_hash(length=6))
		r = self._sign_in(s, self.username, self.starting)
		# Frappe's own refusal: a SecurityException saying the account is locked.
		self.assertNotEqual(r.status_code, 200, r.text[:200])
		self.assertIn("has been locked", r.text)
		self.assertNotEqual(self._who(s)[1], self.account)


class TestTheExpiryOverHttp182(_Http):
	def _expire(self):
		frappe.db.set_value(DOCTYPE, self.name, "expires_on", add_to_date(now(), days=-1),
		                    update_modified=False)
		frappe.cache().hdel(auth._CHOSEN_CACHE, self.account)
		frappe.db.commit()

	def test_a_live_starting_password_signs_in(self):
		# The control: without it the refusal below could be any refusal.
		r = self._sign_in(self._browser(), self.username, self.starting)
		self.assertEqual(r.status_code, 200)

	def test_an_expired_starting_password_is_refused_on_the_real_login_route(self):
		self._expire()
		s = self._browser()
		r = self._sign_in(s, self.username, self.starting)
		self.assertEqual(r.status_code, 401, r.text[:300])
		self.assertIn(auth.EXPIRED_CODE, r.text)
		self.assertIn("starting password has expired", r.text)
		# no session was left behind
		self.assertEqual(self._sessions(), 0)
		self.assertNotEqual(self._who(s)[1], self.account)

	def test_the_sign_in_page_carries_the_sentence_for_that_code(self):
		page = self._get(self._browser(), "/alvoraa-login")
		self.assertEqual(page.status_code, 200)
		self.assertIn("PASS-EXPIRED", page.text)

	def test_a_refusal_writes_one_log_line_that_names_nobody(self):
		# OPS-37: one line per refusal, and no username, address or password in it.
		# The level is forced to DEBUG for this test only. FINDING (see the report):
		# Frappe's default level is ERROR on any server that is not a dev server, and
		# no site here sets `log_level`, so on a real tenant this WARNING line reaches
		# no file at all. This test proves the line exists and is clean; whether
		# anybody can read it is configuration.
		import io
		import logging

		stream = io.StringIO()
		handler = logging.StreamHandler(stream)
		logger = frappe.logger("alvoraa")
		logger.addHandler(handler)
		was = logger.level
		logger.setLevel(logging.DEBUG)
		try:
			self._expire()
			self.assertEqual(
				self._sign_in(self._browser(), self.username, self.starting).status_code, 401)
		finally:
			logger.setLevel(was)
			logger.removeHandler(handler)
		lines = [ln for ln in stream.getvalue().splitlines()
		         if "expired starting password was refused" in ln]
		self.assertEqual(len(lines), 1, stream.getvalue())
		for secret in (self.username, self.starting, self.account):
			self.assertNotIn(secret, lines[0])

	def test_a_person_who_chose_their_own_password_is_not_stopped_by_the_clock(self):
		s = self._browser()
		self._sign_in(s, self.username, self.starting)
		new = self._fresh_password()
		s.post(self.base + "/api/method/alvoraa_portal.auth.update_password",
		       data={"old_password": self.starting, "new_password": new},
		       headers=self._csrf(s), timeout=60)
		self._expire()
		self.assertEqual(self._sign_in(self._browser(), self.username, new).status_code, 200)

	def test_the_check_fails_open_over_http_when_its_lookup_errors(self):
		# Surbhi's decision. The control (expired + working lookup) is refused in the
		# test above, so the same sign-in only passes here because the look-up broke.
		self._expire()
		with mock.patch.object(auth, "_has_chosen_own_password", side_effect=RuntimeError("x")):
			r = self._sign_in(self._browser(), self.username, self.starting)
		self.assertEqual(r.status_code, 200, r.text[:300])
		self.assertNotIn(auth.EXPIRED_CODE, r.text)


class TestTheButtonsOverHttp182(_Http):
	def test_the_rate_limit_fires_on_the_31st_press_of_each_button(self):
		for endpoint, who in (("issue_a_new_password", "s182lim1"),
		                      ("sent_to_wrong_number", "s182lim2")):
			user = own_user(who, ("Employee", "HR Manager"))
			headers = self._hr_token(user)
			missing = "NO-SUCH-ROW-182"
			codes = [self._press(endpoint, headers, missing).status_code for _ in range(31)]
			self.assertNotIn(429, codes[:30], endpoint)
			self.assertEqual(codes[30], 429, (endpoint, codes[-3:]))

	def test_the_response_is_never_cached(self):
		r = self._press("issue_a_new_password", self._hr_token(self.hr))
		self.assertEqual(r.status_code, 200, r.text[:200])
		self.assertIn("no-store", r.headers.get("Cache-Control", ""))

	def test_an_employee_without_hr_rights_is_refused_over_http(self):
		r = self._press("issue_a_new_password", self._hr_token(self.staff_user))
		self.assertIn(r.status_code, (403, 417), r.text[:200])
		self.assertNotIn("Password", r.text)

	def test_ac109_wrong_number_kills_the_old_password_and_the_open_session(self):
		s = self._browser()
		self.assertEqual(self._sign_in(s, self.username, self.starting).status_code, 200)
		self.assertEqual(self._sessions(), 1)
		r = self._press("sent_to_wrong_number", self._hr_token(self.hr))
		self.assertEqual(r.status_code, 200, r.text[:300])
		message = r.json()["message"]
		new = _the_password_in(message["message"])
		self.assertNotEqual(new, self.starting)
		# (a) the old password is refused at once; (c) the open session is gone
		self.assertEqual(self._sign_in(self._browser(), self.username, self.starting).status_code, 401)
		self.assertEqual(self._sessions(), 0)
		self.assertNotEqual(self._who(s)[0], 200)
		# (b) the new one signs in and the lock holds again
		s2 = self._browser()
		self.assertEqual(self._sign_in(s2, self.username, new).status_code, 200)
		self.assertEqual(self._get(s2, "/hrms-employee").headers.get("Location"), "/update-password")
		# (d) it re-arms the lock even if they had chosen a password
		self._reload()
		self.assertIsNone(frappe.db.get_value("User", self.account, "last_password_reset_date"))

	def test_with_the_feature_off_the_breach_button_works_and_issue_refuses(self):
		# Surbhi 17 Dec: the duty to report a leak outlives the feature switch.
		fx079.switch_the_form_off()
		headers = self._hr_token(self.hr)
		issue = self._press("issue_a_new_password", headers)
		self.assertNotEqual(issue.status_code, 200, issue.text[:200])
		self.assertNotIn(self.starting, issue.text)
		wrong = self._press("sent_to_wrong_number", headers)
		self.assertEqual(wrong.status_code, 200, wrong.text[:300])
		self.assertIn("message", wrong.json()["message"])


class TestAPromotedPersonSeesOnlyTheirOwnRecordOverHttp182(_Http):
	def test_ac74_own_record_only(self):
		s = self._browser()
		self._sign_in(s, self.username, self.starting)
		new = self._fresh_password()
		s.post(self.base + "/api/method/alvoraa_portal.auth.update_password",
		       data={"old_password": self.starting, "new_password": new},
		       headers=self._csrf(s), timeout=60)
		other = self.p["other_branch"]
		own = self._get(s, f"/api/resource/Employee/{self.employee}")
		theirs = self._get(s, f"/api/resource/Employee/{other}")
		listing = self._get(s, "/api/resource/Employee?fields=%5B%22name%22%5D&limit_page_length=500")
		self.assertEqual(own.status_code, 200, own.text[:200])
		self.assertIn(theirs.status_code, (403, 404), theirs.text[:200])
		names = {row["name"] for row in listing.json().get("data", [])}
		self.assertEqual(names, {self.employee}, "list must hold only their own row")
		# An empty result is not a pass: HR can see that the other row exists.
		self.assertTrue(frappe.db.exists("Employee", other))


class TestTheAccountShape182(_Promote):
	"""Surbhi chose a System User holding the Employee role. Nothing here has run
	on that shape before (there were 0 Employee Self Service accounts on the bench),
	so prove the shape, and that it survives the saves that happen to every staff
	login afterwards."""

	def _shape(self):
		frappe.db.commit()
		return (frappe.db.get_value("User", self.account, "user_type"),
		        frappe.db.get_value("User", self.account, "enabled"),
		        sorted(frappe.get_all("Has Role", {"parent": self.account,
		                                           "parenttype": "User"}, pluck="role")))

	def setUp(self):
		super().setUp()
		self._link()
		self.want = ("System User", 1, ["Employee"])

	def test_the_promoted_account_holds_the_employee_role_and_is_a_system_user(self):
		self.assertEqual(self._shape(), self.want)
		self.assertIn("Employee", frappe.get_roles(self.account))
		self.assertNotIn(auth.JOINER_ROLE, frappe.get_roles(self.account))

	def test_a_later_save_of_the_user_keeps_the_role_and_the_type(self):
		user = frappe.get_doc("User", self.account)
		user.last_name = "Changed"
		user.save(ignore_permissions=True)
		self.assertEqual(self._shape(), self.want)

	def test_a_later_save_of_the_employee_keeps_the_role_and_the_type(self):
		employee = frappe.get_doc("Employee", self.employee)
		employee.cell_number = "+91 98765 00182"
		employee.save(ignore_permissions=True)
		self.assertEqual(self._shape(), self.want)

	def test_saving_the_user_from_the_desk_as_hr_manager_keeps_the_role(self):
		# The form HR opens to look at the account: a save with nothing changed.
		frappe.set_user("Administrator")
		user = frappe.get_doc("User", self.account)
		user.save()
		self.assertEqual(self._shape(), self.want)

	def test_the_promoted_account_is_not_the_joiner_shape_any_more(self):
		# The joiner shape is Website User + the joiner role; the one-page gate keys
		# on the role, so the role must be gone from the cached role list too.
		self.assertNotIn(auth.JOINER_ROLE, frappe.get_all(
			"Has Role", {"parent": self.account}, pluck="role"))


class TestNoJobCarriesThePassword182(_Promote):
	def test_nothing_enqueued_during_the_link_holds_the_password(self):
		# AC-93. Read every argument of every job queued on the way. The spy does not
		# queue them: the test bench has no worker, so real jobs pile up in Redis and
		# past 500 Frappe refuses all further jobs (QueueOverloaded).
		seen = []

		def spy(*args, **kwargs):
			seen.append(repr((args, kwargs)))

		with mock.patch.object(frappe, "enqueue", spy), \
		     mock.patch("frappe.utils.background_jobs.enqueue", spy):
			login = self._link()["login"]
		password = _the_password_in(login["message"])
		for call in seen:
			self.assertNotIn(password, call)
		# Positive control: the spy does see jobs (three on this site), so "none holds
		# the password" is a statement about real calls and not about an empty list.
		self.assertGreater(len(seen), 0)
