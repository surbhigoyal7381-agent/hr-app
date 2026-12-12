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

	def test_the_part_is_last_and_is_not_an_approval(self):
		self.assertEqual(inbox_api.PARTS[-1][0], KEY)
		self.assertNotIn(KEY, inbox_api.APPROVAL_PARTS)

	def test_hr_sees_the_no_deduction_row_and_the_bell_number_counts_it(self):
		name = self.advance_accepted(deduct=False)
		box = self.inbox(self.w.hr_user)
		part = _part(box)
		self.assertEqual((part["count"], part["shown"]), (1, 1))
		row = part["rows"][0]
		self.assertEqual((row["name"], row["action"], row["route"]), (name, "open_request", "/app/employee-advance/" + name))
		self.assertIn("accepted an advance of", row["title"])
		self.assertIn("no deduction was made", row["title"])
		self.assertTrue(row["waiting_since"])
		frappe.set_user(self.w.hr_user)
		counts = {p["key"]: p["count"] for p in inbox_api.get_nav_counts()["parts"]}
		self.assertEqual(counts[KEY], 1, "the bell reads the same part, so it counts the same row")

	def test_the_row_carries_only_the_listed_keys_and_no_salary_slip_or_employee_id(self):
		self.advance_accepted(deduct=False)
		row = _part(self.inbox(self.w.hr_user))["rows"][0]
		self.assertEqual(set(row), {"name", "title", "action", "route", "waiting_since"})
		self.assertEqual(set(row), set(inbox_api.row_keys(KEY)))
		self.assertNotIn(self.w.e1, json.dumps(row), "the employee id is not in the row")

	def test_a_fully_repaid_loan_row_reaches_home_too(self):
		name = self.loan()
		self.as_hr()
		al.set_documents(name, received=1)
		frappe.set_user("Administrator")
		row_name = self.additional()[0].name
		frappe.db.set_value("Additional Salary", row_name, {"from_date": add_months(self.this_month, -7),
		                                                    "to_date": get_last_day(add_months(self.this_month, -2))})
		part = _part(self.inbox(self.w.hr_user))
		self.assertEqual([r["name"] for r in part["rows"]], [name])
		self.assertIn("fully repaid", part["rows"][0]["title"])

	def test_nobody_else_gets_the_part_not_hr_of_another_company_nor_the_borrower_nor_a_system_manager(self):
		self.advance_accepted(deduct=False)
		for user in (self.w.hrb_user, self.w.la_user, self.w.e1_user, self.w.e2_user, self.w.sm_user):
			part = _part(self.inbox(user))
			self.assertEqual((part["count"], part["rows"]), (0, []), user)

	def test_a_failure_costs_this_part_only(self):
		self.advance_accepted(deduct=False)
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

	def test_query_budget_one_reminder_costs_a_few_queries_and_more_reminders_cost_one_each_at_most(self):
		"""Before = the same HR user with the part switched off. After = with it on. The numbers are printed so
		the implementation notes can quote them. A no-deduction row asks one slip question (`hr_home_rows`)."""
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
		self.advance_accepted(deduct=False, amount=1000)
		after1 = {"nav": measure(inbox_api.get_nav_counts), "inbox": measure(inbox_api.get_inbox)}
		self.advance_accepted(deduct=False, amount=1000)
		self.advance_accepted(deduct=False, amount=1000)
		after3 = {"nav": measure(inbox_api.get_nav_counts), "inbox": measure(inbox_api.get_inbox)}
		print("loan_reminders query budget (HR user): before=%s after_1_row=%s after_3_rows=%s" % (before, after1, after3))
		for call in ("nav", "inbox"):
			self.assertLessEqual(after1[call] - before[call], 12, call + ": one reminder costs a bounded number")
			self.assertLessEqual(after3[call] - after1[call], 2, call + ": two more reminders add at most one each")

	def test_a_user_who_is_not_hr_pays_for_no_loan_query(self):
		frappe.set_user(self.w.e2_user)
		frappe.get_roles(self.w.e2_user)      # the role read is the framework's own and is cached for the request
		with _Count() as c:
			rows = al.hr_home_rows(self.w.e2_user)
		self.assertEqual(rows, [])
		self.assertEqual(c.n, 0, "no HR Manager role: it stops before any query")
