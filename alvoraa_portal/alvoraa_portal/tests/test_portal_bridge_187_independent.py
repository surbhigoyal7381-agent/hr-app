"""Slice 187, independent proof (written by the test engineer, not the author).

The author's own file (`test_portal_bridge_187.py`) pins the happy path and the
decisions it knew about. This file goes after what that file does not reach:

  * the ticket under attack: two at once, a race on one ticket, a ticket whose
    worker is relinked to somebody else, a raised exception, the exact bytes of
    every refusal (AC-11, AC-14, AC-16, AC-18, AC-19, SEC-1, SEC-3);
  * "don't disturb": same login left alone, different login replaced, the end
    never extended, an unknown cookie, a refusal never signs anyone out
    (AC-24 to AC-31);
  * the kill in the same save, for every event that stops a phone, and the two
    savepoint paths with a phone save that really fails (AC-33 to AC-42);
  * the 60-minute end on every read path, and the hook that runs on every
    request cannot raise (AC-22 to AC-25, OPS-31);
  * an ordinary refusal still reads as a refusal for somebody not using the app;
  * the switch is off by default and fails closed (AC-56).

Each test names what it proves; a break-test for each is in the report.
Real HTTP through Frappe's WSGI application where a GET's commit matters.
"""

import json
import threading
from datetime import UTC, datetime, timedelta
from unittest import mock

from werkzeug.test import Client

import frappe
from frappe.app import application
from frappe.utils import add_to_date, now_datetime, nowdate

from alvoraa_portal import auth
from alvoraa_portal import field_app_device as device_api
from alvoraa_portal import field_app_housekeeping as housekeeping
from alvoraa_portal import field_app_portal_bridge as bridge
from alvoraa_portal import field_app_settings as fas
from alvoraa_portal import field_checkin as fc
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_field_device.alvoraa_field_device import JOIN_QR
from alvoraa_portal.tests.test_field_app_password_signin_128 import (
	OTHER_EMAIL,
	PASSWORD,
	PW_EMAIL,
	ROLE_2FA,
)
from alvoraa_portal.tests.test_portal_bridge_187 import OPEN, SAME_WORDS, BridgeCase

REFUSAL_PROBE = "/api/method/frappe.client.get?doctype=System%20Settings&name=System%20Settings"


class Independent(BridgeCase):
	"""The author's fixture, plus the helpers the attacks need."""

	_SYSTEM = ("enable_two_factor_auth", "two_factor_method", "force_user_to_reset_password")

	def setUp(self):
		super().setUp()
		# Put back by tearDown even when a test stops half way (a gate test that fails
		# on its first assertion used to leave the site demanding 2FA and password resets).
		self._system_before = {f: frappe.db.get_single_value("System Settings", f) for f in self._SYSTEM}

	def tearDown(self):
		frappe.set_user("Administrator")
		for field, value in self._system_before.items():
			frappe.db.set_single_value("System Settings", field, value, update_modified=False)
		frappe.get_doc("User", PW_EMAIL).remove_roles(ROLE_2FA, "HR Manager")
		frappe.clear_cache()
		frappe.db.set_value("Employee", self.employee, {"user_id": PW_EMAIL, "status": "Active",
		                                                "relieving_date": None}, update_modified=False)
		frappe.db.set_value("User", PW_EMAIL, "enabled", 1, update_modified=False)
		frappe.db.set_value("User", OTHER_EMAIL, "last_password_reset_date", None, update_modified=False)
		frappe.db.delete("Sessions", {"user": OTHER_EMAIL})
		frappe.db.commit()
		super().tearDown()

	# ── helpers ──────────────────────────────────────────────────────────────

	def sign_in_as(self, email):
		client = Client(application)
		r = client.post("/api/method/login", headers=self.host, data={"usr": email, "pwd": PASSWORD})
		self.put_state_back()
		self.assertEqual(r.status_code, 200, email)
		return client

	def get(self, path, client=None, cookie=None):
		headers = dict(self.host)
		if cookie:
			headers["Cookie"] = cookie
		return self.http_with(path, client, headers)

	def http_with(self, path, client, headers):
		client = client or Client(application)
		response = client.get(path, headers=headers)
		self.put_state_back()
		return client, response

	def row_of(self, user=PW_EMAIL):
		return {r.sid: r.sessiondata for r in frappe.db.sql(
			"select sid, sessiondata from tabSessions where user = %s", user, as_dict=True)}

	def end_of(self, sid):
		return json.loads(self.row_of()[sid])["session_end"]

	def cookies_set(self, response):
		return ";".join(response.headers.getlist("Set-Cookie"))

	def sids_handed_out(self, response):
		"""The `sid` values the response asks the browser to keep. Frappe re-sends the
		SAME sid on an ordinary request, so what matters is whether it is a new one."""
		out = set()
		for line in response.headers.getlist("Set-Cookie"):
			if line.startswith("sid="):
				out.add(line.split(";")[0][4:])
		return out

	def make_bridge_session(self):
		client, r = self.open_ticket(self.ticket())
		self.assertEqual(r.headers["Location"], bridge.HOME)
		return client, self.bridge_sessions()[0].sid

	def set_end(self, sid, when, redis="forget"):
		"""Rewrite the stored `session_end`. `redis`: forget the cached copy, edit it
		to match, or leave it as it was."""
		data = json.loads(self.row_of()[sid])
		data["session_end"] = when
		frappe.db.sql("update tabSessions set sessiondata = %s where sid = %s", (json.dumps(data), sid))
		frappe.db.commit()
		cached = frappe.cache.hget("session", sid)
		if redis == "forget":
			frappe.cache.hdel("session", sid)
		elif redis == "edit":
			self.assertTrue(cached, "no cached copy to edit")
			cached["data"]["session_end"] = when
			frappe.cache.hset("session", sid, cached)

	def ago(self, minutes):
		return (datetime.now(tz=UTC) - timedelta(minutes=minutes)).isoformat()

	def relink_employee(self, user):
		emp = frappe.get_doc("Employee", self.employee)
		emp.user_id = user
		emp.save(ignore_permissions=True)
		frappe.db.commit()

	def second_login_can_use_my_hr(self):
		frappe.db.set_value("User", OTHER_EMAIL, "last_password_reset_date", nowdate(), update_modified=False)
		frappe.cache.hdel(auth._CHOSEN_CACHE, OTHER_EMAIL)
		frappe.db.commit()


# ══ the ticket under attack ══════════════════════════════════════════════════

class TicketAttacks(Independent):

	def test_187q_ac11_only_the_newest_of_two_tickets_works(self):
		first, second = self.ticket(), self.ticket()
		self.assertNotEqual(first, second)
		_, r1 = self.open_ticket(first)
		self.assertEqual(r1.headers["Location"], bridge.SIGN_IN)
		self.assertEqual(self.sessions(), [])
		_, r2 = self.open_ticket(second)
		self.assertEqual(r2.headers["Location"], bridge.HOME)
		self.assertEqual(len(self.bridge_sessions()), 1)

	def test_187q_sec_one_ticket_cannot_make_two_sessions_when_redeemed_at_the_same_moment(self):
		"""Two browsers redeem the SAME ticket together. Both read the phone's row
		before either has spent it; the second waits on the lock, then must see the
		first one's commit. Exactly one may get the portal."""
		ticket = self.ticket()
		frappe.db.commit()
		barrier = threading.Barrier(2, timeout=20)
		seen = threading.local()
		real = bridge._employee
		outcomes = []

		def meet_then_go(*args, **kwargs):
			if not getattr(seen, "met", False):
				seen.met = True
				barrier.wait()            # both have done their first look; neither has locked
			return real(*args, **kwargs)

		def redeem():
			r = Client(application).get(f"{OPEN}?t={ticket}", headers=self.host)
			outcomes.append((r.status_code, r.headers.get("Location")))

		with mock.patch.object(bridge, "_employee", meet_then_go):
			threads = [threading.Thread(target=redeem) for _ in range(2)]
			for t in threads:
				t.start()
			for t in threads:
				t.join(60)
		self.put_state_back()
		self.assertEqual(len(outcomes), 2, outcomes)
		made = len(self.bridge_sessions())
		self.assertEqual(made, 1, f"one ticket made {made} sessions; answers: {outcomes}")
		self.assertEqual(sorted(o[1] for o in outcomes), sorted([bridge.HOME, bridge.SIGN_IN]), outcomes)

	def test_187q_ac10_the_eleventh_mint_in_an_hour_is_refused(self):
		for _ in range(10):
			self.assertIn("ticket", self.call(bridge.start_my_hr, {"token": self.token}) or {}, self.words())
		self.assertIsNone(self.call(bridge.start_my_hr, {"token": self.token}))
		self.assertEqual(self.answer()[1], "TOO_MANY_TRIES")

	def test_187q_ac51_every_redeem_is_counted_by_outcome_with_no_person_in_the_key(self):
		def counted():
			by_outcome = housekeeping.counters_for(frappe.utils.today()).get("open_my_hr", {})
			return {k: sum(v.values()) for k, v in by_outcome.items()}

		before = counted()
		ticket = self.ticket()
		self.open_ticket(ticket)                       # opened
		self.open_ticket(ticket)                       # replayed
		self.open_ticket("abc")                        # malformed
		after = counted()
		moved = {k: after.get(k, 0) - before.get(k, 0) for k in after if after.get(k, 0) != before.get(k, 0)}
		self.assertEqual(moved, {"ok": 1, "NO_TICKET": 1, "BAD_TICKET": 1})
		keys = json.dumps(list(housekeeping.counters_for(frappe.utils.today())))
		self.assertNotIn(PW_EMAIL, keys)

	def test_187q_ac14_a_raised_exception_is_still_a_plain_302_and_the_ticket_is_in_no_log(self):
		ticket = self.ticket()
		before = frappe.db.count("Error Log")
		with mock.patch.object(bridge, "_redeem", side_effect=RuntimeError(f"boom {ticket} {PW_EMAIL}")):
			_, r = self.open_ticket(ticket)
		self.assertEqual((r.status_code, r.headers["Location"]), (302, bridge.SIGN_IN))
		self.assertNotIn("t=", r.headers["Location"])
		self.assertNotIn(b"t=", r.get_data())
		self.assertIn("no-store", r.headers["Cache-Control"])
		self.assertEqual(self.sessions(), [])
		logged = json.dumps(frappe.get_all("Error Log", fields=["method", "error"],
		                                   order_by="creation desc", limit=frappe.db.count("Error Log") - before + 1),
		                    default=str)
		self.assertGreater(frappe.db.count("Error Log"), before, "the failure must still be logged")
		for secret in (ticket, PW_EMAIL):
			self.assertNotIn(secret, logged)
		self.assertNotIn(ticket, json.dumps(frappe.get_all("Activity Log", fields=["subject"]), default=str))

	def test_187q_ac18_every_refusal_is_the_same_bytes(self):
		# A phone holds one ticket at a time, so each live-ticket case is made and
		# used in turn; the blocked phone goes last because it stays blocked.
		def seen_at(path):
			_, r = self.http(path)
			return (r.status_code, r.headers["Location"], r.get_data(), r.headers["Cache-Control"])

		seen = {}
		for label, path in {
			"missing": OPEN, "empty": f"{OPEN}?t=", "short": f"{OPEN}?t=abc", "long": f"{OPEN}?t={'A' * 200}",
			"unknown": f"{OPEN}?t={'B' * 43}", "list": f"{OPEN}?t={'A' * 43}&t={'B' * 43}",
			"unicode": f"{OPEN}?t=%E2%82%AC{'A' * 41}",
		}.items():
			seen[label] = seen_at(path)
		expired = self.ticket()
		frappe.db.set_value(bridge.DEVICE, self.phone, "bridge_ticket_expires",
		                    add_to_date(now_datetime(), seconds=-5), update_modified=False)
		frappe.db.commit()
		seen["expired"] = seen_at(f"{OPEN}?t={expired}")
		replayed = self.ticket()
		self.open_ticket(replayed)
		self.clear_sessions()
		frappe.db.commit()
		seen["replayed"] = seen_at(f"{OPEN}?t={replayed}")
		blocked = self.ticket()
		frappe.db.set_value(bridge.DEVICE, self.phone, "status", "Blocked", update_modified=False)
		frappe.db.commit()
		# A real ticket refused at the gates now goes to the closed screen (decision
		# M4), not /login. Every ticket FAILURE stays byte-identical; the gate
		# refusal is asserted on its own.
		_, gate = self.http(f"{OPEN}?t={blocked}")
		self.assertEqual((gate.status_code, gate.headers["Location"]), (302, bridge.CLOSED))
		self.assertEqual(len(set(seen.values())), 1,
		                 {k: (v[0], v[1], v[3]) for k, v in seen.items() if v != seen["missing"]})
		self.assertEqual(seen["missing"][:2], (302, bridge.SIGN_IN))
		self.assertEqual(self.sessions(), [])

	def test_187q_ac16_a_ticket_does_not_follow_a_password_phone_to_a_new_login(self):
		self.second_login_can_use_my_hr()
		ticket = self.ticket()
		self.relink_employee(OTHER_EMAIL)       # the unlink hook blocks the password phone
		_, r = self.open_ticket(ticket)
		self.assertEqual(r.headers["Location"], bridge.SIGN_IN)
		self.assertEqual(self.row_of(PW_EMAIL), {})
		self.assertEqual(self.row_of(OTHER_EMAIL), {})

	def test_187q_ac16_a_ticket_does_not_follow_a_code_phone_to_a_new_login(self):
		"""A phone that joined with HR's code is NOT blocked when its employee is
		relinked. The ticket it already holds must not open the NEW login's portal."""
		self.second_login_can_use_my_hr()
		frappe.db.set_value(bridge.DEVICE, self.phone, "join_method", JOIN_QR, update_modified=False)
		frappe.db.commit()
		out = self.call(bridge.start_my_hr, {"token": self.token})
		if out is None:
			self.skipTest(f"a code phone could not mint in this fixture ({self.answer()[1]}); cannot attack it")
		ticket = out["ticket"]
		self.relink_employee(OTHER_EMAIL)
		self.assertEqual(frappe.db.get_value(bridge.DEVICE, self.phone, "status"), "Active",
		                 "precondition: a code phone is left alone by an unlink")
		_, r = self.open_ticket(ticket)
		self.assertEqual((self.row_of(OTHER_EMAIL), self.row_of(PW_EMAIL)), ({}, {}),
		                 "a ticket minted for one person opened another's portal")
		self.assertEqual(r.headers["Location"], bridge.SIGN_IN)


# ══ don't disturb ════════════════════════════════════════════════════════════

class DontDisturb(Independent):

	def test_187q_ac26_the_same_login_is_left_exactly_alone(self):
		own = self.sign_in_normally()
		before = self.row_of()
		logged_in_rows = frappe.db.count("Activity Log", {"user": PW_EMAIL, "subject": ["like", "%logged in%"]})
		_, r = self.open_ticket(self.ticket(), own)
		self.assertEqual((r.status_code, r.headers["Location"]), (302, bridge.HOME))
		self.assertLessEqual(self.sids_handed_out(r), set(before), "a new cookie was handed to a worker who was already signed in")
		# Since the fix round the kept session carries the phone's tag (so a block or
		# "Sign out of My HR" ends it) and nothing else changes: same sid, same
		# user, no session_end, no new length.
		after = self.row_of()
		self.assertEqual(set(after), set(before), "the worker's own session row changed")
		for sid, raw in after.items():
			now, was = json.loads(raw), json.loads(before[sid])
			self.assertEqual(now.pop(bridge.TAG), self.phone)
			# Frappe's own session update restamps last_updated and adds lang;
			# nothing else may differ (user, creation, expiry, no session_end).
			for key in ("last_updated", "lang"):
				now.pop(key, None)
				was.pop(key, None)
			self.assertEqual(now, was, "the worker's own session row changed")
		self.assertNotIn("session_end", next(iter(before.values())))
		self.assertEqual(frappe.db.count("Activity Log", {"user": PW_EMAIL, "subject": ["like", "%logged in%"]}),
		                 logged_in_rows)
		self.assertEqual(self.who(own), PW_EMAIL)

	def test_187q_ac29_a_second_tap_leaves_the_bridge_session_and_its_end_alone(self):
		client, sid = self.make_bridge_session()
		end_at_start = self.end_of(sid)
		_, r = self.open_ticket(self.ticket(), client)
		self.assertEqual(r.headers["Location"], bridge.HOME)
		self.assertLessEqual(self.sids_handed_out(r), {sid})
		self.assertEqual(list(self.row_of()), [sid], "a second tap made a second session")
		self.assertEqual(self.end_of(sid), end_at_start, "the hour was extended by tapping again")

	def test_187q_ac24_activity_never_extends_the_hour(self):
		client, sid = self.make_bridge_session()
		end_at_start = self.end_of(sid)
		for _ in range(3):
			self.assertEqual(self.who(client), PW_EMAIL)
		self.assertEqual(self.end_of(sid), end_at_start)
		self.assertEqual(list(self.row_of()), [sid])

	def test_187q_ac27_ac28_a_different_login_is_replaced_and_its_session_is_not_ours_to_touch(self):
		other = self.sign_in_as(OTHER_EMAIL)
		theirs = self.row_of(OTHER_EMAIL)
		self.assertEqual(self.who(other), OTHER_EMAIL)
		_, r = self.open_ticket(self.ticket(), other)
		self.assertEqual(r.headers["Location"], bridge.HOME)
		theirs_sid = next(iter(theirs))
		self.assertTrue(self.sids_handed_out(r) - {theirs_sid}, "the other person's cookie was not replaced")
		self.assertEqual(self.who(other), PW_EMAIL, "the phone's worker must see their own portal, not the other person's")
		self.assertEqual(self.row_of(OTHER_EMAIL), theirs, "their own session row must be untouched")
		self.assertEqual(len(self.bridge_sessions()), 1)

	def test_187q_ac30_a_cookie_the_server_does_not_know_is_treated_as_no_session(self):
		client = Client(application)
		try:
			client.set_cookie("sid", "z" * 40)
		except TypeError:                                  # older werkzeug: (domain, key, value)
			client.set_cookie(self.site, "sid", "z" * 40)
		_, r = self.open_ticket(self.ticket(), client)
		self.assertEqual(r.headers["Location"], bridge.HOME)
		self.assertEqual(len(self.bridge_sessions()), 1)
		self.assertEqual(self.who(client), PW_EMAIL, "the worker was sent into the portal with no cookie")

	def test_187q_ac31_a_refusal_never_signs_anybody_out(self):
		own = self.sign_in_normally()
		ticket = self.ticket()
		frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 0, update_modified=False)
		frappe.db.commit()
		before = self.row_of()
		_, r = self.open_ticket(ticket, own)
		self.assertEqual(r.headers["Location"], bridge.CLOSED)
		self.assertEqual(self.row_of(), before)
		self.assertEqual(self.who(own), PW_EMAIL)

	def test_187q_ac25_after_the_hour_a_new_tap_makes_a_new_session(self):
		client, sid = self.make_bridge_session()
		self.set_end(sid, self.ago(1), redis="forget")
		_, r = self.open_ticket(self.ticket(), client)
		self.assertEqual(r.headers["Location"], bridge.HOME)
		fresh = list(self.row_of())
		self.assertEqual(len(fresh), 1)
		self.assertNotEqual(fresh[0], sid)
		self.assertEqual(self.who(client), PW_EMAIL)


# ══ the hour ends, on every read path ════════════════════════════════════════

class TheHourOnEveryPath(Independent):

	def test_187q_a_session_whose_row_was_deleted_dies_even_if_redis_still_has_it(self):
		"""A request in flight can write a killed session back into Redis. The
		database row is the truth for a bridge session."""
		client, sid = self.make_bridge_session()
		self.assertEqual(self.who(client), PW_EMAIL)       # warms the cached copy
		self.assertTrue(frappe.cache.hget("session", sid), "the cached copy must exist for this to prove anything")
		frappe.db.delete("Sessions", {"sid": sid})
		frappe.db.commit()
		self.assertNotEqual(self.who(client), PW_EMAIL)

	def test_187q_an_unreadable_end_time_fails_closed(self):
		client, sid = self.make_bridge_session()
		self.set_end(sid, "not-a-time", redis="forget")
		self.assertNotEqual(self.who(client), PW_EMAIL)
		self.assertEqual(self.row_of(), {})

	def test_187q_ac24_a_session_with_a_minute_left_still_works(self):
		client, sid = self.make_bridge_session()
		end_in_a_minute = (datetime.now(tz=UTC) + timedelta(minutes=1)).isoformat()
		self.set_end(sid, end_in_a_minute, redis="forget")
		self.assertEqual(self.who(client), PW_EMAIL)
		self.assertEqual(list(self.row_of()), [sid])

	def test_187q_the_ended_answer_says_so_and_a_refusal_does_not(self):
		"""The live page tells 'your session ended' from 'you may not see this' by
		the answer. An ended bridge session carries `session_expired`; the same
		person refused while still signed in carries nothing of the kind, and keeps
		the user_id cookie. Same for a bridge session still inside its hour."""
		own = self.sign_in_normally()
		_, refused = self.get(REFUSAL_PROBE, own)
		self.assertEqual(refused.status_code, 403, refused.get_data(as_text=True)[:200])
		body = json.loads(refused.get_data(as_text=True))
		self.assertNotIn("session_expired", body)
		self.assertNotIn("user_id=;", self.cookies_set(refused).replace(" ", ""))
		client, sid = self.make_bridge_session()
		_, refused = self.get(REFUSAL_PROBE, client)
		self.assertEqual(refused.status_code, 403)
		self.assertNotIn("session_expired", json.loads(refused.get_data(as_text=True)))
		# nobody signed in at all: a plain refusal, not an ended session
		_, nobody = self.get(REFUSAL_PROBE)
		self.assertIn(nobody.status_code, (401, 403))
		self.assertNotIn("session_expired", json.loads(nobody.get_data(as_text=True)))
		# and the ended one says so
		self.set_end(sid, self.ago(1), redis="forget")
		_, ended = self.get(REFUSAL_PROBE, client)
		self.assertEqual(json.loads(ended.get_data(as_text=True)).get("session_expired"), 1)


class TheEveryRequestHook(Independent):
	"""OPS-31: this runs on every request on every tenant."""

	def test_187q_ops31_an_ordinary_session_and_a_guest_cost_no_query(self):
		queries = []
		real = frappe.db.sql

		def counting(*a, **k):
			queries.append(a[0] if a else "")
			return real(*a, **k)

		for session_user, data in (("Guest", None), ("rahul@example.com", frappe._dict()),
		                           ("rahul@example.com", frappe._dict(last_updated="x"))):
			queries.clear()
			with mock.patch.object(frappe.local, "session", frappe._dict(user=session_user, data=data, sid="x")), \
			     mock.patch.object(frappe.db, "sql", counting):
				self.assertIsNone(bridge.end_a_session_that_is_over())
			self.assertEqual(queries, [], f"{session_user} {data}")

	def test_187q_ops31_nothing_it_meets_makes_it_raise(self):
		cases = {
			"no data at all": dict(user="x@example.com", data=None),
			"end is a number": dict(user="x@example.com", data=frappe._dict(session_end=12345)),
			"end is garbage": dict(user="x@example.com", data=frappe._dict(session_end="nope")),
			"end is a list": dict(user="x@example.com", data=frappe._dict(session_end=["a"])),
			"user is None": dict(user=None, data=frappe._dict(session_end="nope")),
		}
		for label, case in cases.items():
			with mock.patch.object(frappe.local, "session", frappe._dict(user=case["user"], data=case["data"], sid="x")), \
			     mock.patch.object(frappe.db, "delete"), mock.patch.object(frappe.db, "commit"), \
			     mock.patch.object(frappe.cache, "hdel"):
				try:
					bridge.end_a_session_that_is_over()
				except Exception as exc:                # noqa: BLE001 - the point is that none escapes
					self.fail(f"{label}: the every-request hook raised {type(exc).__name__}: {exc}")

	def test_187q_ops31_a_database_failure_lets_the_request_through(self):
		future = (datetime.now(tz=UTC) + timedelta(minutes=30)).isoformat()
		with mock.patch.object(frappe.local, "session", frappe._dict(user="x@example.com", sid="x",
		                                                         data=frappe._dict(session_end=future))), \
		     mock.patch.object(frappe.qb, "from_", side_effect=RuntimeError("db down")):
			bridge.end_a_session_that_is_over()      # must not raise


# ══ the kill in the same save, event by event ═══════════════════════════════

class TheKillEveryEvent(Independent):

	def pair(self):
		"""The worker's own session (the icon) and a bridge session of this phone."""
		own = self.sign_in_normally()
		client, sid = self.make_bridge_session()
		self.assertEqual(len(self.row_of()), 2)
		return own, client, sid

	def only_the_own_session_is_left(self, own, client, sid):
		self.assertNotIn(sid, self.row_of(), "the bridge session row is still there")
		self.assertEqual(len(self.row_of()), 1, "the worker's own session must stay")
		self.assertEqual(self.who(own), PW_EMAIL)
		self.assertNotEqual(self.who(client), PW_EMAIL, "the old cookie still opens the portal")

	def test_187q_ac34_removing_the_phone_ends_its_session(self):
		own, client, sid = self.pair()
		self.assertEqual(self.remove(self.token), {})
		self.only_the_own_session_is_left(own, client, sid)

	def test_187q_ac36_signing_in_on_a_new_phone_ends_the_old_phones_session(self):
		own, client, sid = self.pair()
		self.signed_in()                                 # a second phone: the first becomes Replaced
		self.assertEqual(frappe.db.get_value(bridge.DEVICE, self.phone, "status"), "Replaced")
		self.only_the_own_session_is_left(own, client, sid)

	def test_187q_ac37_a_changed_password_signs_the_phone_out_and_ends_its_session(self):
		own, client, sid = self.pair()
		frappe.db.set_value(bridge.DEVICE, self.phone, "password_stamp", "0" * 32, update_modified=False)
		frappe.db.commit()
		self.assertIsNone(self.status(self.token))      # the phone's next call
		self.assertEqual(self.answer()[1], "PASSWORD_CHANGED_SIGN_IN_AGAIN")
		self.assertEqual(frappe.db.get_value(bridge.DEVICE, self.phone, "status"), "Signed out")
		self.only_the_own_session_is_left(own, client, sid)

	# The events below call the hook itself, not a User or Employee save. A real save
	# also disables the login or changes the user, and Frappe then clears EVERY session
	# of that user, which hides whether our own line did anything. (A first version of
	# these used real saves and still passed with our lines removed: hollow.)

	def test_187q_the_three_hooks_are_wired_to_the_events(self):
		hooks = frappe.get_hooks("doc_events")
		self.assertIn("alvoraa_portal.field_app_device.block_phones_for_disabled_login", hooks["User"]["on_update"])
		self.assertIn("alvoraa_portal.field_app_device.block_phones_for_unlinked_login", hooks["Employee"]["on_update"])
		self.assertIn("alvoraa_portal.field_checkin.block_devices_for_leaver", hooks["Employee"]["on_update"])

	def test_187q_ac39_unlinking_the_login_ends_the_session_of_a_code_phone(self):
		own, client, sid = self.pair()
		frappe.db.set_value(bridge.DEVICE, self.phone, "join_method", JOIN_QR, update_modified=False)
		frappe.db.commit()
		emp = frappe.get_doc("Employee", self.employee)
		emp.load_doc_before_save()
		emp.user_id = None
		device_api.block_phones_for_unlinked_login(emp)
		frappe.db.commit()
		self.assertEqual(frappe.db.get_value(bridge.DEVICE, self.phone, "status"), "Active",
		                 "precondition: an unlink does not block a code phone")
		self.only_the_own_session_is_left(own, client, sid)

	def test_187q_ac40_a_leaver_loses_the_session_with_the_phone(self):
		own, client, sid = self.pair()
		emp = frappe.get_doc("Employee", self.employee)
		emp.status = "Left"
		fc.block_devices_for_leaver(emp)
		frappe.db.commit()
		self.assertEqual(frappe.db.get_value(bridge.DEVICE, self.phone, "status"), "Blocked")
		self.only_the_own_session_is_left(own, client, sid)

	def test_187q_ac41_a_block_that_fails_after_the_kill_leaves_the_phone_active_and_the_session_alive(self):
		_, client, sid = self.pair()
		real = bridge.end_bridge_sessions_for_phone

		def kill_then_fail(doc):
			real(doc)
			raise RuntimeError("the save failed after the kill")

		doc = frappe.get_doc(bridge.DEVICE, self.phone)
		doc.status = "Blocked"
		doc.block_reason = "Phone lost or stolen"
		with mock.patch.object(bridge, "end_bridge_sessions_for_phone", kill_then_fail):
			with self.assertRaises(RuntimeError):
				doc.save(ignore_permissions=True)
		frappe.db.rollback()                              # what the request's end does
		self.assertEqual(frappe.db.get_value(bridge.DEVICE, self.phone, "status"), "Active")
		self.assertIn(sid, self.row_of())
		self.assertEqual(self.who(client), PW_EMAIL, "the kill was not taken back with the save")

	def test_187q_ac43_after_sign_out_of_my_hr_the_old_cookie_is_refused_by_the_server(self):
		own, client, sid = self.pair()
		self.assertEqual(self.call(bridge.end_my_hr, {"token": self.token}), {})
		self.only_the_own_session_is_left(own, client, sid)

	def test_187q_ac46_sign_out_of_my_hr_on_a_removed_phone_is_refused_and_touches_nothing(self):
		own, _, sid = self.pair()
		self.remove(self.token)
		before = self.row_of()
		self.assertIsNone(self.call(bridge.end_my_hr, {"token": self.token}))
		self.assertEqual(self.answer()[1], "DEVICE_REMOVED")
		self.assertEqual(self.row_of(), before)

	def test_187q_sign_out_of_my_hr_still_works_with_the_switch_off(self):
		_, client, sid = self.pair()
		frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 0, update_modified=False)
		frappe.db.commit()
		self.assertEqual(self.call(bridge.end_my_hr, {"token": self.token}), {})
		self.assertNotIn(sid, self.row_of())


class TheSavepoints(Independent):
	"""A phone save that REALLY fails: the kill ran, then the save raised."""

	def failing_phone_save(self):
		real = bridge.end_bridge_sessions_for_phone

		def kill_then_fail(doc):
			real(doc)
			raise RuntimeError("could not save this phone")

		return mock.patch.object(bridge, "end_bridge_sessions_for_phone", kill_then_fail)

	def test_187q_a_disabled_logins_phone_that_will_not_save_is_put_back_whole(self):
		_, client, sid = TheKillEveryEvent.pair(self)
		before = frappe.db.count("Error Log", {"method": ["like", "could not block field device%"]})
		with self.failing_phone_save():
			names = device_api._block_password_phones(PW_EMAIL, "Login disabled")     # must not raise
		self.assertEqual(names, [self.phone])
		self.assertEqual(frappe.db.get_value(bridge.DEVICE, self.phone, "status"), "Active",
		                 "the phone is half blocked: its status changed but its save failed")
		self.assertIn(sid, self.row_of(), "its session was killed though the phone was not blocked")
		self.assertEqual(frappe.db.count("Error Log", {"method": ["like", "could not block field device%"]}), before + 1)

	def test_187q_a_leavers_phone_that_will_not_save_is_put_back_whole_and_the_hook_goes_on(self):
		# The hook itself, not an Employee save: a real Left save also disables the
		# login, and Frappe then clears every session, which would hide what this proves.
		_, client, sid = TheKillEveryEvent.pair(self)
		before = frappe.db.count("Error Log", {"method": ["like", "could not block field device%"]})
		with self.failing_phone_save():
			fc.block_devices_for_leaver(frappe._dict(name=self.employee, status="Left"))    # must not raise
		self.assertEqual(frappe.db.get_value(bridge.DEVICE, self.phone, "status"), "Active")
		self.assertIn(sid, self.row_of())
		self.assertEqual(frappe.db.count("Error Log", {"method": ["like", "could not block field device%"]}), before + 1)


# ══ the gates, one at a time ═════════════════════════════════════════════════

class EveryGate(Independent):

	def refused_with(self, code, label=""):
		self.assertIsNone(self.call(bridge.start_my_hr, {"token": self.token}), f"{label}: a ticket was handed out")
		self.assertEqual(self.answer()[1], code, f"{label}: {self.words()}")
		self.assertEqual(self.sessions(), [])
		self.assertIsNone(frappe.db.get_value(bridge.DEVICE, self.phone, "bridge_ticket_hash"))
		return self.words()

	def test_187q_ac9_each_gate_refuses_and_g7_to_g13_say_the_same_sentence(self):
		# A code phone: a password phone whose login is disabled or unlinked is refused
		# earlier, as DEVICE_BLOCKED (the phone's own gate), so G8 and G9 are only
		# reachable through a code phone.
		frappe.db.set_value(bridge.DEVICE, self.phone, "join_method", JOIN_QR, update_modified=False)
		frappe.db.commit()
		sentences = []

		def login_disabled():
			frappe.db.set_value("User", PW_EMAIL, "enabled", 0, update_modified=False)

		def no_login():
			frappe.db.set_value("Employee", self.employee, "user_id", None, update_modified=False)

		def two_factor():
			if not frappe.db.exists("Role", ROLE_2FA):
				frappe.get_doc({"doctype": "Role", "role_name": ROLE_2FA, "desk_access": 0,
				                "two_factor_auth": 1}).insert(ignore_permissions=True)
			frappe.db.set_value("Role", ROLE_2FA, "two_factor_auth", 1, update_modified=False)
			frappe.get_doc("User", PW_EMAIL).add_roles(ROLE_2FA)
			frappe.db.set_single_value("System Settings", "enable_two_factor_auth", 1, update_modified=False)
			frappe.db.set_single_value("System Settings", "two_factor_method", "Email", update_modified=False)

		def password_due():
			frappe.db.set_single_value("System Settings", "force_user_to_reset_password", 30, update_modified=False)
			frappe.db.set_value("User", PW_EMAIL, "last_password_reset_date",
			                    add_to_date(nowdate(), days=-90), update_modified=False)

		for label, make_it_so in (("login disabled", login_disabled), ("no login", no_login),
		                          ("two-factor", two_factor), ("password due", password_due)):
			frappe.db.rollback()
			frappe.set_user("Administrator")
			make_it_so()
			frappe.db.commit()
			frappe.clear_cache()
			frappe.set_user("Guest")
			sentences.append((label, self.refused_with("SIGN_IN_IN_PORTAL", label)))
			frappe.set_user("Administrator")
			frappe.db.set_value("User", PW_EMAIL, {"enabled": 1, "last_password_reset_date": nowdate()},
			                    update_modified=False)
			frappe.db.set_value("Employee", self.employee, "user_id", PW_EMAIL, update_modified=False)
			frappe.db.set_single_value("System Settings", "enable_two_factor_auth", 0, update_modified=False)
			frappe.db.set_single_value("System Settings", "force_user_to_reset_password", 0, update_modified=False)
			frappe.get_doc("User", PW_EMAIL).remove_roles(ROLE_2FA)
			frappe.db.commit()
			frappe.clear_cache()
			frappe.set_user("Guest")
		self.assertEqual({s for _, s in sentences}, {SAME_WORDS}, sentences)

	def test_187q_sec_a_login_with_hr_rights_gets_no_password_free_session(self):
		"""A phone that joined with a password is not held to the designation list, so
		the only thing between a passwordless 60-minute session and an HR Manager's
		payroll screens is a check on the login's own roles."""
		ticket = self.ticket()
		frappe.set_user("Administrator")
		frappe.get_doc("User", PW_EMAIL).add_roles("HR Manager")
		# add_roles makes the login a System User, which the account-type gate would
		# refuse first. Put the type back so the ROLE gate is the one under test.
		frappe.db.set_value("User", PW_EMAIL, "user_type", "Website User", update_modified=False)
		frappe.clear_cache(user=PW_EMAIL)
		frappe.db.commit()
		self.assertIn("HR Manager", frappe.get_roles(PW_EMAIL))
		frappe.set_user("Guest")
		_, r = self.open_ticket(ticket)
		self.assertEqual(self.bridge_sessions(), [], "an HR Manager was signed in with no password")
		self.assertIsNone(self.call(bridge.start_my_hr, {"token": self.token}))
		self.assertEqual(self.answer()[1], "SIGN_IN_IN_PORTAL")

	def test_187q_ac9_a_left_employee_and_a_blocked_phone_keep_their_own_codes(self):
		frappe.db.set_value("Employee", self.employee, "status", "Left", update_modified=False)
		frappe.db.commit()
		self.refused_with("EMPLOYEE_NOT_ACTIVE")
		frappe.db.set_value("Employee", self.employee, "status", "Active", update_modified=False)
		frappe.db.set_value(bridge.DEVICE, self.phone, "status", "Blocked", update_modified=False)
		frappe.db.commit()
		self.refused_with("DEVICE_BLOCKED")


# ══ the switch ═══════════════════════════════════════════════════════════════

class TheSwitch(Independent):

	def test_187q_ac56_it_is_off_by_default_and_a_site_that_never_set_it_refuses(self):
		meta_field = frappe.get_meta(fas.SETTINGS).get_field(fas.F_MY_HR)
		self.assertIsNotNone(meta_field, "the switch is not on the settings screen")
		self.assertEqual(str(meta_field.default), "0")
		frappe.db.sql("delete from tabSingles where doctype = %s and field = %s", (fas.SETTINGS, fas.F_MY_HR))
		frappe.db.commit()
		self.assertFalse(fas.my_hr_is_on())
		self.assertIsNone(self.call(bridge.start_my_hr, {"token": self.token}))
		self.assertEqual(self.answer()[1], "SIGN_IN_IN_PORTAL")

	def test_187q_a_switch_that_cannot_be_read_is_off(self):
		with mock.patch.object(frappe.db, "get_single_value", side_effect=RuntimeError("db hiccup")):
			self.assertFalse(fas.my_hr_is_on())

	def test_187q_ac56_nothing_opens_with_the_switch_off_even_with_a_live_ticket_and_a_good_phone(self):
		ticket = self.ticket()
		frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 0, update_modified=False)
		frappe.db.commit()
		_, r = self.open_ticket(ticket)
		self.assertEqual(r.headers["Location"], bridge.CLOSED)
		self.assertEqual(self.sessions(), [])
		self.assertIsNone(self.call(bridge.start_my_hr, {"token": self.token}))
		self.assertEqual(self.answer()[1], "SIGN_IN_IN_PORTAL")
		self.assertEqual(self.sessions(), [])


# ══ the closed screen, the way a worker reaches it ═══════════════════════════

class TheClosedScreenEndToEnd(Independent):

	CARD_ENDS = "</main>"

	def card(self, html):
		start = html.index("kx-closed-title")
		return html[start:html.index(self.CARD_ENDS, start)]

	def reach(self, client=None, cookie=None):
		headers = dict(self.host)
		if cookie:
			headers["Cookie"] = cookie
		client = client or Client(application)
		r = client.get("/hrms-employee?from=app", headers=headers, follow_redirects=True)
		self.put_state_back()
		return r

	def test_187q_ac91_a_signed_out_visit_to_the_marked_page_ends_on_the_closed_screen(self):
		r = self.reach()
		html = r.get_data(as_text=True)
		self.assertEqual(r.status_code, 200)
		self.assertIn("kx-closed-title", html, "the marked visit did not end on the closed screen")
		self.assertNotIn('type="password"', html)

	def test_187q_ac96_the_unmarked_visit_ends_on_the_ordinary_sign_in(self):
		r = Client(application).get("/hrms-employee", headers=self.host, follow_redirects=True)
		self.put_state_back()
		html = r.get_data(as_text=True)
		self.assertEqual(r.status_code, 200)
		self.assertNotIn("kx-closed-title", html)
		self.assertIn('type="password"', html)

	def test_187q_ac95_the_screen_has_no_button_link_or_form_and_no_person(self):
		card = self.card(self.reach().get_data(as_text=True))
		for tag in ("<button", "<a ", "<input", "<form", "<select", "<textarea"):
			self.assertNotIn(tag, card)
		for person in (PW_EMAIL, "Zqxpwone", self.employee):
			self.assertNotIn(person, card)

	def test_187q_ac94_the_screen_is_the_same_whatever_ended_the_session(self):
		client, sid = self.make_bridge_session()
		self.set_end(sid, self.ago(1), redis="forget")
		ended_by_the_hour = self.card(self.reach(client).get_data(as_text=True))
		client2, sid2 = self.make_bridge_session()
		self.call(bridge.end_my_hr, {"token": self.token})
		signed_out = self.card(self.reach(client2).get_data(as_text=True))
		client3, sid3 = self.make_bridge_session()
		doc = frappe.get_doc(bridge.DEVICE, self.phone)
		doc.status = "Blocked"
		doc.block_reason = "Phone lost or stolen"
		doc.save(ignore_permissions=True)
		frappe.db.commit()
		blocked = self.card(self.reach(client3).get_data(as_text=True))
		nobody = self.card(self.reach().get_data(as_text=True))
		self.assertEqual(ended_by_the_hour, signed_out)
		self.assertEqual(ended_by_the_hour, blocked)
		self.assertEqual(ended_by_the_hour, nobody)
		for word in ("blocked", "signed out", "removed", "disabled", "HR stopped"):
			self.assertNotIn(word, ended_by_the_hour.lower().split("hindi draft")[0])

	def test_187q_ac98_the_marked_page_sets_no_session_cookie(self):
		r = self.reach()
		self.assertEqual([c for c in r.headers.getlist("Set-Cookie") if c.startswith("sid=") and "Guest" not in c], [])
		self.assertEqual(self.sessions(), [])

	def test_187q_a_typed_marker_with_a_second_value_or_a_huge_address_shows_the_ordinary_page(self):
		for target in ("/hrms-employee%3Ffrom%3Dapp%26from%3Dweb", "/hrms-employee%3Ffrom%3Dapp%00",
		               "/hrms-employee%3Ffrom%3Dapp%26x%3D" + "a" * 600):
			_, r = self.http(f"/alvoraa-login?redirect-to={target}")
			self.assertEqual(r.status_code, 200)
			self.assertNotIn("kx-closed-title", r.get_data(as_text=True), target[:60])
