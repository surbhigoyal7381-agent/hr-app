"""Slice 175, Option A: HR's two loan reminders on the live Home list and the bell number.

The rules for WHO sees a reminder are tested in test_advance_payout_175.py (`TestHome`, on `hr_home_rows`). This file
tests what Option A adds: the reminders reach `inbox_api.get_inbox` and `get_nav_counts` (the two calls the live
portal makes), carry only the listed keys, never reach anybody else, cost a bounded number of queries, and a failure
costs only this part.

In process, as each person (frappe.set_user). Made-up people only (the fixtures of slice 095).
"""

import json
from unittest.mock import patch

import frappe
from frappe.utils import add_months, get_last_day

from alvoraa_portal import advance_loans as al
from alvoraa_portal import inbox_api
from alvoraa_portal.tests.test_advance_payout_175 import DT, PayoutCase

KEY = "loan_reminders"


def _part(payload):
	return next(p for p in payload["parts"] if p["key"] == KEY)


def _mine(payload, *names):
	"""The part's rows that this test created, in the order shown (other accepted requests in the company are ignored)."""
	return [r for r in _part(payload)["rows"] if r["name"] in names]


class _Count:
	"""Every SQL statement run inside the block (the same door as test_scale_flatness_044)."""

	def __enter__(self):
		self.n = 0
		self._real = frappe.db.sql

		def spy(query, *args, **kwargs):
			self.n += 1
			return self._real(query, *args, **kwargs)

		frappe.db.sql = spy
		return self

	def __exit__(self, *exc):
		frappe.db.sql = self._real
		return False


class TestLoanRemindersOnHome(PayoutCase):
	def inbox(self, user):
		frappe.set_user(user)
		return inbox_api.get_inbox()

	def test_the_part_comes_after_the_approvals_and_is_not_an_approval(self):
		# Slice 176 added `checkin_replies` after it, slice 189 added `joiners` after that.
		self.assertEqual([k for k, _t in inbox_api.PARTS][-3:], [KEY, "checkin_replies", "joiners"])
		self.assertNotIn(KEY, inbox_api.APPROVAL_PARTS)

	def test_hr_sees_the_payment_not_recorded_row_and_the_bell_number_counts_it(self):
		seen_before = _part(self.inbox(self.w.hr_user))["count"]
		frappe.set_user("Administrator")
		name = self.advance_accepted()
		box = self.inbox(self.w.hr_user)
		part = _part(box)
		self.assertEqual(part["count"] - seen_before, 1)
		row = _mine(box, name)[0]
		self.assertEqual((row["name"], row["action"], row["route"]), (name, "open_request", "/app/employee-advance/" + name))
		self.assertIn("accepted an advance of", row["title"])
		self.assertIn("payment is not recorded. Nothing is deducted until you record it.", row["title"])
		self.assertTrue(row["waiting_since"])
		frappe.set_user(self.w.hr_user)
		counts = {p["key"]: p["count"] for p in inbox_api.get_nav_counts()["parts"]}
		self.assertEqual(counts[KEY], part["count"], "the bell reads the same part, so it counts the same rows")

	def test_the_row_carries_only_the_listed_keys_and_no_salary_slip_or_employee_id(self):
		name = self.advance_accepted()
		row = _mine(self.inbox(self.w.hr_user), name)[0]
		self.assertEqual(set(row), {"name", "title", "action", "route", "waiting_since"})
		self.assertEqual(set(row), set(inbox_api.row_keys(KEY)))
		self.assertNotIn(self.w.e1, json.dumps(row), "the employee id is not in the row")

	def test_a_fully_repaid_loan_row_reaches_home_too(self):
		name = self.loan_ready()
		self.pay(name)
		frappe.set_user("Administrator")
		row_name = self.additional()[0].name
		frappe.db.set_value("Additional Salary", row_name, {"from_date": add_months(self.this_month, -7),
		                                                    "to_date": get_last_day(add_months(self.this_month, -2))})
		rows = _mine(self.inbox(self.w.hr_user), name)
		self.assertEqual([r["name"] for r in rows], [name])
		self.assertIn("fully repaid", rows[0]["title"])

	def test_nobody_else_gets_the_part_not_hr_of_another_company_nor_the_borrower_nor_a_system_manager(self):
		self.advance_accepted()
		for user in (self.w.hrb_user, self.w.la_user, self.w.e1_user, self.w.e2_user, self.w.sm_user):
			part = _part(self.inbox(user))
			self.assertEqual((part["count"], part["rows"]), (0, []), user)

	def test_a_failure_costs_this_part_only(self):
		self.advance_accepted()
		frappe.set_user(self.w.hr_user)
		before = frappe.db.count("Error Log", {"method": "Loan reminders could not be read for Home"})
		with patch.object(al, "hr_home_rows", side_effect=RuntimeError("boom")):
			box = inbox_api.get_inbox()
			counts = inbox_api.get_nav_counts()
		self.assertEqual(_part(box)["count"], 0)
		self.assertEqual(len(box["parts"]), len(inbox_api.PARTS), "every other part still answered")
		self.assertEqual(len(counts["parts"]), len(inbox_api.PARTS))
		self.assertGreater(frappe.db.count("Error Log", {"method": "Loan reminders could not be read for Home"}), before,
		                   "the failure is written to the Error Log, so somebody can find it")

	def test_query_budget_one_reminder_costs_a_few_queries_and_three_cost_the_same(self):
		"""Before = the same HR user with the part switched off. After = with it on. The numbers are printed so
		the implementation notes can quote them. The slip check is one query for all rows (review M1)."""
		def measure(fn):
			frappe.set_user(self.w.hr_user)
			fn()                                  # warm the caches both runs share
			with _Count() as c:
				fn()
			return c.n

		off = patch.object(inbox_api, "_part_loan_reminders", side_effect=lambda who: inbox_api.Part(
			KEY, "/app/employee-advance", scope="off", filters=(), count_fn=lambda f: 0, rows_fn=lambda f, n: [],
			available=False))
		with off:
			before = {"nav": measure(inbox_api.get_nav_counts), "inbox": measure(inbox_api.get_inbox)}
		self.advance_accepted(amount=1000)
		after1 = {"nav": measure(inbox_api.get_nav_counts), "inbox": measure(inbox_api.get_inbox)}
		self.advance_accepted(amount=1000)
		self.advance_accepted(amount=1000)
		after3 = {"nav": measure(inbox_api.get_nav_counts), "inbox": measure(inbox_api.get_inbox)}
		print("loan_reminders query budget (HR user): before=%s after_1_row=%s after_3_rows=%s" % (before, after1, after3))
		for call in ("nav", "inbox"):
			self.assertLessEqual(after1[call] - before[call], 12, call + ": one reminder costs a bounded number")
			self.assertEqual(after3[call], after1[call], call + ": three reminders cost what one costs (no query per row)")

	def test_a_user_who_is_not_hr_pays_for_no_loan_query(self):
		frappe.set_user(self.w.e2_user)
		frappe.get_roles(self.w.e2_user)      # the role read is the framework's own and is cached for the request
		with _Count() as c:
			rows = al.hr_home_rows(self.w.e2_user)
		self.assertEqual(rows, [])
		self.assertEqual(c.n, 0, "no HR Manager role: it stops before any query")

	def test_a_fault_after_the_rows_are_read_leaves_no_person_in_the_error_log(self):
		"""Review B1. The fault is raised INSIDE hr_home_rows, after the borrower rows are in local variables. Frappe's
		default traceback writes those variables out, and a System Manager can read the Error Log."""
		self.advance_accepted()
		frappe.set_user("Administrator")
		title = "Loan reminders could not be read for Home"
		frappe.db.delete("Error Log", {"method": title})
		frappe.set_user(self.w.hr_user)
		with patch.object(al, "rupees", side_effect=RuntimeError("boom")):
			self.assertEqual(_part(inbox_api.get_inbox())["count"], 0)
		frappe.set_user("Administrator")
		logged = frappe.get_all("Error Log", filters={"method": title}, pluck="error")
		self.addCleanup(lambda: (frappe.db.delete("Error Log", {"method": title}), frappe.db.commit()))
		self.assertEqual(len(logged), 1, "the fault is written once, so somebody can find it")
		self.assertIn("boom", logged[0])
		first_name = frappe.db.get_value("Employee", self.w.e1, "first_name")
		for planted in (first_name, self.w.e1, self.w.hr_user, "5000"):
			self.assertNotIn(planted, logged[0], "the Error Log row must hold no local value")

	def test_the_oldest_reminder_is_first_whichever_kind_it_is(self):
		"""Review P3: a System Manager's count row opens the first row."""
		loan = self.loan_ready()
		self.pay(loan)
		frappe.set_user("Administrator")
		frappe.db.set_value("Additional Salary", self.additional()[0].name,
		                    {"from_date": add_months(self.this_month, -7), "to_date": get_last_day(add_months(self.this_month, -2))})
		frappe.db.set_value(DT, loan, "modified", "2026-11-01 09:00:00", update_modified=False)
		advance = self.advance_accepted(amount=1000)
		frappe.db.set_value(DT, advance, "modified", "2026-11-20 09:00:00", update_modified=False)
		self.assertEqual([r["name"] for r in _mine(self.inbox(self.w.hr_user), loan, advance)], [loan, advance])
		frappe.db.set_value(DT, loan, "modified", "2026-12-01 09:00:00", update_modified=False)
		self.assertEqual([r["name"] for r in _mine(self.inbox(self.w.hr_user), loan, advance)], [advance, loan])
