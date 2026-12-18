"""ALV-690 - the ESS check-in banner on an overnight shift.

The bug: an employee on `NOIDA - 8:30 PM - 7:30 AM` saw no cost ladder, no green
window and no red window. A day-shift colleague on the same tenant saw all three.
Same fault as ALV-679, reached by a second path: the banner built its own shift
numbers and never wrapped the end past midnight.

These tests are site-free on purpose. `shift_span`, `_mins`, `_green` and
`_ladder` are all plain functions, and the three consumers that were broken can
each be pinned without a bench. What they do NOT cover is the screen itself -
whether the page draws the right ladder is still a thing a person has to look at.

The numbers used throughout are DTC's real night shift: 20:30 to 07:30, which is
minute 1230 to minute 1890 on the clock the punches run on.
"""

import unittest
from types import SimpleNamespace

from alvoraa_portal.day_marks import _green, _ladder, _mins
from alvoraa_portal.payroll_rules import shift_span

DAY = "2026-12-15"           # the working day
NEXT = "2026-12-16"          # the calendar date its morning falls on

NIGHT_START, NIGHT_END = 1230, 1890      # 20:30 -> 07:30 next morning
DAY_START, DAY_END = 570, 1110           # 09:30 -> 18:30


def slab(frm, to, quarters=0, red=False):
	return SimpleNamespace(percent_from=frm, percent_to=to, quarters_off=quarters, raises_red=red)


RULE_SET = {"slabs": [slab(0, 50, 4, True), slab(50, 75, 2), slab(75, 100, 0)]}


class TestShiftSpan(unittest.TestCase):
	"""The one wrap, now shared by the engine and the banner."""

	def test_a_night_shift_ends_past_midnight(self):
		self.assertEqual(shift_span(1230, 450), (NIGHT_START, NIGHT_END))

	def test_a_day_shift_is_left_exactly_as_it_was(self):
		self.assertEqual(shift_span(DAY_START, DAY_END), (DAY_START, DAY_END))

	def test_a_shift_ending_at_midnight_ends_at_1440_not_at_zero(self):
		"""16:00 to 00:00 is eight hours, not minus sixteen."""
		self.assertEqual(shift_span(960, 0), (960, 1440))

	def test_a_zero_length_shift_stays_zero_and_does_not_become_a_whole_day(self):
		"""`<` and never `<=`. The callers' own "no length" guards must still fire."""
		self.assertEqual(shift_span(600, 600), (600, 600))

	def test_a_missing_time_is_no_answer(self):
		self.assertIsNone(shift_span(None, 450))
		self.assertIsNone(shift_span(1230, None))
		self.assertIsNone(shift_span(None, None))


class TestPunchesOnTheSameClock(unittest.TestCase):
	"""`_mins` with a day, so a punch and the shift can be compared at all."""

	def test_a_next_morning_punch_runs_past_1440(self):
		self.assertEqual(_mins(NEXT + " 07:30:00", DAY), 1890)

	def test_a_punch_on_the_working_day_itself_is_untouched(self):
		self.assertEqual(_mins(DAY + " 20:30:00", DAY), 1230)

	def test_without_a_day_the_date_is_thrown_away_as_before(self):
		"""The old behaviour, still there for the rule set's own clock times."""
		self.assertEqual(_mins(NEXT + " 07:30:00"), 450)

	def test_a_shift_type_time_carries_no_date_so_a_day_never_moves_it(self):
		self.assertEqual(_mins("20:30:00", DAY), 1230)
		self.assertEqual(_mins("07:30:00", DAY), 450)

	def test_nothing_in_nothing_out(self):
		self.assertIsNone(_mins(None, DAY))
		self.assertIsNone(_mins("not a time", DAY))


ABLE_BOTH = {"morning": True, "night": True, "earns_marks": True}


def rows(*times):
	return [{"time": t, "log_type": None} for t in times]


class TestTheNightGreen(unittest.TestCase):
	"""The regression this fix exists to avoid.

	Wrapping the shift end alone would have put the night green out of reach for
	ever: `after` becomes 1950 while the departure still read 450.
	"""

	def test_a_next_morning_departure_earns_the_night_green(self):
		out = _green(ABLE_BOTH, NIGHT_START, NIGHT_END,
		             rows(DAY + " 20:25:00", NEXT + " 08:40:00"), DAY)
		self.assertTrue(out["night"]["earned"])
		self.assertFalse(out["night"]["still_possible"])

	def test_leaving_before_the_night_window_earns_nothing(self):
		"""07:30 shift end plus the hour: out at 08:00 is not enough."""
		out = _green(ABLE_BOTH, NIGHT_START, NIGHT_END,
		             rows(DAY + " 20:25:00", NEXT + " 08:00:00"), DAY)
		self.assertFalse(out["night"]["earned"])

	def test_without_the_day_the_same_departure_could_never_be_earned(self):
		"""Pins the trap itself, so nobody re-introduces it.

		Read without `day`, the 08:40 departure is minute 520 against an `after`
		of 1950 - unreachable by thirteen hours.
		"""
		out = _green(ABLE_BOTH, NIGHT_START, NIGHT_END,
		             rows(DAY + " 20:25:00", NEXT + " 08:40:00"))
		self.assertFalse(out["night"]["earned"])

	def test_the_morning_green_still_works_on_a_night_shift(self):
		"""Two hours before 20:30 is 18:20 - MORNING_GREEN_EARLY_MINUTES is 120."""
		out = _green(ABLE_BOTH, NIGHT_START, NIGHT_END, rows(DAY + " 18:20:00"), DAY)
		self.assertTrue(out["morning"]["earned"])

	def test_a_day_shift_is_unchanged(self):
		out = _green(ABLE_BOTH, DAY_START, DAY_END,
		             rows(DAY + " 07:20:00", DAY + " 19:40:00"), DAY)
		self.assertTrue(out["morning"]["earned"])
		self.assertTrue(out["night"]["earned"])


class TestTheLadder(unittest.TestCase):
	"""The consumer that gave up outright: `length = end - start` was -780."""

	def test_a_night_shift_now_has_a_ladder(self):
		got = _ladder(RULE_SET, NIGHT_START, NIGHT_END, NIGHT_START, False)
		self.assertIsNotNone(got)
		self.assertTrue(len(got) > 0)

	def test_the_old_numbers_gave_no_ladder_at_all(self):
		"""What the employee actually saw: nothing. 450 - 1230 is -780."""
		self.assertIsNone(_ladder(RULE_SET, 1230, 450, 1230, False))

	def test_a_zero_length_shift_still_has_no_ladder(self):
		self.assertIsNone(_ladder(RULE_SET, 600, 600, 600, False))

	def test_a_day_shift_ladder_is_unchanged(self):
		self.assertIsNotNone(_ladder(RULE_SET, DAY_START, DAY_END, DAY_START, False))


if __name__ == "__main__":
	unittest.main()
