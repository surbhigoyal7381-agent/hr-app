"""Slice 094 on a real site: the three overtime settings, from the saved rule set
through to a day judged from real punches.

The arithmetic is in `test_overtime_settings_094` (no database). This file proves
the wiring: that the basis decides which COLUMN of the table is the threshold, that
the Green Rule reaches the judge, and that the eligibility field behaves as Surbhi
decided on 29 Nov 2026 - a blank value on the Employee means NO.

The eligibility field here is `employment_type`, because it exists on every site and
the fixture can set it or leave it blank. In production it would be a field created
for the purpose; what is being tested is the mechanism, not the field.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, nowdate

from alvoraa_portal.payroll_rules import (OVERTIME_BASIS_AFTER_SHIFT,
                                          OVERTIME_BASIS_CLOCK,
                                          OVERTIME_BASIS_PERCENT_OF_SHIFT)
from alvoraa_portal.payroll_rules_apply import _employee_flags, judge, prepare
from alvoraa_portal.tests.test_payroll_flags import (  # noqa: F401
	COMPANY, _employee, _rule_set, setUpModule,
)

SHIFT = "OT094 10:30-20:30"

# The same three steps, written three ways. On a 10:30-20:30 shift - 600 minutes -
# they mean the same three clock times, which is what the first class below proves.
CLOCK = [{"last_punch_at": "23:00:00", "next_day": 0, "total_quarters": 1},
         {"last_punch_at": "01:00:00", "next_day": 1, "total_quarters": 2},
         {"last_punch_at": "03:00:00", "next_day": 1, "total_quarters": 4}]
AFTER = [{"after_shift_minutes": 150, "total_quarters": 1},
         {"after_shift_minutes": 270, "total_quarters": 2},
         {"after_shift_minutes": 390, "total_quarters": 4}]
PERCENT = [{"percent_of_shift": 25, "total_quarters": 1},
           {"percent_of_shift": 45, "total_quarters": 2},
           {"percent_of_shift": 65, "total_quarters": 4}]


def _ctx(**overrides):
	day = getdate(nowdate())
	return prepare(_rule_set(**overrides), day, day)


class TheBandBasisSetting(FrappeTestCase):
	def test_blank_is_the_clock_so_an_untouched_rule_set_does_not_move(self):
		self.assertEqual(_ctx(overtime_bands=CLOCK)["overtime_basis"],
		                 OVERTIME_BASIS_CLOCK)

	def test_each_basis_reads_its_own_column(self):
		cases = [(OVERTIME_BASIS_CLOCK, CLOCK, [(1380, 1), (1500, 2), (1620, 4)]),
		         (OVERTIME_BASIS_AFTER_SHIFT, AFTER, [(150, 1), (270, 2), (390, 4)]),
		         (OVERTIME_BASIS_PERCENT_OF_SHIFT, PERCENT, [(25.0, 1), (45.0, 2), (65.0, 4)])]
		for basis, rows, expected in cases:
			ctx = _ctx(overtime_bands=rows, overtime_band_basis=basis)
			self.assertEqual(ctx["overtime_bands"], expected, basis)

	def test_the_rows_may_be_typed_in_any_order_under_every_basis(self):
		for basis, rows in ((OVERTIME_BASIS_AFTER_SHIFT, AFTER),
		                    (OVERTIME_BASIS_PERCENT_OF_SHIFT, PERCENT)):
			ctx = _ctx(overtime_bands=list(reversed(rows)), overtime_band_basis=basis)
			self.assertEqual([q for _v, q in ctx["overtime_bands"]], [1, 2, 4], basis)

	def test_a_basis_that_is_not_one_of_the_three_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			_rule_set(overtime_bands=CLOCK, overtime_band_basis="Phase of the moon")

	def test_the_column_the_basis_needs_is_required(self):
		with self.assertRaises(frappe.ValidationError):
			_rule_set(overtime_band_basis=OVERTIME_BASIS_AFTER_SHIFT,
			          overtime_bands=[{"total_quarters": 1}])
		with self.assertRaises(frappe.ValidationError):
			_rule_set(overtime_band_basis=OVERTIME_BASIS_PERCENT_OF_SHIFT,
			          overtime_bands=[{"total_quarters": 1}])
		with self.assertRaises(frappe.ValidationError):
			_rule_set(overtime_bands=[{"total_quarters": 1}])  # clock time

	def test_minutes_below_the_one_hour_gate_are_refused(self):
		"""The column is in MINUTES. Somebody typing 2 for "two hours" would pay a
		quarter to everyone who stayed one hour, and anything under 60 can never pay
		at all - so the row is refused rather than saved as a line doing nothing."""
		for bad in (1, 2, 59):
			with self.assertRaises(frappe.ValidationError, msg=repr(bad)):
				_rule_set(overtime_band_basis=OVERTIME_BASIS_AFTER_SHIFT,
				          overtime_bands=[{"after_shift_minutes": bad, "total_quarters": 1}])
		ctx = _ctx(overtime_band_basis=OVERTIME_BASIS_AFTER_SHIFT,
		           overtime_bands=[{"after_shift_minutes": 60, "total_quarters": 1}])
		self.assertEqual(ctx["overtime_bands"], [(60, 1)], "60 is allowed: it is the gate")

	def test_a_percent_outside_nought_to_two_hundred_is_refused(self):
		for bad in (0, -5, 201):
			with self.assertRaises(frappe.ValidationError, msg=repr(bad)):
				_rule_set(overtime_band_basis=OVERTIME_BASIS_PERCENT_OF_SHIFT,
				          overtime_bands=[{"percent_of_shift": bad, "total_quarters": 1}])

	def test_a_later_row_that_pays_no_more_is_still_refused_under_every_basis(self):
		cases = [(OVERTIME_BASIS_AFTER_SHIFT, [AFTER[0], dict(AFTER[1], total_quarters=1)]),
		         (OVERTIME_BASIS_PERCENT_OF_SHIFT,
		          [PERCENT[0], dict(PERCENT[1], total_quarters=1)])]
		for basis, rows in cases:
			with self.assertRaises(frappe.ValidationError, msg=basis):
				_rule_set(overtime_band_basis=basis, overtime_bands=rows)

	def test_two_rows_with_the_same_threshold_are_refused(self):
		with self.assertRaises(frappe.ValidationError):
			_rule_set(overtime_band_basis=OVERTIME_BASIS_AFTER_SHIFT,
			          overtime_bands=[{"after_shift_minutes": 150, "total_quarters": 1},
			                          {"after_shift_minutes": 150, "total_quarters": 2}])


class TheGreenRuleSetting(FrappeTestCase):
	def test_blank_and_stack_both_mean_stack(self):
		for value in (None, "", "Stack"):
			self.assertFalse(_ctx(overtime_bands=CLOCK, overtime_green_rule=value)
			                 ["overtime_replaces_night"], repr(value))

	def test_replace_night_green_reaches_the_context(self):
		self.assertTrue(_ctx(overtime_bands=CLOCK,
		                     overtime_green_rule="Replace night green")
		                ["overtime_replaces_night"])


class WhoMayEarnOvertime(FrappeTestCase):
	def setUp(self):
		self.date = getdate(nowdate())

	def _eligible(self, field, employment_type):
		rs = _rule_set(overtime_bands=CLOCK, overtime_eligibility_field=field)
		emp = _employee(employment_type)
		flags = _employee_flags(emp, self.date, prepare(rs, self.date, self.date))
		return flags["overtime_eligible"]

	def test_naming_no_field_means_everybody_as_it_does_today(self):
		self.assertTrue(self._eligible(None, "Permanent"))
		self.assertTrue(self._eligible("", None))

	def test_a_value_on_the_employee_means_yes(self):
		self.assertTrue(self._eligible("employment_type", "Permanent"))

	def test_a_blank_value_on_the_employee_means_no(self):
		"""Surbhi, 29 Nov 2026. The opposite of every other eligibility flag here,
		and deliberate: overtime is new money, so it is paid only where HR said so."""
		self.assertFalse(self._eligible("employment_type", None))

	def test_a_field_the_tenant_never_created_pays_nobody(self):
		"""A typo in this setting stops overtime rather than opening it. The
		fail-safe direction for money, but it must be visible: the day's reasons
		say the person is not marked eligible."""
		self.assertFalse(self._eligible("dtc_overtime_eligible", "Permanent"))


class ADayJudgedFromRealPunches(FrappeTestCase):
	"""End to end: punches on two calendar dates, one shift day, a saved rule set."""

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

	def _judge(self, out, **overrides):
		rs = _rule_set(night_green_for_everyone=1,
		               **dict({"overtime_bands": CLOCK}, **overrides))
		emp = _employee("Permanent")
		start = "{0} 10:30:00".format(self.d1)
		self._punch(emp, start, start)
		self._punch(emp, out, start)
		att = frappe._dict(name="X", employee=emp, attendance_date=self.d1,
		                   status="Present", shift=SHIFT)
		return judge(att, prepare(rs, self.d1, self.d2))

	def test_an_untouched_rule_set_pays_both_exactly_as_today(self):
		v = self._judge("{0} 01:10:00".format(self.d2))
		self.assertEqual((v.overtime_quarters, v.greens), (2, 1))

	def test_replace_night_green_drops_the_green_and_says_so(self):
		v = self._judge("{0} 01:10:00".format(self.d2),
		                overtime_green_rule="Replace night green")
		self.assertEqual((v.overtime_quarters, v.greens), (2, 0))
		self.assertIn("pays the overtime instead of it", " ".join(v.reasons))

	def test_the_after_shift_basis_pays_the_same_evening_on_this_shift(self):
		"""150/270/390 minutes after 20:30 are 23:00, 01:00 and 03:00. The same
		punch must earn the same quarters as the clock table did."""
		out = "{0} 01:10:00".format(self.d2)
		self.assertEqual(self._judge(out, overtime_bands=AFTER,
		                             overtime_band_basis=OVERTIME_BASIS_AFTER_SHIFT)
		                 .overtime_quarters, 2)

	def test_the_percent_basis_pays_the_same_evening_on_this_shift(self):
		out = "{0} 01:10:00".format(self.d2)
		self.assertEqual(self._judge(out, overtime_bands=PERCENT,
		                             overtime_band_basis=OVERTIME_BASIS_PERCENT_OF_SHIFT)
		                 .overtime_quarters, 2)

	def test_an_employee_not_marked_eligible_earns_nothing_and_keeps_the_green(self):
		v = self._judge("{0} 01:10:00".format(self.d2),
		                overtime_eligibility_field="dtc_overtime_eligible")
		self.assertEqual((v.overtime_quarters, v.greens), (0, 1))
		self.assertIn("not marked eligible for overtime", " ".join(v.reasons))

	def test_the_daily_report_remark_carries_the_reason_hr_needs(self):
		"""HR reads the Remarks column, not the engine. A green that vanished
		because of a company setting has to explain itself there, or the drop in
		greens is read as money lost to a bug."""
		from alvoraa_portal.alvoraa_portal.report.daily_attendance_workings import (
			daily_attendance_workings as daily)
		rs = _rule_set(overtime_bands=CLOCK, night_green_for_everyone=1,
		               overtime_green_rule="Replace night green")
		emp = _employee("Permanent")
		start = "{0} 10:30:00".format(self.d1)
		self._punch(emp, start, start)
		self._punch(emp, "{0} 01:10:00".format(self.d2), start)
		ctx = prepare(rs, self.d1, self.d2)
		att = frappe._dict(name="X", employee=emp, attendance_date=self.d1,
		                   status="Present", shift=SHIFT, company=COMPANY)
		att.get = lambda k, d=None: att[k] if k in att else d
		who = frappe._dict(name=emp, employee_name="T", company=COMPANY,
		                   default_shift=SHIFT, date_of_joining=None, relieving_date=None)
		row = daily._day(str(self.d1), who, att, ctx, {}, {})
		self.assertEqual((row["overtime"], row["green"]), (2, None))
		self.assertIn("pays the overtime instead of it", row["remarks"])
