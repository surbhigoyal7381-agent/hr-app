"""Slice 099, the Approvals page: what the server owes it.

Names the rules by their spec number so a bad merge that drops one fails by name.
Every test that guards a rule has been broken on purpose once (the note in
03-implementation-notes.md lists how). Synthetic people only (S099).

Covers: SEC-6 (HR with no company), the leave balance (AC-20 to AC-24, AC-99 to
AC-101), the shift part's count and sort (AC-84, AC-106, AC-107), the company of a
shift request (AC-90), `may_review` (SEC-1), and the "who decided it" sentences
for leave, expense and attendance (AC-93 to AC-95, AC-108 to AC-111, AC-115).
"""
from unittest import mock

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from alvoraa_portal import attendance_correction, hr_api, inbox_api
from alvoraa_portal.tests import fixtures_099 as fx
from alvoraa_portal.tests.test_inbox_parts_042 import _Recorder

BALANCE = "hrms.hr.doctype.leave_application.leave_application.get_leave_balance_on"


class _World(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.w = fx.people()

	def setUp(self):
		super().setUp()
		fx.clear(self.w)

	def tearDown(self):
		fx.clear(self.w)
		super().tearDown()

	def _as(self, login):
		frappe.set_user(login)
		frappe.clear_cache(user=login)

	def part(self, box, key):
		return [p for p in box["parts"] if p["key"] == key][0]


class TestNoCompanyHrReadsNobody(_World):
	"""SEC-6 / AC-52 to AC-54: an HR login with no company looks after nobody."""

	def test_hr_login_with_no_company_gets_an_empty_queue(self):
		# Break-check: delete the HR branch in `review_queue_filters` and this fails.
		frappe.db.delete("User Permission", {"user": self.w.hr, "allow": "Company"})
		frappe.clear_cache(user=self.w.hr)
		frappe.set_user(self.w.hr)
		with mock.patch("hrms.alvoraa_hr_core.access.permitted_companies", return_value=[]):
			filters, is_hr = attendance_correction.review_queue_filters(self.w.hr)
		self.assertTrue(is_hr)
		self.assertEqual(filters["employee"], ["in", []])

	def test_a_reviewer_who_is_not_hr_keeps_the_old_scope(self):
		frappe.set_user("Administrator")
		with mock.patch("hrms.alvoraa_hr_core.access.permitted_companies", return_value=[]):
			filters, is_hr = attendance_correction.review_queue_filters(self.w.boss)
		self.assertFalse(is_hr)
		self.assertNotEqual(filters.get("employee"), ["in", []])


class TestLeaveBalanceOnlyForThePage(_World):
	def _leave_part(self, **kw):
		self._as(self.w.boss)
		return self.part(inbox_api.get_inbox(**kw), "leave_approvals")

	def test_the_balance_is_allocation_minus_this_leave(self):
		# AC-20: 8 allocated, none taken, a 2-day application -> 6.
		name = fx.open_leave(self.w, days=2)
		row = [r for r in self._leave_part(rows_per_part=5)["rows"] if r["name"] == name][0]
		self.assertEqual(row["balance_after"], 6)

	def test_a_half_day_leaves_a_half_day_figure(self):
		name = fx.open_leave(self.w, days=0.5)
		row = [r for r in self._leave_part(rows_per_part=5)["rows"] if r["name"] == name][0]
		self.assertEqual(row["balance_after"], 7.5)

	def test_a_balance_can_go_below_zero_and_says_so(self):
		name = fx.open_leave(self.w, days=9)
		row = [r for r in self._leave_part(rows_per_part=5)["rows"] if r["name"] == name][0]
		self.assertEqual(row["balance_after"], -1)

	def test_home_and_notifications_carry_no_balance_and_cost_nothing(self):
		# AC-101. Break-check: compute the balance whatever the argument is.
		fx.open_leave(self.w, days=2)
		with mock.patch(BALANCE) as spy:
			part = self._leave_part()
		self.assertEqual(spy.call_count, 0)
		self.assertTrue(part["rows"])
		for row in part["rows"]:
			self.assertNotIn("balance_after", row)

	def test_the_bell_never_looks_up_a_balance(self):
		# AC-23.
		fx.open_leave(self.w, days=2)
		self._as(self.w.boss)
		with mock.patch(BALANCE) as spy:
			inbox_api.get_nav_counts()
		self.assertEqual(spy.call_count, 0)

	def test_leave_without_pay_and_no_allocation_show_no_balance(self):
		# AC-21: nothing at all, not "0".
		lwp = fx.ensure_leave_type("S099 Unpaid", is_lwp=1)
		other = fx.ensure_leave_type("S099 Nothing Given")
		a = fx.open_leave(self.w, days=1, leave_type=lwp)
		b = fx.open_leave(self.w, from_date=add_days(nowdate(), 10), days=1, leave_type=other)
		rows = {r["name"]: r for r in self._leave_part(rows_per_part=5)["rows"]}
		self.assertIsNone(rows[a]["balance_after"])
		self.assertIsNone(rows[b]["balance_after"])

	def test_a_failed_lookup_fails_soft_and_logs_only_the_leave_id(self):
		# AC-22. Break-check: remove the try/except and the whole call raises.
		a = fx.open_leave(self.w, days=1)
		b = fx.open_leave(self.w, from_date=add_days(nowdate(), 8), days=1)
		self._as(self.w.boss)
		# Review round 1: Frappe's own "Not permitted" is an EXPECTED refusal. No figure, no
		# Error Log entry. Break-check: turn the PermissionError branch back into the catch-all.
		with mock.patch(BALANCE, side_effect=frappe.PermissionError("Not permitted")):
			box = inbox_api.get_inbox(rows_per_part=5)
		self.assertEqual(frappe.db.count("Error Log", {"method": "inbox: balance after failed"}), 0)
		for r in self.part(box, "leave_approvals")["rows"]:
			self.assertIsNone(r["balance_after"])
		# An UNEXPECTED error is still logged, with the leave id and nothing else.
		with mock.patch(BALANCE, side_effect=ValueError("boom")):
			box = inbox_api.get_inbox(rows_per_part=5)
		part = self.part(box, "leave_approvals")
		self.assertEqual(part["count"], 2)
		self.assertEqual({r["name"] for r in part["rows"]}, {a, b})
		for r in part["rows"]:
			self.assertIsNone(r["balance_after"])
		logged = frappe.get_all("Error Log", filters={"method": "inbox: balance after failed"},
		                        fields=["method", "error"])
		self.assertEqual(len(logged), 2)
		for entry in logged:
			self.assertIn(entry.error.strip(), (a, b))   # the leave id, nothing else

	def test_five_rows_at_most_and_one_lookup_per_employee_type_and_day(self):
		# AC-24.
		day = add_days(nowdate(), 5)
		for i in range(12):
			fx.open_leave(self.w, from_date=add_days(day, i * 3), days=1)
		fx.open_leave(self.w, from_date=day, days=1)   # same key as the first
		with mock.patch(BALANCE, return_value=8) as spy:
			part = self._leave_part(rows_per_part=5)
		self.assertEqual(len(part["rows"]), 5)
		self.assertEqual(part["count"], 13)
		self.assertTrue(part["capped"])
		self.assertLessEqual(spy.call_count, 5)
		# Two applications with the same employee, type and start share one call.
		with mock.patch(BALANCE, return_value=8) as spy2:
			self._leave_part(rows_per_part=50)
		self.assertEqual(spy2.call_count, 12)   # 13 rows, 12 distinct days

	def test_see_all_returns_every_row_with_a_balance(self):
		# AC-99 / AC-100 (small version: 6 rows, none missing the key).
		for i in range(6):
			fx.open_leave(self.w, from_date=add_days(nowdate(), 3 + i * 3), days=1)
		part = self._leave_part(rows_per_part=50)
		self.assertEqual(len(part["rows"]), 6)
		self.assertFalse(part["capped"])
		for r in part["rows"]:
			self.assertIn("balance_after", r)


class TestTheQueryCountOfTheApprovalsCalls(_World):
	"""OPS-30: the page's own call is measured and separate from BUDGET = 25.

	The number is written here on purpose. If it moves, this fails and somebody
	has to look at why.
	"""

	# 60 -> 61 in slice 176: the manager's check-ins-waiting count is one more statement on every Inbox read, the same
	# for 5 or 40 waiting. Measured: the count takes 10 ms on 400,000 check-ins.
	# 61 -> 62 in slice 177: the bell reads the caller's Employee row and then their direct reports, to count the
	# approval-level requests waiting for that manager. That is TWO statements on every Inbox read (measured 15 Dec
	# 2026: 60 before, 62 after, the same for 5 or 40 waiting), so the old budget of 61 had one spare and this one
	# has none. The budget is the measured number.
	# 62 -> 65 on 21 Dec 2026 (dev CI run 50701099037 caught 66 before the joiner part was made cheaper): slice 188's
	# waive-off part reads two more statements on every Inbox read (measured 64 with the joiner part switched off),
	# and slice 189's joiner part reads one: the reporting manager's joiner rows, by Employee id. The caller's own
	# Employee row is read only when that finds a joiner. The same for 5 or 40 waiting.
	PAGE_BUDGET = 65   # measured 57 on 6 Dec 2026: 5 balances, and also 57 with 40 waiting

	def _statements(self, n_leaves, rows_per_part):
		for i in range(n_leaves):
			fx.open_leave(self.w, from_date=add_days(nowdate(), 3 + i * 2), days=1)
		self._as(self.w.boss)
		inbox_api.get_inbox(rows_per_part=rows_per_part)   # warm
		with _Recorder() as rec:
			inbox_api.get_inbox(rows_per_part=rows_per_part)
		frappe.set_user("Administrator")
		return len(rec.statements)

	def test_five_balances_cost_the_same_with_more_waiting(self):
		five = self._statements(5, 5)
		fx.clear(self.w)
		forty = self._statements(40, 5)
		print("\n099 get_inbox(rows_per_part=5): %d statements with 5 waiting, %d with 40" % (five, forty))
		self.assertLessEqual(forty, five + 2, "the page's cost grew with the queue: an N+1")
		self.assertLessEqual(forty, self.PAGE_BUDGET)

	def test_see_all_and_the_counts_call_are_measured(self):
		# OPS-30c, OPS-31: "See all" (50 rows, a balance on each) is its own figure, and the
		# bell's get_nav_counts is not made dearer by this slice.
		import time
		for i in range(52):
			fx.open_leave(self.w, from_date=add_days(nowdate(), 3 + i * 2), days=1)
		self._as(self.w.boss)
		inbox_api.get_inbox(rows_per_part=50)   # warm
		t0 = time.perf_counter()
		with _Recorder() as rec:
			part = [p for p in inbox_api.get_inbox(rows_per_part=50)["parts"] if p["key"] == "leave_approvals"][0]
		ms = (time.perf_counter() - t0) * 1000
		self.assertEqual(len(part["rows"]), 50)
		inbox_api.get_nav_counts()
		with _Recorder() as rec2:
			inbox_api.get_nav_counts()
		frappe.set_user("Administrator")
		print("\n099 SEE-ALL get_inbox(rows_per_part=50): %d statements, %.0f ms; get_nav_counts: %d statements"
		      % (len(rec.statements), ms, len(rec2.statements)))
		self.assertLessEqual(len(rec2.statements), 25)

	def test_old_callers_are_still_inside_the_old_budget(self):
		for i in range(8):
			fx.open_leave(self.w, from_date=add_days(nowdate(), 3 + i * 2), days=1)
		self._as(self.w.boss)
		inbox_api.get_inbox()
		with _Recorder() as rec:
			inbox_api.get_inbox()
		frappe.set_user("Administrator")
		# 25 -> 26 in slice 176: one COUNT for the check-ins waiting for this person's reply.
		# 26 -> 27 in slice 177: the manager's approval step reads the caller's direct reports, one statement (the bell
		# already holds the caller's Employee and passes it in; dev CI on 15 Dec caught 28 when it read it again).
		# 27 -> 30 on 21 Dec 2026: slice 188's waive-off part (+2, measured 29 with the joiner part off) and slice 189's
		# joiner rows by reporting manager (+1).
		print("\n099 get_inbox() with no argument: %d statements" % len(rec.statements))
		self.assertLessEqual(len(rec.statements), 30)


class TestMayReviewFlag(_World):
	def test_both_replies_carry_one_boolean_and_nothing_else_new(self):
		# SEC-1.
		self._as(self.w.stranger)
		box, counts = inbox_api.get_inbox(), inbox_api.get_nav_counts()
		self.assertIs(box["may_review"], False)
		self.assertIs(counts["may_review"], False)
		self.assertIs(box["waiver_open"], False)
		self.assertIs(counts["waiver_open"], False)
		# slice 188 added `waiver_open`: a second boolean, for the menu only, false for anybody without an open waive-off row
		self.assertEqual(set(counts), {"total", "approvals_total", "has_employee",
		                               "may_review", "waiver_open", "parts", "corrections_hr_scope"})


class TestShiftPart(_World):
	def setUp(self):
		super().setUp()
		self.today, self.future = nowdate(), add_days(nowdate(), 6)

	def _part(self, n=5):
		self._as(self.w.boss)
		return self.part(inbox_api.get_inbox(rows_per_part=n), "shift_requests")

	def _past(self, i):
		"""A request that started in the past: inserted, then moved back, because
		Frappe's own validation would refuse a past date on a new document."""
		name = fx.shift_request(self.w, add_days(self.future, 40 + i * 3))
		frappe.db.set_value("Shift Request", name, {"from_date": add_days(self.today, -20 - i),
		                                             "to_date": add_days(self.today, -20 - i)})
		return name

	def test_row_keys_are_exactly_the_agreed_set(self):
		# AC-84 / PRIV-5.
		fx.shift_request(self.w, self.future)
		row = self._part()["rows"][0]
		self.assertEqual(set(row), {"name", "employee_name", "from_date", "to_date",
		                            "shift_type", "action", "waiting_since", "past_start"})
		self.assertIs(row["past_start"], False)

	def test_past_rows_are_listed_after_the_pressable_ones_and_not_counted(self):
		# AC-106. Break-check: sort all rows by from_date ascending and this fails.
		past = [self._past(i) for i in range(3)]
		real = [fx.shift_request(self.w, add_days(self.future, i * 3)) for i in range(4)]
		part = self._part(5)
		self.assertEqual(part["count"], 4)
		names = [r["name"] for r in part["rows"]]
		self.assertEqual(names[:4], real)
		self.assertIn(names[4], past)
		self.assertTrue(part["rows"][4]["past_start"])

	def test_capped_is_asked_of_the_counted_rows_only(self):
		# AC-107: four pressable and three past -> no "See all".
		for i in range(3):
			self._past(i)
		for i in range(4):
			fx.shift_request(self.w, add_days(self.future, i * 3))
		self.assertIs(self._part(5)["capped"], False)
		fx.shift_request(self.w, add_days(self.future, 40))
		fx.shift_request(self.w, add_days(self.future, 44))
		self.assertIs(self._part(5)["capped"], True)

	def test_a_request_starting_today_is_counted(self):
		fx.shift_request(self.w, self.today)
		self.assertEqual(self._part()["count"], 1)


class TestShiftRequestCompany(_World):
	def test_the_company_comes_from_the_employee_not_the_browser(self):
		# AC-90. Break-check: restore `company or emp.company`.
		emp_company = frappe.db.get_value("Employee", self.w.emp, "company")
		other = "S099 Somewhere Else"
		self._as(self.w.hr)
		frappe.db.set_value("Employee", self.w.hr_emp, "shift_request_approver", self.w.boss)
		frappe.db.set_value("Employee", self.w.hr_emp, "user_id", self.w.hr)
		fx.shift_type()
		frappe.db.commit()
		out = hr_api.submit_shift_request("S099 Late", add_days(nowdate(), 9),
		                                  add_days(nowdate(), 9), company=other)
		self.assertEqual(set(out), {"name"})
		hr_company = frappe.db.get_value("Employee", self.w.hr_emp, "company")
		self.assertEqual(frappe.db.get_value("Shift Request", out["name"], "company"), hr_company)
		self.assertNotEqual(frappe.db.get_value("Shift Request", out["name"], "company"), other)
		frappe.db.delete("Shift Request", {"name": out["name"]})
		self.assertTrue(emp_company)


class TestWhoDecidedIt(_World):
	"""Surbhi Q10 / 01c Addendum B: the entitled person is told who; a stranger learns nothing."""

	def _approve_leave(self):
		name = fx.open_leave(self.w, days=1)
		self._as(self.w.boss)
		hr_api.action_leave(name, "approve")
		return name

	def test_the_approver_who_is_late_is_told_who_decided_it(self):
		# AC-110, and it settles the "Inferred" row: modified_by is the approver.
		name = self._approve_leave()
		self.assertEqual(frappe.db.get_value("Leave Application", name, "modified_by"), self.w.boss)
		boss_name = frappe.db.get_value("User", self.w.boss, "full_name")
		with self.assertRaises(frappe.ValidationError) as ctx:
			hr_api.action_leave(name, "approve")
		self.assertIn("Already approved by %s." % boss_name, str(ctx.exception))

	def test_a_stranger_gets_the_not_yours_sentence_for_every_state(self):
		# AC-108 / AC-93: same words for a decided, a cancelled and an unknown name.
		decided = self._approve_leave()
		cancelled = fx.open_leave(self.w, from_date=add_days(nowdate(), 12), days=1)
		frappe.db.set_value("Leave Application", cancelled, "status", "Cancelled")
		self._as(self.w.stranger)
		said = []
		for leave in (decided, cancelled, "LAP-NO-SUCH-099"):
			with self.assertRaises(frappe.PermissionError) as ctx:
				hr_api.action_leave(leave, "approve")
			said.append(str(ctx.exception))
		# 099 (B2): the WHOLE sentence is the same for a decided, a cancelled and an unknown
		# id, and it carries no name, no email and no state. Break-check: put the old
		# "Only {approver} can action this request" sentence back.
		self.assertEqual(set(said), {"Only the approver named on this request can decide it."})

	def test_the_approver_still_hears_that_it_was_cancelled(self):
		# AC-94.
		name = fx.open_leave(self.w, days=1)
		frappe.db.set_value("Leave Application", name, "status", "Cancelled")
		self._as(self.w.boss)
		with self.assertRaises(frappe.ValidationError) as ctx:
			hr_api.action_leave(name, "approve")
		self.assertIn("cancelled this request", str(ctx.exception))

	def test_the_leave_is_read_with_a_row_lock(self):
		# AC-115. Break-check: remove `for_update=True`.
		name = fx.open_leave(self.w, days=1)
		self._as(self.w.boss)
		real = frappe.get_doc
		seen = []

		def spy(*args, **kwargs):
			if args and args[0] == "Leave Application":
				seen.append(kwargs.get("for_update"))
			return real(*args, **kwargs)

		with mock.patch.object(frappe, "get_doc", side_effect=spy):
			hr_api.action_leave(name, "approve")
		self.assertTrue(seen and seen[0], "the leave was read without a row lock")

	def test_the_decider_is_named_only_when_it_is_the_named_approver(self):
		# AC-113: HR approved it in Desk -> no name, never a guess.
		self.assertEqual(hr_api.already_decided_sentence(True, self.w.hr, self.w.boss), "Already approved.")
		self.assertEqual(hr_api.already_decided_sentence(False, None, None), "Already declined.")
		self.assertTrue(hr_api.already_decided_sentence(True, self.w.boss, self.w.boss).startswith("Already approved by "))
		self.assertNotIn("@", hr_api.already_decided_sentence(True, self.w.boss, self.w.boss))


class TestExpenseGroupLockedOff(_World):
	def test_a_locked_expense_type_drops_that_group_and_the_rest_still_draw_AC39(self):
		# AC-39: the part's `available` is false, get_inbox does not throw, no Expense Claim query
		# runs, and the other groups still draw. Control: unlocked, the same call does read Expense Claim.
		# Break-check: drop `_may_read("Expense Claim")` from the expense part's `available`.
		fx.open_leave(self.w, from_date=add_days(nowdate(), 3), days=1)
		# The control needs the approver to be allowed to read Expense Claim. On a fresh site
		# nothing else gives this login a role, so the test gives it, and takes it back.
		frappe.get_doc("User", self.w.boss).add_roles("Expense Approver")
		self.addCleanup(lambda: (frappe.set_user("Administrator"),
		                         frappe.get_doc("User", self.w.boss).remove_roles("Expense Approver")))
		self._as(self.w.boss)
		inbox_api.get_inbox(rows_per_part=5)   # warm
		with _Recorder() as open_rec:
			inbox_api.get_inbox(rows_per_part=5)
		real_may_read = inbox_api._may_read
		with mock.patch("alvoraa_portal.inbox_api._may_read",
		                side_effect=lambda *dts: False if "Expense Claim" in dts else real_may_read(*dts)):
			with _Recorder() as locked_rec:
				box = inbox_api.get_inbox(rows_per_part=5)
		frappe.set_user("Administrator")
		self.assertTrue(any("tabExpense Claim" in q for q in open_rec.statements), "control: unlocked, it reads claims")
		self.assertFalse(any("tabExpense Claim" in q for q in locked_rec.statements))
		self.assertEqual(self.part(box, "leave_approvals")["count"], 1)
		self.assertEqual(self.part(box, "expense_approvals")["count"], 0)
