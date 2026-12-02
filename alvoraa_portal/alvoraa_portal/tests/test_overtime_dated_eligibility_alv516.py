"""Overtime eligibility is dated, so a reprocess uses the month's own answer.

Slice 094 shipped eligibility as a tick on the Employee record. A tick says
what is true TODAY. Re-running October in December then paid October on
December's tick - inventing overtime nobody earned that month, or removing
overtime that was earned and already paid.

Surbhi, 2 December 2026: eligibility must be read AS OF THE MONTH BEING JUDGED
(ALV-516). So `Alvoraa Overtime Eligibility` holds a dated row per employee,
the same shape and the same latest-start-wins rule as `Alvoraa Green
Eligibility` - see `test_green_eligibility.py`, which cured this for greens.

THE ONE THING TO KEEP STRAIGHT: three answers, not two. A dated row saying No
and no dated row at all are different. "Nobody has said" must fall through to
the Employee tick, or a tenant that has created no rows would lose everybody's
overtime the day this shipped. That is what `_overtime_on` returning None
means, and the first pure test below pins it.

Resolving a row is pure, so it is tested without a site. The precedence over
the tick, the record rules and the money reaching a judged day need a bench and
live in the classes after it.
"""

import unittest
from datetime import date

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, nowdate

from alvoraa_portal.payroll_rules_apply import _employee_flags, _overtime_on, judge, prepare
from alvoraa_portal.tests.test_payroll_flags import (  # noqa: F401
	COMPANY, _employee, _rule_set, setUpModule,
)

D = date
DOCTYPE = "Alvoraa Overtime Eligibility"
SHIFT = "OT516 10:30-20:30"

# The clock table slice 091 ships with: 23:00, 01:00 and 03:00 on a
# 10:30-20:30 shift, worth one, two and four quarters.
CLOCK = [{"last_punch_at": "23:00:00", "next_day": 0, "total_quarters": 1},
         {"last_punch_at": "01:00:00", "next_day": 1, "total_quarters": 2},
         {"last_punch_at": "03:00:00", "next_day": 1, "total_quarters": 4}]

# A field that exists on every site, so the fixture can set it or leave it
# blank. In production this would be a field created for the purpose; what is
# under test is the mechanism, not the field. Same choice as the 094 tests.
TICK_FIELD = "employment_type"


def ctx(windows):
	return {"overtime_windows": windows}


class ResolvingADatedRow(unittest.TestCase):
	"""Pure. No site needed."""

	STANDING_YES = (D(2026, 1, 1), None, "yes")
	AUTUMN_NO = (D(2026, 10, 15), D(2026, 11, 15), "no")

	def setUp(self):
		self.ctx = ctx({"EMP-1": [self.STANDING_YES, self.AUTUMN_NO]})

	def test_no_row_at_all_is_None_not_False(self):
		"""The whole safety of this change. None sends the caller back to the
		tick; False would silently stop every tenant's overtime on day one."""
		self.assertIsNone(_overtime_on("EMP-1", D(2025, 6, 1), self.ctx))
		self.assertIsNone(_overtime_on("NOBODY", D(2026, 10, 20), self.ctx))

	def test_a_context_without_the_key_is_also_None(self):
		"""The home banner builds its own context. A missing key must not raise."""
		self.assertIsNone(_overtime_on("EMP-1", D(2026, 10, 20), {}))

	def test_a_row_saying_yes_is_True_and_one_saying_no_is_False(self):
		self.assertIs(_overtime_on("EMP-1", D(2026, 5, 1), self.ctx), True)
		self.assertIs(_overtime_on("EMP-1", D(2026, 10, 20), self.ctx), False)

	def test_the_first_and_last_day_of_a_window_are_inside_it(self):
		"""Boundaries, because a month that starts a day late is a pay query."""
		self.assertIs(_overtime_on("EMP-1", D(2026, 10, 15), self.ctx), False)
		self.assertIs(_overtime_on("EMP-1", D(2026, 11, 15), self.ctx), False)

	def test_the_day_before_and_after_fall_back_to_the_standing_row(self):
		self.assertIs(_overtime_on("EMP-1", D(2026, 10, 14), self.ctx), True)
		self.assertIs(_overtime_on("EMP-1", D(2026, 11, 16), self.ctx), True)

	def test_an_open_ended_row_covers_every_later_day(self):
		self.assertIs(_overtime_on("EMP-1", D(2030, 6, 1), self.ctx), True)

	def test_the_later_start_wins_where_two_rows_overlap(self):
		"""The rule that makes narrowing one edit instead of three."""
		self.assertIs(_overtime_on("EMP-1", D(2026, 10, 20), self.ctx), False)
		self.assertIs(_overtime_on("EMP-1", D(2026, 12, 1), self.ctx), True)

	def test_it_wins_in_the_other_direction_too(self):
		"""Standing No, widened to Yes for a season. Same rule, opposite values -
		so the test cannot pass just because "no" happens to sort later."""
		c = ctx({"E": [(D(2026, 1, 1), None, "no"),
		               (D(2026, 5, 1), D(2026, 5, 31), "yes")]})
		self.assertIs(_overtime_on("E", D(2026, 5, 15), c), True)
		self.assertIs(_overtime_on("E", D(2026, 6, 15), c), False)

	def test_one_persons_rows_are_never_read_for_another(self):
		c = ctx({"EMP-1": [self.STANDING_YES]})
		self.assertIs(_overtime_on("EMP-1", D(2026, 5, 1), c), True)
		self.assertIsNone(_overtime_on("EMP-2", D(2026, 5, 1), c))

	def test_a_value_nobody_expected_is_not_eligible(self):
		"""The field is a Select, so this cannot happen through the form. It can
		through Data Import, and the safe direction for new money is No."""
		c = ctx({"E": [(D(2026, 1, 1), None, "maybe")]})
		self.assertIs(_overtime_on("E", D(2026, 5, 1), c), False)


class ADatedRowBeatsTheTick(FrappeTestCase):
	"""Needs a site: `_employee_flags` reads the Employee record."""

	def setUp(self):
		self.date = getdate(nowdate())

	def _row(self, employee, from_date, to_date, eligible):
		doc = frappe.get_doc({
			"doctype": DOCTYPE, "employee": employee,
			"from_date": from_date, "to_date": to_date,
			"eligible": eligible, "reason": "test"})
		doc.flags.ignore_permissions = True
		doc.insert()
		return doc

	def _eligible(self, employee, field=TICK_FIELD):
		rs = _rule_set(overtime_bands=CLOCK, overtime_eligibility_field=field)
		flags = _employee_flags(employee, self.date,
		                        prepare(rs, self.date, self.date))
		return flags["overtime_eligible"]

	def test_with_no_row_the_tick_still_decides_exactly_as_094_shipped(self):
		"""The 094 rule, unchanged: a blank tick means NOT eligible."""
		self.assertFalse(self._eligible(_employee(None)))
		self.assertTrue(self._eligible(_employee("Permanent")))

	def test_with_no_row_and_no_field_named_everybody_is_still_eligible(self):
		self.assertTrue(self._eligible(_employee(None), field=None))

	def test_a_row_saying_yes_beats_a_blank_tick(self):
		emp = _employee(None)
		self.assertFalse(self._eligible(emp), "blank tick, before the row")
		self._row(emp, add_days(self.date, -30), None, "Yes")
		self.assertTrue(self._eligible(emp))

	def test_a_row_saying_no_beats_a_tick_that_says_eligible(self):
		emp = _employee("Permanent")
		self.assertTrue(self._eligible(emp), "ticked, before the row")
		self._row(emp, add_days(self.date, -30), None, "No")
		self.assertFalse(self._eligible(emp))

	def test_a_row_that_does_not_cover_the_day_leaves_the_tick_in_charge(self):
		emp = _employee("Permanent")
		self._row(emp, add_days(self.date, -90), add_days(self.date, -60), "No")
		self.assertTrue(self._eligible(emp))

	def test_a_row_wins_even_when_the_rule_set_names_no_field(self):
		"""Somebody who created rows deliberately means them, whether or not the
		rule set also names a tick."""
		emp = _employee("Permanent")
		self._row(emp, add_days(self.date, -30), None, "No")
		self.assertFalse(self._eligible(emp, field=None))

	def test_the_reprocess_case_this_was_built_for(self):
		"""The failure in one test. Somebody was eligible last month and was
		switched off this month. Judging last month must still say yes."""
		emp = _employee(None)
		last_month_day = getdate(add_days(self.date, -40))
		self._row(emp, add_days(self.date, -200), add_days(self.date, -10), "Yes")
		self._row(emp, add_days(self.date, -9), None, "No")
		rs = _rule_set(overtime_bands=CLOCK, overtime_eligibility_field=TICK_FIELD)

		was = _employee_flags(emp, last_month_day,
		                      prepare(rs, last_month_day, last_month_day))
		now = _employee_flags(emp, self.date, prepare(rs, self.date, self.date))
		self.assertTrue(was["overtime_eligible"], "last month: paid, and stays paid")
		self.assertFalse(now["overtime_eligible"], "today: switched off")


class TheRecordItself(FrappeTestCase):
	def _employee_fresh(self):
		return _employee("Permanent")

	def test_an_end_before_the_start_is_refused(self):
		emp = self._employee_fresh()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": DOCTYPE, "employee": emp,
			                "from_date": "2026-11-30", "to_date": "2026-11-01",
			                "eligible": "Yes"}).insert(ignore_permissions=True)

	def test_one_decision_per_employee_per_start_date(self):
		"""The record is named after the employee and the start date, which is
		what makes latest-start-wins unambiguous. A second row on the same day
		is a rewrite, and it collides rather than quietly winning."""
		emp = self._employee_fresh()
		frappe.get_doc({"doctype": DOCTYPE, "employee": emp,
		                "from_date": "2026-11-01", "eligible": "Yes"}
		               ).insert(ignore_permissions=True)
		with self.assertRaises(frappe.DuplicateEntryError):
			frappe.get_doc({"doctype": DOCTYPE, "employee": emp,
			                "from_date": "2026-11-01", "eligible": "No"}
			               ).insert(ignore_permissions=True)


class TheMoneyOnAJudgedDay(FrappeTestCase):
	"""End to end, because everything above could be right and still pay nothing.

	Punches on two calendar dates, one shift day, a saved rule set - the same
	fixture the 094 tests use, with a dated row added.
	"""

	def setUp(self):
		if not frappe.db.exists("Shift Type", SHIFT):
			frappe.get_doc({"doctype": "Shift Type", "name": SHIFT,
			                "start_time": "10:30:00", "end_time": "20:30:00"}
			               ).insert(ignore_permissions=True)
		self.d1 = getdate(add_days(nowdate(), -20))
		self.d2 = add_days(self.d1, 1)

	def _punch(self, emp, when, shift_start):
		doc = frappe.get_doc({"doctype": "Employee Checkin", "employee": emp,
		                      "time": when, "log_type": ""})
		doc.insert(ignore_permissions=True)
		frappe.db.set_value("Employee Checkin", doc.name, "shift_start", shift_start,
		                    update_modified=False)

	def _judge(self, row_value=None):
		"""A blank tick - so without a dated row this day earns nothing - plus
		an open-ended row if one is asked for."""
		rs = _rule_set(night_green_for_everyone=1, overtime_bands=CLOCK,
		               overtime_eligibility_field=TICK_FIELD)
		emp = _employee(None)
		if row_value:
			frappe.get_doc({"doctype": DOCTYPE, "employee": emp,
			                "from_date": add_days(self.d1, -10),
			                "eligible": row_value}).insert(ignore_permissions=True)
		start = "{0} 10:30:00".format(self.d1)
		self._punch(emp, start, start)
		self._punch(emp, "{0} 01:10:00".format(self.d2), start)
		att = frappe._dict(name="X", employee=emp, attendance_date=self.d1,
		                   status="Present", shift=SHIFT)
		return judge(att, prepare(rs, self.d1, self.d2))

	def test_a_blank_tick_and_no_row_earns_nothing_and_keeps_the_green(self):
		v = self._judge()
		self.assertEqual((v.overtime_quarters, v.greens), (0, 1))
		self.assertIn("not marked eligible for overtime", " ".join(v.reasons))

	def test_a_row_saying_yes_pays_the_quarters_the_ladder_owes(self):
		v = self._judge("Yes")
		self.assertEqual(v.overtime_quarters, 2)
		self.assertIn("Overtime: last punch", " ".join(v.reasons))

	def test_a_row_saying_no_pays_nothing_and_says_why(self):
		v = self._judge("No")
		self.assertEqual(v.overtime_quarters, 0)
		self.assertIn("not marked eligible for overtime", " ".join(v.reasons))
