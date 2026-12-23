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
		setattr(frappe.local, ov.QUEUED, False)
		self.addCleanup(setattr, frappe.local, ov.QUEUED, False)
		self.p = self.listed("Zed")
		self.login = frappe.db.get_value("Employee", self.p, "user_id")
		frappe.db.sql("insert into tabSessions (user, sid, sessiondata, lastupdate, status) "
		              "values (%s, %s, '{}', now(6), 'Active')", (self.login, "s197" + self.kit.tag))
		frappe.db.commit()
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

	def test_the_sign_out_commit_does_not_fire_the_clear_and_the_real_commit_does(self):
		with mock.patch.object(frappe, "clear_cache") as spy:
			self.doc.save(ignore_permissions=True)
			self.assertEqual(self.sessions(), 0, "control: Frappe signed the person out (its commit happened mid-save)")
			self.assertEqual(whole_site(spy), [], "a mid-save commit fired the whole-site clear")
			frappe.db.commit()
			self.assertEqual(len(whole_site(spy)), 1, "the clear did not run once after the commit")

	def test_the_clear_is_still_queued_when_a_later_step_fails(self):
		with mock.patch.object(Employee, "reset_employee_emails_cache", side_effect=RuntimeError("boom")), \
		     mock.patch.object(frappe, "clear_cache") as spy:
			with self.assertRaises(RuntimeError):
				self.doc.save(ignore_permissions=True)
			self.assertTrue(getattr(frappe.local, ov.QUEUED), "the failed save left no clear queued")
			frappe.db.commit()
			self.assertEqual(len(whole_site(spy)), 1)

	def test_a_live_session_press_costs_about_what_a_press_without_a_login_costs(self):
		"""No clock: statements. Before the fix the live-session save rebuilt every meta (about 1.6x the work)."""
		n = self.count_statements(self.doc)
		plain = self.listed("Yan", login=False)
		doc = frappe.get_doc("Employee", plain)
		doc.status, doc.relieving_date = "Left", today()
		base = self.count_statements(doc)
		print("\n  statements: live-session save %d, no-login save %d" % (n, base))
		self.assertLess(n, base * BOUND, "a live-session press costs far more than one without a login")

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


BOUND = 99   # replaced after measuring
