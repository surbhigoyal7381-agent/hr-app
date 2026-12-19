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
from alvoraa_portal.tests.fixtures_045 import Wave4Base, own_company, own_user

DOCTYPE = "Alvoraa Joiner Submission"


class _Base(Wave4Base):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.p = fx.people()
		cls.hr = cls.p["hr_wide_user"]
		joiner_invite.make_role()
		cls.staff_user = own_user("s182staff", ("Employee",))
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
			# An Employee must never be left pointing at an account we delete.
			frappe.db.sql("update tabEmployee set user_id = null where user_id = %s", user)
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
		                      "invited_by": self.hr, "full_name": "S182 Person",
		                      "company": own_company()}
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


# ── the promotion ───────────────────────────────────────────────────────────

import json
import re
from types import SimpleNamespace

from frappe.utils import add_to_date, cint, now

from alvoraa_portal import auth, joiner_login, joiner_to_employee as j2e
from alvoraa_portal.tests.test_joiner_to_employee_082 import SENT

LOG = "Alvoraa Photo Access Log"


def _the_password_in(message):
	"""The line after the Password label. Hindi / English heading, then the value."""
	lines = message.split("\n")
	return lines[lines.index("पासवर्ड / Password") + 1]


def _the_username_in(message):
	lines = message.split("\n")
	return lines[lines.index("यूज़रनेम / Username") + 1]


class _Promote(_Base):
	def setUp(self):
		super().setUp()
		from alvoraa_portal.tests import fixtures_079 as fx079
		fx079.switch_the_form_on()
		self.addCleanup(fx079.switch_the_form_off)
		self._switch_was = frappe.db.get_single_value("System Settings", "allow_login_using_user_name")
		self._switch(1)
		self.employee = fx.employee_without_a_login()
		frappe.db.set_value("Employee", self.employee, {"user_id": None, "status": "Active"},
		                    update_modified=False)
		self.account = self._a_joiner_account("s182join")
		self.name = self._a_submitted_row(self.account)
		self._linked.append(self.employee)

	def tearDown(self):
		frappe.set_user("Administrator")
		self._switch(self._switch_was or 0)
		frappe.db.delete("User Permission", {"allow": "Employee", "for_value": self.employee})
		super().tearDown()

	def _spy_on_the_password(self):
		"""Keep every password made, in a variable whose NAME Frappe's snapshot hides,
		so the test's own frame cannot leak what it is looking for."""
		real = joiner_login._a_password
		made_password = []

		def spy(first_name):
			got = real(first_name)
			made_password.append(got)
			return got

		patcher = mock.patch.object(joiner_login, "_a_password", side_effect=spy)
		patcher.start()
		self.addCleanup(patcher.stop)
		return made_password

	def _switch(self, on):
		frappe.db.set_single_value("System Settings", "allow_login_using_user_name", on)
		frappe.clear_cache(doctype="System Settings")
		frappe.db.commit()

	def _a_submitted_row(self, account):
		row = frappe.get_doc({"doctype": DOCTYPE, "status": "Submitted", "invited_by": self.hr,
		                      # Slice 189 (Q7): HR opens only their company's rows.
		                      "company": own_company(), **SENT}).insert(ignore_permissions=True)
		self._rows.append(row.name)
		frappe.db.set_value(DOCTYPE, row.name, {
			"user": account, "expires_on": add_to_date(now(), days=1)}, update_modified=False)
		frappe.db.commit()
		return row.name

	def _link(self):
		frappe.set_user(self.hr)
		try:
			return j2e.link_the_employee(submission=self.name, employee=self.employee)
		finally:
			frappe.set_user("Administrator")

	def _roles(self, account):
		return set(frappe.get_all("Has Role", {"parent": account, "parenttype": "User"},
		                          pluck="role"))

	def _a_session(self, account):
		frappe.db.sql("""insert into tabSessions (sid, user, lastupdate, sessiondata, ipaddress)
			values (%s, %s, now(), '{}', '127.0.0.1')""", ("s182" + frappe.generate_hash(length=10), account))
		frappe.db.commit()


class TestThePromotion182(_Promote):
	def test_the_account_becomes_an_employee_login(self):
		out = self._link()
		login = out["login"]
		self.assertEqual(login["outcome"], "made")
		self.assertEqual(frappe.db.get_value("Employee", self.employee, "user_id"), self.account)
		user = frappe.db.get_value("User", self.account, ["user_type", "enabled", "username"],
		                           as_dict=True)
		self.assertEqual(user.user_type, "System User")
		self.assertEqual(user.enabled, 1)
		# The roles are not empty, and the joiner role has gone.
		self.assertEqual(self._roles(self.account), {"Employee"})
		self.assertTrue(re.fullmatch(r"[a-z.]+[2-9]{6}", user.username), user.username)
		row = frappe.db.get_value(DOCTYPE, self.name, ["status", "employee"], as_dict=True)
		self.assertEqual((row.status, row.employee), ("Made an employee", self.employee))
		# The username in the message is the one in the database (SEC-4).
		self.assertEqual(_the_username_in(login["message"]), user.username)

	def test_the_starting_password_works_once_and_is_unique(self):
		from frappe.utils.password import check_password

		login = self._link()["login"]
		pwd = _the_password_in(login["message"])
		self.assertEqual(check_password(self.account, pwd), self.account)
		self.assertIsNone(frappe.db.get_value("User", self.account, "last_password_reset_date"))
		# A second one is a different password and the first stops working.
		frappe.set_user(self.hr)
		again = joiner_login.issue_a_new_password(submission=self.name)
		frappe.set_user("Administrator")
		pwd2 = _the_password_in(again["message"])
		self.assertNotEqual(pwd, pwd2)
		self.assertEqual(check_password(self.account, pwd2), self.account)
		with self.assertRaises(frappe.AuthenticationError):
			check_password(self.account, pwd)

	def test_the_password_reaches_the_response_and_nothing_else(self):
		# Not "Comment": Frappe writes its own audit comments when an Employee and a
		# User are saved. What matters is that none of them holds the password,
		# which the substring search below checks.
		before = {t: frappe.db.count(t) for t in ("Error Log", "Email Queue", "Version")}
		frappe.clear_messages()
		login = self._link()["login"]
		pwd = _the_password_in(login["message"])
		self.assertEqual(json.dumps(login, ensure_ascii=False).count(pwd), 1)
		for t, n in before.items():
			self.assertEqual(frappe.db.count(t), n, t)
		for table, field in (("Version", "data"), ("Comment", "content"), ("Comment", "subject"),
		                     ("Alvoraa Photo Access Log", "reason")):
			self.assertFalse(frappe.db.sql(f"select 1 from `tab{table}` where `{field}` like %s",
			                               (f"%{pwd}%",)), table)
		self.assertFalse(frappe.local.message_log)

	def test_one_audit_row_and_it_says_what_the_account_was(self):
		self._link()
		rows = frappe.get_all(LOG, {"source": joiner_login.HANDED, "reference_name": self.name},
		                      ["reason", "viewed_by"])
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0].viewed_by, self.hr)
		self.assertEqual(rows[0].reason, "was Website User; roles: Alvoraa Joiner")

	def test_only_one_commit_in_the_whole_link(self):
		"""The rollback depends on there being no hidden commit before the sessions
		step. One live session means exactly one commit, inside `clear_sessions`."""
		self._a_session(self.account)
		real = frappe.db.commit
		calls = []
		with mock.patch.object(frappe.db, "commit", side_effect=lambda *a, **k: (calls.append(1), real(*a, **k))[1]):
			self._link()
		self.assertEqual(len(calls), 1)
		self.assertFalse(frappe.db.exists("Sessions", {"user": self.account}))

	def test_both_caches_are_cleared(self):
		cache = frappe.cache()
		cache.hset(auth._CHOSEN_CACHE, self.account, 1)
		cache.hset(auth._JOINER_CACHE, self.account, 1)
		self._link()
		self.assertFalse(cache.hget(auth._CHOSEN_CACHE, self.account))
		self.assertFalse(cache.hget(auth._JOINER_CACHE, self.account))

	def test_a_failure_part_way_rolls_everything_back(self):
		for broken in ("_set_the_password", "_write_the_username"):
			with self.subTest(broken):
				with mock.patch.object(joiner_login, broken, side_effect=RuntimeError("forced")):
					with self.assertRaises(frappe.ValidationError):
						self._link()
				frappe.db.rollback()
				self.assertFalse(frappe.db.get_value("Employee", self.employee, "user_id"))
				self.assertEqual(frappe.db.get_value("User", self.account, "user_type"), "Website User")
				self.assertEqual(self._roles(self.account), {joiner_invite.JOINER_ROLE})
				self.assertEqual(frappe.db.get_value(DOCTYPE, self.name, "status"), "Submitted")
				self.assertFalse(frappe.db.exists(LOG, {"reference_name": self.name}))

	def test_a_clashing_username_is_redrawn_and_read_back(self):
		taken = "clash.person234567"
		draws = iter(["234567", "234567", "345678"])
		own_user("s182clash", ())
		frappe.db.set_value("User", "s045.s182clash@example.com", "username", taken)
		self._accounts.append("s045.s182clash@example.com")
		with mock.patch.object(joiner_login, "_stem", return_value="clash.person"), \
		     mock.patch.object(joiner_login, "_six_digits", side_effect=lambda: next(draws)):
			login = self._link()["login"]
		stored = frappe.db.get_value("User", self.account, "username")
		self.assertEqual(stored, "clash.person345678")
		self.assertEqual(_the_username_in(login["message"]), stored)

	def test_five_clashes_make_no_login_and_roll_everything_back(self):
		own_user("s182clash2", ())
		frappe.db.set_value("User", "s045.s182clash2@example.com", "username", "clash.person234567")
		self._accounts.append("s045.s182clash2@example.com")
		before = frappe.db.get_value("User", self.account, "username")
		expires = frappe.db.get_value(DOCTYPE, self.name, "expires_on")
		raised = False
		with mock.patch.object(joiner_login, "_stem", return_value="clash.person"), \
		     mock.patch.object(joiner_login, "_six_digits", return_value="234567"):
			try:
				self._link()
			except frappe.ValidationError:
				raised = True
		# What the request would do next: roll back on an error, commit on a return.
		# A bare rollback here would hide a half-promoted account.
		frappe.db.rollback() if raised else frappe.db.commit()
		# Steps 2 and 3 had already run. A return would have left all of this changed.
		self.assertFalse(frappe.db.get_value("Employee", self.employee, "user_id"))
		self.assertEqual(frappe.db.get_value("User", self.account, "user_type"), "Website User")
		self.assertEqual(self._roles(self.account), {joiner_invite.JOINER_ROLE})
		self.assertEqual(frappe.db.get_value("User", self.account, "username"), before)
		self.assertEqual(frappe.db.get_value(DOCTYPE, self.name, "expires_on"), expires)
		self.assertEqual(frappe.db.get_value(DOCTYPE, self.name, "status"), "Submitted")
		self.assertTrue(raised, "the link must fail in words, not complete")

	def test_a_login_with_no_row_scope_is_refused_in_words(self):
		"""Security review F2. With no User Permission row, the Employee role would
		read every employee and every payslip. ERPNext writes the row only when
		Create User Permission is ticked, and our own hook writes it regardless; the
		promotion reads it back and refuses if neither did."""
		frappe.db.set_value("Employee", self.employee, "create_user_permission", 0,
		                    update_modified=False)
		self.addCleanup(frappe.db.set_value, "Employee", self.employee,
		                "create_user_permission", 1, update_modified=False)
		# Our own hook (own_record_permission) writes the same row whatever the box
		# says, so the test switches it off as well, to reach the refusal.
		with mock.patch("alvoraa_portal.own_record_permission.sync", return_value=None):
			out = self._link()["login"]
		self.assertEqual(out["outcome"], "not_made")
		self.assertEqual(out["reason"], "no_scope")
		self.assertIn("Create User Permission", out["words"])
		self.assertNotIn("message", out)
		# Still a joiner (Frappe's own save added the Employee role), so the press can
		# be tried again; and no password was made.
		self.assertIn(joiner_invite.JOINER_ROLE, self._roles(self.account))
		self.assertFalse(frappe.db.get_value("User", self.account, "last_login"))

	def test_the_default_gives_the_row_scope(self):
		self._link()
		self.assertTrue(frappe.db.exists("User Permission", {
			"allow": "Employee", "for_value": self.employee, "user": self.account}))

	def test_an_error_after_the_message_is_built_leaves_no_password_in_the_snapshot(self):
		"""Review R1 / F1. Frappe's error snapshot prints every frame's locals and
		hides them by NAME only. The locals that hold the whole message must have
		'password' in their names."""
		made_password = self._spy_on_the_password()
		snapshot = ""
		with mock.patch("alvoraa_portal.joiner_housekeeping._days",
		                side_effect=RuntimeError("forced")):
			try:
				self._link()
			except RuntimeError:
				snapshot = frappe.utils.get_traceback(with_context=True)
		self.assertTrue(made_password, "the test never saw a password being made")
		self.assertIn("forced", snapshot)
		self.assertNotIn(made_password[0], snapshot)

	def test_the_stems(self):
		self.assertEqual(joiner_login._stem("Hemant Kumar Bhandari"), "hemant.bhandari")
		self.assertEqual(joiner_login._stem("Hemant"), "hemant")
		self.assertEqual(joiner_login._stem("D'Souza Anne-Marie"), "dsouza.annemarie")
		self.assertEqual(joiner_login._stem("हेमंत भंडारी"), "user")

	def test_the_site_password_rule_is_called_directly(self):
		with mock.patch("frappe.core.doctype.user.user.test_password_strength",
		                return_value={"feedback": {"password_policy_validation_passed": False}}):
			out = self._link()
		self.assertEqual(out["login"]["reason"], "weak")
		self.assertEqual(self._roles(self.account), {joiner_invite.JOINER_ROLE})

	def test_username_switch_off_links_and_changes_no_login(self):
		self._switch(0)
		out = self._link()
		self.assertEqual(out["login"]["reason"], "switch_off")
		self.assertNotIn("message", out["login"])
		self.assertEqual(self._roles(self.account), {joiner_invite.JOINER_ROLE})
		self.assertEqual(frappe.db.get_value("User", self.account, "enabled"), 1)
		self.assertFalse(frappe.db.get_value("Employee", self.employee, "user_id"))
		self.assertFalse(frappe.db.exists(LOG, {"source": joiner_login.HANDED, "reference_name": self.name}))
		self.assertEqual(frappe.db.get_value(DOCTYPE, self.name, "status"), "Made an employee")
		# The switch itself is untouched.
		self.assertEqual(cint(frappe.db.get_single_value("System Settings", "allow_login_using_user_name")), 0)
		# And pressing Issue later, once a System Manager has switched it on, makes it.
		self._switch(1)
		frappe.set_user(self.hr)
		done = joiner_login.issue_a_new_password(submission=self.name)
		frappe.set_user("Administrator")
		self.assertEqual(done["outcome"], "made")
		self.assertEqual(frappe.db.get_value("Employee", self.employee, "user_id"), self.account)

	def test_another_login_on_the_employee_is_left_alone(self):
		other = own_user("s182other", ("Employee",))
		self._accounts.append(other)
		frappe.db.set_value("Employee", self.employee, "user_id", other, update_modified=False)
		out = self._link()
		self.assertEqual(out["login"]["reason"], "has_a_login")
		self.assertEqual(frappe.db.get_value("Employee", self.employee, "user_id"), other)
		self.assertEqual(self._roles(self.account), {joiner_invite.JOINER_ROLE})

	def test_an_employee_who_is_not_active_gets_no_login(self):
		frappe.db.set_value("Employee", self.employee, "status", "Inactive", update_modified=False)
		out = self._link()
		self.assertEqual(out["login"]["reason"], "not_active")
		self.assertEqual(self._roles(self.account), {joiner_invite.JOINER_ROLE})

	def test_a_row_with_no_account_still_links(self):
		frappe.db.set_value(DOCTYPE, self.name, "user", None, update_modified=False)
		out = self._link()
		self.assertEqual(out["login"]["reason"], "no_account")
		self.assertEqual(frappe.db.get_value(DOCTYPE, self.name, "status"), "Made an employee")

	def test_the_nightly_job_keeps_the_new_login(self):
		"""The end of the whole chain: promote, then run the job that used to delete it."""
		self._link()
		hk._erase_the_redundant_copies()
		self.assertTrue(frappe.db.exists("User", self.account))
		self.assertEqual(frappe.db.get_value("User", self.account, "enabled"), 1)
		self.assertEqual(self._roles(self.account), {"Employee"})
		self.assertEqual(frappe.db.get_value("Employee", self.employee, "user_id"), self.account)

	def test_hr_resaving_the_employee_does_no_harm(self):
		self._link()
		emp = frappe.get_doc("Employee", self.employee)
		emp.designation = emp.designation
		emp.save(ignore_permissions=True)
		self.assertEqual(self._roles(self.account), {"Employee"})
		self.assertEqual(frappe.db.get_value("User", self.account, "user_type"), "System User")

	def test_the_other_endings_still_close_the_account(self):
		doc = frappe.get_doc(DOCTYPE, self.name)
		doc.status = "Cancelled"
		doc.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value("User", self.account, "enabled"), 0)


class TestTheMessage182(_Promote):
	def test_the_order_and_the_contents(self):
		msg = self._link()["login"]["message"]
		order = ["Username", "Password", "/hrms-employee", "Type them exactly as shown above.",
		         "Old Password", "New Password", "Confirm New Password",
		         "After you have set your own password, please delete this message.",
		         "Keep Alvora on your phone", "Do this AFTER you have signed in",
		         "ANDROID", "iPHONE"]
		at = [msg.index(x) for x in order]
		self.assertEqual(at, sorted(at))
		# Nothing the joiner sent is in it.
		for value in SENT.values():
			if value != SENT["full_name"]:
				self.assertNotIn(value, msg)

	def test_the_install_steps_equal_the_checkin_page(self):
		import os
		page = open(os.path.join(os.path.dirname(joiner_login.__file__), "www", "field-checkin.html"),
		            encoding="utf-8").read()
		msg = joiner_login._the_message("X", "u", "p")
		for step in re.findall(r'"([^"]*(?:Chrome|Safari|Add)[^"]*)"', page.split("function renderA2HS")[1].split("$(\"a2hs-h\")")[0]):
			self.assertIn(step, msg)

	def test_the_update_password_labels_exist_in_frappe(self):
		import os
		path = os.path.join(os.path.dirname(frappe.__file__), "www", "update-password.html")
		text = open(path, encoding="utf-8").read()
		for label in ("Old Password", "New Password", "Confirm New Password"):
			self.assertIn(label, text)

	def test_it_tells_them_to_save_the_hr_number_before_deleting(self):
		"""17 Dec 2026. HR's number is in this very message, so deleting it would
		leave the worker with nobody to call. The line sits beside the delete line."""
		with mock.patch.object(joiner_login, "hr_contact", return_value={"phone": "+91 90000 00000"}):
			msg = joiner_login._the_message("X", "u", "p")
		self.assertIn("Before you delete it, save the HR number at the end of this message in your phone.", msg)
		self.assertIn("सेव कर लें", msg)
		self.assertLess(msg.index("please delete this message."), msg.index("Before you delete it, save"))
		self.assertLess(msg.index("Before you delete it, save"), msg.index("Keep Alvora on your phone"))

	def test_no_save_the_number_line_when_there_is_no_number(self):
		with mock.patch.object(joiner_login, "hr_contact", return_value={"email": "hr@example.com"}):
			msg = joiner_login._the_message("X", "u", "p")
		self.assertNotIn("save the HR number", msg)

	def test_the_help_line_is_the_wording_surbhi_gave(self):
		"""Surbhi, 17 Dec 2026. She replaced "कुछ अटके तो फ़ोन करें" because it reads
		too casual for a factory or a store floor. Do not drift it back."""
		with mock.patch.object(joiner_login, "hr_contact", return_value={"phone": "+91 90000 00000"}):
			msg = joiner_login._the_message("X", "u", "p")
		self.assertIn("किसी भी सहायता के लिए फ़ोन करें:", msg)
		self.assertIn("For any help, call:", msg)
		self.assertNotIn("अटके", msg)
		self.assertNotIn("get stuck", msg)

	def test_the_five_hindi_sentences_are_the_wording_surbhi_approved(self):
		"""Surbhi read all five Hindi sentences and approved them on 18 Dec 2026.
		Nothing in Hindi reaches a joiner until she has read it, so a reword needs
		her yes again. The "Old Password" and "New Password" words stay in English
		on purpose - that is literally what the screen says."""
		with mock.patch.object(joiner_login, "hr_contact", return_value={"phone": "+91 90000 00000"}):
			msg = joiner_login._the_message("X", "u", "p")
		for line in (
			"जैसा ऊपर लिखा है, ठीक वैसा ही लिखें।",
			"पहली बार एक पेज (अंग्रेज़ी में) खुलेगा।",
			"अपना पासवर्ड बनाने के बाद कृपया यह मैसेज डिलीट कर दें।",
			"डिलीट करने से पहले, इस मैसेज के आख़िर में लिखा HR का नंबर अपने फ़ोन में सेव कर लें।",
			"यह तभी करें जब आप साइन इन करके ऐप खोल चुके हों।",
		):
			self.assertIn(line, msg)

	def test_it_still_never_mentions_the_seven_days(self):
		"""Surbhi declined telling the worker about the clock. Do not add it."""
		msg = joiner_login._the_message("X", "u", "p")
		self.assertNotIn("7 days", msg)
		self.assertNotIn("seven days", msg.lower())

	def test_it_never_says_the_seven_days_is_a_lock(self):
		self.assertNotIn("always", joiner_login._the_message("X", "u", "p"))


class TestTheButtons182(_Promote):
	def setUp(self):
		super().setUp()
		self._link()

	def _as(self, user, fn, *a, **k):
		frappe.set_user(user)
		try:
			return fn(*a, **k)
		finally:
			frappe.set_user("Administrator")

	def test_a_stale_issue_is_refused_after_they_chose_a_password(self):
		frappe.db.set_value("User", self.account, "last_password_reset_date", frappe.utils.today())
		out = self._as(self.hr, joiner_login.issue_a_new_password, submission=self.name)
		self.assertEqual(out["outcome"], "stale")
		self.assertNotIn("message", out)

	def test_the_issue_reads_the_database_not_the_cache(self):
		frappe.cache().hset(auth._CHOSEN_CACHE, self.account, 1)
		out = self._as(self.hr, joiner_login.issue_a_new_password, submission=self.name)
		self.assertEqual(out["outcome"], "made")

	def test_the_breach_button_works_with_the_feature_off_but_issue_still_refuses(self):
		# Surbhi, 17 Dec: the duty to report a leak outlives the feature switch.
		from alvoraa_portal.tests import fixtures_079 as fx079
		fx079.switch_the_form_off()
		with self.assertRaisesRegex(frappe.ValidationError, "switched off"):
			self._as(self.hr, joiner_login.issue_a_new_password, submission=self.name)
		out = self._as(self.hr, joiner_login.sent_to_wrong_number, submission=self.name)
		self.assertTrue(out.get("message"))

	def test_who_may_press(self):
		for who in ("Guest", self.staff_user, self.account):
			with self.assertRaises(frappe.PermissionError):
				self._as(who, joiner_login.issue_a_new_password, submission=self.name)
		self.assertEqual(self._as(self.hr, joiner_login.issue_a_new_password,
		                          submission=self.name)["outcome"], "made")

	def test_missing_and_not_yours_get_the_same_sentence(self):
		said = set()
		for name in ("NOPE-0001",):
			try:
				self._as(self.hr, joiner_login.issue_a_new_password, submission=name)
			except frappe.PermissionError as e:
				said.add(str(e))
		self.assertEqual(said, {"You cannot open this login message."})

	def test_an_old_hired_row_is_refused(self):
		account = self._a_joiner_account("s182oldrow")
		old = self._a_hired_row(account)
		# What `end_the_sign_in` did to every account closed at hire before this slice.
		frappe.db.delete("Has Role", {"parent": account, "parenttype": "User"})
		out = self._as(self.hr, joiner_login.issue_a_new_password, submission=old)
		self.assertEqual(out["outcome"], "none")

	def test_an_erased_row_with_a_kept_login_still_works(self):
		"""Decision 3: the link survives the nightly clean-up, and the first name
		comes from the Employee, not from the erased row."""
		hk._erase_the_redundant_copies()
		self.assertTrue(frappe.db.get_value(DOCTYPE, self.name, "erased_on"))
		out = self._as(self.hr, joiner_login.issue_a_new_password, submission=self.name)
		self.assertEqual(out["outcome"], "made")
		self.assertTrue(out["first_name"])

	def test_each_press_writes_one_shown_row(self):
		for _i in range(2):
			self._as(self.hr, joiner_login.issue_a_new_password, submission=self.name)
		self.assertEqual(frappe.db.count(LOG, {"source": joiner_login.SHOWN,
		                                       "reference_name": self.name}), 2)

	def test_a_failed_audit_write_refuses_the_press(self):
		with mock.patch.object(joiner_login, "_write_joiner_row", side_effect=RuntimeError("x")):
			with self.assertRaises(frappe.ValidationError):
				self._as(self.hr, joiner_login.issue_a_new_password, submission=self.name)

	def _wrong(self):
		return self._as(self.hr, joiner_login.sent_to_wrong_number, submission=self.name)

	def test_wrong_number_with_no_sign_in(self):
		from frappe.utils.password import check_password
		out = self._wrong()
		self.assertEqual(out["finding"], "none")
		self.assertIn("We found no sign-in", out["detail"])
		rows = frappe.get_all(LOG, {"source": joiner_login.WRONG, "reference_name": self.name},
		                      ["reason"])
		self.assertEqual(len(rows), 1)
		self.assertNotIn(_the_password_in(out["message"]), rows[0].reason)
		self.assertEqual(check_password(self.account, _the_password_in(out["message"])), self.account)

	def test_wrong_number_cancels_the_old_password_and_arms_the_lock(self):
		from frappe.utils.password import check_password
		first = _the_password_in(self._as(self.hr, joiner_login.issue_a_new_password,
		                                  submission=self.name)["message"])
		frappe.db.set_value("User", self.account, "last_password_reset_date", frappe.utils.today())
		frappe.cache().hset(auth._CHOSEN_CACHE, self.account, 1)
		self._a_session(self.account)
		out = self._wrong()
		self.assertEqual(out["finding"], "chose")
		with self.assertRaises(frappe.AuthenticationError):
			check_password(self.account, first)
		self.assertFalse(frappe.db.get_value("User", self.account, "last_password_reset_date"))
		self.assertFalse(frappe.cache().hget(auth._CHOSEN_CACHE, self.account))
		self.assertFalse(frappe.db.exists("Sessions", {"user": self.account}))
		self.assertEqual(frappe.db.get_value("Employee", self.employee, "user_id"), self.account)

	def test_wrong_number_finds_a_sign_in_before_cancelling(self):
		frappe.db.set_value("User", self.account, "last_login", now(), update_modified=False)
		out = self._wrong()
		self.assertEqual(out["finding"], "signed")
		self.assertTrue(out["second_deadline"]["strong"])
		self.assertIn("six hours", out["second_deadline"]["detail"])

	def test_unreadable_evidence_never_says_nobody_signed_in(self):
		real = frappe.get_all

		def broken(doctype, *a, **k):
			if doctype == "Activity Log":
				raise RuntimeError("forced")
			return real(doctype, *a, **k)

		with mock.patch.object(frappe, "get_all", side_effect=broken):
			out = self._wrong()
		self.assertEqual(out["finding"], "unknown")
		for text in (out["detail"], out["lead"]):
			self.assertNotIn("no sign-in", text.lower())
			self.assertNotIn("nobody signed in", text.lower())

	def test_the_second_deadline_wording_is_the_approved_one(self):
		sd = self._wrong()["second_deadline"]
		text = sd["lead"] + " " + sd["detail"]
		self.assertIn("six hours", text)
		self.assertNotIn("72", text)
		for banned in ("CERT-In", "Data Fiduciary", "unauthorised access"):
			self.assertNotIn(banned, text)
		self.assertFalse(sd["strong"])

	def test_wrong_number_reads_the_evidence_before_cancelling(self):
		"""If it cancelled first, the cleared last_login would say nobody signed in."""
		frappe.db.set_value("User", self.account, "last_login", now(), update_modified=False)
		self.assertEqual(self._wrong()["finding"], "signed")

	def test_a_failed_wrong_number_changes_nothing_and_writes_no_row(self):
		from frappe.utils.password import check_password
		first = _the_password_in(self._as(self.hr, joiner_login.issue_a_new_password,
		                                  submission=self.name)["message"])
		frappe.db.commit()
		with mock.patch.object(joiner_login, "_end_the_sessions_last", side_effect=RuntimeError("x")):
			with self.assertRaises(frappe.ValidationError) as caught:
				self._wrong()
		frappe.db.rollback()
		self.assertIn("Do not wait for the button", str(caught.exception))
		self.assertEqual(check_password(self.account, first), self.account)
		self.assertFalse(frappe.db.exists(LOG, {"source": joiner_login.WRONG,
		                                        "reference_name": self.name}))

	def test_an_error_after_the_new_message_is_built_leaves_no_password_in_the_snapshot(self):
		made_password = self._spy_on_the_password()
		snapshot = ""
		with mock.patch.object(joiner_login, "_end_the_sessions_last",
		                       side_effect=frappe.ValidationError("forced")):
			try:
				self._wrong()
			except frappe.ValidationError:
				snapshot = frappe.utils.get_traceback(with_context=True)
		frappe.db.rollback()
		self.assertTrue(made_password)
		self.assertIn("forced", snapshot)
		self.assertNotIn(made_password[0], snapshot)

	def test_the_breach_is_recorded_and_the_old_password_dies_even_if_no_new_one_can_be_made(self):
		"""Security review F3. The report is owed from the moment of discovery, so
		neither the record nor the cancel may wait on a new password."""
		from frappe.utils.password import check_password
		first = _the_password_in(self._as(self.hr, joiner_login.issue_a_new_password,
		                                  submission=self.name)["message"])
		with mock.patch.object(joiner_login, "_a_password", return_value=None):
			out = self._wrong()
		self.assertEqual(out["outcome"], "cancelled")
		self.assertFalse(out["message"])
		self.assertIn("Issue a new password", out["words"])
		with self.assertRaises(frappe.AuthenticationError):
			check_password(self.account, first)
		self.assertEqual(frappe.db.count(LOG, {"source": joiner_login.WRONG,
		                                       "reference_name": self.name}), 1)
		# And HR can then make the new one.
		again = self._as(self.hr, joiner_login.issue_a_new_password, submission=self.name)
		self.assertEqual(again["outcome"], "made")

	def test_a_refused_wrong_number_press_is_logged_under_its_own_name(self):
		with mock.patch("hrms.alvoraa_hr_core.access.log_refusal") as logged:
			with self.assertRaises(frappe.PermissionError):
				self._as(self.staff_user, joiner_login.sent_to_wrong_number, submission=self.name)
		self.assertTrue(logged.called)
		self.assertTrue(logged.call_args[0][1].endswith(".sent_to_wrong_number"),
		                logged.call_args[0])

	def test_the_switch_off_words_warn_that_the_window_is_short(self):
		self.assertIn("tonight", joiner_login._words("switch_off", company="X"))



class TestTheExpiryAndTheLock182(_Promote):
	def setUp(self):
		super().setUp()
		self._link()

	def _login(self):
		auth.refuse_an_expired_starting_password(login_manager=SimpleNamespace(user=self.account))

	def _age(self, days):
		frappe.db.set_value(DOCTYPE, self.name, "expires_on", add_to_date(now(), days=days),
		                    update_modified=False)
		frappe.cache().hdel(auth._CHOSEN_CACHE, self.account)

	def test_an_expired_starting_password_is_refused_at_sign_in(self):
		self._age(-1)
		with self.assertRaises(frappe.AuthenticationError) as caught:
			self._login()
		self.assertIn(auth.EXPIRED_CODE, str(caught.exception))

	def test_a_live_one_and_a_chosen_one_pass(self):
		self._age(1)
		self._login()
		self._age(-1)
		frappe.db.set_value("User", self.account, "last_password_reset_date", frappe.utils.today())
		self._login()

	def test_ordinary_staff_with_no_row_pass(self):
		auth.refuse_an_expired_starting_password(login_manager=SimpleNamespace(user=self.staff_user))

	def test_the_look_up_fails_open(self):
		self._age(-1)
		with mock.patch.object(auth, "_has_chosen_own_password", side_effect=RuntimeError("x")):
			self._login()

	def test_it_is_the_first_on_login_hook(self):
		from alvoraa_portal import hooks
		self.assertEqual(hooks.on_login[0], "alvoraa_portal.auth.refuse_an_expired_starting_password")
		self.assertEqual(len(hooks.on_login), 3)

	def test_the_sign_in_page_knows_the_code(self):
		import os
		page = open(os.path.join(os.path.dirname(auth.__file__), "www", "alvoraa-login.html"),
		            encoding="utf-8").read()
		self.assertIn("PASS-EXPIRED", page)

	def test_the_lock_refuses_when_the_refusal_stage_breaks(self):
		self._age(1)
		frappe.set_user(self.account)
		with mock.patch.object(frappe.db, "get_value", wraps=frappe.db.get_value):
			request = SimpleNamespace(path="/api/method/frappe.ping")
			with mock.patch.object(frappe.local, "request", request, create=True), \
			     mock.patch.object(auth, "_", side_effect=RuntimeError("forced")):
				with self.assertRaises(frappe.PermissionError):
					auth.lock_until_password_chosen()
		frappe.set_user("Administrator")

	def test_the_lock_still_fails_open_before_it_knows_who_is_asking(self):
		frappe.set_user(self.account)
		request = SimpleNamespace(path="/hrms-employee")
		with mock.patch.object(frappe.local, "request", request, create=True), \
		     mock.patch.object(auth, "_has_chosen_own_password", side_effect=RuntimeError("x")):
			auth.lock_until_password_chosen()
		frappe.set_user("Administrator")

	def test_the_reset_setting_cannot_be_switched_on(self):
		# Start from "off" and always roll back: if the guard is ever broken this
		# save would otherwise stamp every user on the site.
		frappe.db.set_single_value("System Settings", "force_user_to_reset_password", 0)
		frappe.db.commit()
		self.addCleanup(lambda: (frappe.db.rollback(), frappe.db.set_single_value(
			"System Settings", "force_user_to_reset_password", 0), frappe.db.commit()))
		settings = frappe.get_doc("System Settings")
		was = settings.force_user_to_reset_password
		settings.force_user_to_reset_password = 5
		# This site has neither set, and Frappe would refuse the save for that
		# reason alone - which would pass this test for the wrong reason.
		settings.language = settings.language or "en"
		settings.time_zone = settings.time_zone or "Asia/Kolkata"
		with self.assertRaisesRegex(frappe.ValidationError, "cannot be switched on"):
			settings.save()
		frappe.db.rollback()
		self.assertEqual(cint(frappe.db.get_single_value("System Settings", "force_user_to_reset_password")),
		                 cint(was))


class TestTheCodeItself182(_Base):
	def _source(self):
		import inspect
		return inspect.getsource(joiner_login)

	def test_the_link_press_shows_a_loading_message_in_both_languages(self):
		"""Surbhi, 18 Dec 2026. The press takes 8-13 s on dev, and frappe.dom.freeze
		renders "msg || \'\'", so with no freeze_message HR stares at a blank grey
		screen and cannot tell it is working. A source check: this is Desk
		JavaScript with no DOM test."""
		import os

		import alvoraa_portal
		app = os.path.dirname(os.path.abspath(alvoraa_portal.__file__))
		path = os.path.join(app, "public", "js", "alvoraa_joiner_submission.js")
		with open(path, encoding="utf-8") as f:
			source = f.read()
		call = source[source.index("function linkItNow("):]
		call = call[:call.index("}).then(")]
		self.assertIn("freeze_message:", call)
		self.assertIn("\u091c\u094b\u0921\u093c\u093e \u091c\u093e \u0930\u0939\u093e \u0939\u0948\u0964", call)       # "Linking." in Hindi
		self.assertIn("Linking. This can take a few seconds.", call)

	def test_no_log_or_throw_takes_the_password(self):
		import ast
		tree = ast.parse(self._source())
		for node in ast.walk(tree):
			if isinstance(node, ast.Call):
				name = getattr(node.func, "attr", getattr(node.func, "id", ""))
				if name in ("info", "warning", "error", "log_error", "msgprint", "throw", "debug"):
					seen = {n.id for a in node.args for n in ast.walk(a) if isinstance(n, ast.Name)}
					self.assertFalse(seen & {"password", "pwd", "message", "made"},
					                 f"{name} at line {node.lineno}")

	def test_digits_come_from_secrets_and_the_switch_is_never_written(self):
		src = self._source()
		self.assertIn("secrets.randbelow", src)
		self.assertNotIn("import random", src)
		for write in ("set_single_value", "set_default"):
			self.assertNotIn(write, src)
		self.assertNotIn('"allow_login_using_user_name", 1', src)
		self.assertNotIn("ignore_password_policy", src)

	def test_the_no_sign_in_sentence_has_one_home(self):
		self.assertEqual(self._source().count("We found no sign-in"), 1)

	def test_no_new_bypass_in_auth(self):
		import inspect
		self.assertNotIn("ignore_permissions", inspect.getsource(auth).replace("ignore_permissions=True", "").split("def refuse_an_expired")[1].split("def on_login")[0])
