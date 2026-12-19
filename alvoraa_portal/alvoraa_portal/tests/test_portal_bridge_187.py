"""Slice 187: My HR inside the phone app, signed in without a password.

Each test below pins one decision, so a bad merge that drops it fails CI:

  * A ticket is single use, lives 60 seconds, and a refusal at redeem is a
    plain 302 to /login that is the same whatever the reason.
  * The session it makes ends after 60 minutes, EVEN WHEN REDIS HAS FORGOTTEN
    IT. Stock Frappe checks `session_end` only on its Redis read path; the
    `before_request` hook covers the database path. (AC-23)
  * Every event that stops a phone ends its My HR sessions: block, disabled
    login, the phone's own "sign out of My HR". A session of the worker's own
    (no tag) is never touched.
  * A worker who is already signed in is left alone.
  * The switch, a joiner role, a password HR set, a blocked phone: each refuses,
    each with the same sentence, and none leaves a session behind.

Over real HTTP (Frappe's WSGI application), because a GET is rolled back at the
end of a request unless the code commits, and an in-process call cannot show that.

**Fail-without-fix recipes** (commit first):
  * Remove `end_a_session_that_is_over` from `before_request` in hooks.py and
    `test_187_the_hour_ends_even_when_redis_forgot_the_session` fails.
  * Delete the `frappe.db.commit()` after the ticket is cleared in `_redeem` and
    `test_187_a_refused_ticket_is_spent_even_though_the_refusal_rolls_back` fails.
  * Take `end_bridge_sessions(...)` out of `block_phones_for_disabled_login` and
    `test_187_a_disabled_login_ends_the_sessions_of_a_phone_the_hook_leaves_alone` fails.
"""

import json
from datetime import UTC, datetime, timedelta

from werkzeug.test import Client

import frappe
from frappe.app import application
from frappe.utils import add_to_date, now_datetime, nowdate

from alvoraa_portal import auth
from alvoraa_portal import field_app_errors as errors
from alvoraa_portal import field_app_portal_bridge as bridge
from alvoraa_portal import field_app_settings as fas
from alvoraa_portal import subscription as sub
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_field_device.alvoraa_field_device import JOIN_QR
from alvoraa_portal.field_app_device import block_phones_for_disabled_login
from alvoraa_portal.tests.test_field_app_password_signin_128 import PASSWORD, PW_EMAIL, PasswordCase

OPEN = "/api/method/alvoraa_portal.field_app_portal_bridge.open_my_hr"
WHOAMI = "/api/method/frappe.auth.get_logged_user"
SAME_WORDS = "My HR could not sign you in on this phone. Ask HR to help you open My HR."


class BridgeCase(PasswordCase):

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 1, update_modified=False)
		frappe.db.set_value("User", PW_EMAIL, "last_password_reset_date", nowdate())
		self.site = frappe.local.site
		self.host = {"Host": self.site}
		self.clear_sessions()
		frappe.db.commit()
		self.with_request()
		frappe.set_user("Guest")
		self.token = self.signed_in()
		self.phone = self.phone_of(self.token).name

	def tearDown(self):
		frappe.set_user("Administrator")
		self.clear_sessions()
		frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 0, update_modified=False)
		frappe.db.commit()
		super().tearDown()

	# ── helpers ──────────────────────────────────────────────────────────────

	def clear_sessions(self):
		frappe.db.delete("Sessions", {"user": PW_EMAIL})

	def ticket(self):
		out = self.call(bridge.start_my_hr, {"token": self.token})
		self.assertIn("ticket", out or {}, f"{self.answer()} {self.words()}")
		return out["ticket"]

	def http(self, path, client=None):
		"""One real request. The WSGI application tears frappe's state down when it
		ends, so the test's own state is put back straight after."""
		client = client or Client(application)
		response = client.get(path, headers=self.host)
		self.put_state_back()
		return client, response

	def put_state_back(self):
		frappe.init(site=self.site)
		frappe.connect()
		# The plan list is set on the in-memory config by the fixture; init drops it.
		frappe.conf["features"] = list(sub.FEATURES)
		frappe.set_user("Administrator")
		self.with_request()

	def open_ticket(self, ticket, client=None):
		return self.http(f"{OPEN}?t={ticket}", client)

	def sessions(self):
		return [frappe._dict(r) for r in frappe.db.sql(
			"select sid, sessiondata from tabSessions where user = %s", PW_EMAIL, as_dict=True)]

	def bridge_sessions(self):
		return [s for s in self.sessions()
		        if json.loads(s.sessiondata or "{}").get(bridge.TAG) == self.phone]

	def who(self, client):
		_, response = self.http(WHOAMI, client)
		return json.loads(response.get_data(as_text=True)).get("message")

	def sign_in_normally(self):
		client = Client(application)
		r = client.post("/api/method/login", headers=self.host,
		                data={"usr": PW_EMAIL, "pwd": PASSWORD})
		self.put_state_back()
		self.assertEqual(r.status_code, 200)
		return client


class TheTicket(BridgeCase):

	def test_187_a_good_ticket_opens_the_portal_with_an_hour_session(self):
		_, r = self.open_ticket(self.ticket())
		self.assertEqual(r.status_code, 302)
		self.assertEqual(r.headers["Location"], bridge.HOME)
		self.assertIn("no-store", r.headers.get("Cache-Control", ""))
		self.assertIn("sid=", ";".join(r.headers.getlist("Set-Cookie")))
		rows = self.bridge_sessions()
		self.assertEqual(len(rows), 1, "the tag must survive into the stored session (AC-35)")
		end = datetime.fromisoformat(json.loads(rows[0].sessiondata)["session_end"])
		left = end - datetime.now(tz=UTC)
		self.assertTrue(timedelta(minutes=58) < left <= timedelta(minutes=60), left)

	def test_187_a_ticket_is_single_use(self):
		ticket = self.ticket()
		self.open_ticket(ticket)
		self.clear_sessions()
		frappe.db.commit()
		_, again = self.open_ticket(ticket)
		self.assertEqual((again.status_code, again.headers["Location"]), (302, bridge.SIGN_IN))
		self.assertEqual(self.sessions(), [])

	def test_187_a_refused_ticket_is_spent_even_though_the_refusal_rolls_back(self):
		ticket = self.ticket()
		frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 0, update_modified=False)
		frappe.db.commit()
		self.open_ticket(ticket)                  # refused at the gate
		frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 1, update_modified=False)
		frappe.db.commit()
		_, again = self.open_ticket(ticket)       # the same ticket, now everything is fine
		self.assertEqual(again.headers["Location"], bridge.SIGN_IN)
		self.assertEqual(self.sessions(), [])

	def test_187_a_late_ticket_is_refused_and_spent(self):
		ticket = self.ticket()
		frappe.db.set_value(bridge.DEVICE, self.phone, "bridge_ticket_expires",
		                    add_to_date(now_datetime(), seconds=-5), update_modified=False)
		frappe.db.commit()
		_, r = self.open_ticket(ticket)
		self.assertEqual((r.status_code, r.headers["Location"]), (302, bridge.SIGN_IN))
		self.assertEqual(self.sessions(), [])
		self.assertFalse(frappe.db.get_value(bridge.DEVICE, self.phone, "bridge_ticket_hash"))

	def test_187_rubbish_and_missing_tickets_get_the_same_plain_redirect(self):
		for path in (OPEN, f"{OPEN}?t=", f"{OPEN}?t=abc", f"{OPEN}?t={'A' * 43}"):
			_, r = self.http(path)
			self.assertEqual((r.status_code, r.headers["Location"]), (302, bridge.SIGN_IN), path)
		self.assertEqual(self.sessions(), [])

	def test_187_the_ticket_is_not_kept_in_clear(self):
		ticket = self.ticket()
		stored = frappe.db.get_value(bridge.DEVICE, self.phone, "bridge_ticket_hash")
		self.assertNotEqual(stored, ticket)
		self.assertNotIn(ticket, json.dumps(frappe.get_all("Activity Log", fields=["subject"])))


class TheGates(BridgeCase):

	def refused(self):
		self.assertEqual(self.answer()[1], "SIGN_IN_IN_PORTAL", self.words())
		self.assertEqual(self.words(), SAME_WORDS)

	def test_187_the_switch_off_refuses_at_the_start_and_at_the_redeem(self):
		frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 0, update_modified=False)
		frappe.db.commit()
		self.assertIsNone(self.call(bridge.start_my_hr, {"token": self.token}))
		self.refused()
		# Switched off AFTER a ticket was handed out: the redeem asks again.
		frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 1, update_modified=False)
		frappe.db.commit()
		ticket = self.ticket()
		frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 0, update_modified=False)
		frappe.db.commit()
		_, r = self.open_ticket(ticket)
		self.assertEqual(r.headers["Location"], bridge.SIGN_IN)
		self.assertEqual(self.sessions(), [])

	def test_187_every_reason_gives_the_same_sentence(self):
		def no_password_of_their_own():
			frappe.db.set_value("User", PW_EMAIL, "last_password_reset_date", None)
			frappe.cache.hdel(auth._CHOSEN_CACHE, PW_EMAIL)

		def a_joiner():
			# The role cannot be given by hand (it is HR's Make sign-in button's job),
			# so the cached answer is set instead; that is what the gate reads.
			frappe.cache.hset(auth._JOINER_CACHE, PW_EMAIL, 1)

		for make_it_so in (no_password_of_their_own, a_joiner):
			frappe.db.rollback()
			make_it_so()
			frappe.db.commit()
			self.assertIsNone(self.call(bridge.start_my_hr, {"token": self.token}))
			self.refused()
			self.assertEqual(self.sessions(), [])
			frappe.set_user("Administrator")
			frappe.db.set_value("User", PW_EMAIL, "enabled", 1, update_modified=False)
			frappe.db.set_value("User", PW_EMAIL, "last_password_reset_date", nowdate())
			frappe.cache.hdel(auth._JOINER_CACHE, PW_EMAIL)
			frappe.db.commit()

	def test_187_a_phone_blocked_after_the_ticket_gets_no_session(self):
		ticket = self.ticket()
		frappe.db.set_value(bridge.DEVICE, self.phone, "status", "Blocked", update_modified=False)
		frappe.db.commit()
		_, r = self.open_ticket(ticket)
		self.assertEqual(r.headers["Location"], bridge.SIGN_IN)
		self.assertEqual(self.sessions(), [])

	def test_187_a_refusal_at_the_redeem_leaves_one_audit_row(self):
		def refused_rows():
			return frappe.db.count("Activity Log", {"subject": ["like", "%My HR sign-in (refused%"]})

		ticket = self.ticket()
		frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 0, update_modified=False)
		frappe.db.commit()
		before = refused_rows()
		self.open_ticket(ticket)
		self.assertEqual(refused_rows(), before + 1, "the refusal was rolled back with the GET")

	def test_187_the_code_is_in_the_table_as_a_403(self):
		self.assertEqual(errors.CODES["SIGN_IN_IN_PORTAL"], (403, ()))


class TheHourEnds(BridgeCase):

	def test_187_the_hour_ends_even_when_redis_forgot_the_session(self):
		client, _ = self.open_ticket(self.ticket())
		self.assertEqual(self.who(client), PW_EMAIL)
		sid = self.bridge_sessions()[0].sid
		data = json.loads(self.bridge_sessions()[0].sessiondata)
		data["session_end"] = (datetime.now(tz=UTC) - timedelta(minutes=1)).isoformat()
		frappe.db.sql("update tabSessions set sessiondata = %s where sid = %s", (json.dumps(data), sid))
		frappe.db.commit()
		frappe.cache.hdel("session", sid)   # Redis has lost it: the database path decides
		self.assertNotEqual(self.who(client), PW_EMAIL)
		self.assertEqual(self.sessions(), [])

	def test_187_a_call_after_the_hour_says_the_session_ended(self):
		# The live page tells "session ended" from "not allowed" by this key in the
		# answer (portal.js `sessionHasEnded`); a refusal while signed in has none.
		client, _ = self.open_ticket(self.ticket())
		sid = self.bridge_sessions()[0].sid
		data = json.loads(self.bridge_sessions()[0].sessiondata)
		data["session_end"] = (datetime.now(tz=UTC) - timedelta(minutes=1)).isoformat()
		frappe.db.sql("update tabSessions set sessiondata = %s where sid = %s", (json.dumps(data), sid))
		frappe.db.commit()
		frappe.cache.hdel("session", sid)
		_, r = self.http("/api/method/alvoraa_portal.hr_api.get_checkin_status", client)
		body = json.loads(r.get_data(as_text=True))
		self.assertEqual(r.status_code, 403)
		self.assertEqual(body.get("session_expired"), 1)

	def test_187_an_ordinary_session_is_left_alone(self):
		client = self.sign_in_normally()
		self.assertEqual(self.who(client), PW_EMAIL)
		self.assertEqual(self.who(client), PW_EMAIL)
		self.assertEqual(len(self.sessions()), 1)


class LeftAlone(BridgeCase):

	def test_187_a_worker_already_signed_in_keeps_their_own_session(self):
		client = self.sign_in_normally()
		before = [s.sid for s in self.sessions()]
		_, r = self.open_ticket(self.ticket(), client)
		self.assertEqual(r.headers["Location"], bridge.HOME)
		self.assertEqual([s.sid for s in self.sessions()], before)
		self.assertEqual(self.bridge_sessions(), [])
		self.assertTrue(frappe.get_all("Activity Log",
		                               filters={"subject": ["like", "%kept existing session%"]}))


class SessionsEndWithThePhone(BridgeCase):

	def own_session_and_bridge_session(self):
		own = self.sign_in_normally()
		self.open_ticket(self.ticket())     # a different client: a bridge session
		self.assertEqual(len(self.sessions()), 2)
		self.assertEqual(len(self.bridge_sessions()), 1)
		return own

	def test_187_sign_out_of_my_hr_ends_only_this_phones_bridge_session(self):
		own = self.own_session_and_bridge_session()
		self.assertEqual(self.call(bridge.end_my_hr, {"token": self.token}), {})
		self.assertEqual(self.bridge_sessions(), [])
		self.assertEqual(len(self.sessions()), 1, "the worker's own session must stay")
		self.assertEqual(self.who(own), PW_EMAIL)
		# twice is safe
		self.assertEqual(self.call(bridge.end_my_hr, {"token": self.token}), {})

	def test_187_a_blocked_phone_ends_its_my_hr_sessions(self):
		self.own_session_and_bridge_session()
		doc = frappe.get_doc(bridge.DEVICE, self.phone)
		doc.status = "Blocked"
		doc.block_reason = "Phone lost or stolen"
		doc.save(ignore_permissions=True)
		frappe.db.commit()
		self.assertEqual(self.bridge_sessions(), [])
		self.assertEqual(len(self.sessions()), 1)

	def test_187_a_disabled_login_ends_the_sessions_of_a_phone_the_hook_leaves_alone(self):
		# A phone that joined with HR's code is not blocked by a disabled login, so
		# only the direct kill in the hook can end its My HR session.
		self.own_session_and_bridge_session()
		frappe.db.set_value(bridge.DEVICE, self.phone, "join_method", JOIN_QR, update_modified=False)
		# The hook itself, not a User save: a save can change the user type, and
		# Frappe then clears every session for that reason, which hides this line.
		block_phones_for_disabled_login(frappe._dict(name=PW_EMAIL, enabled=0))
		frappe.db.commit()
		self.assertEqual(frappe.db.get_value(bridge.DEVICE, self.phone, "status"), "Active")
		self.assertEqual(self.bridge_sessions(), [])

	def test_187_a_kill_that_rolls_back_leaves_the_session_alone(self):
		self.own_session_and_bridge_session()
		bridge.end_bridge_sessions([PW_EMAIL], self.phone)
		frappe.db.rollback()
		self.assertEqual(len(self.bridge_sessions()), 1)


class TheClosedScreen(BridgeCase):

	def page(self, redirect_to):
		_, r = self.http(f"/alvoraa-login?redirect-to={redirect_to}")
		return r.status_code, r.get_data(as_text=True)

	def test_187_a_visit_that_began_in_the_app_sees_the_closed_screen(self):
		status, html = self.page("/hrms-employee%3Ffrom%3Dapp")
		self.assertEqual(status, 200)
		self.assertIn("kx-closed-title", html)
		self.assertNotIn('type="password"', html)

	def test_187_without_the_marker_the_login_page_is_unchanged(self):
		for target in ("/hrms-employee", "/hrms-employee%3Ffrom%3Dweb", "/other%3Ffrom%3Dapp"):
			status, html = self.page(target)
			self.assertEqual(status, 200)
			self.assertNotIn("kx-closed-title", html, target)
