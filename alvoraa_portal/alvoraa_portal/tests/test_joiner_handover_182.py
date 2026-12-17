"""Slice 182 (ALV-711): a joiner becomes an employee and keeps one login.

This file grows with the slice. It starts with the guard, because the guard is
the most serious part: **without it our own nightly job and HR's Purge button
permanently delete a promoted employee's login.**
"""

from unittest import mock

import frappe

from alvoraa_portal import joiner_housekeeping as hk
from alvoraa_portal import joiner_invite
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import (
	erase,
)
from alvoraa_portal.tests import fixtures_078 as fx
from alvoraa_portal.tests.fixtures_045 import Wave4Base, own_user

DOCTYPE = "Alvoraa Joiner Submission"


class _Base(Wave4Base):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.p = fx.people()
		cls.hr = cls.p["hr_wide_user"]
		joiner_invite.make_role()
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self._rows = []
		self._accounts = []
		self._linked = []

	def tearDown(self):
		frappe.set_user("Administrator")
		for employee in self._linked:
			frappe.db.set_value("Employee", employee, "user_id", None,
			                    update_modified=False)
		for name in self._rows:
			if frappe.db.exists(DOCTYPE, name):
				frappe.delete_doc(DOCTYPE, name, force=True, ignore_permissions=True,
				                  delete_permanently=True)
		for user in self._accounts:
			if frappe.db.exists("User", user):
				frappe.delete_doc("User", user, force=True, ignore_permissions=True,
				                  delete_permanently=True)
		frappe.db.commit()
		super().tearDown()

	def _a_joiner_account(self, local):
		"""A Website User holding the joiner role, the shape `make_sign_in` makes."""
		user = own_user(local, ())
		doc = frappe.get_doc("User", user)
		doc.user_type = "Website User"
		doc.append("roles", {"role": joiner_invite.JOINER_ROLE})
		doc.flags[joiner_invite.INVITE_FLAG] = True
		doc.save(ignore_permissions=True)
		self._accounts.append(user)
		return user

	def _a_hired_row(self, account, linked_employee=None):
		"""A row already in "Made an employee" with no files, which is the shape the
		nightly pass erases. Built with SQL-level writes so the controller does not
		close the account on the way in."""
		row = frappe.get_doc({"doctype": DOCTYPE, "status": "Submitted",
		                      "invited_by": self.hr, "full_name": "S182 Person"}
		                     ).insert(ignore_permissions=True)
		self._rows.append(row.name)
		frappe.db.set_value(DOCTYPE, row.name, {
			"status": "Made an employee", "user": account,
			"employee": self.p["other_branch"],
		}, update_modified=False)
		if linked_employee:
			frappe.db.set_value("Employee", linked_employee, "user_id", account,
			                    update_modified=False)
			self._linked.append(linked_employee)
		frappe.db.commit()
		return row.name

	def _state(self, account):
		return {
			"exists": frappe.db.exists("User", account),
			"enabled": frappe.db.get_value("User", account, "enabled"),
			"first_name": frappe.db.get_value("User", account, "first_name"),
			"roles": sorted(frappe.get_all("Has Role", {"parent": account,
			                                            "parenttype": "User"}, pluck="role")),
		}


class TestTheGuard182(_Base):
	"""US-12. An account that is an Employee's login is never deleted or stripped."""

	def test_the_nightly_pass_keeps_a_promoted_login(self):
		account = self._a_joiner_account("s182night")
		name = self._a_hired_row(account, linked_employee=self.p["other_branch"])
		before = self._state(account)
		hk._erase_the_redundant_copies()
		self.assertTrue(frappe.db.get_value(DOCTYPE, name, "erased_on"),
		                "the row itself should still be erased")
		self.assertEqual(self._state(account), before)
		# Decision 3: the erased shell KEEPS its link to the account.
		self.assertEqual(frappe.db.get_value(DOCTYPE, name, "user"), account)

	def test_hr_purge_keeps_a_promoted_login(self):
		account = self._a_joiner_account("s182purge")
		name = self._a_hired_row(account, linked_employee=self.p["other_branch"])
		before = self._state(account)
		frappe.set_user(self.hr)
		joiner_invite.purge_submission(submission=name)
		frappe.set_user("Administrator")
		self.assertEqual(self._state(account), before)
		self.assertEqual(frappe.db.get_value(DOCTYPE, name, "user"), account)

	def test_the_90_day_backstop_keeps_a_promoted_login(self):
		"""The backstop takes a row in any state, which is why the guard lives in
		`erase` and not at each caller."""
		account = self._a_joiner_account("s182back")
		name = self._a_hired_row(account, linked_employee=self.p["other_branch"])
		before = self._state(account)
		self.assertTrue(erase(name, why="backstop"))
		self.assertEqual(self._state(account), before)

	def test_a_failed_delete_does_not_strip_a_promoted_login(self):
		"""The fallback path used to rename the person "Erased", disable the
		account and delete every role. A promoted login must not get there."""
		account = self._a_joiner_account("s182fall")
		name = self._a_hired_row(account, linked_employee=self.p["other_branch"])
		before = self._state(account)
		with mock.patch("frappe.delete_doc", side_effect=RuntimeError("forced")):
			erase(name, why="forced failure")
		self.assertEqual(self._state(account), before)
		self.assertNotEqual(before["first_name"], "Erased")

	def test_an_old_closed_hired_account_is_still_deleted(self):
		"""Pins AC-80 and the reason for the guard's shape. An account nobody
		uses as an Employee's login goes, exactly as before this slice."""
		account = self._a_joiner_account("s182old")
		name = self._a_hired_row(account)  # no Employee link
		erase(name, why="old shape")
		self.assertFalse(frappe.db.exists("User", account))
		self.assertFalse(frappe.db.get_value(DOCTYPE, name, "user"))

	def test_if_the_lookup_fails_the_account_is_not_deleted(self):
		"""DevOps: the guard's lookup sits OUTSIDE the `except`, so an error stops
		this row instead of being read as 'not an employee login'."""
		account = self._a_joiner_account("s182look")
		name = self._a_hired_row(account, linked_employee=self.p["other_branch"])
		real = frappe.db.exists

		def broken(doctype, *a, **k):
			if doctype == "Employee":
				raise RuntimeError("forced lookup failure")
			return real(doctype, *a, **k)

		with mock.patch.object(frappe.db, "exists", side_effect=broken):
			with self.assertRaises(RuntimeError):
				erase(name, why="lookup fails")
		self.assertTrue(frappe.db.exists("User", account))
		self.assertEqual(frappe.db.get_value("User", account, "enabled"), 1)
