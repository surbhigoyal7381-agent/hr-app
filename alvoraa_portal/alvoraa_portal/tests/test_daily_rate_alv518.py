"""The daily rate is Basic over the days in the day's OWN month (ALV-518).

The bug: the salary report divided Basic by the length of the range picked, so
1-2 Nov gave 22,000 / 2 = 11,000 a day instead of 22,000 / 30 = 733.33.

Surbhi's decisions, 2 Dec 2026:
  1. GBL-02 stands: the divisor is the real calendar length of the month.
  2. A range over two months prices each day at its own month's rate.
What must not move: a whole single month, leave credits and their 28-31 day
gate, mark rupees.
"""

import dataclasses
import unittest
from datetime import date

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_months, get_first_day, get_last_day, getdate, nowdate

from alvoraa_portal.alvoraa_portal.report.salary_components_and_workings import (
	salary_components_and_workings as report,
)
from alvoraa_portal.payroll_month import days_in_month, summarise_month
from alvoraa_portal.payroll_rules import DayVerdict
from alvoraa_portal.payroll_slip import month_summary
from alvoraa_portal.tests import test_salary_report as base
from alvoraa_portal.tests.utils import ensure_fiscal_years

BASIC = 22000
CLASS_A = dict(period_days=15.0, credit_per_period=4.0, monthly_cap=4.0,
               threshold_days=15, accrual_month_days=15)


def setUpModule():
	base.setUpModule()


def worked(extra=0, overtime=0):
	v = DayVerdict()
	v.extra_quarters = extra
	v.overtime_quarters = overtime
	return v


def run(verdicts, dates=None, period=None, **kw):
	"""summarise_month for a period; `dates` are the verdict dates."""
	args = dict(basic=BASIC, month_days=period or len(verdicts), earns_leave_credits=False)
	if dates:
		args.update(day_dates=dates, pay_date=dates[-1])
	args.update(kw)
	return summarise_month(verdicts, **args)


def days(first, count):
	return [add_days(first, i) for i in range(count)]


class TestThePureMaths(unittest.TestCase):
	def test_days_in_month_is_the_calendar_length(self):
		self.assertEqual(
			[days_in_month(date(2026, m, 1)) for m in (11, 12, 2)] + [days_in_month(date(2028, 2, 1))],
			[30, 31, 28, 29])

	def test_a_two_day_range_is_priced_at_the_month_not_at_two(self):
		"""1-2 Nov: the bug gave 22000 / 2 = 11000 a day."""
		m = run([worked(), worked()], days(date(2026, 11, 1), 2))
		self.assertAlmostEqual(m.daily_rate, 22000 / 30, 6)
		self.assertAlmostEqual(m.earning_basic, 2 * 22000 / 30, 6)

	def test_late_window_and_overtime_use_the_month_rate_too(self):
		m = run([worked(extra=2, overtime=4), worked()], days(date(2026, 11, 1), 2))
		self.assertAlmostEqual(m.late_window_deduction, 2 / 4 * 22000 / 30, 6)
		self.assertAlmostEqual(m.overtime_earning, 4 / 4 * 22000 / 30, 6)

	def test_two_months_each_day_at_its_own_months_rate(self):
		"""29 Nov to 2 Dec: two Nov days over 30, two Dec days over 31."""
		dates = days(date(2026, 11, 29), 4)
		m = run([worked() for _ in dates], dates)
		self.assertAlmostEqual(m.earning_basic, 2 * 22000 / 30 + 2 * 22000 / 31, 6)
		both = run([worked(extra=1, overtime=1) for _ in dates], dates)
		self.assertAlmostEqual(both.late_window_deduction, (1 / 4) * 22000 / 30 * 2 + (1 / 4) * 22000 / 31 * 2, 6)
		self.assertAlmostEqual(both.overtime_earning, (1 / 4) * 22000 / 30 * 2 + (1 / 4) * 22000 / 31 * 2, 6)
		# the shown rate is the month the period ends in, and the report says so
		self.assertAlmostEqual(m.daily_rate, 22000 / 31, 6)
		self.assertTrue([n for n in m.notes if "crosses months" in n])

	def test_paid_out_leave_is_priced_at_the_month_the_period_ends_in(self):
		"""16 Nov to 5 Dec, 20 days worked, class A gives 4 leave days."""
		dates = days(date(2026, 11, 16), 20)
		m = run([worked() for _ in dates], dates, earns_leave_credits=True, **CLASS_A)
		self.assertEqual(m.leave_credits_earned, 4)
		nov, dec = 15, 5
		self.assertAlmostEqual(m.earning_basic, nov * 22000 / 30 + (dec + 4) * 22000 / 31, 6)
		self.assertTrue([n for n in m.notes if "leave paid out" in n])

	def test_one_month_says_nothing_about_crossing(self):
		dates = days(date(2026, 11, 1), 5)
		self.assertFalse([n for n in run([worked() for _ in dates], dates).notes if "crosses" in n])

	def test_a_whole_month_is_identical_to_before(self):
		"""Same figures, same notes, field by field, with and without the dates."""
		verdicts = [worked(extra=1, overtime=2) for _ in range(20)]
		for i, v in enumerate(verdicts):
			v.slab_quarters = i % 3
			v.reds = 1 if i % 4 == 0 else 0
			v.greens = 1 if i % 5 == 0 else 0
		held = DayVerdict()
		held.held = True
		gone = DayVerdict()
		gone.absent = True
		gone.slab_quarters = 4
		verdicts += [held, gone] + [worked() for _ in range(8)]
		dates = days(date(2026, 11, 1), 30)
		for kw in (dict(earns_leave_credits=False), dict(earns_leave_credits=True, **CLASS_A)):
			before = run(verdicts, None, period=30, mark_rate=100, free_reds=2, **kw)
			after = run(verdicts, dates, period=30, mark_rate=100, free_reds=2, **kw)
			self.assertEqual(dataclasses.asdict(after), dataclasses.asdict(before))
			self.assertGreater(after.earning_basic, 0)

	def test_a_26th_to_25th_cycle_still_earns_its_leave_credit(self):
		"""The credit and its gate read the period length, not the month."""
		for first, length in ((date(2026, 11, 26), 30), (date(2026, 10, 26), 31)):
			dates = days(first, length)
			verdicts = [worked() for _ in dates]
			before = run(verdicts, None, period=length, earns_leave_credits=True, **CLASS_A)
			after = run(verdicts, dates, period=length, earns_leave_credits=True, **CLASS_A)
			self.assertEqual(after.leave_credits_earned, 4)
			self.assertEqual(after.leave_credits_earned, before.leave_credits_earned)
			self.assertEqual(after.paid_days, before.paid_days)


class TestTheReportEndToEnd(FrappeTestCase):
	"""Attendance dated last month and the month before, so every day is past."""

	def setUp(self):
		self.m1 = get_first_day(add_months(nowdate(), -1))
		self.m0 = get_first_day(add_months(nowdate(), -2))
		ensure_fiscal_years(self.m0, self.m1)
		doc = frappe.get_doc({
			"doctype": "Employee", "first_name": "Rate Subject", "company": base.COMPANY,
			"date_of_birth": "1990-01-01", "date_of_joining": str(self.m0),
			"gender": base._gender(), "status": "Active", "default_shift": base.SHIFT})
		doc.flags.ignore_permissions = True
		doc.insert()
		self.emp = doc.name
		ss = frappe.db.get_value("Salary Structure", {"docstatus": 1, "company": base.COMPANY}, "name")
		if not ss:
			case = base.SalaryReportCase()
			case.emp = self.emp
			case._paid()  # makes the structure (and a throwaway assignment)
			ss = frappe.db.get_value("Salary Structure", {"docstatus": 1, "company": base.COMPANY}, "name")
			frappe.db.sql("delete from `tabSalary Structure Assignment` where employee=%s", self.emp)
		a = frappe.get_doc({"doctype": "Salary Structure Assignment", "employee": self.emp,
		                    "salary_structure": ss,
		                    "from_date": str(self.m0), "base": BASIC, "company": base.COMPANY})
		a.flags.ignore_permissions = True
		a.insert()
		a.submit()

	def _attend(self, day):
		att = frappe.get_doc({"doctype": "Attendance", "employee": self.emp, "company": base.COMPANY,
		                      "attendance_date": day, "status": "Present", "shift": base.SHIFT})
		att.flags.ignore_permissions = True
		att.insert()
		att.submit()
		for t in ("10:02:00", "17:45:00"):
			c = frappe.get_doc({"doctype": "Employee Checkin", "employee": self.emp,
			                    "time": "%s %s" % (day, t), "shift": base.SHIFT})
			c.flags.ignore_permissions = True
			c.insert()

	def _row(self, from_date, to_date):
		rows = report.execute(
			{"company": base.COMPANY, "from_date": str(from_date), "to_date": str(to_date)})[1]
		return [r for r in rows if r["employee"] == self.emp][0]

	def test_a_two_day_range_is_priced_at_the_month_length(self):
		for d in days(self.m1, 2):
			self._attend(d)
		row = self._row(self.m1, add_days(self.m1, 1))
		rate = BASIC / days_in_month(self.m1)
		self.assertAlmostEqual(row["daily_rate"], rate, 1)
		self.assertAlmostEqual(row["basic"], 2 * rate, 1)

	def test_a_range_over_two_months_prices_each_day_at_its_own_month(self):
		before = days(add_days(self.m1, -3), 3)
		after = days(self.m1, 3)
		for d in before + after:
			self._attend(d)
		row = self._row(before[0], after[-1])
		expected = 3 * BASIC / days_in_month(before[0]) + 3 * BASIC / days_in_month(after[0])
		self.assertAlmostEqual(row["basic"], expected, 1)
		self.assertAlmostEqual(row["daily_rate"], BASIC / days_in_month(after[0]), 1)
		summary = month_summary(self.emp, base.COMPANY, str(before[0]), str(after[-1]))
		self.assertTrue([n for n in summary.notes if "crosses months" in n])

	def test_a_whole_month_is_the_calendar_rate(self):
		for d in days(self.m1, 3):
			self._attend(d)
		row = self._row(self.m1, get_last_day(self.m1))
		self.assertAlmostEqual(row["daily_rate"], BASIC / days_in_month(self.m1), delta=0.01)
		self.assertAlmostEqual(row["basic"], 3 * BASIC / days_in_month(self.m1), 1)

	def test_the_reprocess_preview_prices_a_day_at_its_months_rate(self):
		"""Same bug in the preview's money column: a one-day range was Basic / 1."""
		from alvoraa_portal import payroll_reprocess
		frappe.set_user("Administrator")
		day = self.m1
		att = frappe.get_doc({"doctype": "Attendance", "employee": self.emp, "company": base.COMPANY,
		                      "attendance_date": day, "status": "Present", "shift": base.SHIFT})
		att.flags.ignore_permissions = True
		att.insert()
		att.submit()
		for t in ("12:00:00", "18:00:00"):
			c = frappe.get_doc({"doctype": "Employee Checkin", "employee": self.emp,
			                    "time": "%s %s" % (day, t), "shift": base.SHIFT})
			c.flags.ignore_permissions = True
			c.insert()
		out = payroll_reprocess.preview(base.COMPANY, str(day), str(day), [self.emp])
		lost = out["totals"]["quarters_after"] - out["totals"]["quarters_before"]
		self.assertGreater(lost, 0)
		self.assertAlmostEqual(out["totals"]["money"], -lost / 4.0 * BASIC / days_in_month(day), 1)


class TestTheSlipDivisor(unittest.TestCase):
	"""Frappe's slip Basic is base x payment_days / total_working_days. The
	divisor must reproduce the engine's Basic, so slip and report agree."""

	def test_one_month_uses_that_months_length(self):
		from alvoraa_portal.payroll_slip import _slip_working_days
		dates = days(date(2026, 11, 1), 30)
		m = run([worked() for _ in dates], dates)
		self.assertEqual(_slip_working_days(m, date(2026, 11, 30)), 30)
		dates = days(date(2026, 12, 1), 31)
		m = run([worked() for _ in dates], dates)
		self.assertEqual(_slip_working_days(m, date(2026, 12, 31)), 31)

	def test_a_period_over_two_months_gives_the_engines_basic(self):
		from alvoraa_portal.payroll_slip import _slip_working_days
		dates = days(date(2026, 11, 26), 30)  # 26 Nov to 25 Dec
		m = run([worked() for _ in dates], dates)
		twd = _slip_working_days(m, date(2026, 12, 25))
		self.assertNotEqual(twd, 31)
		self.assertAlmostEqual(BASIC * m.paid_days / twd, m.earning_basic, delta=1.0)
