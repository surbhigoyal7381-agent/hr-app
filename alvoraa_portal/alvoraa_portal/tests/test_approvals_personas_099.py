"""Slice 099 (test step): who sees what on the Approvals page, one login per persona.

The spec's section 3 matrix, run against the real endpoints with real logins and
no mocks (the engineer's HR-with-no-company test patches `permitted_companies`;
this one does not). Every call here is the whitelisted function itself, so it is
what a direct call bypassing the screen gets.

Personas: Employee, a manager with no review right, HR of one company, HR who
holds no company, CXO (System Manager). Negatives: peer, other company, the raiser.
Synthetic people only (S045 and S099, from the shared fixtures).
"""
import json
from unittest import mock

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import inbox_api
from alvoraa_portal.tests import fixtures_099 as fx
from alvoraa_portal.tests.fixtures_045 import own_employee, own_user, second_company
from alvoraa_portal.tests.leave_fixtures import assign_holiday_list
from alvoraa_portal.tests.test_decided_as_045 import _Corrections

APPROVAL_PARTS = ("leave_approvals", "expense_approvals", "goal_updates", "attendance_fixes", "shift_requests")


def part(box, key):
	return [p for p in box["parts"] if p["key"] == key][0]


class TestAttendanceQueueByPersona(_Corrections):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.cxo_user = own_user("p099cxo", ("Employee", "System Manager"))
		cls.far_company = second_company()
		cls.far = own_employee("S099Far", company=cls.far_company)
		assign_holiday_list(cls.far)
		cls.hr_none_user = own_user("p099hrnone", ("Employee", "HR Manager"))
		cls.hr_none = own_employee("S099HrNone", user=cls.hr_none_user)
		assign_holiday_list(cls.hr_none)
		frappe.db.commit()

	def names(self, user):
		self.as_user(user)
		return [r["name"] for r in ac.to_review(limit=500)]

	def test_an_employee_gets_nothing_and_the_endpoint_refuses_them(self):
		# AC-5, AC-55. Break-check: give the Employee role the submit right on Attendance Request.
		self._request(self.covered_only[0])
		self.as_user(self.rahul_user)
		with self.assertRaises(frappe.PermissionError):
			ac.to_review()
		box = inbox_api.get_inbox(rows_per_part=5)
		self.assertFalse(box["may_review"])
		self.assertEqual(box["approvals_total"], 0)
		for key in APPROVAL_PARTS:
			self.assertEqual((part(box, key)["count"], part(box, key)["rows"]), (0, []), key)
		self.assertEqual(part(inbox_api.get_nav_counts(), "attendance_fixes")["count"], 0)

	def test_a_manager_without_the_review_right_gets_no_attendance_queue(self):
		# AC-16, AC-55. Sandeep manages Rahul and holds only Employee.
		req = self._request(self.rahul)
		self.as_user(self.sandeep_user)
		with self.assertRaises(frappe.PermissionError):
			ac.to_review()
		box = inbox_api.get_inbox(rows_per_part=5)
		self.assertFalse(box["may_review"])
		self.assertEqual((part(box, "attendance_fixes")["count"], part(box, "attendance_fixes")["rows"]), (0, []))
		self.assertNotIn(req.name, str(box))

	def test_hr_of_one_company_sees_that_company_and_not_the_other(self):
		# SEC-6 / AC-53. Priya holds HR User in the company; `far` works in another one.
		mine = self._request(self.covered_only[0])
		theirs = self._request(self.far)
		seen = self.names(self.priya_user)
		self.assertIn(mine.name, seen)
		self.assertNotIn(theirs.name, seen)
		self.as_user(self.priya_user)
		with self.assertRaises(frappe.PermissionError):   # and the decide door agrees
			ac.decide(theirs.name, 0, "no")

	def test_a_missing_request_name_and_one_outside_the_scope_answer_alike(self):
		# Review round 1: the decide door must not show a stranger which request names exist.
		# Break-check: remove the DoesNotExist branch in attendance_correction.decide.
		theirs = self._request(self.far)
		said = []
		for name in (theirs.name, "ATT-REQ-NO-SUCH-099"):
			self.as_user(self.priya_user)
			frappe.local.message_log = []
			with self.assertRaises(frappe.PermissionError) as ctx:
				ac.decide(name, 0, "no")
			said.append((str(ctx.exception), [m.get("message") if isinstance(m, dict) else json.loads(m).get("message") for m in frappe.local.message_log]))
		self.assertEqual(said[0], said[1])

	def test_a_cxo_sees_every_company(self):
		mine = self._request(self.covered_only[1])
		theirs = self._request(self.far)
		seen = self.names(self.cxo_user)
		self.assertIn(mine.name, seen)
		self.assertIn(theirs.name, seen)

	def test_hr_with_no_company_gets_an_empty_list_not_an_error_AC52(self):
		# Real data, no mock. A HR Manager whose Employee record is Left and who holds
		# no Company permission. Control: the same login sees the request once the
		# Employee is Active again, so the empty list is not just missing data.
		# Break-check: delete the `HR Manager/HR User` branch in `review_queue_filters`.
		req = self._request(self.covered_only[2])
		frappe.db.set_value("Employee", self.hr_none, {"status": "Left", "relieving_date": nowdate()})
		frappe.db.delete("User Permission", {"user": self.hr_none_user})
		frappe.clear_cache(user=self.hr_none_user)
		frappe.db.commit()
		self.addCleanup(lambda: (frappe.db.set_value("Employee", self.hr_none,
		                {"status": "Active", "relieving_date": None}), frappe.db.commit()))
		self.as_user(self.hr_none_user)
		self.assertEqual(ac.to_review(limit=500), [])
		self.assertEqual(part(inbox_api.get_nav_counts(), "attendance_fixes")["count"], 0)
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.hr_none, {"status": "Active", "relieving_date": None})
		frappe.clear_cache(user=self.hr_none_user)
		self.assertIn(req.name, self.names(self.hr_none_user))

	def test_the_raiser_cannot_decide_their_own_request_and_does_not_see_it(self):
		# AC-12. Priya raises one for herself; she is HR, so the only guard is the own-decision rule.
		own = self._request(self.priya)
		self.assertNotIn(own.name, self.names(self.priya_user))
		self.as_user(self.priya_user)
		with self.assertRaises(frappe.PermissionError):
			ac.decide(own.name, 1)
		self.assertEqual(frappe.db.get_value(ac.REQUEST, own.name, "docstatus"), 0)

	def test_the_page_call_does_not_read_the_attendance_queue_but_the_bell_does_OPS34(self):
		# Replaces the engineer's `test_the_page_call_skips_the_attendance_read`, which patched a
		# name that does not exist and so could not fail (see 04-test-report.md, P2 test debt).
		# `_with_decide_flag` is imported inside the part, so the patch goes on its real home.
		# Break-check: change `n = 0 if page and p.key == "attendance_fixes" else p.count()`
		# in `inbox_api.get_inbox` to `n = p.count()`.
		self._request(self.covered_only[1])
		self.as_user(self.priya_user)
		real = ac._with_decide_flag
		with mock.patch.object(ac, "_with_decide_flag", side_effect=real) as flag:
			inbox_api.get_nav_counts()
			bell_reads = flag.call_count
			flag.reset_mock()
			box = inbox_api.get_inbox(rows_per_part=5)
			page_reads = flag.call_count
		self.assertGreaterEqual(bell_reads, 1, "control: the bell does read the queue")
		self.assertEqual(page_reads, 0)
		self.assertEqual(part(box, "attendance_fixes")["count"], 0)   # the page reads to_review instead


class TestLeaveRowsByPersona(FrappeTestCase):
	"""A manager sees the rows that name them, and only those (AC-19, AC-55, AC-60)."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.w = fx.people()

	def setUp(self):
		super().setUp()
		fx.clear(self.w)

	def tearDown(self):
		frappe.set_user("Administrator")
		fx.clear(self.w)
		super().tearDown()

	def rows(self, login):
		frappe.set_user(login)
		frappe.clear_cache(user=login)
		return [r["name"] for r in part(inbox_api.get_inbox(rows_per_part=5), "leave_approvals")["rows"]]

	def test_only_the_named_approver_sees_the_leave_a_peer_and_hr_see_nothing(self):
		# AC-19, AC-55, AC-60. The leave names the boss. Everyone else holds a real login and a real
		# Employee record, and still gets no row. (A second approver is not set up: changing
		# `leave_approver` after the insert skips the share Frappe HR makes, so a peer named that
		# way sees nothing for the wrong reason.)
		# Break-check: drop the `leave_approver` filter in `_part_leave_approvals`.
		mine = fx.open_leave(self.w, days=1)
		self.assertEqual(self.rows(self.w.boss), [mine])
		for login in (self.w.stranger, self.w.hr):
			self.assertEqual(self.rows(login), [], login)
		frappe.set_user("Administrator")
		emp_user = frappe.db.get_value("Employee", self.w.emp, "user_id")
		if emp_user:
			self.assertEqual(self.rows(emp_user), [])

	def test_the_leave_reason_is_never_in_a_row_or_a_count_call(self):
		# PRIV-1. A reason the approver must not read on this page.
		leave = fx.open_leave(self.w, days=1)
		secret = "S099 secret medical reason"
		frappe.db.set_value("Leave Application", leave, "description", secret)
		frappe.db.commit()
		frappe.set_user(self.w.boss)
		self.assertNotIn(secret, str(inbox_api.get_inbox(rows_per_part=5)))
		self.assertNotIn(secret, str(inbox_api.get_inbox()))
		self.assertNotIn(secret, str(inbox_api.get_nav_counts()))
