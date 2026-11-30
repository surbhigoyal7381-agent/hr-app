"""Slice 094: the three overtime settings.

Slice 091 built overtime with three rules fixed in code: band thresholds are clock
times, everybody is eligible, and overtime is paid ON TOP of the night green. All
three are live on main. This slice makes each one a setting, and every default
reproduces 091 exactly - these tests are most of the proof of that.

Surbhi's decisions, 29 November 2026:

* a blank eligibility value on the Employee means NOT eligible;
* the default green rule stays Stack, and DTC picks Replace night green;
* Replace drops the NIGHT green only - the morning green is a different end of
  the day and is never touched;
* overtime is still paid in quarters of a day. No fixed-amount option was built.

Times are minutes from the SHIFT DAY's midnight (ALV-402), so 01:00 the next
morning is 1500. Plain unit tests: the engine touches no database.
"""

import unittest

from alvoraa_portal.payroll_rules import (OVERTIME_BASIS_AFTER_SHIFT,
                                          OVERTIME_BASIS_CLOCK,
                                          OVERTIME_BASIS_PERCENT_OF_SHIFT,
                                          evaluate_day, overtime_band_edges,
                                          overtime_quarters_for)
from alvoraa_portal.tests.test_payroll_rules import DTC_SLABS, SHIFT_END, SHIFT_START, hm

# DTC's live table, as clock times: 23:00 = 1 quarter, 01:00 = 2, 03:00 = 4.
CLOCK_BANDS = [(hm(23), 1), (hm(25), 2), (hm(27), 4)]

# The same three steps written as minutes after the person's own shift end. On the
# 10:30-20:30 shift the two tables mean the same thing to the minute, which is what
# `TheThreeBasesAgreeOnTheShiftTheyWereWrittenFor` below pins down.
AFTER_BANDS = [(150, 1), (270, 2), (390, 4)]

# And as a percent of the shift's length. 600 minutes of shift: 25% is 150 minutes.
PERCENT_BANDS = [(25.0, 1), (45.0, 2), (65.0, 4)]


def day(last_out, **kwargs):
	args = dict(shift_start=SHIFT_START, shift_end=SHIFT_END, first_in=SHIFT_START,
	            last_out=last_out, punch_count=2, grace_minutes=6, slabs=DTC_SLABS,
	            special_day_multiplier=2, overtime_bands=CLOCK_BANDS,
	            night_green_eligible=True, morning_green_eligible=True)
	args.update(kwargs)
	return evaluate_day(**args)


def said(verdict, phrase):
	return any(phrase in r for r in verdict.reasons)


class TheDefaultsRepeatSlice091(unittest.TestCase):
	"""Nothing moves for a rule set nobody has touched. This is the whole safety
	case for shipping onto main, where 091 is already paying."""

	def test_an_untouched_rule_set_still_stacks_the_green_and_the_overtime(self):
		v = day(hm(26))  # 02:00, past the 01:00 band, and well past a night green
		self.assertEqual((v.greens, v.overtime_quarters), (1, 2))

	def test_the_default_basis_reads_the_numbers_as_clock_times(self):
		self.assertEqual(day(hm(22, 59)).overtime_quarters, 0)
		self.assertEqual(day(hm(23)).overtime_quarters, 1)

	def test_nobody_needs_a_tick_until_a_tenant_names_the_field(self):
		self.assertEqual(day(hm(23)).overtime_quarters, 1)


class TheBandBasis(unittest.TestCase):
	def test_the_three_bases_agree_on_the_shift_they_were_written_for(self):
		"""10:30-20:30 is 10 hours. 150 minutes after it, and 25% of it after it,
		are both 23:00 - so all three tables pay the same quarters all evening."""
		for out in (hm(22, 59), hm(23), hm(25), hm(26, 30), hm(27), hm(29)):
			clock = day(out).overtime_quarters
			after = day(out, overtime_bands=AFTER_BANDS,
			            overtime_band_basis=OVERTIME_BASIS_AFTER_SHIFT).overtime_quarters
			pct = day(out, overtime_bands=PERCENT_BANDS,
			          overtime_band_basis=OVERTIME_BASIS_PERCENT_OF_SHIFT).overtime_quarters
			self.assertEqual((after, pct), (clock, clock), "last punch %s" % out)

	def test_a_clock_band_pays_an_earlier_shift_for_longer_hours(self):
		"""The unfairness the setting exists to fix. Two people, one quarter each.
		Ravi's shift ends 20:30 and he leaves at 23:00: two and a half hours extra.
		Sunil's ends 19:00 and he also has to reach 23:00: four hours extra."""
		ravi = day(hm(23))
		sunil = day(hm(23), shift_start=hm(9), shift_end=hm(19))
		self.assertEqual((ravi.overtime_quarters, sunil.overtime_quarters), (1, 1))
		# Sunil at 21:30 - the same two and a half hours Ravi did - earns nothing.
		self.assertEqual(day(hm(21, 30), shift_start=hm(9), shift_end=hm(19))
		                 .overtime_quarters, 0)

	def test_hours_after_shift_end_pays_both_of_them_for_the_same_extra_time(self):
		kw = dict(overtime_bands=AFTER_BANDS, overtime_band_basis=OVERTIME_BASIS_AFTER_SHIFT)
		ravi = day(hm(23), **kw)                                        # 20:30 + 2h30
		sunil = day(hm(21, 30), shift_start=hm(9), shift_end=hm(19), **kw)  # 19:00 + 2h30
		self.assertEqual((ravi.overtime_quarters, sunil.overtime_quarters), (1, 1))

	def test_percent_of_shift_scales_with_how_long_the_shift_already_was(self):
		kw = dict(overtime_bands=PERCENT_BANDS,
		          overtime_band_basis=OVERTIME_BASIS_PERCENT_OF_SHIFT)
		# An 8-hour shift, 11:00-19:00. 25% of 480 minutes is 120, so 21:00.
		eight = dict(shift_start=hm(11), shift_end=hm(19), **kw)
		self.assertEqual(day(hm(20, 59), **eight).overtime_quarters, 0)
		self.assertEqual(day(hm(21), **eight).overtime_quarters, 1)
		# The 10-hour shift has to stay 150 minutes for the same quarter.
		self.assertEqual(day(hm(22, 59), **kw).overtime_quarters, 0)
		self.assertEqual(day(hm(23), **kw).overtime_quarters, 1)

	def test_the_sixty_minute_gate_holds_under_every_basis(self):
		"""A band set inside the first hour after the shift still pays nothing
		until that hour is up - the gate is not part of the band table."""
		# 60 is the smallest the rule set lets anybody type under the minutes basis,
		# and it lands exactly on the gate. The other two bases are not floored at
		# save time - a clock time is a clock time, and a percent cannot be measured
		# against a shift length until an employee is in front of it - so those two
		# rows really are reachable settings, and the gate is what stops them paying.
		cases = [(OVERTIME_BASIS_CLOCK, [(SHIFT_END + 30, 1)]),
		         (OVERTIME_BASIS_AFTER_SHIFT, [(60, 1)]),
		         (OVERTIME_BASIS_PERCENT_OF_SHIFT, [(5.0, 1)])]
		for basis, bands in cases:
			self.assertEqual(day(SHIFT_END + 59, overtime_bands=bands,
			                     overtime_band_basis=basis).overtime_quarters, 0, basis)
			self.assertEqual(day(SHIFT_END + 60, overtime_bands=bands,
			                     overtime_band_basis=basis).overtime_quarters, 1, basis)

	def test_edges_land_on_a_whole_minute(self):
		"""A payslip question is answered with a time off a punch list. 7% of 600
		minutes is 42; 7% of 605 would be 42.35 and must read as 42."""
		edges = overtime_band_edges([(7.0, 1)], SHIFT_END, 605,
		                            OVERTIME_BASIS_PERCENT_OF_SHIFT)
		self.assertEqual(edges, [(SHIFT_END + 42, 1)])
		self.assertTrue(all(isinstance(e, int) for e, _q in edges))

	def test_a_bigger_number_is_always_a_later_time_under_every_basis(self):
		"""The rule set's save check can only read the ORDER of the rows, so the
		order has to decide the clock for every shift length."""
		for basis, bands in ((OVERTIME_BASIS_CLOCK, CLOCK_BANDS),
		                     (OVERTIME_BASIS_AFTER_SHIFT, AFTER_BANDS),
		                     (OVERTIME_BASIS_PERCENT_OF_SHIFT, PERCENT_BANDS)):
			for length in (120, 480, 600, 720):
				edges = [e for e, _q in overtime_band_edges(bands, SHIFT_END, length, basis)]
				self.assertEqual(edges, sorted(edges), "%s / %s min" % (basis, length))

	def test_the_next_band_rule_still_works_on_a_shift_based_basis(self):
		"""ALV-478 counts from one edge to the next, and under these bases both
		edges are worked out from the employee's own shift."""
		# 75% of the way from 150 to 270 minutes after the shift end is 240 = 00:30.
		kw = dict(overtime_bands=AFTER_BANDS, overtime_band_basis=OVERTIME_BASIS_AFTER_SHIFT,
		          overtime_next_band_percent=75)
		self.assertEqual(day(hm(24, 29), **kw).overtime_quarters, 1)
		self.assertEqual(day(hm(24, 30), **kw).overtime_quarters, 2)

	def test_an_unknown_basis_reads_as_a_clock_time_rather_than_inventing_one(self):
		"""A direct caller passing a basis this function does not know gets the clock,
		not a threshold invented out of the shift length.

		This is a seatbelt on the function itself, NOT the production path: a rule set
		cannot be saved with a basis outside the three (the controller refuses it), and
		if one were ever stored, `overtime_band_basis` raises out of `prepare` before
		this code is reached. So nothing in the app depends on this branch - it is here
		so that the function is safe to call from somewhere new."""
		self.assertEqual(overtime_quarters_for(hm(23), SHIFT_END, CLOCK_BANDS, 100,
		                                       "something else", 600), 1)


class WhoMayEarnOvertime(unittest.TestCase):
	def test_a_person_not_marked_eligible_earns_nothing(self):
		v = day(hm(26), overtime_eligible=False)
		self.assertEqual(v.overtime_quarters, 0)

	def test_and_the_day_says_why_so_hr_does_not_read_it_as_a_bug(self):
		self.assertTrue(said(day(hm(26), overtime_eligible=False),
		                     "not marked eligible for overtime"))

	def test_nothing_is_said_on_a_day_that_would_have_earned_nothing_anyway(self):
		"""The line is only worth printing where the money was actually lost."""
		self.assertFalse(said(day(hm(21), overtime_eligible=False),
		                      "not marked eligible for overtime"))
		self.assertFalse(said(day(hm(26), overtime_eligible=False, overtime_bands=[]),
		                      "not marked eligible for overtime"))

	def test_being_ineligible_for_overtime_leaves_the_greens_alone(self):
		v = day(hm(26), overtime_eligible=False)
		self.assertEqual(v.greens, 1)


class TheGreenRule(unittest.TestCase):
	def test_stack_is_the_default_and_pays_both(self):
		v = day(hm(26))
		self.assertEqual((v.greens, v.overtime_quarters), (1, 2))

	def test_replace_drops_the_night_green_on_an_overtime_day(self):
		v = day(hm(26), overtime_replaces_night_green=True)
		self.assertEqual((v.greens, v.overtime_quarters), (0, 2))
		self.assertTrue(said(v, "pays the overtime instead of it"))

	def test_replace_keeps_the_night_green_when_no_band_was_reached(self):
		"""21:30 is a night green and no overtime. Nothing replaces nothing."""
		v = day(hm(21, 30), overtime_replaces_night_green=True)
		self.assertEqual((v.greens, v.overtime_quarters), (1, 0))

	def test_replace_never_touches_the_morning_green(self):
		early = dict(first_in=SHIFT_START - 120, punch_count=2)
		both = day(hm(26), overtime_replaces_night_green=True, **early)
		self.assertEqual(both.greens, 1)  # the morning one survives
		self.assertTrue(said(both, "Morning green"))
		self.assertTrue(said(both, "pays the overtime instead of it"))

	def test_replace_does_not_bite_when_the_person_is_not_eligible(self):
		"""No overtime was earned, so the night green is still the only money."""
		v = day(hm(26), overtime_replaces_night_green=True, overtime_eligible=False)
		self.assertEqual((v.greens, v.overtime_quarters), (1, 0))

	def test_a_typed_leaving_time_still_pays_neither(self):
		v = day(hm(24), punch_count=3, confirmed_out=hm(24, 40),
		        overtime_replaces_night_green=True)
		self.assertEqual((v.greens, v.overtime_quarters), (0, 0))
		self.assertTrue(said(v, "confirmed by a person"))

	def test_the_reasons_still_read_in_clock_order(self):
		v = day(hm(26), first_in=SHIFT_START - 120)
		headings = [r.split(":")[0] for r in v.reasons
		            if r.startswith(("Morning green", "Night green", "Overtime"))]
		self.assertEqual(headings, ["Morning green", "Night green", "Overtime"])
