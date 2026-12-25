"""Slice 197 speed fix (08-speed-fix-strategy.md): A = a status-only Employee save no longer re-syncs every
Loan Approver; B = the whole-site cache clear is queued last, so a mid-save commit cannot fire it.

Group B tests COMMIT (Frappe's own session delete commits, which is the thing under test), so they delete what
they made in `addCleanup`. Everything is made up."""

from unittest import mock

import frappe
from frappe.utils import today
from erpnext.setup.doctype.employee.employee import Employee

from alvoraa_portal import absent_without_leave as aw
from alvoraa_portal import advance_access as aa
from alvoraa_portal.overrides import employee as ov
from alvoraa_portal.tests.fixtures_197 import Base197


def whole_site(spy):
	return [c for c in spy.call_args_list if not c.args and not c.kwargs]


class SyncOnlyWhatChanged197(Base197):
	"""A. Approver rows are by company, any status, so a status-only change touches only the person's own login."""

	def setUp(self):
		super().setUp()
		if not frappe.db.exists("Role", aa.LOAN_APPROVER):
			frappe.get_doc({"doctype": "Role", "role_name": aa.LOAN_APPROVER}).insert(ignore_permissions=True)
		self.appr_user = self.kit.user("appr", ("Employee", aa.LOAN_APPROVER))
		self.appr = self.kit.employee("Appr", user=self.appr_user)
		self.other = self.kit.employee("Plain", user=self.kit.user("plain"))
		aa.sync_approver(self.appr_user)

	def rows(self, user=None):
		return {(r.name, r.for_value) for r in frappe.get_all(
			"User Permission", filters={"user": user or self.appr_user, "allow": "Employee", aa.SYNC: 1},
			fields=["name", "for_value"], limit_page_length=0)}

	def leave(self, name):
		doc = frappe.get_doc("Employee", name)
		doc.status, doc.relieving_date = "Left", today()
		doc.save(ignore_permissions=True)

	def watch(self):
		return mock.patch.object(aa, "sync_approver", wraps=aa.sync_approver)

	def test_a_non_approver_going_left_leaves_the_approver_rows_alone(self):
		before = self.rows()
		self.assertIn(self.other, {v for _, v in before}, "control: the approver holds a row for this person")
		with self.watch() as spy:
			self.leave(self.other)
		asked = {c.args[0] for c in spy.call_args_list}
		self.assertNotIn(self.appr_user, asked, "the approver was re-synced for a person who is not one")
		self.assertEqual(self.rows(), before, "the approver's rows moved")

	def test_an_approver_going_left_loses_their_rows(self):
		self.assertTrue(self.rows(), "control")
		self.leave(self.appr)
		self.assertEqual(self.rows(), set())

	def test_a_new_employee_gives_the_approver_a_row(self):
		new = self.kit.employee("Fresh")
		self.assertIn(new, {v for _, v in self.rows()})

	def test_a_company_change_resyncs_every_approver(self):
		second_user = self.kit.user("appr2", ("Employee", aa.LOAN_APPROVER))
		self.kit.employee("Appr2", user=second_user)
		aa.sync_approver(second_user)
		target = self.second_company()
		self.assertIn(self.other, {v for _, v in self.rows()}, "control")
		with self.watch() as spy:
			doc = frappe.get_doc("Employee", self.other)
			doc.company = target
			doc.save(ignore_permissions=True)
		asked = {c.args[0] for c in spy.call_args_list}
		self.assertTrue({self.appr_user, second_user} <= asked, "both approvers must be re-synced")
		self.assertNotIn(self.other, {v for _, v in self.rows()}, "the mover left this approver's company")


class WhenTheCacheClearFires197(Base197):
	"""B. A real Sessions row, so Frappe's own sign-out commits in the middle of the save."""

	def setUp(self):
		super().setUp()
		self.was_on = frappe.db.get_value("Company", self.kit.company, aw.SWITCH)
		self.addCleanup(self.clean)
		setattr(frappe.local, ov.QUEUED, None)
		self.addCleanup(setattr, frappe.local, ov.QUEUED, None)
		self.p = self.listed("Zed")
		self.login = frappe.db.get_value("Employee", self.p, "user_id")
		frappe.db.sql("insert into tabSessions (user, sid, sessiondata, lastupdate, status) "
		              "values (%s, %s, '{}', now(6), 'Active')", (self.login, "s197" + self.kit.tag))
		frappe.db.commit()
		# In-process there is no web login manager, so Frappe would skip the sign-out. This stands in for it with
		# the same call the real one makes (frappe.sessions.clear_sessions -> delete_session, which commits).
		from frappe.sessions import clear_sessions
		frappe.local.login_manager = mock.Mock(logout=lambda user=None: clear_sessions(user=user, force=True))
		self.addCleanup(lambda: setattr(frappe.local, "login_manager", None))
		doc = frappe.get_doc("Employee", self.p)    # warm the doc before spying
		doc.status, doc.relieving_date = "Left", today()
		self.doc = doc

	def clean(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		emps = frappe.get_all("Employee", filters={"first_name": ["like", self.kit.tag + "%"]}, pluck="name")
		users = frappe.get_all("User", filters={"email": ["like", self.kit.tag.lower() + ".%.a194@example.com"]}, pluck="name")
		for dt, f in (("Attendance", "employee"), ("Holiday List Assignment", "assigned_to")):
			frappe.db.delete(dt, {f: ["in", emps or [""]]})
		frappe.db.delete("Comment", {"reference_doctype": "Employee", "reference_name": ["in", emps or [""]]})
		frappe.db.delete("Version", {"ref_doctype": "Employee", "docname": ["in", emps or [""]]})
		frappe.db.delete("Employee", {"name": ["in", emps or [""]]})
		for dt, f in (("User Permission", "user"), ("Has Role", "parent"), ("Sessions", "user"),
		              ("Notification Log", "for_user"), ("ToDo", "allocated_to")):
			frappe.db.delete(dt, {f: ["in", users or [""]]})
		frappe.db.delete("__Auth", {"doctype": "User", "name": ["in", users or [""]]})
		frappe.db.delete("User", {"name": ["in", users or [""]]})
		frappe.db.delete("Holiday List", {"holiday_list_name": ["like", "A194 %s %%" % self.kit.tag]})
		frappe.db.set_value("Company", self.kit.company, aw.SWITCH, self.was_on or 0)
		frappe.db.commit()
		frappe.clear_document_cache("Company", self.kit.company)

	def sessions(self):
		return frappe.db.sql("select count(*) from tabSessions where user=%s", self.login)[0][0]

	def test_the_sign_out_commit_does_not_fire_the_forget_and_the_real_commit_does(self):
		# ALV-782: the whole-site clear is gone; the after-commit step is now `_forget_portal_pages`.
		with mock.patch.object(ov, "_forget_portal_pages", wraps=ov._forget_portal_pages) as spy, \
		     mock.patch.object(frappe, "clear_cache") as whole:
			self.doc.save(ignore_permissions=True)
			self.assertEqual(self.sessions(), 0, "control: Frappe signed the person out (its commit happened mid-save)")
			self.assertEqual(spy.call_count, 0, "a mid-save commit fired the forget")
			frappe.db.commit()
			self.assertEqual(spy.call_count, 1, "the forget did not run once after the commit")
			self.assertEqual(whole_site(whole), [], "an Employee save cleared the whole site again")

	def test_the_clear_is_still_queued_when_a_later_step_fails(self):
		with mock.patch.object(Employee, "reset_employee_emails_cache", side_effect=RuntimeError("boom")), \
		     mock.patch.object(ov, "_forget_portal_pages", wraps=ov._forget_portal_pages) as spy:
			with self.assertRaises(RuntimeError):
				self.doc.save(ignore_permissions=True)
			self.assertTrue(getattr(frappe.local, ov.QUEUED), "the failed save left nothing queued")
			frappe.db.commit()
			self.assertEqual(spy.call_count, 1)

	def test_a_live_session_press_costs_about_what_the_same_press_without_a_session_costs(self):
		"""No clock: statements. Both people have a login; only one is signed in. Before the fix the sign-out's
		commit emptied the cache and the rest of the save rebuilt it (about 3x the statements)."""
		def leaver(first):
			doc = frappe.get_doc("Employee", self.listed(first))     # has a login, no session row
			doc.status, doc.relieving_date = "Left", today()
			return doc

		warm, quiet = leaver("Wim"), leaver("Yan")
		self.count_statements(warm)       # warms what a save needs; its queued clear is thrown away below
		self.settle()
		quiet_n = self.count_statements(quiet)
		self.settle()
		live = self.count_statements(self.doc)
		quiet = quiet_n
		print("\n  statements: live-session save %d, same save with no session %d" % (live, quiet))
		self.assertLess(live, quiet * BOUND, "signing a person out made the save rebuild the cache")

	def settle(self):
		"""Drop the clear a measured save queued, so the next measured save starts with a warm cache."""
		frappe.db.after_commit.reset()
		ov._drop_the_list()

	def count_statements(self, doc):
		real, n = frappe.db.sql, [0]

		def counted(*a, **k):
			n[0] += 1
			return real(*a, **k)

		frappe.db.sql = counted
		try:
			doc.save(ignore_permissions=True)
		finally:
			frappe.db.sql = real
		return n[0]


BOUND = 1.4   # measured 1.11 with the fix on a Mac; without it about 3x. Statements, so no clock.
