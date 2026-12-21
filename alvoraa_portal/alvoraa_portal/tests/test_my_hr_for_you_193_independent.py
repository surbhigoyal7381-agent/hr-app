"""Slice 193, written by the test engineer apart from the engineer's own tests.

Two things the engineer's file does not prove:

  * The start screen's key and the My HR start call really agree, in every state
    a login can be in, by running BOTH for real (no stand-in for the shared
    function). If someone copies the checks into one place and edits only one, the
    two drift and this fails.
  * What the extra check costs `field_status` in database reads (OPS-43).

**Fail-without-fix recipe** (commit first): in `field_checkin._my_hr_for_this_login`
return `1` whenever `settings.my_hr_is_on()` is true, ignoring the login, and
`test_193i_the_key_and_the_start_call_agree_in_every_state` fails.
"""

from unittest import mock

import frappe
from frappe.utils import nowdate

from alvoraa_portal import auth
from alvoraa_portal import field_app_portal_bridge as bridge
from alvoraa_portal import field_app_settings as fas
from alvoraa_portal import field_checkin as fc
from alvoraa_portal.tests.test_field_app_password_signin_128 import PW_EMAIL
from alvoraa_portal.tests.test_portal_bridge_187 import BridgeCase


def _admin(fn):
	frappe.set_user("Administrator")
	fn()
	frappe.db.commit()
	frappe.clear_cache(user=PW_EMAIL)
	frappe.set_user("Guest")


class MyHrKeyAgreesWithGate(BridgeCase):

	def key(self):
		return self.call(fc.field_status, {"token": self.token})["my_hr_for_you"]

	def start_works(self):
		out = self.call(bridge.start_my_hr, {"token": self.token})
		return bool(out and out.get("ticket"))

	def normal(self):
		frappe.get_doc("User", PW_EMAIL).remove_roles("HR User", "HR Manager", "System Manager")
		frappe.db.set_value("User", PW_EMAIL, {"enabled": 1, "user_type": "Website User",
		                                       "last_password_reset_date": nowdate()}, update_modified=False)
		frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 1, update_modified=False)
		frappe.cache.hdel(auth._JOINER_CACHE, PW_EMAIL)

	def test_193i_the_key_and_the_start_call_agree_in_every_state(self):
		states = {
			"ordinary login": (lambda: None, 1),
			"switch off": (lambda: frappe.db.set_single_value(fas.SETTINGS, fas.F_MY_HR, 0, update_modified=False), 0),
			"system user": (lambda: frappe.db.set_value("User", PW_EMAIL, "user_type", "System User", update_modified=False), 0),
			"employee self service type": (lambda: frappe.db.set_value("User", PW_EMAIL, "user_type", "Employee Self Service", update_modified=False), 0),
			"hr user role": (lambda: frappe.get_doc("User", PW_EMAIL).add_roles("HR User"), 0),
			"hr manager role": (lambda: frappe.get_doc("User", PW_EMAIL).add_roles("HR Manager"), 0),
			"system manager role": (lambda: frappe.get_doc("User", PW_EMAIL).add_roles("System Manager"), 0),
			"joiner": (lambda: frappe.cache.hset(auth._JOINER_CACHE, PW_EMAIL, 1), 0),
			"never chose own password": (lambda: frappe.db.set_value("User", PW_EMAIL, "last_password_reset_date", None), 0),
		}
		for name, (make_it_so, expected) in states.items():
			_admin(lambda: (frappe.db.rollback(), self.normal()))
			_admin(make_it_so)
			frappe.cache.hdel(auth._CHOSEN_CACHE, PW_EMAIL)
			key = self.key()
			self.assertEqual(key, expected, f"{name}: the key")
			self.assertEqual(self.start_works(), bool(key), f"{name}: the start call must agree with the key")
		_admin(self.normal)
		self.assertEqual(self.key(), 1, "the control: back to normal gives 1 again")

	def test_193i_an_employee_who_has_left_gets_the_leaver_refusal_and_no_key(self):
		_admin(lambda: frappe.db.set_value("Employee", self.employee, "status", "Left", update_modified=False))
		try:
			out = self.call(fc.field_status, {"token": self.token})
			self.assertIsNone(out, "a leaver gets a refusal, not a status with a key")
			body = str(frappe.local.response)
			self.assertNotIn("my_hr_for_you", body)
		finally:
			_admin(lambda: frappe.db.set_value("Employee", self.employee, "status", "Active", update_modified=False))

	def test_193i_field_status_database_reads_with_and_without_the_new_check(self):
		"""OPS-43. Counts the statements one `field_status` runs. The 'without' figure
		stands in for before the slice (the new function replaced by a constant). Prints
		both; asserts the check adds a small, fixed number, the same on a second call."""
		def count(patch):
			real = frappe.db.sql
			n = {"q": 0}

			def counting(*a, **k):
				n["q"] += 1
				return real(*a, **k)
			with mock.patch.object(frappe.db, "sql", side_effect=counting), patch:
				self.call(fc.field_status, {"token": self.token})
			return n["q"]

		off = mock.patch.object(bridge, "login_may_open_my_hr", return_value=False)
		self.key()  # warm caches once
		before = count(off)
		after = count(mock.patch.object(bridge, "login_may_open_my_hr", wraps=bridge.login_may_open_my_hr))
		again = count(mock.patch.object(bridge, "login_may_open_my_hr", wraps=bridge.login_may_open_my_hr))
		print(f"\n[OPS-43] field_status statements: without the check {before}, with it {after}, with it again {again}")
		self.assertEqual(after, again, "the count does not drift between calls")
		self.assertLessEqual(after - before, 8, "the new check adds a few reads, not a loop")
