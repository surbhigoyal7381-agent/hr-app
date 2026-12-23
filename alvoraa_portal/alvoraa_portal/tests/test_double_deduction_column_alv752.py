"""ALV-752. The salary report shows the part of "Quarters off" that special-day
doubling added, as its own pair of columns.

Surbhi, 21 Dec 2026: "add a column of double deductions in salary working report".

WHAT THE COLUMN IS. On a special day the slab quarters are multiplied. The column
carries only what the multiplying ADDED: an absence is 4 quarters, doubled to 8, and
the column says 4. It is a split-out, exactly like the 11 AM pair: the quarters are
already inside Quarters off, so Basic earned and Net already carry them and neither
may move because the column exists.

WHAT IT MUST NEVER SHOW. An approved leave (she confirmed the same day: never
doubled), a person who takes the single deduction, a held day (neither paid nor
deducted), the 11 AM quarter (never doubled), and a quarter a waive-off removed.
"""

import unittest
from calendar import monthrange

import frappe
from frappe.utils import add_days, getdate

from alvoraa_portal.payroll_month import summarise_month
from alvoraa_portal.payroll_rules import DayVerdict
from alvoraa_portal.tests.test_payroll_rules import WINDOW_FROM, WINDOW_TO, hm, judge
from alvoraa_portal.tests.test_salary_report import (  # noqa: F401  (setUpModule is run by unittest)
	BASE, COMPANY, SalaryReportCase, setUpModule,
)

SPECIAL = dict(is_special_day=True, double_deduction_applies=True)


class TestTheDayCarriesWhatTheDoublingAdded(unittest.TestCase):
	def test_an_absence_on_a_special_day_adds_four(self):
		v = judge(first_in=None, last_out=None, punch_count=0, marked_absent=True, **SPECIAL)
		self.assertEqual(v.slab_quarters, 8)
		self.assertEqual(v.doubled_quarters, 4)

	def test_a_short_worked_day_adds_what_its_band_charged(self):
		"""60% of the shift: 2 quarters, doubled to 4, so the doubling added 2."""
		v = judge(first_in=hm(10, 30), last_out=hm(16, 30), **SPECIAL)
		self.assertEqual(v.slab_quarters, 4)
		self.assertEqual(v.doubled_quarters, 2)

	def test_an_approved_leave_on_a_special_day_adds_nothing(self):
		v = judge(first_in=None, last_out=None, punch_count=0, marked_on_leave=True, **SPECIAL)
		self.assertTrue(v.on_leave)
		self.assertEqual(v.total_quarters, 0)
		self.assertEqual(v.doubled_quarters, 0)

	def test_a_person_on_the_single_deduction_adds_nothing(self):
		v = judge(first_in=None, last_out=None, punch_count=0, marked_absent=True,
		          is_special_day=True, double_deduction_applies=False)
		self.assertEqual(v.slab_quarters, 4)
		self.assertEqual(v.doubled_quarters, 0)

	def test_an_ordinary_day_adds_nothing(self):
		v = judge(first_in=None, last_out=None, punch_count=0, marked_absent=True)
		self.assertEqual(v.slab_quarters, 4)
		self.assertEqual(v.doubled_quarters, 0)

	def test_the_11am_quarter_is_not_part_of_it(self):
		"""1 from the slab, doubled to 2, plus the 11 AM quarter: 3 off, 1 of them doubling."""
		v = judge(first_in=hm(11, 0), last_out=hm(17, 42),
		          late_window_from=WINDOW_FROM, late_window_to=WINDOW_TO,
		          late_window_extra_quarters=1, late_window_flagged=True, **SPECIAL)
		self.assertEqual(v.total_quarters, 3)
		self.assertEqual(v.doubled_quarters, 1)

	def test_a_full_day_on_a_special_day_adds_nothing(self):
		"""Nothing charged, so nothing to double: the flag is set and the column stays 0."""
		v = judge(first_in=hm(10, 30), last_out=hm(20, 30), **SPECIAL)
		self.assertEqual(v.slab_quarters, 0)
		self.assertEqual(v.doubled_quarters, 0)

	def test_a_half_day_leave_with_the_other_half_missed_adds_two(self):
		"""Her ruling of 21 Oct 2026 (slice 063): the missed half is absent and is doubled."""
		v = judge(half_day_leave=True, first_in=None, last_out=None, punch_count=0, **SPECIAL)
		self.assertEqual(v.slab_quarters, 4)
		self.assertEqual(v.doubled_quarters, 2)


class TestTheMonthAddsItUp(unittest.TestCase):
	def _absent(self, doubled):
		return DayVerdict(absent=True, slab_quarters=8 if doubled else 4,
		                  doubled=doubled, doubled_quarters=4 if doubled else 0)

	def _month(self, days):
		return summarise_month(days, basic=300000, month_days=30, earns_leave_credits=False)

	def test_quarters_and_money(self):
		short = DayVerdict(slab_quarters=4, doubled=True, doubled_quarters=2)
		m = self._month([self._absent(True), short, DayVerdict()])
		self.assertEqual(m.double_quarters, 6)
		self.assertAlmostEqual(m.double_deduction, 6 / 4 * 10000)

	def test_it_is_already_inside_basic(self):
		"""The same month with and without the doubling: Basic and Net fall by exactly the column."""
		worked = [DayVerdict() for _ in range(10)]
		doubled = self._month(worked + [self._absent(True)])
		single = self._month(worked + [self._absent(False)])
		self.assertEqual(single.double_deduction, 0)
		self.assertAlmostEqual(single.earning_basic - doubled.earning_basic, doubled.double_deduction)
		self.assertAlmostEqual(single.net - doubled.net, doubled.double_deduction)

	def test_the_money_is_what_pay_lost_not_quarters_over_four(self):
		"""A rule set whose lowest band takes 2: an absence doubles to 4, and an absent day
		charges only the quarters above four. Two quarters were added and no pay was lost,
		so the rupee column must say 0. It said 5,000 in the first version of this change."""
		absent = DayVerdict(absent=True, slab_quarters=4, doubled=True, doubled_quarters=2)
		with_it = self._month([absent, DayVerdict()])
		without = self._month([DayVerdict(absent=True, slab_quarters=2), DayVerdict()])
		self.assertEqual(with_it.double_quarters, 2)
		self.assertEqual(with_it.double_deduction, 0)
		self.assertAlmostEqual(with_it.net, without.net)

	def test_a_held_day_charges_none_of_it(self):
		held = DayVerdict(held=True, slab_quarters=8, doubled=True, doubled_quarters=4)
		m = self._month([held, DayVerdict()])
		self.assertEqual(m.double_quarters, 0)
		self.assertEqual(m.double_deduction, 0)


class TestAWaiveOffTakesItAway(SalaryReportCase):
	def _waived(self, charged_quarters):
		from alvoraa_portal.payroll_rules_apply import _apply_waiver
		day = getdate(self.start)
		v = DayVerdict(absent=True, slab_quarters=8, doubled=True, doubled_quarters=4)
		w = frappe._dict(charged_reds=0, charged_quarters=charged_quarters,
		                 decided_by="Administrator", decided_on=day)
		ctx = {"waivers": {(self.emp, str(day)): w}}
		return _apply_waiver(v, frappe._dict(employee=self.emp), ctx, day)

	def test_a_part_waive_off_cannot_leave_more_doubled_than_is_charged(self):
		v = self._waived(6)
		self.assertEqual(v.slab_quarters, 2)
		self.assertEqual(v.doubled_quarters, 2)

	def test_a_full_waive_off_leaves_none(self):
		v = self._waived(8)
		self.assertEqual(v.slab_quarters, 0)
		self.assertEqual(v.doubled_quarters, 0)


class TestTheReportShowsIt(SalaryReportCase):
	"""Through the report itself, on a real special day from a real Holiday List."""

	LIST = "ALV-752 Special Days"

	def setUp(self):
		super().setUp()
		self.rule_set = frappe.db.get_value("Alvoraa Payroll Rule Set", {"company": COMPANY})
		self.day = getdate(add_days(self.start, 5))
		self._paid()
		self._days()                       # five full days, then:
		self._mark(self.day, "Absent")     # an absence on the day that will be special

	def _mark(self, day, status, **more):
		att = frappe.get_doc(dict({"doctype": "Attendance", "employee": self.emp, "company": COMPANY,
		                           "attendance_date": day, "status": status}, **more))
		att.flags.ignore_permissions = True
		att.insert()
		att.submit()
		return att

	def _special(self, on=True):
		if on and not frappe.db.exists("Holiday List", self.LIST):
			frappe.get_doc({"doctype": "Holiday List", "holiday_list_name": self.LIST,
			                "from_date": add_days(self.day, -30), "to_date": add_days(self.day, 30),
			                "holidays": [{"holiday_date": self.day, "description": "Sale day"}]}
			               ).insert(ignore_permissions=True)
		frappe.db.set_value("Alvoraa Payroll Rule Set", self.rule_set,
		                    {"special_day_holiday_list": self.LIST if on else None,
		                     "special_day_multiplier": 2})
		# This test company's lowest band takes 2 quarters. DTC's takes 4, a whole day, and
		# that is the shape being proven here.
		frappe.db.set_value("Alvoraa Attendance Slab", {"parent": self.rule_set, "percent_from": 0},
		                    "quarters_off", 4)
		frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")

	def _row(self):
		_c, rows, _m = self.run_it()
		return [r for r in rows if r["employee"] == self.emp][0]

	def _one_day(self):
		return BASE / monthrange(self.day.year, self.day.month)[1]

	def test_the_two_columns_are_there_and_explained(self):
		cols, _rows, msg = self.run_it()
		by = {c["fieldname"]: c for c in cols}
		self.assertEqual(by["double_quarters"]["label"], "Double deduction quarters")
		self.assertEqual(by["double_deduction"]["label"], "Double deduction")
		self.assertEqual(by["double_deduction"]["fieldtype"], "Currency")
		self.assertIn("Double deduction", msg)

	def test_an_absence_on_a_special_day_shows_one_extra_day(self):
		self._special()
		row = self._row()
		self.assertEqual(row["double_quarters"], 4)
		self.assertAlmostEqual(row["double_deduction"], self._one_day(), 1)

	def test_net_falls_by_exactly_the_column_and_not_twice(self):
		self._special(False)
		plain = self._row()
		self.assertEqual(plain["double_quarters"], 0)
		self.assertEqual(plain["double_deduction"], 0)
		self._special()
		special = self._row()
		self.assertAlmostEqual(plain["net"] - special["net"], special["double_deduction"], 1)
		self.assertEqual(special["quarters"] - plain["quarters"], special["double_quarters"])

	def test_it_agrees_with_the_slips_own_figures(self):
		from alvoraa_portal.payroll_slip import month_summary
		from frappe.utils import nowdate
		self._special()
		row = self._row()
		direct = month_summary(self.emp, COMPANY, str(self.start), nowdate())
		self.assertEqual(row["double_quarters"], direct.double_quarters)
		self.assertAlmostEqual(row["double_deduction"], direct.double_deduction, 1)


class TestAnApprovedLeaveShowsNothing(TestTheReportShowsIt):
	def setUp(self):
		SalaryReportCase.setUp(self)
		self.rule_set = frappe.db.get_value("Alvoraa Payroll Rule Set", {"company": COMPANY})
		self.day = getdate(add_days(self.start, 5))
		self._paid()
		self._days()
		self._mark(self.day, "On Leave")

	def test_the_two_columns_are_there_and_explained(self):
		pass      # the parent's; nothing about leave

	def test_an_absence_on_a_special_day_shows_one_extra_day(self):
		"""The same day as the parent's, as an approved leave: not doubled."""
		self._special()
		row = self._row()
		self.assertEqual(row["double_quarters"], 0)
		self.assertEqual(row["double_deduction"], 0)

	def test_net_falls_by_exactly_the_column_and_not_twice(self):
		self._special(False)
		plain = self._row()
		self._special()
		self.assertAlmostEqual(plain["net"], self._row()["net"], 1)

	def test_it_agrees_with_the_slips_own_figures(self):
		pass      # the parent's
