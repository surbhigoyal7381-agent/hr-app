"""ALV-679: a night shift has a length, and it is judged on the punches' own clock.

`NOIDA - 8:30 PM - 7:30 AM` read as end 450 against start 1230, so the engine held
every such day with "the shift has no length" and `punch_fix._engine_must_agree`
then refused every approval. The fix is in `payroll_rules_apply.prepare()`: a shift
that ends before it starts has its end run on past 1440, the same clock
`punch_minutes` puts a next-morning punch on (07:30 reads as 1890).

These need no site and no rows. The database is stood in for at the four places
`prepare` / `judge` / `evaluate_attendance` / `breaks_by_day` touch it; everything
else - the real `prepare`, the real `judge`, the real `evaluate_day` - runs as written.
The Shift Type rows are shaped as the database returns them (Time fields as timedelta).
"""

import unittest
from datetime import date, datetime, timedelta
from unittest import mock

import frappe

from alvoraa_portal import payroll_rules_apply as apply
from alvoraa_portal.payroll_rules import (
	OVERTIME_BASIS_AFTER_SHIFT,
	OVERTIME_BASIS_PERCENT_OF_SHIFT,
	evaluate_day,
	punch_minutes,
)
from alvoraa_portal.tests.test_payroll_rules import DTC_SLABS

DAY = date(2026, 11, 1)
NIGHT = "NOIDA - 8:30 PM - 7:30 AM"
OFFICE = "Office - 9:30 AM - 6:30 PM"
BROKEN = "Zero length"
MIDNIGHT = "Evening - 4 PM - 12 AM"


def hm(hours, minutes=0):
	return timedelta(hours=hours, minutes=minutes)


SHIFT_ROWS = [
	frappe._dict(name=NIGHT, start_time=hm(20, 30), end_time=hm(7, 30),
	             enable_late_entry_marking=0, late_entry_grace_period=0),
	frappe._dict(name=OFFICE, start_time=hm(9, 30), end_time=hm(18, 30),
	             enable_late_entry_marking=0, late_entry_grace_period=0),
	# Ends exactly at midnight: `prepare()` wraps its end from 0 to exactly 1440.
	frappe._dict(name=MIDNIGHT, start_time=hm(16), end_time=hm(0),
	             enable_late_entry_marking=0, late_entry_grace_period=0),
	# Frappe's Shift Type refuses start == end, so this can only exist by a direct
	# database edit. It is here to prove the "no length" guard still catches it.
	frappe._dict(name=BROKEN, start_time=hm(10), end_time=hm(10),
	             enable_late_entry_marking=0, late_entry_grace_period=0),
]


def rule_set(**extra):
	values = dict(
		special_day_holiday_list=None, slabs=DTC_SLABS, grace_minutes=6,
		special_day_multiplier=2, late_window_from=None, late_window_to=None,
		late_window_extra_quarters=0, late_window_employee_field="",
		double_deduction_field="", green_eligibility_field="", leave_classes=[],
		categories=[], leave_class_field="", category_field="", leave_threshold_days=0,
		night_green_for_everyone=1, break_allowance_minutes=30,
		# Overtime from one hour after the shift's own end: a quarter of a day.
		overtime_band_basis=OVERTIME_BASIS_AFTER_SHIFT,
		overtime_bands=[frappe._dict(after_shift_minutes=60, total_quarters=1)],
	)
	values.update(extra)
	return frappe._dict(values)


def at(hours, minutes=0, next_day=False):
	return datetime(2026, 11, 2 if next_day else 1, hours, minutes)


def shift_numbers(special=False, rs=None):
	def get_all(doctype, *a, **k):
		if doctype == "Shift Type":
			return SHIFT_ROWS
		return [DAY] if doctype == "Holiday" else []

	with mock.patch.object(frappe, "get_all", side_effect=get_all), \
	     mock.patch.object(apply, "_green_windows", return_value={}), \
	     mock.patch.object(apply, "_overtime_windows", return_value={}):
		return apply.prepare(rule_set(special_day_holiday_list="Special" if special else None, **(rs or {})))


def verdict(shift_name, first_in, last_out, confirmed_out=None, special=False, rs=None, emp=None):
	"""The real `judge` on a day whose punches are `first_in` .. `last_out`.
	With `confirmed_out` ("07:30:00") the day has ONE punch and HR confirmed the
	leaving time, as the Attendance form stores it: a plain Time."""
	ctx = shift_numbers(special, rs)
	one_punch = confirmed_out is not None
	times = [first_in] if one_punch else [first_in, last_out]
	minutes = punch_minutes(times, day=DAY)
	punches = (minutes[0], None if one_punch else minutes[-1], len(minutes), [], False, False)
	att = frappe._dict(name="ATT-TEST", employee="EMP-TEST", attendance_date=DAY,
	                   status="Present", shift=shift_name)
	if one_punch:
		att.update(alvoraa_held_confirmed=1, alvoraa_confirmed_out_time=confirmed_out)
	emp = emp or {}  # the Employee fields the rule set names, as the database returns them
	db = mock.Mock()
	db.get_value.return_value = frappe._dict(emp)
	with mock.patch.object(apply, "_punches", return_value=punches), \
	     mock.patch.object(frappe, "db", db, create=True), \
	     mock.patch.object(frappe, "get_meta", return_value=mock.Mock(has_field=lambda f: f in emp)):
		return apply.judge(att, ctx), ctx


class TestNightShiftIsMeasured(unittest.TestCase):

	def test_the_night_shift_has_a_length_on_the_punch_clock(self):
		"""07:30 next morning is minute 1890 on the punch clock; the shift end must be too."""
		start, end, _ = shift_numbers()["shifts"][NIGHT]
		self.assertEqual((start, end), (1230, 1890))
		self.assertEqual(punch_minutes([at(7, 30, next_day=True)], day=DAY), [1890])

	def test_a_night_shift_is_judged_not_held(self):
		"""Full night, 20:30 to 07:30: 100%, no quarters off, not held."""
		v, _ = verdict(NIGHT, at(20, 30), at(7, 30, next_day=True))
		self.assertFalse(v.held, v.reasons)
		self.assertEqual(v.attendance_percent, 100.0)
		self.assertEqual(v.slab_quarters, 0)
		self.assertNotIn("no length", " ".join(v.reasons))

	def test_a_short_night_is_measured_against_eleven_hours(self):
		"""20:30 to 02:30 is 360 of 660 minutes = 54.5%, which the slab table prices at 2 quarters."""
		v, _ = verdict(NIGHT, at(20, 30), at(2, 30, next_day=True))
		self.assertFalse(v.held, v.reasons)
		self.assertAlmostEqual(v.attendance_percent, 54.55, places=1)
		self.assertEqual(v.slab_quarters, 2)
		self.assertTrue(v.early_departure)

	def test_leaving_at_shift_end_is_not_early_and_earns_no_night_green_or_overtime(self):
		"""THE TRAP. Mending only the span left shift_end at 450 against a punch at 1890:
		nobody could be early, and every night earned the green and overtime."""
		v, _ = verdict(NIGHT, at(20, 30), at(7, 30, next_day=True))
		self.assertFalse(v.early_departure)
		self.assertEqual(v.greens, 0)
		self.assertEqual(v.overtime_quarters, 0)

	def test_staying_an_hour_past_the_end_does_earn_them(self):
		"""The other side of the trap: the green and the overtime are still reachable."""
		v, _ = verdict(NIGHT, at(20, 30), at(8, 30, next_day=True))
		self.assertEqual(v.greens, 1)
		self.assertEqual(v.overtime_quarters, 1)


class TestOtherShiftsAreUntouched(unittest.TestCase):

	def test_a_day_shift_keeps_its_exact_numbers_and_verdict(self):
		v, ctx = verdict(OFFICE, at(9, 30), at(18, 30))
		self.assertEqual(ctx["shifts"][OFFICE], (570, 1110, None))
		flags = apply._employee_flags  # the same flags `judge` hands the engine
		with mock.patch.object(frappe, "get_meta", return_value=mock.Mock(has_field=lambda f: False)):
			expected = evaluate_day(
				shift_start=570, shift_end=1110, first_in=570, last_out=1110, punch_count=2,
				marked_absent=False, marked_on_leave=False, confirmed_out=None,
				slabs=ctx["slabs"], is_special_day=False, special_day_multiplier=2,
				late_window_from=None, late_window_to=None, late_window_extra_quarters=0,
				half_day_leave=False, other_half_regularised=False,
				shift_hours_only=False, break_gaps=[],
				overtime_bands=ctx["overtime_bands"],
				overtime_next_band_percent=ctx["overtime_next_percent"],
				overtime_band_basis=ctx["overtime_basis"],
				typed_first_in=False, typed_last_out=False,
				**flags("EMP-TEST", DAY, ctx, shift_grace=None))
		self.assertEqual(vars(v), vars(expected))
		self.assertEqual((v.attendance_percent, v.held, v.early_departure), (100.0, False, False))

	def test_a_shift_with_no_length_is_still_held(self):
		"""start == end must not become a 24-hour shift: `<`, not `<=`."""
		v, ctx = verdict(BROKEN, at(10), at(18))
		self.assertEqual(ctx["shifts"][BROKEN][:2], (600, 600))
		self.assertTrue(v.held)
		self.assertIn("the shift has no length", " ".join(v.reasons))


class TestWhereTheFixIsFelt(unittest.TestCase):

	def test_the_engine_no_longer_holds_a_night_shift_day_so_an_approval_can_pass(self):
		"""Asserts what `_engine_must_agree` reads: `evaluate_attendance` returns held=False.
		(The full approval is not run; this is the one input that refused it.)"""
		from alvoraa_portal import punch_fix

		att = frappe._dict(name="ATT-TEST", employee="EMP-TEST", attendance_date=DAY,
		                   status="Present", shift=NIGHT, company="Test Co")
		minutes = punch_minutes([at(20, 30), at(7, 30, next_day=True)], day=DAY)
		punches = (minutes[0], minutes[-1], 2, [], False, False)
		db = mock.Mock()
		db.get_value.return_value = att
		with mock.patch.object(frappe, "db", db, create=True), \
		     mock.patch.object(frappe, "get_meta", return_value=mock.Mock(has_field=lambda f: False)), \
		     mock.patch.object(frappe, "get_all", side_effect=lambda dt, *a, **k:
		                       SHIFT_ROWS if dt == "Shift Type" else []), \
		     mock.patch.object(apply, "rule_set_for", return_value=rule_set()), \
		     mock.patch.object(apply, "_green_windows", return_value={}), \
		     mock.patch.object(apply, "_overtime_windows", return_value={}), \
		     mock.patch.object(apply, "_punches", return_value=punches), \
		     mock.patch.object(apply, "write_verdict") as written:
			verdict_ = apply.evaluate_attendance("ATT-TEST")
			self.assertFalse(verdict_.held, verdict_.reasons)
			written.assert_called_once()
			# An approval that writes Present agrees with the engine: nothing is thrown.
			punch_fix._engine_must_agree(frappe._dict(name="ATT-TEST"), {"status": "Present"})

	def test_breaks_are_measured_on_a_night_shift(self):
		"""Before the fix this day fell out at `shift[1] <= shift[0]` and showed no break."""
		times = [at(20, 30), at(23, 0), at(23, 45), at(7, 30, next_day=True)]
		with mock.patch.object(apply, "rule_set_for", return_value=rule_set()), \
		     mock.patch.object(frappe, "get_all", side_effect=lambda dt, *a, **k:
		                       SHIFT_ROWS if dt == "Shift Type" else []), \
		     mock.patch.object(apply, "_green_windows", return_value={}), \
		     mock.patch.object(apply, "_overtime_windows", return_value={}), \
		     mock.patch.object(frappe, "get_meta", return_value=mock.Mock(has_field=lambda f: False)):
			allowance, out = apply.breaks_by_day(
				"EMP-TEST", "Test Co", {DAY: ("Present", NIGHT)}, {DAY: times})
		self.assertEqual(allowance, 30)
		self.assertEqual(out[DAY], {"break_state": "measured", "break_minutes": 45, "break_over": 15})


class TestHrConfirmedLeavingTime(unittest.TestCase):
	"""The blocker the architect found. `alvoraa_confirmed_out_time` is a plain Time, so
	07:30 is 450 while the night shift's end now runs to 1890."""

	def test_a_confirmed_night_shift_day_is_not_judged_1440_minutes_early(self):
		v, _ = verdict(NIGHT, at(20, 30), None, confirmed_out="07:30:00")
		self.assertFalse(v.held, v.reasons)
		self.assertFalse(v.early_departure)
		self.assertEqual(v.attendance_percent, 100.0)
		self.assertEqual(v.slab_quarters, 0)
		self.assertEqual(v.total_quarters, 0)

	def test_on_a_special_day_no_extra_day_of_pay_is_removed(self):
		v, ctx = verdict(NIGHT, at(20, 30), None, confirmed_out="07:30:00", special=True)
		self.assertIn(DAY, ctx["special_days"])
		self.assertEqual(v.total_quarters, 0)
		self.assertEqual(v.days_deducted, 0)

	def test_a_day_shift_confirmed_time_is_never_pushed_past_midnight(self):
		"""THE SECOND TRAP: the guard on `shift[1]`. A mistaken 08:00 on a 09:30-18:30 shift must
		not become 1920 (32:00). Note a typed time never earns overtime or a green in this engine
		(`typed_out`), so a bad guard shows as a wrong PERCENTAGE and wrong reasons, not as pay."""
		v, _ = verdict(OFFICE, at(9, 30), None, confirmed_out="08:00:00")
		self.assertNotEqual(v.attendance_percent, 100.0)
		# Not `assertNotIn("32:00", ...)`: since ALV-682 this line goes through `_clock`,
		# which can never print a 32nd hour, so that assertion could not fail. The
		# percentage and the early mark are what a bad guard actually moves.
		self.assertTrue(v.early_departure)

	def test_a_day_shift_confirmed_midnight_is_not_charged_as_a_zero_day(self):
		"""OFFICE + 00:00, the pair that was missing. Confirmed 00:00 stays at minute 0 unless the
		guard lets `confirmed_out == 0` through, and the day was then charged 0% and four quarters."""
		for confirmed in ("00:00:00", timedelta(0)):
			v, _ = verdict(OFFICE, at(9, 30), None, confirmed_out=confirmed)
			self.assertFalse(v.held, v.reasons)
			self.assertEqual((v.attendance_percent, v.slab_quarters, v.total_quarters), (100.0, 0, 0))
			self.assertEqual((v.greens, v.overtime_quarters), (0, 0))


# DTC's rule set as measured on the tenant on 13 Dec 2026 (told to me, not read by me).
# Overtime table: three rows at 25 / 45 / 65 percent of the shift, read from DTC by the
# coordinator on 13 Dec 2026. Quarters 1, 2, 4 as read from DTC (round 5). Round 3 used an invented
# one-row 10% table; that was wrong.
DTC = dict(
	overtime_band_basis=OVERTIME_BASIS_PERCENT_OF_SHIFT,
	overtime_bands=[frappe._dict(percent_of_shift=25.0, total_quarters=1),
	                frappe._dict(percent_of_shift=45.0, total_quarters=2),
	                frappe._dict(percent_of_shift=65.0, total_quarters=4)],
	count_shift_hours_only=1, break_allowance_minutes=40, late_quarter_after_minutes=30,
	overtime_green_rule=apply.OVERTIME_REPLACES_NIGHT_GREEN,  # measured
	night_green_for_everyone=0,  # measured; no green-eligibility field is set here, so the night green stays open
	late_window_from=None, late_window_to=None, overtime_next_band_percent=None,
	# Read from DTC (13 Dec 2026). Overtime has no eligibility field, so nobody is excluded.
	green_eligibility_field="dtc_green_eligibility", double_deduction_field="dtc_double_deduction",
)
# An employee the night green and the special-day doubling apply to, and one it does not.
ELIGIBLE = {"dtc_green_eligibility": "Night Green", "dtc_double_deduction": "Yes"}
INELIGIBLE = {"dtc_green_eligibility": "Morning Green", "dtc_double_deduction": "Yes"}


class TestUnderDtcsOwnRuleSet(unittest.TestCase):

	def test_a_worked_night_counts_shift_hours_only_of_660(self):
		"""20:30 to 07:10: 640 of 660 minutes = 96.97%, the 97.0% the architect worked by hand."""
		v, ctx = verdict(NIGHT, at(20, 30), at(7, 10, next_day=True), rs=DTC, emp=ELIGIBLE)
		self.assertTrue(ctx["shift_hours_only"])
		self.assertFalse(v.held, v.reasons)
		self.assertAlmostEqual(v.attendance_percent, 640 / 660 * 100, places=2)
		self.assertEqual((v.slab_quarters, v.reds, v.greens, v.overtime_quarters), (0, 1, 0, 0))
		self.assertTrue(v.early_departure)
		self.assertIn("Counted 640 of 660 minutes, 97.0%", " ".join(v.reasons))

	def test_70_minutes_past_the_end_is_below_the_first_overtime_band(self):
		"""08:40 is 70 minutes (10.6% of 660) past 07:30; the first band is 25% = 165 minutes.
		No overtime. The night green is NOT replaced, because there is no overtime to replace it."""
		v, _ = verdict(NIGHT, at(20, 30), at(8, 40, next_day=True), rs=DTC, emp=ELIGIBLE)
		self.assertEqual(v.attendance_percent, 100.0)
		self.assertEqual((v.overtime_quarters, v.greens), (0, 1))
		self.assertFalse(v.early_departure)

	def test_the_night_green_needs_dtcs_green_eligibility_field(self):
		"""The greens pinned above are for an employee whose `dtc_green_eligibility` is Night Green.
		One who is not eligible earns no night green, and overtime (no eligibility field) is unaffected."""
		v, _ = verdict(NIGHT, at(20, 30), at(8, 40, next_day=True), rs=DTC, emp=INELIGIBLE)
		self.assertEqual((v.overtime_quarters, v.greens), (0, 0))
		v, _ = verdict(NIGHT, at(20, 30), at(10, 15, next_day=True), rs=DTC, emp=INELIGIBLE)
		self.assertEqual((v.overtime_quarters, v.greens), (1, 0))

	def test_165_minutes_past_the_end_earns_the_first_band_and_replaces_the_green(self):
		"""10:15 = minute 2055 = shift end 1890 + 25% of 660 (165). Band 1; the green is replaced."""
		v, _ = verdict(NIGHT, at(20, 30), at(10, 15, next_day=True), rs=DTC, emp=ELIGIBLE)
		self.assertEqual((v.overtime_quarters, v.greens), (1, 0))
		v, _ = verdict(NIGHT, at(20, 30), at(10, 14, next_day=True), rs=DTC, emp=ELIGIBLE)
		self.assertEqual(v.overtime_quarters, 0)

	def test_an_hr_confirmed_0730_under_dtcs_settings_is_a_full_night(self):
		v, _ = verdict(NIGHT, at(20, 30), None, confirmed_out="07:30:00", rs=DTC, emp=ELIGIBLE)
		self.assertFalse(v.held, v.reasons)
		self.assertFalse(v.early_departure)
		self.assertEqual((v.attendance_percent, v.slab_quarters, v.total_quarters), (100.0, 0, 0))
		self.assertEqual((v.greens, v.overtime_quarters), (0, 0))

	def test_the_same_confirmed_0730_on_a_special_day_removes_no_extra_day(self):
		v, _ = verdict(NIGHT, at(20, 30), None, confirmed_out="07:30:00", special=True, rs=DTC, emp=ELIGIBLE)
		self.assertEqual((v.total_quarters, v.days_deducted), (0, 0))

	def test_a_day_shift_under_dtcs_settings_is_unchanged(self):
		# The shift tuple itself is pinned once, in TestOtherShiftsAreUntouched:
		# `prepare()` builds it from the Shift Type row alone and `shift_grace_of`
		# reads only `enable_late_entry_marking`, so it cannot vary with the rule set.
		v, _ = verdict(OFFICE, at(9, 30), at(18, 30), rs=DTC, emp=ELIGIBLE)
		self.assertEqual((v.held, v.attendance_percent, v.slab_quarters, v.early_departure),
		                 (False, 100.0, 0, False))
		v, _ = verdict(OFFICE, at(9, 30), at(17, 30), rs=DTC, emp=ELIGIBLE)  # 480 of 540 = 88.9%
		self.assertAlmostEqual(v.attendance_percent, 480 / 540 * 100, places=2)
		self.assertEqual((v.slab_quarters, v.early_departure), (1, True))

	def test_each_overtime_band_pays_its_own_quarters(self):
		"""Edges after 07:30 (660 min): 25% = 165 (10:15), 45% = 297 (12:27), 65% = 429 (14:39). Quarters 1 / 2 / 4."""
		for out, quarters in ((at(10, 15), 1), (at(12, 27), 2), (at(14, 39), 4), (at(14, 38), 2)):
			v, _ = verdict(NIGHT, at(20, 30), out.replace(day=2), rs=DTC, emp=ELIGIBLE)
			self.assertEqual(v.overtime_quarters, quarters, out)


class TestShiftEndingAtMidnight(unittest.TestCase):
	"""16:00-00:00. `prepare()` makes its end exactly 1440, so the guard must be `>=`, not `>`."""

	def test_the_shift_end_is_exactly_1440(self):
		self.assertEqual(shift_numbers()["shifts"][MIDNIGHT][:2], (960, 1440))

	def test_a_confirmed_midnight_leaving_is_a_full_day(self):
		"""Both shapes the value arrives in. A Time comes back from the database as a timedelta, and
		`timedelta(0)` is falsy: `judge()` once tested it for truthiness, so a confirmed 00:00 read as
		"never confirmed" and the day stayed held."""
		for confirmed in ("00:00:00", timedelta(0)):
			with self.subTest(confirmed=repr(confirmed)):
				v, _ = verdict(MIDNIGHT, at(16, 0), None, confirmed_out=confirmed)
				self.assertFalse(v.held, v.reasons)
				self.assertFalse(v.early_departure)
				self.assertEqual((v.attendance_percent, v.slab_quarters, v.total_quarters), (100.0, 0, 0))

	def test_a_confirmed_time_just_after_a_midnight_end_is_still_the_next_morning(self):
		"""16:00-00:00 and HR confirms 00:30. Only `shift[1] >= 1440` wraps it; with `confirmed_out == 0`
		in the clause, the midnight case alone no longer needs `>=`, so this is what pins it."""
		v, _ = verdict(MIDNIGHT, at(16, 0), None, confirmed_out="00:30:00")
		self.assertFalse(v.held, v.reasons)
		self.assertEqual((v.attendance_percent, v.slab_quarters, v.early_departure), (100.0, 0, False))


class TestTheReasonTextReadsAsAClock(unittest.TestCase):
	"""ALV-682. Putting the shift end and the confirmed time on the punches' clock
	(ALV-679, above) made three reason lines print an hour past 24: a night shift's
	07:30 is 1890, which `{0:02d}:{1:02d}` wrote as "31:30". These lines are what an
	employee reads when they query their own pay, so they must read as a clock.

	The fault is this slice's own: before ALV-679 a night-shift day stopped at the
	"no length" guard and no reason line was written at all.
	"""

	def test_the_clock_helper_names_the_day_a_time_falls_on(self):
		from alvoraa_portal.payroll_rules import _clock
		self.assertEqual(_clock(0), "00:00")
		self.assertEqual(_clock(450), "07:30")          # a day shift: unchanged
		self.assertEqual(_clock(1230), "20:30")         # the night shift's start
		self.assertEqual(_clock(1439), "23:59")         # the last minute of the day
		self.assertEqual(_clock(1440), "00:00 next morning")
		self.assertEqual(_clock(1890), "07:30 next morning")   # the night shift's end
		self.assertEqual(_clock(1890.0), "07:30 next morning")  # floats reach it too
		# A shift may be configured to end at any hour of the next day. Do not
		# promise "morning" for an afternoon.
		self.assertEqual(_clock(2160), "12:00 next day")

	def test_a_confirmed_night_leaving_time_is_told_back_as_0730(self):
		"""The line HR reads after confirming Updesh's leaving time."""
		v, _ = verdict(NIGHT, at(20, 30), None, confirmed_out="07:30:00")
		said = " ".join(v.reasons)
		self.assertIn("confirmed afterwards as 07:30 next morning", said)
		self.assertNotIn("31:30", said)

	def test_a_confirmed_time_on_an_odd_punch_night_day_reads_the_same(self):
		"""The three-punch door into the same text (ALV-351), a different line."""
		ctx = shift_numbers()
		att = frappe._dict(name="ATT-TEST", employee="EMP-TEST", attendance_date=DAY,
		                   status="Present", shift=NIGHT,
		                   alvoraa_held_confirmed=1, alvoraa_confirmed_out_time="07:30:00")
		times = [at(20, 30), at(23, 0), at(1, 0, next_day=True)]
		minutes = punch_minutes(times, day=DAY)
		punches = (minutes[0], minutes[-1], 3, [], False, False)
		db = mock.Mock()
		db.get_value.return_value = frappe._dict()
		with mock.patch.object(apply, "_punches", return_value=punches), \
		     mock.patch.object(frappe, "db", db, create=True), \
		     mock.patch.object(frappe, "get_meta", return_value=mock.Mock(has_field=lambda f: False)):
			v = apply.judge(att, ctx)
		said = " ".join(v.reasons)
		self.assertIn("confirmed afterwards as 07:30 next morning", said)
		self.assertNotIn("31:30", said)

	def test_the_counted_window_is_told_back_as_a_clock(self):
		"""DTC counts only time inside the shift, so this is the line on its night days."""
		v, _ = verdict(NIGHT, at(20, 30), at(7, 30, next_day=True),
		               rs={"count_shift_hours_only": 1})
		said = " ".join(v.reasons)
		self.assertIn("from 20:30 to 07:30 next morning", said)
		self.assertNotIn("31:30", said)

	def test_the_overtime_line_was_already_a_clock_and_is_left_alone(self):
		"""Deliberately NOT changed. This line already had its own `% 24`, so it never
		printed an hour past 24 and was not this slice's fault. Putting `_clock` here
		too would have added "next morning" to every day-shift overtime day that
		already reads correctly - `test_overtime_091` asserts the exact words. That
		it says 09:00 with no hint of which morning is a fair complaint, but it is a
		separate wording decision and Surbhi's to make, not a side effect of ALV-679."""
		v, _ = verdict(NIGHT, at(20, 30), at(9, 0, next_day=True))
		self.assertTrue(v.overtime_quarters, v.reasons)
		said = " ".join(v.reasons)
		self.assertIn("last punch 09:00", said)
		self.assertNotIn("last punch 33:00", said)

	def test_a_day_shift_says_exactly_what_it_said_before(self):
		"""The regression guard: nothing on an ordinary day may gain "next"."""
		v, _ = verdict(OFFICE, at(9, 30), at(18, 30), rs={"count_shift_hours_only": 1})
		said = " ".join(v.reasons)
		self.assertIn("from 09:30 to 18:30", said)
		self.assertNotIn("next", said)

	def test_the_clock_answers_none_for_none_so_the_report_can_share_it(self):
		"""The Daily Attendance Workings report carried its own `_clock` with no wrap, so a
		night shift's check-out printed there as "31:30" - the same fault ALV-682 fixed in the
		engine, one module away. It now calls this one. Its old copy answered None for None (a
		day with no check-out has no out time), so this one must too, or that report breaks."""
		from alvoraa_portal.payroll_rules import _clock
		self.assertIsNone(_clock(None))
		self.assertEqual(_clock(450), "07:30")
		self.assertEqual(_clock(1890), "07:30 next morning")
