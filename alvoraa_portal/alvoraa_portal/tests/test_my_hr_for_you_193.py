"""Slice 193: the start screen tells the app whether My HR is meant for THIS login.

One new key, `my_hr_for_you`, 1 or 0. It comes from the same true/false function
the My HR start call uses, so the two cannot disagree (AC-55), and it must never
say why (SEC-12, PRIV-4): no message, no row, no counter, no log of a person.

**Fail-without-fix recipes** (commit first):
  * Make `login_may_open_my_hr` call `refuse(...)` and
    `test_193_every_reason_gives_zero_and_no_message` fails.
  * Copy the checks into `field_status` instead of calling the function and
    `test_193_the_start_screen_and_the_gate_use_one_function` fails.
  * Take `@_private_request("token")` off `start_my_hr` and
    `test_193_start_my_hr_is_counted_by_outcome` fails.
"""

import json
from unittest import mock

import frappe
from frappe.utils import nowdate

from alvoraa_portal import auth
from alvoraa_portal import field_app_portal_bridge as bridge
from alvoraa_portal import field_app_settings as fas
from alvoraa_portal import field_checkin as fc
from alvoraa_portal.tests.test_field_app_password_signin_128 import PW_EMAIL
from alvoraa_portal.tests.test_portal_bridge_187 import BridgeCase

TABLES = ("Activity Log", "Version", "Error Log", "Alvoraa Field Device")


class MyHrForYou(BridgeCase):

	def refused(self):
		self.assertEqual(self.answer()[1], "SIGN_IN_IN_PORTAL", self.words())

	def key(self):
		return self.call(fc.field_status, {"token": self.token})["my_hr_for_you"]

	def counts(self):
		return {t: frappe.db.count(t) for t in TABLES}

	def test_193_an_ordinary_employee_login_gets_one(self):
		out = self.call(fc.field_status, {"token": self.token})
		self.assertEqual(out["my_hr_for_you"], 1)
		self.assertEqual(out["my_hr"], 1, "the old key is still there for old apps")

	def test_193_every_reason_gives_zero_and_no_message(self):
		def switch_off():
			frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 0, update_modified=False)

		def a_desk_login():
			frappe.db.set_value("User", PW_EMAIL, "user_type", "System User", update_modified=False)
			frappe.clear_cache(user=PW_EMAIL)

		def an_hr_role():
			frappe.get_doc("User", PW_EMAIL).add_roles("HR User")
			frappe.db.set_value("User", PW_EMAIL, "user_type", "Website User", update_modified=False)
			frappe.clear_cache(user=PW_EMAIL)

		def no_password_of_their_own():
			frappe.db.set_value("User", PW_EMAIL, "last_password_reset_date", None)
			frappe.cache.hdel(auth._CHOSEN_CACHE, PW_EMAIL)

		def a_joiner():
			frappe.cache.hset(auth._JOINER_CACHE, PW_EMAIL, 1)

		for make_it_so in (switch_off, a_desk_login, an_hr_role,
		                   no_password_of_their_own, a_joiner):
			frappe.db.rollback()
			frappe.set_user("Administrator")
			make_it_so()
			frappe.db.commit()
			frappe.set_user("Guest")
			out = self.call(fc.field_status, {"token": self.token})
			self.assertIsNotNone(out, f"{make_it_so.__name__}: {self.answer()} {self.words()}")
			self.assertEqual(out["my_hr_for_you"], 0, make_it_so.__name__)
			body = json.dumps(out, default=str)
			self.assertNotIn("_server_messages", body, make_it_so.__name__)
			self.assertNotIn("exc_type", body, make_it_so.__name__)
			self.assertEqual(frappe.get_message_log(), [], make_it_so.__name__)
			# put the login back to normal for the next reason
			frappe.set_user("Administrator")
			frappe.get_doc("User", PW_EMAIL).remove_roles("HR User")
			frappe.db.set_value("User", PW_EMAIL, {"enabled": 1, "user_type": "Website User",
			                                       "last_password_reset_date": nowdate()}, update_modified=False)
			frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 1, update_modified=False)
			frappe.cache.hdel(auth._JOINER_CACHE, PW_EMAIL)
			frappe.clear_cache(user=PW_EMAIL)
			frappe.db.commit()
			frappe.set_user("Guest")
		self.assertEqual(self.key(), 1, "the control: back to normal gives 1 again")

	def test_193_no_login_at_all_is_refused_by_the_function(self):
		self.assertFalse(bridge.login_may_open_my_hr(None))
		self.assertFalse(bridge.login_may_open_my_hr(""))

	def test_193_a_disabled_login_is_refused_by_the_function(self):
		# A disabled login also blocks the phone (a hook), so the start screen then
		# shows the blocked screen; the function itself must still say no.
		frappe.set_user("Administrator")
		frappe.db.set_value("User", PW_EMAIL, "enabled", 0, update_modified=False)
		try:
			self.assertFalse(bridge.login_may_open_my_hr(PW_EMAIL))
		finally:
			frappe.db.set_value("User", PW_EMAIL, "enabled", 1, update_modified=False)
		self.assertTrue(bridge.login_may_open_my_hr(PW_EMAIL))

	def test_193_a_check_that_breaks_gives_zero_and_the_screen_still_draws(self):
		with mock.patch.object(bridge, "login_may_open_my_hr", side_effect=RuntimeError("boom")):
			out = self.call(fc.field_status, {"token": self.token})
		self.assertEqual(out["my_hr_for_you"], 0)
		self.assertEqual(out["employee"], self.employee)

	def test_193_a_broken_check_logs_a_fixed_message_with_no_login_in_it(self):
		# review m-2: the traceback of a missing User names the login, and Error Log is read by many people
		before = frappe.db.count("Error Log")
		with mock.patch.object(bridge, "login_may_open_my_hr", side_effect=frappe.DoesNotExistError("User " + PW_EMAIL)):
			self.call(fc.field_status, {"token": self.token})
		rows = frappe.get_all("Error Log", fields=["method", "error"], order_by="creation desc", limit=frappe.db.count("Error Log") - before)
		mine = [r for r in rows if "my_hr_for_you" in (r.method or "")]
		self.assertEqual(len(mine), 1, rows)
		self.assertNotIn(PW_EMAIL, mine[0].error)
		self.assertNotIn("Traceback", mine[0].error)

	def test_193_the_switch_is_read_once_per_start_screen(self):
		# review m-1: one uncached read, handed to the shared function, not two
		with mock.patch.object(fas, "my_hr_is_on", wraps=fas.my_hr_is_on) as read:
			self.call(fc.field_status, {"token": self.token})
		self.assertEqual(read.call_count, 1)

	def test_193_five_calls_write_nothing(self):
		before = self.counts()
		for _ in range(5):
			self.key()
		self.assertEqual(self.counts(), before)

	def test_193_the_start_screen_and_the_gate_use_one_function(self):
		# A forced tab for a refused login is still refused by the start call (AC-56).
		frappe.set_user("Administrator")
		frappe.db.set_value("User", PW_EMAIL, "user_type", "System User", update_modified=False)
		frappe.clear_cache(user=PW_EMAIL)
		frappe.db.commit()
		frappe.set_user("Guest")
		self.assertEqual(self.key(), 0)
		self.assertIsNone(self.call(bridge.start_my_hr, {"token": self.token}))
		self.refused()
		# Both ask the one function: change its answer and both change.
		frappe.set_user("Administrator")
		frappe.db.set_value("User", PW_EMAIL, "user_type", "Website User", update_modified=False)
		frappe.clear_cache(user=PW_EMAIL)
		frappe.db.commit()
		frappe.set_user("Guest")
		with mock.patch.object(bridge, "login_may_open_my_hr", return_value=False) as asked:
			self.assertEqual(self.key(), 0)
			self.assertIsNone(self.call(bridge.start_my_hr, {"token": self.token}))
			self.assertGreaterEqual(asked.call_count, 2)

	def test_193_start_my_hr_is_counted_by_outcome(self):
		# US-21 asked for a counter line. The line already exists, through
		# `_private_request`; this test is the proof, and fails if that goes.
		from alvoraa_portal import field_app_housekeeping as hk
		for key in frappe.cache.get_keys(hk.COUNTER_PREFIX):
			frappe.cache.delete(key)
		out = self.call(bridge.start_my_hr, {"token": self.token})
		self.assertIn("ticket", out)
		keys = [k.decode() if isinstance(k, bytes) else str(k)
		        for k in frappe.cache.get_keys(hk.COUNTER_PREFIX)]
		self.assertTrue(any(":start_my_hr:ok:" in k for k in keys), keys)

	def test_193_the_user_agent_token_is_not_read_by_any_server_code(self):
		# SEC-13: the token only changes what the portal draws.
		import os
		root = os.path.dirname(os.path.dirname(__file__))
		hits = []
		for folder, _dirs, files in os.walk(root):
			if "tests" in folder.split(os.sep) or "public" in folder.split(os.sep):
				continue
			for name in files:
				if name.endswith(".py"):
					with open(os.path.join(folder, name), encoding="utf-8") as f:
						if "AlvoraMyHr" in f.read():
							hits.append(name)
		self.assertEqual(hits, [])
