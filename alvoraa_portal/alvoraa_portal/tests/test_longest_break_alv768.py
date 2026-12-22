"""ALV-768: a gap too long to be a break is not charged as one.

An app tap three minutes after a machine scan makes four punches, and the gap
between the second and the third read as a ten-hour break: "Counted 40 of 600
minutes, 6.7%", four quarters lost on a full day. The rule set now carries a
"Longest Break" (default 180 minutes); a longer gap is left out and the day is
left out of the break total.

EVERY DAY HERE IS MADE UP. No real person's attendance is in this file.
"""

import unittest

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal.payroll_rules import break_gaps, collapse_duplicate_punches, evaluate_day
from alvoraa_portal.tests.test_payroll_rules import DTC_SLABS
from alvoraa_portal.tests.test_shift_hours_alv326 import mins

ALLOWANCE = 40
LONGEST = 180
SHIFT = "10:30-20:30"


def day(punches, longest=LONGEST, **extra):
	"""One day through the engine as `judge` hands it over: shift hours only, 40 minutes of break
	allowed, and the gaps read from the punches (not yet cut by the limit - the engine does that)."""
	start, end = (mins(t) for t in SHIFT.split("-"))
	p = collapse_duplicate_punches([mins(t) for t in punches.split()])
	args = dict(
		shift_start=start, shift_end=end, first_in=p[0], last_out=p[-1], punch_count=len(p),
		grace_minutes=6, slabs=DTC_SLABS, shift_hours_only=True,
		break_allowance_minutes=ALLOWANCE, break_gaps=break_gaps(p), longest_break_minutes=longest)
	args.update(extra)
	return evaluate_day(**args)


class TestFalseBreak(unittest.TestCase):

	def test_alv768_shape_a_machine_then_phone_in_the_morning_then_an_added_exit(self):
		"""09:48 machine, 09:51 phone, 20:35 machine, 20:40 added by the manager."""
		v = day("09:48 09:51 20:35 20:40")
		self.assertEqual(v.attendance_percent, 100.0)
		self.assertEqual(v.slab_quarters, 0)

	def test_alv768_shape_b_a_pair_at_each_end_of_the_day(self):
		"""Machine and phone in the morning AND phone and machine in the evening, 3 to 7 minutes apart."""
		v = day("09:48 09:55 20:31 20:34")
		self.assertEqual(v.attendance_percent, 100.0)
		self.assertEqual(v.slab_quarters, 0)

	def test_alv768_a_stray_tap_in_the_middle_of_the_day(self):
		v = day("10:25 11:04 20:31 20:35")
		self.assertEqual(v.attendance_percent, 100.0)

	def test_alv768_the_old_behaviour_with_no_limit_is_unchanged(self):
		"""0 is how a site not yet migrated reads: every gap is a break, exactly as before."""
		v = day("09:48 09:51 20:35 20:40", longest=0)
		self.assertAlmostEqual(v.attendance_percent, 40 / 600 * 100, places=1)

	def test_alv768_a_real_sixty_minute_break_is_still_charged_beyond_the_allowance(self):
		v = day("10:30 13:00 14:00 20:35")
		self.assertAlmostEqual(v.attendance_percent, 580 / 600 * 100, places=1)
		self.assertTrue(any("Breaks: 60 minutes" in r for r in v.reasons), v.reasons)

	def test_alv768_a_gap_exactly_at_the_limit_is_a_break_and_one_minute_over_is_not(self):
		at = day("10:30 13:00 16:00 20:35")           # 180 minutes
		over = day("10:30 13:00 16:01 20:35")         # 181 minutes
		self.assertAlmostEqual(at.attendance_percent, 460 / 600 * 100, places=1)
		self.assertEqual(over.attendance_percent, 100.0)

	def test_alv768_a_rule_set_with_another_limit_behaves_differently(self):
		punches = "10:30 13:00 15:30 20:35"             # a 150 minute gap
		self.assertAlmostEqual(day(punches, longest=180).attendance_percent, 490 / 600 * 100, places=1)
		self.assertEqual(day(punches, longest=120).attendance_percent, 100.0)

	def test_alv768_the_reason_names_the_gap_and_the_limit(self):
		v = day("09:48 09:51 20:35 20:40")
		line = [r for r in v.reasons if "not counted as a break" in r]
		self.assertEqual(len(line), 1, v.reasons)
		self.assertEqual(
			line[0], "A gap of 644 minutes between punches (09:51 to 20:35) is longer than the "
			"180 minute limit, so it is not counted as a break.")
		self.assertNotIn("paid from", line[0])

	def test_alv768_no_reason_line_when_every_gap_is_a_real_break(self):
		v = day("10:30 13:00 14:00 20:35")
		self.assertFalse(any("not counted as a break" in r for r in v.reasons), v.reasons)

	def test_alv768_an_odd_count_is_still_held(self):
		self.assertTrue(day("09:48 09:51 20:35").held)

	def test_alv768_no_break_rule_means_nothing_is_said(self):
		v = day("09:48 09:51 20:35 20:40", break_allowance_minutes=0)
		self.assertFalse(any("not counted as a break" in r for r in v.reasons), v.reasons)

	def test_alv768_break_gaps_cuts_the_same_way_for_the_screens(self):
		"""The on-screen break and the day-marks ladder call `break_gaps` with the limit."""
		p = [588, 591, 1235, 1240]
		self.assertEqual(break_gaps(p), [(591, 1235)])
		self.assertEqual(break_gaps(p, 180), [])
		self.assertEqual(break_gaps([630, 780, 840, 1235], 180), [(780, 840)])

	def test_alv768_a_half_day_leave_day_reads_the_limit_too(self):
		v = day("10:30 13:00 17:00 20:35", half_day_leave=True)
		self.assertTrue(any("not counted as a break" in r for r in v.reasons), v.reasons)


def rule_set(**fields):
	args = {"doctype": "Alvoraa Payroll Rule Set", "company": "ALV768 Co", "grace_minutes": 6,
	        "free_reds_per_month": 2, "special_day_multiplier": 2, "leave_threshold_days": 15,
	        "accrual_month_days": 30, "count_shift_hours_only": 1, "break_allowance_minutes": 40,
	        "slabs": [{"percent_from": 0, "percent_to": 50, "quarters_off": 2, "raises_red": 0},
	                  {"percent_from": 50, "percent_to": 90, "quarters_off": 1, "raises_red": 0},
	                  {"percent_from": 90, "percent_to": 100, "quarters_off": 0, "raises_red": 0}]}
	args.update(fields)
	return frappe.get_doc(args)


class TestLongestBreakSetting(FrappeTestCase):

	def test_alv768_a_new_rule_set_starts_at_180(self):
		self.assertEqual(frappe.get_meta("Alvoraa Payroll Rule Set").get_field("longest_break_minutes").default, "180")
		cols = {c["Field"]: c["Default"] for c in frappe.db.sql(
			"show columns from `tabAlvoraa Payroll Rule Set`", as_dict=True)}
		self.assertEqual(str(cols["longest_break_minutes"]), "180")

	def test_alv768_a_good_value_is_accepted(self):
		rs = rule_set(longest_break_minutes=120)
		rs._normalise()
		self.assertEqual(rs.longest_break_minutes, 120)

	def test_alv768_zero_negative_or_not_above_the_allowance_is_refused(self):
		for bad in (0, -5, 40, 39):
			with self.assertRaises(frappe.ValidationError, msg=str(bad)) as cm:
				rule_set(longest_break_minutes=bad)._normalise()
			self.assertIn("must be more than the break allowance", str(cm.exception))

	def test_alv768_a_category_allowance_not_below_the_limit_is_refused(self):
		rs = rule_set(longest_break_minutes=100, categories=[
			{"category": "Contract", "break_allowance_minutes": 100}])
		with self.assertRaises(frappe.ValidationError) as cm:
			rs._check_categories()
		self.assertIn("must be less than the longest break", str(cm.exception))

	def test_alv768_a_save_before_migrate_behaves_as_before(self):
		"""An image deployed before its migrate has no column: the record has no such attribute and
		the save must not crash on it (QA D1)."""
		from unittest.mock import patch
		rs = rule_set(categories=[{"category": "Contract", "break_allowance_minutes": 100}])
		rs.__dict__.pop("longest_break_minutes", None)
		real = frappe.db.has_column
		with patch.object(frappe.db, "has_column",
		                  lambda dt, col: False if col == "longest_break_minutes" else real(dt, col)):
			rs._normalise()
			rs._check_categories()

	def test_alv768_the_loaded_rule_set_carries_the_value_for_every_day(self):
		"""`prepare` reads it once, with the rest of the rule set; `judge` and the screens take it from there."""
		from alvoraa_portal.payroll_rules_apply import prepare
		self.assertEqual(prepare(rule_set(longest_break_minutes=180), "2026-12-01", "2026-12-01")["longest_break"], 180)
		self.assertEqual(prepare(rule_set(longest_break_minutes=120), "2026-12-01", "2026-12-01")["longest_break"], 120)


# ---- the callers really pass the rule set's value (review m2) and the report agrees (review M1) ----

from datetime import datetime  # noqa: E402

from alvoraa_portal import payroll_rules_apply as apply_  # noqa: E402
from alvoraa_portal.payroll_rules_apply import judge, prepare  # noqa: E402
from alvoraa_portal.day_marks import marks_today  # noqa: E402
from alvoraa_portal.tests import test_salary_report as base  # noqa: E402
from alvoraa_portal.tests.test_daily_workings_alv358 import DailyCase, report  # noqa: E402,F401
from alvoraa_portal.tests.test_daily_workings_alv358 import MONTHS  # noqa: E402,F401

FALSE_BREAK = ["09:48:31", "09:51:12", "18:05:00", "18:10:00"]  # shift 10:00-18:00 in the shared fixture


def setUpModule():
	base.setUpModule()


class TestEveryReaderCutsTheSame(DailyCase):
	"""The same false-break day through the verdict, the portal's break, the day-marks ladder and the
	Daily Attendance Workings report. Each caller must read the rule set's value: stop passing it and the
	matching test fails."""

	def setUp(self):
		super().setUp()
		self.rs = frappe.db.get_value("Alvoraa Payroll Rule Set", {"company": base.COMPANY})
		self.saved = frappe.db.get_value("Alvoraa Payroll Rule Set", self.rs,
		                                 ["break_allowance_minutes", "count_shift_hours_only", "longest_break_minutes"],
		                                 as_dict=True)
		self.set_rules(break_allowance_minutes=40, count_shift_hours_only=1, longest_break_minutes=180)
		self.d = self.day(1, FALSE_BREAK)
		self.att = frappe.db.get_value("Attendance", {"employee": self.emp, "attendance_date": self.d},
		                               ["name", "employee", "attendance_date", "status", "shift", "company"],
		                               as_dict=True)

	def tearDown(self):
		self.set_rules(**self.saved)
		super().tearDown()

	def set_rules(self, **values):
		frappe.db.set_value("Alvoraa Payroll Rule Set", self.rs, values)
		frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")

	def ctx(self):
		return prepare(frappe.get_doc("Alvoraa Payroll Rule Set", self.rs), self.d, self.d, employee=self.emp)

	def test_alv768_judge_passes_the_rule_sets_limit(self):
		ctx = self.ctx()
		self.assertEqual(judge(frappe._dict(self.att), ctx).attendance_percent, 100.0)
		ctx["longest_break"] = 0
		self.assertLess(judge(frappe._dict(self.att), ctx).attendance_percent, 20)

	def test_alv768_the_portal_break_passes_the_rule_sets_limit(self):
		times = [datetime.strptime("%s %s" % (self.d, t), "%Y-%m-%d %H:%M:%S") for t in FALSE_BREAK]
		args = (self.emp, base.COMPANY, {self.d: ("Present", base.SHIFT)}, {self.d: times})
		self.assertEqual(apply_.breaks_by_day(*args)[1][self.d]["break_minutes"], 0)
		self.set_rules(longest_break_minutes=600)
		self.assertEqual(apply_.breaks_by_day(*args)[1][self.d]["break_minutes"], 480)

	def test_alv768_the_day_marks_ladder_passes_the_rule_sets_limit(self):
		rows = [{"time": datetime.strptime("%s %s" % (self.d, t), "%Y-%m-%d %H:%M:%S")} for t in FALSE_BREAK]
		shift = {"name": base.SHIFT, "start": "10:00:00", "end": "18:00:00"}
		row = frappe.db.get_value("Employee", self.emp, ["name", "company"], as_dict=True)

		def over():
			return marks_today(self.emp, row, shift, rows, self.d)["ladder"]["break_over"]
		self.assertEqual(over(), 0)
		self.set_rules(longest_break_minutes=600)
		self.assertGreater(over(), 0)

	def test_alv768_the_report_shows_the_break_the_verdict_counted(self):
		"""M1: the Daily Attendance Workings Break column and total, the portal's break and the verdict agree."""
		_, rows, _ = self.run_it()
		mine = [r for r in rows if r.get("date") == self.d][0]
		self.assertEqual(mine.get("break_minutes") or 0, 0)
		self.assertEqual([r for r in rows if r.get("is_total")][0].get("break_minutes") or 0, 0)
		self.assertEqual(judge(frappe._dict(self.att), self.ctx()).attendance_percent, 100.0)
		self.set_rules(longest_break_minutes=600)
		_, rows, _ = self.run_it()
		self.assertEqual([r for r in rows if r.get("date") == self.d][0].get("break_minutes"), 494)
