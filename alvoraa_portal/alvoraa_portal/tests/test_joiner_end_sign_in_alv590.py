"""ALV-590: closing an invite must never close an account that is not a joiner's.

`Alvoraa Joiner Submission.user` is `read_only`, and Frappe does not enforce
`read_only` on a save. So anybody who can write a submission can name ANY
account there and then cancel the invite, and `end_the_sign_in` used to
disable that account, strip every role, destroy its password and clear its
sessions. HR Manager holds that write today.

Two fixes, each with its own test, plus a test that cancelling still works:

  * the field is at permlevel 2, so a save by anybody but a System Manager
    cannot aim it (Frappe resets the change, it does not throw);
  * `end_the_sign_in` leaves an account that is not a joiner's untouched, so even
    a row that was aimed some other way (a database write, a row from before the
    fix) cannot close a staff account. It does NOT throw: the status move (cancel,
    link, expire) still completes, so a bad account never blocks a hire.

Run as an HR User, the lowest role that can write a submission and the one this
slice newly allows to cancel an invite. (Before slice 098 gave HR User write
these ran as HR Manager.)
"""

from unittest import mock

import frappe

from alvoraa_portal import joiner_invite
from alvoraa_portal.tests import fixtures_189
from alvoraa_portal.tests import fixtures_079 as fx
from alvoraa_portal.tests.fixtures_045 import Wave4Base, own_company, own_employee, own_user

DOCTYPE = "Alvoraa Joiner Submission"


class JoinerEndSignInOnlyClosesJoiners(Wave4Base):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.hr = own_user("s590hr", ("Employee", "HR User"))
		# Slice 189 (Q7): HR opens only their company's rows, so this HR User is an employee of it.
		own_employee("S590hr", user=cls.hr)
		cls.victim_login = "s590victim"

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		fx.clear_the_rows()
		fx.switch_the_form_on()
		fx.allow_sign_in_by_mobile(True)
		# Every test, not once: `fx.clear_the_rows` deletes any account a row
		# points at, and these tests point rows at this one on purpose.
		self.victim = own_user(self.victim_login, ("System Manager",))
		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")
		fx.clear_the_rows()
		fx.switch_the_form_off()
		super().tearDown()

	def _victim_state(self):
		return {
			"enabled": frappe.db.get_value("User", self.victim, "enabled"),
			"roles": sorted(frappe.get_all(
				"Has Role", filters={"parent": self.victim, "parenttype": "User"},
				pluck="role")),
		}

	def _aimed_row(self, name):
		frappe.set_user("Administrator")
		row = fx.a_row(full_name=name, login_id="+91 98100 5900" + str(len(name) % 10),
		               company=own_company())
		frappe.db.commit()
		return row

	def test_the_field_is_at_level_2_and_a_system_manager_can_still_write_it(self):
		self.assertEqual(frappe.get_meta(DOCTYPE).get_field("user").permlevel, 2)
		row = self._aimed_row("S590 Level Two")
		frappe.set_user(self.victim)   # a System Manager
		doc = frappe.get_doc(DOCTYPE, row.name)
		doc.user = self.victim
		doc.save()
		frappe.db.commit()
		self.assertEqual(frappe.db.get_value(DOCTYPE, row.name, "user"), self.victim,
		                 "a System Manager could not write the field, so the "
		                 "level-2 rows are missing")

	def test_hr_user_cannot_aim_the_field_by_a_save_or_set_value(self):
		from frappe.client import set_value

		row = self._aimed_row("S590 Aim By Save")
		frappe.set_user(self.hr)
		doc = frappe.get_doc(DOCTYPE, row.name)
		doc.user = self.victim
		doc.save()
		frappe.db.commit()
		self.assertFalse(frappe.db.get_value(DOCTYPE, row.name, "user"),
		                 "a direct save aimed `user` at another account")
		try:
			set_value(DOCTYPE, row.name, "user", self.victim)
		except Exception:
			pass
		frappe.db.commit()
		self.assertFalse(frappe.db.get_value(DOCTYPE, row.name, "user"),
		                 "frappe.client.set_value aimed `user` at another account")

	def test_cancel_leaves_an_account_that_is_not_a_joiners_untouched(self):
		"""The guard on its own: the row is aimed by a database write, which no
		permission level stops, and the invite is then cancelled. The oracle is the
		victim account, not the mechanism: enabled, every role, the password and the
		sessions are all as they were, and the cancel itself still went through."""
		row = self._aimed_row("S590 Attacker Target")
		before = self._victim_state()
		self.assertEqual(before["enabled"], 1)
		self.assertIn("System Manager", before["roles"],
		              "the victim has no System Manager role, so nothing here is proven")
		from frappe.utils.password import update_password
		update_password(self.victim, "Vq7!kd29#Zr-590")
		password_before = frappe.db.sql(
			"select count(*) from `__Auth` where doctype='User' and name=%s",
			self.victim)[0][0]
		self.assertEqual(password_before, 1, "the victim has no password, so nothing is proven")
		frappe.db.set_value(DOCTYPE, row.name, "user", self.victim)
		frappe.db.commit()

		frappe.set_user(self.hr)
		with mock.patch("frappe.sessions.clear_sessions") as cleared:
			joiner_invite.cancel_invite(submission=row.name, reason="By HR")

		self.assertEqual(self._victim_state(), before,
		                 "the account named on the invite was changed")
		self.assertFalse(cleared.called, "the victim's sessions were cleared")
		self.assertEqual(frappe.db.sql(
			"select count(*) from `__Auth` where doctype='User' and name=%s",
			self.victim)[0][0], password_before, "the victim's password was destroyed")
		self.assertEqual(frappe.db.get_value(DOCTYPE, row.name, "status"), "Cancelled",
		                 "a bad account must not stop the invite being cancelled")

	def test_cancel_still_cancels_and_closes_a_real_joiners_sign_in(self):
		"""The regression guard: neither fix may stop the job it protects."""
		frappe.set_user(self.hr)
		row = fx.a_row(full_name="S590 Real Joiner", login_id="+91 98100 59002")
		joiner_invite.make_sign_in(submission=fixtures_189.ready(row.name))
		account = frappe.db.get_value(DOCTYPE, row.name, "user")
		self.assertTrue(account)
		joiner_invite.cancel_invite(submission=row.name, reason="By HR")
		self.assertEqual(frappe.db.get_value(DOCTYPE, row.name, "status"), "Cancelled")
		self.assertEqual(frappe.db.get_value("User", account, "enabled"), 0)
		self.assertFalse(frappe.db.exists(
			"Has Role", {"parent": account, "parenttype": "User"}))
