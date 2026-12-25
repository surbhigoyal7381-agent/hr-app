"""A time a person typed earns no green and no overtime (ALV-492).

Surbhi's rule, 25 Nov 2026, quoted in `payroll_rules.py`: "a time a person typed
pays neither the night green nor overtime. Only a real punch supports a payment."

Until December 2026 the engine kept that promise for ONE route in and broke it
for the other:

- the held-day confirmation (`confirmed_out`) set `typed_out`, so it was refused;
- a punch inserted by an APPROVED missing-punch request is a real
  `Employee Checkin` row. Nothing in the pay engine read
  `alvoraa_fix_added_request`, so the engine could not tell it from a machine
  scan, and a typed late OUT earned the night green and overtime.

A second hole, found while reading and not in the ticket: the MORNING green had
no typed-time guard at all, by either route.

Measured on production on 1 December 2026: DTC's rule set is enabled, and three
typed-time requests exist, all approved, none since the feature was released. So
this stops money going out, rather than repairing money already paid.

What this deliberately does NOT change: the late-arrival charge, the worked
percentage, and whether the day is Held, Absent or Present. A missing-punch fix
exists so that a genuinely forgotten punch still counts as a worked day. Her
rule names green and overtime only. `test_a_typed_time_still_counts_the_day_as
_worked` pins that, so a later change cannot quietly make a typed time worth
less than a real one without a test going red.
"""

import unittest
from unittest import mock

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, nowdate

from alvoraa_portal import punch_fix
from alvoraa_portal.payroll_rules import evaluate_day
from alvoraa_portal.payroll_rules_apply import ADDED_BY_REQUEST, _punches, prepare
from alvoraa_portal.payroll_rules_apply import judge as judge_day
from alvoraa_portal.tests import test_night_shift_length_alv679 as alv679
from alvoraa_portal.tests.test_payroll_flags import _employee, _rule_set, setUpModule  # noqa: F401
from alvoraa_portal.tests.test_payroll_rules import DTC_SLABS


def hm(hours, minutes=0):
	"""A clock time as minutes from midnight, so the tests read like a roster."""
	return hours * 60 + minutes


# The common DTC shift: 10:30 to 20:30.
SHIFT_START = hm(10, 30)
SHIFT_END = hm(20, 30)

# One band, so a late OUT earns a measurable quarter. Slice 091/094's shape is
# [(value, total_quarters)] and the default basis reads the value as a clock
# time, so this is "out at or after 21:30 earns one quarter".
BANDS = ((hm(21, 30), 1),)


def judge(**kwargs):
	"""`evaluate_day` with a shift, DTC's slabs and a night green configured.

	THE SLABS ARE NOT OPTIONAL, and leaving them out cost a test round. Without a
	slab row covering the day's percentage the engine answers "Held: no slab row
	covers 100.0%. The rule set has a gap and cannot judge this day." and returns
	BEFORE the greens block. Every green then reads 0 whatever the times were, so
	a test that says "this earns no green" passes for the wrong reason and a test
	that says "this earns one" fails. First written without them: 7 of 16 red.
	"""
	args = dict(
		shift_start=SHIFT_START,
		shift_end=SHIFT_END,
		punch_count=2,
		slabs=DTC_SLABS,
		night_green_eligible=True,
		morning_green_eligible=True,
	)
	args.update(kwargs)
	return evaluate_day(**args)


class ATypedTimeEarnsNoGreenAndNoOvertime(FrappeTestCase):
	"""The judgment half. No database: `evaluate_day` is pure."""

	def test_a_typed_last_out_earns_no_night_green(self):
		"""Out at 21:40, over an hour after the 20:30 shift end. A real punch
		earns the night green; the same time typed earns nothing."""
		punched = judge(first_in=hm(10, 30), last_out=hm(21, 40))
		typed = judge(first_in=hm(10, 30), last_out=hm(21, 40), typed_last_out=True)

		self.assertEqual(punched.greens, 1)
		self.assertEqual(typed.greens, 0)
		self.assertIn("No night green: the leaving time was confirmed by a person",
		              " ".join(typed.reasons))

	def test_a_typed_last_out_earns_no_overtime(self):
		punched = judge(first_in=hm(10, 30), last_out=hm(21, 40), overtime_bands=BANDS)
		typed = judge(first_in=hm(10, 30), last_out=hm(21, 40), overtime_bands=BANDS,
		              typed_last_out=True)

		self.assertGreater(punched.overtime_quarters, 0)
		self.assertEqual(typed.overtime_quarters, 0)

	def test_a_typed_first_in_earns_no_morning_green(self):
		"""The hole that was in neither the ticket nor the old code: the morning
		green had no typed guard of any kind."""
		punched = judge(first_in=hm(8, 0), last_out=hm(20, 30))
		typed = judge(first_in=hm(8, 0), last_out=hm(20, 30), typed_first_in=True)

		self.assertEqual(punched.greens, 1)
		self.assertEqual(typed.greens, 0)
		self.assertIn("No morning green: the arrival time was typed by a person",
		              " ".join(typed.reasons))

	def test_both_ends_typed_earns_neither_green(self):
		"""In early AND out late, both typed. Two greens become none."""
		punched = judge(first_in=hm(8, 0), last_out=hm(21, 40))
		typed = judge(first_in=hm(8, 0), last_out=hm(21, 40),
		              typed_first_in=True, typed_last_out=True)

		self.assertEqual(punched.greens, 2)
		self.assertEqual(typed.greens, 0)

	def test_a_typed_in_does_not_stop_the_night_green(self):
		"""The two ends are judged separately. Somebody who forgot to punch IN
		and really did punch OUT late still earns the late green."""
		v = judge(first_in=hm(8, 0), last_out=hm(21, 40), typed_first_in=True)
		self.assertEqual(v.greens, 1)
		self.assertIn("Night green", " ".join(v.reasons))

	def test_a_typed_out_does_not_stop_the_morning_green(self):
		v = judge(first_in=hm(8, 0), last_out=hm(21, 40), typed_last_out=True)
		self.assertEqual(v.greens, 1)
		self.assertIn("Morning green", " ".join(v.reasons))

	def test_a_typed_time_still_counts_the_day_as_worked(self):
		"""HER RULE, AND ITS LIMIT. A typed time earns nothing EXTRA. It is not
		worth less than a real punch for the day itself.

		Same times, typed and punched: the same attendance percentage, the same
		slab quarters, the same late arrival, the same held and absent answers.
		If a later change decides a typed time should also cost the day, this
		test goes red and somebody has to say so out loud."""
		punched = judge(first_in=hm(11, 30), last_out=hm(17, 42), grace_minutes=6)
		typed = judge(first_in=hm(11, 30), last_out=hm(17, 42), grace_minutes=6,
		              typed_first_in=True, typed_last_out=True)

		# A real charge on both sides, so the comparison is not 0 == 0.
		self.assertGreater(punched.slab_quarters, 0)
		self.assertFalse(punched.held)
		self.assertEqual(punched.attendance_percent, typed.attendance_percent)
		self.assertEqual(punched.slab_quarters, typed.slab_quarters)
		self.assertEqual(punched.reds, typed.reds)
		self.assertEqual(punched.late_arrival, typed.late_arrival)
		self.assertEqual(punched.early_departure, typed.early_departure)
		self.assertEqual(punched.held, typed.held)

	def test_the_held_day_confirmation_still_behaves_exactly_as_before(self):
		"""`confirmed_out` was the one route the old code did refuse. ALV-492
		must not have changed it."""
		v = judge(first_in=hm(10, 30), last_out=None, punch_count=1,
		          confirmed_out=hm(21, 40), overtime_bands=BANDS)
		self.assertEqual(v.greens, 0)
		self.assertEqual(v.overtime_quarters, 0)
		self.assertIn("confirmed by a person", " ".join(v.reasons))

	def test_nothing_moves_when_neither_end_is_typed(self):
		"""The defaults are the old behaviour, which is what keeps every other
		suite green."""
		explicit = judge(first_in=hm(8, 0), last_out=hm(21, 40),
		                 typed_first_in=False, typed_last_out=False,
		                 overtime_bands=BANDS)
		default = judge(first_in=hm(8, 0), last_out=hm(21, 40), overtime_bands=BANDS)
		# Assert the day is actually EARNING something first. Comparing two
		# identical calls passes whatever the engine does, including when a
		# misconfigured day is held and every number is 0 - which is how the
		# first version of this file fooled itself.
		self.assertEqual(default.greens, 2)
		self.assertGreater(default.overtime_quarters, 0)
		self.assertEqual(explicit.greens, default.greens)
		self.assertEqual(explicit.overtime_quarters, default.overtime_quarters)
		self.assertEqual(explicit.reasons, default.reasons)


class TheEngineReadsWhichPunchWasTyped(FrappeTestCase):
	"""The reading half: `_punches` must report the right end of the day.

	Runs on an empty site: `setUp` installs punch_fix's own Custom Fields if the
	site has never had them, because the reader is guarded on the column and
	would otherwise report False and prove nothing.
	"""

	def setUp(self):
		# Her rule (ALV-470): a test must run on an empty site. The field is
		# created by punch_fix's after_migrate, which a freshly built test site
		# may never have run.
		if not frappe.db.has_column("Employee Checkin", ADDED_BY_REQUEST):
			punch_fix.after_migrate()
			# Creating a Custom Field runs ALTER TABLE, which commits in MariaDB.
			# Say so rather than leave a surprise for the next file in the shard.
			frappe.db.commit()
		self.emp = _employee("Permanent")
		self.day = getdate(add_days(nowdate(), -9))

	def _punch(self, when, added_request=None):
		"""One check-in at "HH:MM:SS" on `self.day`, optionally marked as added
		by a request - the one thing that distinguishes a typed punch."""
		doc = frappe.get_doc({"doctype": "Employee Checkin", "employee": self.emp,
		                      "time": "{0} {1}".format(self.day, when),
		                      "log_type": ""})
		doc.insert(ignore_permissions=True)
		if added_request:
			frappe.db.set_value("Employee Checkin", doc.name, ADDED_BY_REQUEST,
			                    added_request, update_modified=False)
		return doc.name

	def test_two_machine_punches_are_not_typed_at_either_end(self):
		self._punch("10:30:00")
		self._punch("20:30:00")
		self.assertEqual(_punches(self.emp, self.day)[4:], (False, False))

	def test_an_added_last_punch_is_reported_as_a_typed_out(self):
		self._punch("10:30:00")
		self._punch("21:40:00", added_request="ALV492-FAKE-REQ")
		first_in, last_out, count, _gaps, typed_in, typed_out = _punches(self.emp, self.day)
		self.assertEqual((first_in, last_out, count), (hm(10, 30), hm(21, 40), 2))
		self.assertFalse(typed_in)
		self.assertTrue(typed_out)

	def test_an_added_first_punch_is_reported_as_a_typed_in(self):
		self._punch("08:00:00", added_request="ALV492-FAKE-REQ")
		self._punch("20:30:00")
		self.assertEqual(_punches(self.emp, self.day)[4:], (True, False))

	def test_both_ends_added_is_reported_as_both(self):
		self._punch("08:00:00", added_request="ALV492-FAKE-REQ")
		self._punch("21:40:00", added_request="ALV492-FAKE-REQ")
		self.assertEqual(_punches(self.emp, self.day)[4:], (True, True))

	def test_an_added_punch_in_the_MIDDLE_of_the_day_changes_nothing(self):
		"""Only the two ends feed a pay decision, which is why the reader
		reports two booleans and not a list."""
		self._punch("10:30:00")
		self._punch("14:00:00", added_request="ALV492-FAKE-REQ")
		self._punch("20:30:00")
		self.assertEqual(_punches(self.emp, self.day)[4:], (False, False))

	def test_a_repeat_scan_after_the_typed_punch_does_not_hide_it(self):
		"""THE CASE THE FOLD EXISTS FOR, and the reason the flags are read from
		rows rather than from the row that happens to be last.

		A typed OUT at 21:40, then the reader fires again at 21:40:30. The
		engine folds the repeat and counts the FIRST of the pair - the typed one
		- so the day's last counted punch is typed, even though the last ROW in
		the table is a machine scan."""
		self._punch("10:30:00")
		self._punch("21:40:00", added_request="ALV492-FAKE-REQ")
		self._punch("21:40:30")
		first_in, last_out, count, _gaps, typed_in, typed_out = _punches(self.emp, self.day)
		self.assertEqual(count, 2)  # the repeat was folded away
		self.assertEqual(last_out, hm(21, 40))
		self.assertFalse(typed_in)
		self.assertTrue(typed_out)

	def test_a_day_with_no_punches_reports_neither_end_typed(self):
		self.assertEqual(_punches(self.emp, self.day), (None, None, 0, [], False, False))


# ── ALV-823: the company ticks "Judge corrected days like any other day" ─────


class WithTheTickOnATypedTimeEarns(FrappeTestCase):
	"""The same times as above, with `typed_times_count`. The tick off is every
	test above this line, which did not change."""

	def test_alv823_a_typed_out_earns_night_green_and_overtime(self):
		v = judge(first_in=hm(10, 30), last_out=hm(21, 40), overtime_bands=BANDS,
		          typed_last_out=True, typed_times_count=True)
		said = " ".join(v.reasons)
		self.assertEqual((v.greens, v.overtime_quarters), (1, 1), said)
		self.assertIn("The leaving time was entered by a person, not punched. It counts like a punch.", said)
		self.assertNotIn("No night green", said)

	def test_alv823_a_typed_in_earns_the_morning_green(self):
		v = judge(first_in=hm(8, 0), last_out=hm(20, 30), typed_first_in=True, typed_times_count=True)
		said = " ".join(v.reasons)
		self.assertEqual(v.greens, 1, said)
		self.assertIn("The arrival time was entered by a person, not punched. It counts like a punch.", said)

	def test_alv823_both_typed_earns_two_greens_and_says_so_once(self):
		v = judge(first_in=hm(8, 0), last_out=hm(21, 40), typed_first_in=True,
		          typed_last_out=True, typed_times_count=True)
		self.assertEqual(v.greens, 2)
		self.assertEqual(sum("entered by a person" in r for r in v.reasons), 1, v.reasons)
		self.assertIn("They count like punches.", " ".join(v.reasons))

	def test_alv823_the_tick_gives_nobody_eligibility(self):
		v = judge(first_in=hm(10, 30), last_out=hm(21, 40), overtime_bands=BANDS,
		          night_green_eligible=False, overtime_eligible=False,
		          typed_last_out=True, typed_times_count=True)
		self.assertEqual((v.greens, v.overtime_quarters), (0, 0))
		self.assertIn("No overtime: this employee is not marked eligible", " ".join(v.reasons))

	def test_alv823_a_held_day_confirmed_time_earns(self):
		v = judge(first_in=hm(10, 30), last_out=None, punch_count=1, confirmed_out=hm(21, 40),
		          overtime_bands=BANDS, typed_times_count=True)
		self.assertEqual((v.greens, v.overtime_quarters), (1, 1), v.reasons)

	def test_alv823_a_refused_confirmed_time_sets_the_day_and_pays_nothing(self):
		day = dict(first_in=hm(10, 30), last_out=None, punch_count=1,
		           confirmed_out=hm(21, 40), overtime_bands=BANDS)
		paid = judge(typed_times_count=True, **day)
		refused = judge(typed_times_count=True, confirmed_out_can_earn=False, **day)
		said = " ".join(refused.reasons)
		self.assertEqual((refused.greens, refused.overtime_quarters), (0, 0), said)
		self.assertEqual((refused.held, refused.attendance_percent), (False, paid.attendance_percent))
		self.assertIn("No night green and no overtime from the confirmed leaving time 21:40", said)
		# Said once, and not also as if the tick were off.
		self.assertNotIn("No night green: the leaving time", said)
		self.assertNotIn("counts like a punch", said)

	def test_alv823_with_the_tick_off_the_guard_changes_nothing(self):
		day = dict(first_in=hm(10, 30), last_out=None, punch_count=1,
		           confirmed_out=hm(21, 40), overtime_bands=BANDS)
		self.assertEqual(vars(judge(**day)), vars(judge(confirmed_out_can_earn=False, **day)))


LATE = "Store - 10:30 AM - 8:30 PM"


def _with_windows(row):
	"""A Shift Type row with four hours of punch window on each side."""
	return frappe._dict(row, begin_check_in_before_shift_start_time=240,
	                    allow_check_out_after_shift_end_time=240)


GUARD_SHIFTS = [_with_windows(r) for r in alv679.SHIFT_ROWS] + [_with_windows(frappe._dict(
	name=LATE, start_time=alv679.hm(10, 30), end_time=alv679.hm(20, 30),
	enable_late_entry_marking=0, late_entry_grace_period=0))]


class TheGuardOnAConfirmedOutTime(unittest.TestCase):
	"""The real `prepare` and `judge`, one machine punch in and HR's Confirmed
	Out Time, with the tick on. No site and no rows, as in ALV-679."""

	def confirmed(self, shift, came_in, out, tick=1):
		with mock.patch.object(alv679, "SHIFT_ROWS", GUARD_SHIFTS):
			v, _ = alv679.verdict(shift, came_in, None, confirmed_out=out,
			                      rs={"judge_typed_times_like_punches": tick})
		return v

	def pays_nothing(self, v):
		said = " ".join(v.reasons)
		self.assertEqual((v.greens, v.overtime_quarters), (0, 0), said)
		self.assertFalse(v.held, said)
		self.assertIn("it is outside the shift's punch window", said)

	def test_alv823_a_time_inside_the_window_earns(self):
		v = self.confirmed(LATE, alv679.at(10, 30), "22:00:00")
		self.assertEqual((v.greens, v.overtime_quarters), (1, 1), v.reasons)

	def test_alv823_the_same_time_earns_nothing_with_the_tick_off(self):
		v = self.confirmed(LATE, alv679.at(10, 30), "22:00:00", tick=0)
		self.assertEqual((v.greens, v.overtime_quarters), (0, 0))

	def test_alv823_midnight_on_a_day_shift_never_pays(self):
		"""00:00 is inside this shift's window (to 00:30), so only its own rule stops it."""
		self.pays_nothing(self.confirmed(LATE, alv679.at(10, 30), "00:00:00"))

	def test_alv823_a_night_time_typed_just_before_the_start_never_pays(self):
		"""20:00 on a 20:30 to 07:30 night is read as 20:00 the NEXT evening."""
		self.pays_nothing(self.confirmed(alv679.NIGHT, alv679.at(20, 30), "20:00:00"))

	def test_alv823_a_time_past_the_window_on_a_day_shift_never_pays(self):
		"""09:30 to 18:30 with four hours after: the window closes at 22:30."""
		self.pays_nothing(self.confirmed(alv679.OFFICE, alv679.at(9, 30), "22:31:00"))

	def test_alv823_a_real_late_finish_on_a_night_shift_earns(self):
		v = self.confirmed(alv679.NIGHT, alv679.at(20, 30), "08:45:00")
		self.assertEqual((v.greens, v.overtime_quarters), (1, 1), v.reasons)

	def test_alv823_after_midnight_on_a_shift_ending_at_midnight_earns(self):
		v = self.confirmed(alv679.MIDNIGHT, alv679.at(16), "01:15:00")
		self.assertEqual((v.greens, v.overtime_quarters), (1, 1), v.reasons)


class TheTickOnARealRuleSet(FrappeTestCase):
	"""One pass with real records: the new field on the rule set, the marked
	punch, and the two window fields read from a real Shift Type."""

	SHIFT = "ALV823 Window 10:30"

	def setUp(self):
		if not frappe.db.has_column("Employee Checkin", ADDED_BY_REQUEST):
			punch_fix.after_migrate()
			frappe.db.commit()
		if not frappe.db.exists("Shift Type", self.SHIFT):
			frappe.get_doc({"doctype": "Shift Type", "__newname": self.SHIFT,
			                "start_time": "10:30:00", "end_time": "20:30:00",
			                "begin_check_in_before_shift_start_time": 60,
			                "allow_check_out_after_shift_end_time": 120}
			               ).insert(ignore_permissions=True)
		self.emp = _employee("Permanent")
		self.day = getdate(add_days(nowdate(), -9))

	def _punch(self, when, added=False):
		doc = frappe.get_doc({"doctype": "Employee Checkin", "employee": self.emp,
		                      "time": "{0} {1}".format(self.day, when), "log_type": ""})
		doc.insert(ignore_permissions=True)
		if added:
			frappe.db.set_value("Employee Checkin", doc.name, ADDED_BY_REQUEST,
			                    "ALV823-FAKE-REQ", update_modified=False)

	def _judge(self, tick, **extra):
		rs = _rule_set(night_green_for_everyone=1, judge_typed_times_like_punches=tick)
		att = frappe._dict(employee=self.emp, attendance_date=self.day, status="Present",
		                   shift=self.SHIFT, **extra)
		return judge_day(att, prepare(rs, self.day, self.day))

	def test_alv823_an_added_punch_earns_only_when_ticked(self):
		self._punch("10:30:00")
		self._punch("21:40:00", added=True)
		self.assertEqual(self._judge(0).greens, 0)
		self.assertEqual(self._judge(1).greens, 1)

	def test_alv823_the_window_comes_from_the_shift_type(self):
		"""The window closes at 22:30: 20:30 plus 120 minutes."""
		self._punch("10:30:00")
		for out, greens in (("22:30:00", 1), ("22:31:00", 0)):
			with self.subTest(out=out):
				v = self._judge(1, alvoraa_held_confirmed=1, alvoraa_confirmed_out_time=out)
				self.assertEqual(v.greens, greens, v.reasons)
