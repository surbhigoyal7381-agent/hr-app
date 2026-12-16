"""ALV-659 QA round: what the engineer's own tests do not reach.

Permissions over the whitelisted API (with the database compared before and after), every failure point of the
one-transaction promise, the rupee arithmetic over a grid, a REAL Salary Slip run, the worst of the money edges
(nothing paid yet, twice in a row, bad numbers), who gets the bell, and two managers pressing at once.
"""

import threading
from unittest.mock import patch

import frappe
from frappe.utils import add_days, add_months, flt, get_first_day, get_last_day, getdate, nowdate

from alvoraa_portal import advance_change as ac
from alvoraa_portal import advance_loans as al
from alvoraa_portal import advance_opening as ao
from alvoraa_portal import hr_api
from alvoraa_portal.tests import fixtures_043 as f43
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests import test_advance_change_659 as base
from alvoraa_portal.tests.test_advance_change_659 import ChangeCase

DT, AS = "Employee Advance", "Additional Salary"
NOTE = base.NOTE


class QaCase(ChangeCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# An HR Manager of the OTHER company: the persona the shared fixture does not have.
		cls.hrb, cls.hrb_user = fx.person("Pooja", fx.COMPANY_B, "hrb", ("Employee", "HR Manager"))
		fx.pay(cls.hrb, fx.COMPANY_B)
		frappe.db.commit()

	def snap(self, request=None):
		"""Everything a change could touch, for the borrower: every deduction row, the request's own fields,
		the comments and history on them, and the bell rows."""
		rows = frappe.get_all(AS, filters={"employee": self.w.e1}, order_by="name",
		                      fields=["name", "docstatus", "disabled", "amount", "from_date", "to_date", "payroll_date", "modified"])
		names = [r.name for r in rows] + ([request] if request else [])
		req = frappe.db.get_value(DT, request, [al.DEDUCTION, al.EMI, al.MONTHS, al.O_PAID, al.FINAL, al.CHANGED_ON, "modified"],
		                          as_dict=True) if request else None
		return {"rows": rows, "request": req,
		        "comments": frappe.db.count("Comment", {"reference_name": ["in", names or ["-"]]}),
		        "versions": frappe.db.count("Version", {"docname": ["in", names or ["-"]]}),
		        "bell": frappe.db.count("Notification Log", {"document_type": DT})}

	def live_recurring(self, component="Loan EMI"):
		return [r for r in self.live_rows(component) if r.is_recurring]

	def slip_for(self, start, docstatus=1, employee=None, name=None):
		"""A slip written straight in, like the engineer's helper, with its own name so several can exist."""
		doc = frappe.get_doc({"doctype": "Salary Slip", "employee": employee or self.w.e1, "company": fx.COMPANY_A,
		                      "posting_date": get_last_day(start), "start_date": start, "end_date": get_last_day(start),
		                      "currency": "INR", "exchange_rate": 1})
		doc.name = name or "A659QA-%s-%s" % (docstatus, str(start))
		doc.db_insert()
		frappe.db.set_value("Salary Slip", doc.name, "docstatus", docstatus, update_modified=False)
		self.addCleanup(lambda n=doc.name: (frappe.db.delete("Salary Slip", {"name": n}), frappe.db.commit()))
		return doc.name


# ── who may press it, proved at the whitelisted door and by what the database holds afterwards ──────────────

class TestPermissionsAtTheApi(QaCase):
	def test_both_calls_are_post_only(self):
		for fn in ("preview_monthly_amount", "change_monthly_amount"):
			f = getattr(hr_api, fn)
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[f], ["POST"])
			self.assertNotIn(f, frappe.guest_methods)

	def test_every_wrong_caller_is_refused_on_both_doors_and_nothing_in_the_database_moves(self):
		name, _old = self.running_loan(paid=2)
		plain = self.plain_row(base.LOSS, amount=3000, months=6, back=2)
		doors = ((DT, name), (AS, plain))
		before = self.snap(name)
		# The right person works (a control, so the refusals below cannot be a broken fixture) ...
		self.as_hr()
		self.assertEqual(hr_api.preview_monthly_amount(DT, name, months="8")["emi"], 2588)
		self.assertEqual(self.snap(name), before)                      # ... and a preview writes nothing
		wrong = {"HR User": self.w.hu_user, "Loan Approver alone": self.w.la_user, "the borrower": self.w.e1_user,
		         "a colleague": self.w.e2_user, "another company's employee": self.w.e3_user,
		         "HR Manager of ANOTHER company": self.hrb_user, "System Manager without HR Manager": self.w.sm_user,
		         "the manager of the borrower": self.w.mgr_user}
		for who, user in wrong.items():
			frappe.set_user(user)
			for doctype, doc_name in doors:
				for fn in (lambda: hr_api.change_monthly_amount(doctype, doc_name, NOTE, months="8"),
				           lambda: hr_api.preview_monthly_amount(doctype, doc_name, months="8")):
					with self.assertRaises(frappe.PermissionError, msg=who):
						fn()
		frappe.set_user("Administrator")
		self.assertEqual(self.snap(name), before)

	def test_a_name_that_does_not_exist_and_a_name_in_another_company_are_both_refused(self):
		name, _old = self.running_loan(paid=2)
		frappe.set_user(self.hrb_user)
		for target in (name, "EMP-ADV-DOES-NOT-EXIST"):
			with self.assertRaises(frappe.PermissionError):
				hr_api.change_monthly_amount(DT, target, NOTE, months=8)

	def test_a_role_taken_away_midway_stops_the_second_call(self):
		name, old = self.running_loan(paid=2)
		frappe.set_user("Administrator")
		frappe.get_doc("User", self.w.hu_user).add_roles("HR Manager")
		self.addCleanup(lambda: (frappe.get_doc("User", self.w.hu_user).remove_roles("HR Manager"),
		                         frappe.clear_cache(user=self.w.hu_user)))
		frappe.clear_cache(user=self.w.hu_user)
		frappe.set_user(self.w.hu_user)
		self.assertEqual(hr_api.preview_monthly_amount(DT, name, months="8")["emi"], 2588)   # while it holds the role
		frappe.set_user("Administrator")
		frappe.get_doc("User", self.w.hu_user).remove_roles("HR Manager")
		frappe.clear_cache(user=self.w.hu_user)
		before = self.snap(name)
		frappe.set_user(self.w.hu_user)
		with self.assertRaises(frappe.PermissionError):
			hr_api.change_monthly_amount(DT, name, NOTE, months="8")
		frappe.set_user("Administrator")
		self.assertEqual(self.snap(name), before)

	def test_the_right_person_changes_it_through_the_api_with_form_strings(self):
		"""The dialog sends text, not numbers: '8' months."""
		name, old = self.running_loan(paid=2)
		self.as_hr()
		out = hr_api.change_monthly_amount(DT, name, NOTE, months="8", start="")
		self.assertEqual((out["emi"], out["months"]), (2588, 8))
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 1)


# ── one transaction: every place it can break ─────────────────────────────────────────────────────────────────

class TestAllOrNothingEverywhere(QaCase):
	def _break_at(self, point):
		"""A `new_doc` that makes the Nth Additional Salary fail at insert or at submit."""
		real = frappe.new_doc
		made = []
		which, step = point

		def flaky(doctype, *a, **kw):
			doc = real(doctype, *a, **kw)
			if doctype == AS and not kw.get("as_dict"):          # frappe itself asks for a blank dict while it writes a Version
				made.append(doc)
				if len(made) == which:
					def boom(*x, **y):
						raise frappe.ValidationError("forced failure at %s %s" % point)
					setattr(doc, step, boom)
			return doc
		return patch.object(ac.frappe, "new_doc", side_effect=flaky)

	def test_a_failure_at_any_step_of_a_request_change_leaves_the_database_exactly_as_it_was(self):
		name, old = self.running_loan(paid=2)
		before = self.snap(name)
		for point in ((1, "insert"), (1, "submit"), (2, "insert"), (2, "submit")):
			with self._break_at(point):
				self.refused(lambda: self.change(DT, name, months=7), "forced failure")      # 7 months: has a last-month row
			self.assertEqual(self.snap(name), before, "after a failure at %s" % (point,))
		with patch.object(ac, "_point_request", side_effect=frappe.ValidationError("forced failure at request")):
			self.refused(lambda: self.change(DT, name, months=7), "forced failure")
		self.assertEqual(self.snap(name), before)
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 0)
		# and nothing is stuck: the same press now works
		self.assertEqual(self.change(DT, name, months=7)["months"], 7)

	def test_a_failure_at_any_step_of_a_plain_row_change_leaves_the_database_exactly_as_it_was(self):
		row = self.plain_row(base.LOSS, amount=3000, months=6, back=2)        # 12,000 owed: 2,500 x 4 + 2,000
		before = self.snap()
		for point in ((1, "insert"), (1, "submit"), (2, "insert"), (2, "submit")):
			with self._break_at(point):
				self.refused(lambda: self.change(AS, row, amount=2500), "forced failure")
			self.assertEqual(self.snap(), before, "after a failure at %s" % (point,))
		self.assertEqual(frappe.db.get_value(AS, row, "disabled"), 0)
		self.assertIsNotNone(self.change(AS, row, amount=2500)["last_month_row"])


# ── the money ─────────────────────────────────────────────────────────────────────────────────────────────

class TestTheArithmetic(QaCase):
	def test_the_split_adds_up_to_the_rupee_for_every_balance_and_number_of_months(self):
		too_small = []
		for owed in (1, 2, 3, 7, 10, 99, 100, 999, 1001, 5176, 12000, 20704, 29999, 31056, 99999, 123457):
			for months in range(1, 121):
				try:
					emi, k, final = ac._split(owed, months, 0)
				except frappe.ValidationError:
					if months <= owed:
						too_small.append((owed, months))
					continue
				self.assertEqual(emi * k + final, owed, (owed, months))
				self.assertTrue(k >= 1 and (final == 0 or 0 < final <= emi), (owed, months, emi, k, final))
				self.assertEqual(k + (1 if final else 0), months, (owed, months))
			for amount in (1, 7, 100, 999, 2588, 5000, 20704, 500000):
				emi, k, final = ac._split(owed, 0, amount)
				self.assertEqual(emi * k + final, owed, (owed, amount))
				self.assertTrue(final == 0 or 0 < final <= emi, (owed, amount, emi, k, final))
		# A real loan balance never hits the "too many months" wall within 120 months. A small balance can: the EMI is
		# rounded UP, so 1,001 over 37 months would need a last month below zero. That is refused with a message that
		# says "choose 1001 months or fewer" (misleading, 37 is already fewer): recorded in the report as P4.
		self.assertEqual([t for t in too_small if t[0] >= 20000], [])
		self.assertTrue(too_small)           # keeps this test honest: the wall is real, it does exist for small balances

	def test_every_month_count_to_24_adds_up_to_the_balance_and_never_overshoots(self):
		name, _old = self.running_loan(paid=2)
		for months in range(4, 13):                       # below 4 the amount rises above the agreed 5,176; above 12 it passes the company maximum
			p = ac.preview(DT, name, months=months)
			self.assertEqual(p["emi"] * p["k"] + p["final"], 20704, months)
			self.assertEqual(p["months"], months)
			self.assertLessEqual(p["final"], p["emi"])

	def test_zero_negative_and_too_big_numbers(self):
		name, old = self.running_loan(paid=2)
		before = self.snap(name)
		for kw, text in (({"months": 0}, "not both and not neither"), ({"amount": 0}, "not both and not neither"),
		                 ({"months": -3}, "must be from 1 to"), ({"months": 121}, "must be from 1 to"),
		                 ({"amount": -100}, "whole number of rupees"), ({"amount": 0.5}, "whole number of rupees"),
		                 ({"months": 2, "amount": 100}, "not both and not neither"), ({}, "not both and not neither")):
			self.refused(lambda: self.change(DT, name, **kw), text)
		for bad in ("nan", "inf", "-inf"):                    # a hand-made API call, not the dialog
			with self.assertRaises(Exception):
				self.change(DT, name, amount=bad)
		self.assertEqual(self.snap(name), before)
		# an amount bigger than the balance is one payment of exactly the balance: now above the agreed EMI, so refused (F4)
		self.refused(lambda: ac.preview(DT, name, amount=10 ** 7), "more than the")

	def test_more_months_than_the_company_allows_is_refused(self):
		"""Since 12 Dec 2026 (R7): the company's own 'Loan maximum months' (12 here) is the ceiling of a change."""
		name, _old = self.running_loan(paid=2)
		self.assertEqual(frappe.db.get_value("Company", fx.COMPANY_A, al.P_MAX_MONTHS), 12)
		self.assertEqual(ac.preview(DT, name, months=12)["months"], 12)
		self.refused(lambda: ac.preview(DT, name, months=13), "from 1 to 12")
		self.refused(lambda: ac.preview(DT, name, months=120), "from 1 to 12")

	def test_nothing_paid_yet_the_whole_balance_is_spread_and_the_page_says_0_of_the_new_count(self):
		name, old = self.running_loan(paid=0)                   # first EMI month is THIS month, no slip yet
		out = self.change(DT, name, months=6)                    # next month: this month's EMI is folded into the new months
		self.assertEqual((out["paid"], out["owed"], out["emi"], out["months"]), (0, 6 * 5176, 5176, 6))
		self.assertTrue(out["this_month_rolled"])
		frappe.set_user(self.w.e1_user)
		(card,) = [h for h in al.page()["history"] if h["name"] == name]
		self.assertEqual((card["paid_months"], card["months"], card["emi"], card["owed"]), (0, 6, 5176, 31056))
		self.as_hr()
		(new,) = self.live_rows()
		self.assertEqual((getdate(new.from_date), new.amount), (self.nxt, 5176))

	def test_a_loan_whose_first_month_has_not_come_can_be_changed_too(self):
		name, old = self.running_loan(paid=-1)                  # deduction starts NEXT month
		out = self.change(DT, name, months=6)
		self.assertEqual((out["paid"], out["owed"]), (0, 6 * 5176))
		self.assertEqual(frappe.db.get_value(AS, old, "disabled"), 1)
		self.assertEqual(self.loan_on(name, nowdate())["owed"], 6 * 5176)

	def test_changing_twice_in_a_row_keeps_every_rupee_and_the_paid_count(self):
		name, old = self.running_loan(paid=2)
		self.change(DT, name, months=7)                          # recurring 2,958 x 6 + one-time 2,956
		first_rows = [r.name for r in self.live_rows()]
		out = self.change(DT, name, months=8)                    # 20,704 / 8 = 2,588, even (a rise above 2,958 would be refused)
		self.assertEqual((out["owed"], out["paid"], out["emi"], out["final"], out["months"]), (20704, 2, 2588, 0, 8))
		for n in first_rows:
			self.assertEqual(frappe.db.get_value(AS, n, "disabled"), 1, "the first change's row %s is still live" % n)
		self.assertEqual(sorted(flt(r.amount) for r in self.live_rows()), [2588])
		s = self.request(name)
		self.assertEqual((s.get(al.MONTHS), s.get(al.O_PAID), flt(s.get(al.EMI)), flt(s.get(al.FINAL))), (10, 2, 2588, 0))
		self.assertEqual(self.loan_on(name, nowdate())["owed"], 20704)

	def test_a_second_change_two_months_later_counts_the_months_that_went_by(self):
		name, _old = self.running_loan(paid=2)
		self.change(DT, name, months=8)                          # 2,588 from next month, 10 in all, 2 paid
		later = add_months(self.nxt, 2)                          # two months on: nxt and nxt+1 are over; nxt+2's slip is made
		self.slip_for(add_months(later, -1))
		self.slip_for(later)
		with patch.object(ac, "nowdate", return_value=str(later.replace(day=10))), \
		     patch.object(al, "nowdate", return_value=str(later.replace(day=10))):
			out = self.change(DT, name, months=5)
		self.assertEqual((out["paid"], out["owed"]), (5, 20704 - 3 * 2588))      # 2 old + 3 at 2,588; 12,940 left
		self.assertEqual((out["emi"], out["final"], out["months"]), (2588, 0, 5))
		self.assertEqual(getdate(out["first_month"]), add_months(later, 1))
		s = self.request(name)
		self.assertEqual((s.get(al.MONTHS), s.get(al.O_PAID)), (10, 5))
		# in rupees, over the whole life: 2 x 5,176 + 3 x 2,588 + 12,940 = the 31,056 the loan always was
		self.assertEqual(2 * 5176 + 3 * 2588 + out["owed"], 31056)

	def test_an_old_loan_with_an_uneven_split_reads_its_last_month_everywhere(self):
		name, _old = base.TestOldLoan174.live_old_loan(self)
		out = self.change(DT, name, months=5)                    # 12,000 over 5 = 2,400, even: no last-month row
		self.assertEqual((out["emi"], out["final"]), (2400, 0))
		out = self.change(DT, name, months=7)                    # 12,000 / 7 = 1,714.3: 1,715 x 6 + 1,710
		self.assertEqual((out["emi"], out["final"], out["months"]), (1715, 1710, 7))
		s = self.request(name)
		self.assertEqual((s.get(al.O_LEFT), s.get(al.O_PAID), s.get(al.MONTHS), flt(s.get(al.FINAL))), (7, 6, 13, 1710))
		last = get_last_day(add_months(self.nxt, 6))
		after = self.loan_on(name, last)
		self.assertEqual((after["owed"], getdate(after["last_month"]), after["closed"]), (1710, last, False))
		(row,) = [r for r in ao._owed_rows([fx.COMPANY_A]) if r.name == name]
		self.assertEqual(row.loan["owed"], 12000)


# ── the slip rules, and the real Salary Slip ──────────────────────────────────────────────────────────────

class TestSlips(QaCase):
	def test_piece_a_with_a_slip_for_this_month_counts_this_month_as_paid(self):
		row = self.plain_row(base.LOSS, amount=3000, months=6, back=2)
		self.slip_for(add_months(self.this, -1))
		self.slip_for(self.this)
		out = ac.preview(AS, row, months=3)
		self.assertEqual((out["paid"], out["owed"]), (3, 9000))
		self.refused(lambda: ac.preview(AS, row, months=3, start=str(self.this)[:7]), "already submitted")

	def test_a_cancelled_or_somebody_elses_slip_does_not_block_this_month(self):
		"""(A draft slip DOES block it now, since the D1 fix: see test_advance_change_659.TestDraftSlip.)"""
		name, _old = self.running_loan(paid=2)
		self.slip_for(self.this, docstatus=2, name="A659QA-CANCELLED")
		self.slip_for(self.this, employee=self.w.e2, name="A659QA-OTHER")
		out = self.change(DT, name, months=8, start=str(self.this)[:7])
		self.assertEqual(getdate(out["first_month"]), self.this)

	def test_a_slip_for_a_cycle_that_runs_across_two_months_still_blocks_the_month_it_touches(self):
		row = self.plain_row(base.LOSS, amount=3000, months=6, back=2)
		doc = frappe.get_doc({"doctype": "Salary Slip", "employee": self.w.e1, "company": fx.COMPANY_A,
		                      "posting_date": self.this.replace(day=26), "start_date": add_months(self.this, -1).replace(day=26),
		                      "end_date": self.this.replace(day=25), "currency": "INR", "exchange_rate": 1})
		doc.name = "A659QA-CYCLE"
		doc.db_insert()
		frappe.db.set_value("Salary Slip", doc.name, "docstatus", 1, update_modified=False)
		self.addCleanup(lambda: (frappe.db.delete("Salary Slip", {"name": "A659QA-CYCLE"}), frappe.db.commit()))
		self.refused(lambda: ac.preview(AS, row, months=3, start=str(self.this)[:7]), "already submitted")

	def _holidays(self):
		"""Real tenants have a holiday list; the shared fixture has none, and a real slip will not build without one.
		Assigned to this one employee (never company-wide) and taken away afterwards."""
		existed = frappe.db.exists("Holiday List Assignment", {"assigned_to": self.w.e1, "holiday_list": f43.HOLIDAYS})
		f43.holiday_list([self.w.e1])
		# the fixture's pay starts in 2020, a year the test company has no Fiscal Year for; a real tenant's does not
		fx.pay(self.w.e1, fx.COMPANY_A, 20000, from_date=add_months(self.this, -3))
		if not frappe.db.sql("select name from `tabFiscal Year` where %s between year_start_date and year_end_date "
		                     "and %s between year_start_date and year_end_date", (add_months(self.this, -3), add_months(self.this, 8))):
			fy = frappe.get_doc({"doctype": "Fiscal Year", "year": "A659 FY", "year_start_date": add_months(self.this, -3),
			                     "year_end_date": add_days(add_months(self.this, 9), -1)}).insert(ignore_permissions=True)
			self.addCleanup(lambda: (frappe.db.delete("Fiscal Year", {"name": fy.name}), frappe.db.commit()))
		if not existed:
			self.addCleanup(lambda: (frappe.db.delete("Holiday List Assignment", {"assigned_to": self.w.e1,
			                                                                    "holiday_list": f43.HOLIDAYS}),
			                         frappe.db.commit()))

	def _real_slip(self, month_start):
		"""A Salary Slip made the way payroll makes it: hrms reads the Additional Salary rows itself."""
		self._holidays()
		slip = frappe.new_doc("Salary Slip")
		slip.employee, slip.company = self.w.e1, fx.COMPANY_A
		slip.posting_date, slip.start_date, slip.end_date = get_last_day(month_start), month_start, get_last_day(month_start)
		slip.salary_structure = fx.STRUCTURE_A
		slip.insert(ignore_permissions=True)
		got = {d.salary_component: flt(d.amount) for d in slip.deductions}
		frappe.delete_doc("Salary Slip", slip.name, force=True, ignore_permissions=True)   # one slip per period: read it, drop it
		return got

	def test_a_real_salary_slip_takes_the_new_amounts_and_nothing_else(self):
		name, old = self.running_loan(paid=2)
		frappe.set_user("Administrator")
		self.assertEqual(self._real_slip(self.this).get("Loan EMI"), 5176)       # control: the old row is what payroll takes today
		self.as_hr()
		self.change(DT, name, months=7)                                          # 2,958 x 6 from next month, 2,956 in month 7
		frappe.set_user("Administrator")
		self.assertIsNone(self._real_slip(self.this).get("Loan EMI"))             # this month: the old row is off, the new one not yet on
		self.assertEqual(self._real_slip(self.nxt).get("Loan EMI"), 2958)
		self.assertEqual(self._real_slip(add_months(self.nxt, 5)).get("Loan EMI"), 2958)
		self.assertEqual(self._real_slip(add_months(self.nxt, 6)).get("Loan EMI"), 2956)
		self.assertIsNone(self._real_slip(add_months(self.nxt, 7)).get("Loan EMI"))
		# the pay report reads the same rows, month by month
		got = [al.loan_amount(self.w.e1, add_months(self.nxt, i), get_last_day(add_months(self.nxt, i))) for i in range(8)]
		self.assertEqual(got, [2958] * 6 + [2956, 0])
		self.assertEqual(sum(got), 20704)

	def test_a_draft_slip_made_before_the_change_never_makes_the_person_pay_this_months_emi_twice(self):
		"""A DRAFT slip for this month already holds the old EMI (5,176) and a plain save or submit does not remove it
		(proven in the QA run). The change must either refuse, or count that month as paid, or clear the draft: the
		money the draft takes THIS month plus what the new schedule collects must equal what was owed at the start of
		this month (4 x 5,176 = 20,704), never more."""
		name, old = self.running_loan(paid=2)
		frappe.set_user("Administrator")
		self._holidays()
		slip = frappe.new_doc("Salary Slip")
		slip.employee, slip.company = self.w.e1, fx.COMPANY_A
		slip.posting_date, slip.start_date, slip.end_date = get_last_day(self.this), self.this, get_last_day(self.this)
		slip.salary_structure = fx.STRUCTURE_A
		slip.insert(ignore_permissions=True)
		self.addCleanup(lambda n=slip.name: (frappe.db.delete("Salary Slip", {"name": n}), frappe.db.commit()))
		self.assertEqual({d.salary_component: flt(d.amount) for d in slip.deductions}.get("Loan EMI"), 5176)
		self.as_hr()
		try:
			self.change(DT, name, months=8)                      # next month; this month has only a draft slip
		except frappe.ValidationError:
			return                                                # refusing is a correct answer
		frappe.set_user("Administrator")
		draft = {d.salary_component: flt(d.amount) for d in frappe.get_doc("Salary Slip", slip.name).deductions}.get("Loan EMI") or 0
		future = sum(flt(r.amount) * ((ac._months_between(r.from_date, r.to_date) + 1) if r.is_recurring else 1)
		             for r in self.live_rows())
		self.assertEqual(draft + future, 4 * 5176,
		                 "the draft slip takes %s this month and the new schedule collects %s more: %s in all, %s was owed" % (
			                 draft, future, draft + future, 4 * 5176))


# ── the bell ─────────────────────────────────────────────────────────────────────────────────────────────

class TestTheBell(QaCase):
	def _rows(self, name):
		return frappe.get_all("Notification Log", filters={"document_type": DT, "document_name": name},
		                      fields=["for_user", "subject"], order_by="creation")

	def test_exactly_one_notice_goes_to_the_borrower_and_to_nobody_else_with_the_right_words(self):
		name, _old = self.running_loan(paid=2)
		before = len(self._rows(name))
		out = self.change(DT, name, months=7)                     # uneven: the notice names the recurring amount
		last = getdate(out["last_month"])
		expected = "Your monthly amount is now ₹2,958, ending in %s %d." % (
			("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())[last.month - 1], last.year)
		new = self._rows(name)[before:]
		# the borrower gets exactly this one; the other HR Managers get a different one without an amount (round 2)
		self.assertEqual([(r.for_user, r.subject) for r in new if al.is_employee_notice(r.subject)], [(self.w.e1_user, expected)])
		others = [r for r in new if not al.is_employee_notice(r.subject)]
		self.assertTrue(others)
		for r in others:
			self.assertNotIn(r.for_user, (self.w.e1_user, self.w.hr_user))
			self.assertNotIn("₹", r.subject)

	def test_a_plain_deduction_sends_no_bell_at_all(self):
		row = self.plain_row(base.LOSS, amount=3000, months=6, back=2)
		self.change(AS, row, months=4)
		self.assertEqual(frappe.db.count("Notification Log", {"document_type": DT}), 0)


# ── the leaver ───────────────────────────────────────────────────────────────────────────────────────────

class TestTheLeaver(QaCase):
	def test_a_person_who_leaves_after_a_change_owes_only_up_to_the_relieving_month(self):
		name, _old = self.running_loan(paid=2)
		self.change(DT, name, months=8)                           # 2,588 from next month
		relieving = get_last_day(add_months(self.nxt, 1))         # leaves at the end of the second new month
		frappe.db.set_value("Employee", self.w.e1, {"status": "Left", "relieving_date": relieving})
		self.addCleanup(frappe.db.set_value, "Employee", self.w.e1, {"status": "Active", "relieving_date": None})
		late = add_months(self.nxt, 3).replace(day=10)
		with patch.object(ao, "nowdate", return_value=str(late)):
			(row,) = [r for r in ao._owed_rows([fx.COMPANY_A]) if r.name == name]
		# two of the new months were deducted before they left: 2 old + 2 new paid, 6 x 2,588 still owed to the company
		self.assertEqual((row.loan["paid"], row.loan["owed"]), (4, 6 * 2588))


# ── two managers at once ─────────────────────────────────────────────────────────────────────────────────

class TestTwoManagersAtOnce(QaCase):
	def test_the_second_of_two_simultaneous_presses_does_not_make_a_second_schedule(self):
		"""Database default is REPEATABLE-READ (proven: select @@tx_isolation). The second manager has already read
		the loan (his transaction's picture is taken) when the first one's change commits. He must be refused, not
		allowed to build a second schedule on top."""
		name, old = self.running_loan(paid=2)
		frappe.db.commit()
		site, sites_path = frappe.local.site, frappe.local.sites_path
		read_done, go = threading.Event(), threading.Event()
		result = {}

		def second_manager():
			try:
				frappe.init(site=site, sites_path=sites_path)
				frappe.connect()
				frappe.set_user(self.w.hr_user)
				frappe.db.exists(DT, name)                          # his picture of the database is taken here
				read_done.set()
				go.wait(60)
				result["out"] = ac.change(DT, name, NOTE, months=8, shown=old)
				frappe.db.commit()
			except BaseException as exc:                             # the answer under test is whether it raises
				result["error"] = exc
				frappe.db.rollback()
			finally:
				frappe.destroy()

		t = threading.Thread(target=second_manager)
		t.start()
		self.assertTrue(read_done.wait(60))
		first = self.change(DT, name, months=8)
		frappe.db.commit()
		go.set()
		t.join(120)
		frappe.set_user("Administrator")
		live = self.live_recurring()
		self.assertEqual([r.name for r in live], [first["new_row"]],
		                "second press: %s" % (result.get("error") or result.get("out")))
		self.assertEqual(frappe.db.get_value(DT, name, al.DEDUCTION), first["new_row"])
		self.assertIn("Someone changed this amount a moment ago", str(result.get("error")))
		self.assertIn("Nothing was changed", str(result["error"]))
		self.assertEqual(len(self.live_rows()), 1)                 # one new schedule, not two
		self.assertEqual(frappe.db.count("Notification Log", {"document_type": DT, "document_name": name,
		                                                      "subject": ["like", "Your monthly amount is now%"]}), 1)
