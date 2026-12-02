"""The month's leave credits cover days not worked, applied for or not (ALV-519).

Surbhi, 2 Dec 2026: "of these 6.5 absent the leaves allocated needs to be
adjusted for DTC as per their rules ... regardless of they have applied or not."

Only the split between "used" and "encashed" moves. paid_days already holds the
whole credit, so no rupee figure may change.
"""

import unittest

from alvoraa_portal.payroll_month import summarise_month
from alvoraa_portal.payroll_rules import DayVerdict

# A class that earns 3 credits at 15 or more days (the live class B figure).
CLASS_B = dict(period_days=7.5, credit_per_period=1.0, monthly_cap=3.0,
               threshold_days=15, accrual_month_days=30)


def worked(quarters=0):
	v = DayVerdict()
	v.slab_quarters = quarters
	return v


def absent():
	v = DayVerdict()
	v.absent = True
	v.slab_quarters = 4
	return v


def held():
	v = DayVerdict()
	v.held = True
	return v


def on_leave():
	v = DayVerdict()
	v.on_leave = True
	return v


def month(days, **kw):
	args = dict(basic=22000, month_days=30, free_reds=2, mark_rate=100)
	args.update(CLASS_B)
	args.update(kw)
	return summarise_month(days, **args)


def money(m):
	return (m.paid_days, m.earning_basic, m.gross, m.net)


class TestCreditsCoverWhatWasNotWorked(unittest.TestCase):
	def test_the_live_november_shape(self):
		"""30 days: 23 worked (2 of them a quarter short), 6 absent, 1 held.
		Quarters off 26 = 6.5 days. 3 credits earned."""
		days = [worked() for _ in range(21)] + [worked(1) for _ in range(2)] \
			+ [absent() for _ in range(6)] + [held()]
		m = month(days)
		self.assertEqual(m.total_quarters, 26)
		self.assertEqual(m.leave_credits_earned, 3.0)
		self.assertEqual(m.leave_used_for_approved, 3.0)
		self.assertEqual(m.leave_encashed, 0.0)
		self.assertEqual(m.paid_days, 25.5)
		# money: the same as a month where the credits were all encashed
		self.assertAlmostEqual(m.net, 25.5 * 22000 / 30, places=6)

	def test_one_absent_day_uses_one_credit(self):
		m = month([worked() for _ in range(24)] + [absent()])
		self.assertEqual(m.leave_credits_earned, 3.0)
		self.assertEqual(m.leave_used_for_approved, 1.0)
		self.assertEqual(m.leave_encashed, 2.0)

	def test_no_absence_uses_nothing(self):
		m = month([worked() for _ in range(25)])
		self.assertEqual(m.leave_used_for_approved, 0.0)
		self.assertEqual(m.leave_encashed, 3.0)

	def test_approved_leave_and_an_absence_are_not_counted_twice(self):
		"""2 approved Paid Leaves days + 1 absent day, 3 credits: all 3 used."""
		m = month([worked() for _ in range(22)] + [on_leave(), on_leave()] + [absent()],
		          approved_leave_days=2)
		self.assertEqual(m.leave_credits_earned, 3.0)
		self.assertEqual(m.leave_used_for_approved, 3.0)
		self.assertEqual(m.leave_encashed, 0.0)
		self.assertEqual(m.approved_leave_unpaid, 0.0)

	def test_approved_leave_with_no_credit_left_is_still_reported_unpaid(self):
		"""The note is about approved leave alone: 5 approved days, 3 credits."""
		m = month([worked() for _ in range(20)] + [on_leave() for _ in range(5)] + [absent()],
		          approved_leave_days=5)
		self.assertEqual(m.approved_leave_unpaid, 2.0)
		self.assertIn("unpaid", " ".join(m.notes))

	def test_credits_never_go_negative_or_above_earned(self):
		m = month([worked() for _ in range(15)] + [absent() for _ in range(15)])
		self.assertEqual(m.leave_used_for_approved + m.leave_encashed, m.leave_credits_earned)
		self.assertEqual(m.leave_encashed, 0.0)

	def test_absent_days_still_do_not_count_toward_the_15_day_gate(self):
		m = month([worked() for _ in range(14)] + [absent() for _ in range(16)])
		self.assertEqual(m.leave_credits_earned, 0.0)

	def test_no_rupee_figure_moves(self):
		"""Money is the same however the credits are split: it depends on paid
		days, which hold the whole credit, never on used or encashed."""
		cases = [
			[worked() for _ in range(25)],
			[worked() for _ in range(24)] + [absent()],
			[worked() for _ in range(21)] + [worked(1) for _ in range(2)] + [absent() for _ in range(6)] + [held()],
		]
		for days in cases:
			m = month(days, approved_leave_days=0)
			self.assertEqual(m.paid_days, m.day_credits + m.leave_credits_earned)
			self.assertEqual(m.earning_basic, m.paid_days * (22000 / 30))
			self.assertAlmostEqual(m.net, m.gross - m.red_deduction - m.grooming_deduction, places=6)
			# the split does not feed back: asking for more approved cover changes
			# used/encashed only
			other = month(days, approved_leave_days=3)
			self.assertEqual(money(m), money(other))

	def test_an_agency_credit_table_is_unchanged(self):
		"""Reported, never paid: used stays on approved leave, encashed stays 0."""
		rows = [(0, 31, 2.0)]
		days = [worked() for _ in range(20)] + [absent() for _ in range(5)]
		m = month(days, earns_leave_credits=False, credit_rows=rows, credit_designation="X",
		          approved_leave_days=0, monthly_cap=4.0)
		self.assertTrue(m.credit_table)
		self.assertEqual(m.leave_used_for_approved, 0.0)
		self.assertEqual(m.leave_encashed, 0.0)
		self.assertEqual(m.paid_days, m.day_credits)
