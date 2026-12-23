"""ALV-752 (option B). The salary slip shows Basic for the whole month and takes each way pay was
lost off as its own line, and Net stays exactly what it was.

Surbhi, 21 Dec 2026: "the impact of these and all the deductions, after considering the waive off,
needs to be shown in the salary slip under other deductions (itemized) for DTC."

HOW THESE TESTS PROVE IT. Real draft Salary Slips are built through Frappe HR's own calculation
(the fixtures are slice 067's: a company with a rule set, a structure whose Basic is `base` and
depends on payment days). Most tests hand the slip a month built by `summarise_month` from chosen
days, because what they prove is the money. The comparison is always against THE SAME MONTH PRICED
THE OLD WAY: the same slip with the new behaviour switched off in the test (`_whole_month_basic_row`
returns nothing, which is exactly what any slip that cannot show a whole month does). Net must match
to the paisa.

Every name starts with L067 (the shared fixtures), so nothing else on the test site collides.
"""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, flt

from alvoraa_portal import payroll_slip
from alvoraa_portal import recovery_limit as rl
from alvoraa_portal.payroll_month import summarise_month
from alvoraa_portal.payroll_rules import DayVerdict
from alvoraa_portal.tests import test_pay_slip_marks_067 as base
from alvoraa_portal.tests import test_recovery_limit_181 as rl_fx
from alvoraa_portal.tests.test_pay_slip_marks_067 import (
	BASE, BASIC, DAYS, END, JUNIOR, START, SENIOR, _employee, _slip, _switch, _wipe, _work,
)

from alvoraa_portal.alvoraa_portal.report.salary_components_and_workings import (
	salary_components_and_workings as report,
)

ABSENCE = payroll_slip.ABSENCE_COMPONENT
SHORT = payroll_slip.SHORT_HOURS_COMPONENT
LATE = payroll_slip.LATE_WINDOW_COMPONENT
DOUBLE = payroll_slip.DOUBLE_COMPONENT
HELD = payroll_slip.HELD_COMPONENT
UNPAID = payroll_slip.UNPAID_LEAVE_COMPONENT
NOT_ON = payroll_slip.NOT_ON_PAYROLL_COMPONENT
CREDIT = payroll_slip.LEAVE_CREDIT_COMPONENT


def setUpModule():
	base.setUpModule()
	payroll_slip.make_line_components()
	# A site may already hold a component of the same name (another test, or a tenant's own). These
	# tests are about the slip, not about a wrong component, so put each one right.
	for name, _abbr, _figure in payroll_slip.ATTENDANCE_LINES:
		frappe.db.set_value("Salary Component", name, {
			"type": "Earning" if name == CREDIT else "Deduction", "depends_on_payment_days": 0, "disabled": 0})
	frappe.db.commit()


def _month(verdicts, **kw):
	"""A summary for the test month from one verdict per day (fewer than the month's days is a
	joiner or a leaver: the days left over have no record)."""
	args = dict(basic=BASE, month_days=DAYS, day_dates=[add_days(START, i) for i in range(len(verdicts))],
	            pay_date=END, earns_leave_credits=False)
	args.update(kw)
	return summarise_month(verdicts, **args)


def _worked(n):
	return [DayVerdict() for _ in range(n)]


def _row(doc, component):
	rows = [r for r in doc.earnings + doc.deductions if r.salary_component == component]
	return rows[0] if rows else None


def _amount(doc, component):
	row = _row(doc, component)
	return flt(row.amount, 2) if row else 0.0


class LinesCase(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_switch(True)
		self.emp = _employee("Lina", grade=JUNIOR)
		self.old_way = _employee("Olga", grade=SENIOR)
		_wipe(self.emp, self.old_way)

	def tearDown(self):
		frappe.set_user("Administrator")
		for c in payroll_slip.LINE_NAMES:
			frappe.db.set_value("Salary Component", c, "disabled", 0)
		_wipe(self.emp, self.old_way)
		_switch(True)
		frappe.db.commit()

	def both(self, summary):
		"""(the slip with Basic shown whole, the same month priced the old way)."""
		new = _slip(self.emp, summary)
		with patch.object(payroll_slip, "_whole_month_basic_row", return_value=None):
			old = _slip(self.old_way, summary)
		return new, old

	def assert_same_net_and_whole_basic(self, new, old):
		# Net is the same to the paisa, and Basic is the month's, not the days counted.
		self.assertEqual(flt(new.net_pay, 2), flt(old.net_pay, 2))
		self.assertEqual(_amount(new, BASIC), flt(BASE, 2))
		# Basic as shown less the lines is the Basic the old way paid.
		lines = sum(_amount(new, c) for c in (ABSENCE, SHORT, LATE, DOUBLE, HELD, UNPAID, NOT_ON))
		self.assertAlmostEqual(_amount(new, BASIC) - lines + _amount(new, CREDIT), _amount(old, BASIC), 2)


class TestNetIsTheSameAndBasicIsWhole(LinesCase):
	def test_a_clean_month_has_no_lines(self):
		new, old = self.both(_month(_worked(DAYS)))
		self.assert_same_net_and_whole_basic(new, old)
		for c in payroll_slip.LINE_NAMES:
			self.assertIsNone(_row(new, c), c)

	def test_absent_days_are_an_absence_line(self):
		new, old = self.both(_month(_worked(DAYS - 2) + [DayVerdict(absent=True)] * 2))
		self.assert_same_net_and_whole_basic(new, old)
		self.assertAlmostEqual(_amount(new, ABSENCE), 2 * BASE / DAYS, 1)

	def test_short_hours_are_their_own_line(self):
		new, old = self.both(_month(_worked(DAYS - 2) + [DayVerdict(slab_quarters=2), DayVerdict(slab_quarters=1)]))
		self.assert_same_net_and_whole_basic(new, old)
		self.assertAlmostEqual(_amount(new, SHORT), 3 / 4 * BASE / DAYS, 1)
		self.assertEqual(_amount(new, LATE), 0)

	def test_the_11am_quarter_is_not_short_hours(self):
		late = DayVerdict(extra_quarters=1)
		new, old = self.both(_month(_worked(DAYS - 1) + [late]))
		self.assert_same_net_and_whole_basic(new, old)
		self.assertAlmostEqual(_amount(new, LATE), 1 / 4 * BASE / DAYS, 1)
		self.assertEqual(_amount(new, SHORT), 0)

	def test_a_doubled_special_day_shows_the_doubling_apart_from_the_absence(self):
		"""An absence doubled to 8 quarters: one day is the absence, the extra day is the doubling."""
		doubled = DayVerdict(absent=True, slab_quarters=8, doubled=True, doubled_quarters=4)
		new, old = self.both(_month(_worked(DAYS - 1) + [doubled]))
		self.assert_same_net_and_whole_basic(new, old)
		self.assertAlmostEqual(_amount(new, ABSENCE), BASE / DAYS, 1)
		self.assertAlmostEqual(_amount(new, DOUBLE), BASE / DAYS, 1)
		self.assertEqual(_amount(new, SHORT), 0)

	def test_a_doubled_short_day_splits_doubling_from_short_hours(self):
		"""60% of the shift: 2 quarters, doubled to 4. Half a day is the band, half the doubling."""
		v = DayVerdict(slab_quarters=4, doubled=True, doubled_quarters=2)
		new, old = self.both(_month(_worked(DAYS - 1) + [v]))
		self.assert_same_net_and_whole_basic(new, old)
		self.assertAlmostEqual(_amount(new, SHORT), 0.5 * BASE / DAYS, 1)
		self.assertAlmostEqual(_amount(new, DOUBLE), 0.5 * BASE / DAYS, 1)

	def test_held_days_are_a_line_named_so_it_is_not_read_as_a_fine(self):
		new, old = self.both(_month(_worked(DAYS - 3) + [DayVerdict(held=True)] * 3))
		self.assert_same_net_and_whole_basic(new, old)
		self.assertAlmostEqual(_amount(new, HELD), 3 * BASE / DAYS, 1)
		self.assertEqual(_amount(new, ABSENCE), 0)

	def test_unpaid_leave_is_a_line(self):
		new, old = self.both(_month(_worked(DAYS - 2) + [DayVerdict(on_leave=True)] * 2))
		self.assert_same_net_and_whole_basic(new, old)
		self.assertAlmostEqual(_amount(new, UNPAID), 2 * BASE / DAYS, 1)

	def test_a_joiner_has_a_days_not_on_payroll_line(self):
		"""Twelve days with a record, the other days of the month before the person joined."""
		new, old = self.both(_month(_worked(12)))
		self.assert_same_net_and_whole_basic(new, old)
		self.assertAlmostEqual(_amount(new, NOT_ON), (DAYS - 12) * BASE / DAYS, 1)

	def test_a_leaver_with_a_part_day_has_the_same_shape(self):
		new, old = self.both(_month(_worked(9) + [DayVerdict(slab_quarters=1)]))
		self.assert_same_net_and_whole_basic(new, old)
		self.assertAlmostEqual(_amount(new, NOT_ON), (DAYS - 10) * BASE / DAYS, 1)
		self.assertAlmostEqual(_amount(new, SHORT), 1 / 4 * BASE / DAYS, 1)

	def test_leave_credits_worth_more_than_the_leave_taken_are_an_earning(self):
		summary = _month(_worked(DAYS), earns_leave_credits=True, period_days=15, credit_per_period=3,
		                 monthly_cap=3)
		self.assertGreater(summary.leave_credits_earned, 0)
		new, old = self.both(summary)
		self.assert_same_net_and_whole_basic(new, old)
		self.assertAlmostEqual(_amount(new, CREDIT), summary.leave_credits_earned * BASE / DAYS, 1)
		self.assertTrue([r for r in new.earnings if r.salary_component == CREDIT])
		self.assertGreater(flt(old.net_pay, 2), flt(BASE, 2))

	def test_credits_covering_leave_and_an_absence_show_as_lines_not_as_a_hole(self):
		days = _worked(DAYS - 3) + [DayVerdict(on_leave=True), DayVerdict(on_leave=True), DayVerdict(absent=True)]
		summary = _month(days, earns_leave_credits=True, period_days=15, credit_per_period=3, monthly_cap=3,
		                 approved_leave_days=2)
		new, old = self.both(summary)
		self.assert_same_net_and_whole_basic(new, old)

	def test_a_waive_off_takes_its_quarters_out_of_the_lines(self):
		"""The waived day is judged without its charge, so its line is smaller than the same month unwaived."""
		from alvoraa_portal.payroll_rules_apply import _apply_waiver
		day = add_days(START, 5)
		w = frappe._dict(charged_reds=0, charged_quarters=6, decided_by="Administrator", decided_on=day)
		ctx = {"waivers": {(self.emp, str(day)): w}}
		doubled = DayVerdict(absent=True, slab_quarters=8, doubled=True, doubled_quarters=4)
		waived = _apply_waiver(DayVerdict(absent=True, slab_quarters=8, doubled=True, doubled_quarters=4),
		                       frappe._dict(employee=self.emp), ctx, day)
		plain_new, _old = self.both(_month(_worked(DAYS - 1) + [doubled]))
		self.assertAlmostEqual(_amount(plain_new, DOUBLE), BASE / DAYS, 1)
		_wipe(self.emp, self.old_way)
		new, old = self.both(_month(_worked(DAYS - 1) + [waived]))
		self.assert_same_net_and_whole_basic(new, old)
		self.assertLess(_amount(new, DOUBLE), BASE / DAYS - 1)
		self.assertGreater(flt(new.net_pay, 2), flt(plain_new.net_pay, 2))

	def test_everything_at_once(self):
		days = (_worked(15) + [DayVerdict(absent=True, slab_quarters=8, doubled=True, doubled_quarters=4),
		                       DayVerdict(slab_quarters=3), DayVerdict(extra_quarters=1),
		                       DayVerdict(held=True), DayVerdict(on_leave=True),
		                       DayVerdict(slab_quarters=4, doubled=True, doubled_quarters=2)])
		new, old = self.both(_month(days, earns_leave_credits=True, period_days=15, credit_per_period=1,
		                            monthly_cap=1))
		self.assert_same_net_and_whole_basic(new, old)
		for c in (ABSENCE, SHORT, LATE, DOUBLE, HELD, NOT_ON):
			self.assertGreater(_amount(new, c), 0, c)

	def test_red_and_grooming_lines_are_as_before(self):
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)], free_reds=0, mark_rate=100, grooming_days=2)
		summary.red_deduction, summary.grooming_deduction = 300.0, 200.0
		new, old = self.both(summary)
		self.assert_same_net_and_whole_basic(new, old)
		self.assertEqual(_amount(new, payroll_slip.RED_COMPONENT), 300)
		self.assertEqual(_amount(new, payroll_slip.GROOMING_COMPONENT), 200)


class TestTheLinesAreRecordsThatAreReplaced(LinesCase):
	def _engine(self, component):
		return payroll_slip.ENGINE_REF and frappe.get_all(
			"Additional Salary", filters={"employee": self.emp, "salary_component": component, "docstatus": 1,
			                              "ref_doctype": payroll_slip.ENGINE_REF}, pluck="name")

	def test_saving_twice_does_not_stack_and_a_changed_figure_replaces(self):
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		slip = _slip(self.emp, summary)
		first = self._engine(ABSENCE)
		self.assertEqual(len(first), 1)
		base._resave(slip, summary)
		self.assertEqual(self._engine(ABSENCE), first)                       # same figure: nothing written
		two_absent = _month(_worked(DAYS - 2) + [DayVerdict(absent=True)] * 2)
		slip = base._resave(slip, two_absent)
		live = self._engine(ABSENCE)
		self.assertEqual(len(live), 1)
		self.assertNotEqual(live, first)
		self.assertAlmostEqual(_amount(slip, ABSENCE), 2 * BASE / DAYS, 1)
		self.assertEqual(len([r for r in slip.deductions if r.salary_component == ABSENCE]), 1)

	def test_a_loss_that_goes_away_takes_its_line_with_it(self):
		slip = _slip(self.emp, _month(_worked(DAYS - 1) + [DayVerdict(absent=True)]))
		self.assertTrue(_row(slip, ABSENCE))
		slip = base._resave(slip, _month(_worked(DAYS)))
		self.assertIsNone(_row(slip, ABSENCE))
		self.assertEqual(self._engine(ABSENCE), [])
		self.assertEqual(_amount(slip, BASIC), flt(BASE, 2))

	def test_the_lines_do_not_scale_with_payment_days(self):
		"""The components must not depend on payment days, or Frappe would shrink each amount again."""
		for name in payroll_slip.LINE_NAMES:
			self.assertEqual(frappe.db.get_value("Salary Component", name, "depends_on_payment_days"), 0, name)
			want = "Earning" if name == CREDIT else "Deduction"
			self.assertEqual(frappe.db.get_value("Salary Component", name, "type"), want, name)


class TestAPartMonthOrAWrongSetupKeepsToday(LinesCase):
	def test_a_slip_for_part_of_a_month_is_not_a_whole_month(self):
		summary = _month(_worked(DAYS))
		row = frappe._dict(additional_salary=None, default_amount=BASE)
		doc = frappe._dict(start_date=START, end_date=add_days(START, 14), earnings=[row])
		doc.get = lambda k, default=None: doc[k] if k in doc else default
		self.assertIsNone(payroll_slip._whole_month_basic_row(doc, summary))
		doc.end_date = END
		self.assertIs(payroll_slip._whole_month_basic_row(doc, summary), row)

	def test_two_rows_that_could_be_basic_means_none_is_changed(self):
		summary = _month(_worked(DAYS))
		rows = [frappe._dict(additional_salary=None, default_amount=BASE) for _ in range(2)]
		doc = frappe._dict(start_date=START, end_date=END, earnings=rows)
		doc.get = lambda k, default=None: doc[k] if k in doc else default
		self.assertIsNone(payroll_slip._whole_month_basic_row(doc, summary))

	def test_a_missing_component_keeps_todays_pay_says_so_and_blocks_submit(self):
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		frappe.db.set_value("Salary Component", ABSENCE, "disabled", 1)
		new, old = self.both(summary)
		self.assertEqual(flt(new.net_pay, 2), flt(old.net_pay, 2))
		self.assertLess(_amount(new, BASIC), flt(BASE, 2))               # Basic still prorated: pay is right
		self.assertIsNone(_row(new, ABSENCE))
		notes = frappe.get_all("Comment", filters={"reference_doctype": "Salary Slip", "reference_name": new.name,
		                                           "content": ("like", "%Absence%")}, pluck="content")
		self.assertTrue(notes)
		new.reload()
		new.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			with self.assertRaises(frappe.ValidationError) as ctx:
				new.submit()
		self.assertIn("Absence", str(ctx.exception))
		self.assertIn(new.employee_name or new.employee, str(ctx.exception))
		# Fixed, saved again: it submits, and Net is what it was.
		frappe.db.set_value("Salary Component", ABSENCE, "disabled", 0)
		new = base._resave(new, summary)
		self.assertEqual(_amount(new, BASIC), flt(BASE, 2))
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			new.submit()
		self.assertEqual(frappe.db.get_value("Salary Slip", new.name, "net_pay"), flt(old.net_pay, 2))

	def test_a_company_with_no_rule_set_is_not_looked_at(self):
		with patch.object(payroll_slip, "rule_set_for", return_value=None), \
				patch.object(payroll_slip, "month_summary") as ms:
			payroll_slip.check_attendance_lines_before_submit(frappe._dict(company="No Rules Co"))
		ms.assert_not_called()


class TestSubmit(LinesCase):
	def _submit(self, slip, summary):
		slip.reload()
		slip.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			slip.submit()
		return slip

	def test_a_slip_with_lines_submits_and_pays_what_the_draft_showed(self):
		summary = _month(_worked(DAYS - 3) + [DayVerdict(absent=True), DayVerdict(slab_quarters=2),
		                                      DayVerdict(held=True)])
		slip = _slip(self.emp, summary)
		draft = frappe.db.get_value("Salary Slip", slip.name, ["net_pay", "gross_pay"], as_dict=True)
		slip = self._submit(slip, summary)
		after = frappe.db.get_value("Salary Slip", slip.name, ["net_pay", "gross_pay", "docstatus"], as_dict=True)
		self.assertEqual(after.docstatus, 1)
		self.assertEqual(flt(after.net_pay, 2), flt(draft.net_pay, 2))
		self.assertEqual(flt(after.gross_pay, 2), flt(draft.gross_pay, 2))
		self.assertEqual(_amount(slip, BASIC), flt(BASE, 2))

	def test_a_live_engine_line_the_slip_does_not_carry_refuses_the_submit(self):
		"""A figure the engine has priced since the draft was saved and the slip knows nothing of."""
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		slip = _slip(self.emp, summary)
		payroll_slip._set_additional_salary(slip, HELD, 100.0, END, frappe.get_doc(
			"Alvoraa Payroll Rule Set", base._rule_set()))
		with self.assertRaises(frappe.ValidationError) as ctx:
			self._submit(slip, summary)
		self.assertIn("Save the slip again", str(ctx.exception))
		self.assertEqual(frappe.db.get_value("Salary Slip", slip.name, "docstatus"), 0)

	def test_a_line_that_was_cancelled_after_the_draft_refuses_the_submit(self):
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		slip = _slip(self.emp, summary)
		name = frappe.get_all("Additional Salary", filters={"employee": self.emp, "salary_component": ABSENCE,
		                                                   "docstatus": 1}, pluck="name")[0]
		doc = frappe.get_doc("Additional Salary", name)
		doc.flags.ignore_permissions = True
		doc.cancel()
		with self.assertRaises(frappe.ValidationError):
			self._submit(slip, summary)
		self.assertEqual(frappe.db.get_value("Salary Slip", slip.name, "docstatus"), 0)

	def test_a_basic_that_would_be_shrunk_again_refuses_the_submit(self):
		"""Whole Basic AND a Basic scaled by payment days is the same absence taken twice."""
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		slip = _slip(self.emp, summary)
		basic = _row(slip, BASIC)
		frappe.db.set_value("Salary Detail", basic.name, "depends_on_payment_days", 1)
		with self.assertRaises(frappe.ValidationError):
			self._submit(slip, summary)

	def test_a_figure_that_changed_since_the_draft_refuses_the_submit(self):
		slip = _slip(self.emp, _month(_worked(DAYS - 1) + [DayVerdict(absent=True)]))
		changed = _month(_worked(DAYS - 2) + [DayVerdict(absent=True)] * 2)
		with self.assertRaises(frappe.ValidationError):
			self._submit(slip, changed)


class TestTheReportAndTheSlipAgree(LinesCase):
	"""Real attendance and punches: the salary report row and the draft slip say the same thing."""

	def test_each_line_column_is_the_slips_line(self):
		_work(self.emp, red_days=3, normal_days=5)                          # then days with no record
		frappe.get_doc({"doctype": "Attendance", "employee": self.emp, "company": base.COMPANY,
		                "attendance_date": add_days(START, 8), "status": "Absent",
		                "shift": base.SHIFT}).insert(ignore_permissions=True).submit()
		slip = _slip(self.emp)
		_c, rows, _m = report.execute({"company": base.COMPANY, "from_date": str(START),
		                                "to_date": str(END), "employee": self.emp})[:3]
		row = [r for r in rows if r["employee"] == self.emp][0]
		self.assertGreater(row["short_hours_deduction"], 0)
		self.assertGreater(row["absence_deduction"], 0)
		self.assertGreater(row["not_on_payroll_deduction"], 0)
		for column, component in (("absence_deduction", ABSENCE), ("short_hours_deduction", SHORT),
		                          ("not_on_payroll_deduction", NOT_ON), ("late_window_deduction", LATE),
		                          ("double_deduction", DOUBLE), ("held_deduction", HELD),
		                          ("unpaid_leave_deduction", UNPAID), ("leave_credit_earning", CREDIT)):
			self.assertAlmostEqual(row[column], _amount(slip, component), delta=0.02, msg=column)
		self.assertAlmostEqual(row["basic_shown"], _amount(slip, BASIC), delta=0.02)
		self.assertEqual(row["monthly_salary"], flt(BASE, 2))
		self.assertAlmostEqual(row["net"], flt(slip.net_pay, 2), delta=0.02)
		# And the report's own chain: Basic shown less the lines is Basic earned.
		self.assertAlmostEqual(
			row["basic_shown"] - row["absence_deduction"] - row["short_hours_deduction"]
			- row["late_window_deduction"] - row["double_deduction"] - row["held_deduction"]
			- row["unpaid_leave_deduction"] - row["not_on_payroll_deduction"] + row["leave_credit_earning"],
			row["basic"], delta=0.02)


class TestRoundOneFixes(LinesCase):
	"""ALV-752 fix round 1 (the test report's D5 and the no-Basic-row note)."""

	def test_the_report_leaves_the_line_columns_blank_for_a_range_that_is_not_one_whole_month(self):
		_work(self.emp, red_days=3, normal_days=5)
		args = {"company": base.COMPANY, "employee": self.emp}
		def row(**kw):
			_c, rows, _m = report.execute(dict(args, **kw))[:3]
			return [r for r in rows if r["employee"] == self.emp][0]
		part = row(from_date=str(START), to_date=str(add_days(START, 14)))
		whole = row(from_date=str(START), to_date=str(END))
		for column in ("absence_deduction", "short_hours_deduction", "held_deduction", "unpaid_leave_deduction",
		               "not_on_payroll_deduction", "leave_credit_earning", "basic_shown"):
			self.assertIsNone(part[column], column)
			self.assertIsNotNone(whole[column], column)
		self.assertIsNotNone(part["net"])

	def test_a_slip_with_no_basic_row_tells_hr_why_it_has_no_lines(self):
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		slip = _slip(self.emp, summary)
		slip.flags.alvoraa_notes = None
		payroll_slip._show_whole_basic(slip, summary, frappe.get_doc("Alvoraa Payroll Rule Set", base._rule_set()),
		                               None, 0)
		self.assertTrue([n for n in slip.flags.alvoraa_notes or [] if "no Basic row" in n])


class TestRoundTwo(LinesCase):
	"""ALV-752 fix round 2 (the review's B1 and M2, the security review's B1, M1 and m1)."""

	def _foreign(self, emp, component, amount, ref_doctype=None):
		"""An Additional Salary on a line component that the engine did not write."""
		doc = frappe.get_doc({
			"doctype": "Additional Salary", "employee": emp, "company": base.COMPANY, "currency": "INR",
			"salary_component": component, "type": "Earning" if component in (CREDIT, "Leave Encashment") else "Deduction",
			"amount": amount, "payroll_date": END, "overwrite_salary_structure_amount": 1,
			"ref_doctype": ref_doctype, "ref_docname": "X" if ref_doctype else None})
		doc.flags.ignore_permissions = True
		doc.flags.ignore_links = True
		doc.insert()
		doc.submit()
		return doc

	def _submit_and_net(self, slip, summary):
		slip.reload()
		slip.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			slip.submit()
		return flt(frappe.db.get_value("Salary Slip", slip.name, "net_pay"), 2)

	def test_a_line_hr_typed_on_a_line_component_does_not_stop_the_slip_or_the_submit(self):
		summary = _month(_worked(DAYS - 2) + [DayVerdict(absent=True)] * 2)
		self._foreign(self.emp, ABSENCE, 1000.0)
		self._foreign(self.old_way, ABSENCE, 1000.0)
		new, old = self.both(summary)
		# The engine's own Absence line is on the slip, Basic is whole, Net is what the old way pays.
		self.assertEqual(flt(new.net_pay, 2), flt(old.net_pay, 2))
		self.assertEqual(_amount(new, BASIC), flt(BASE, 2))
		self.assertEqual(len([r for r in new.deductions if r.salary_component == ABSENCE]), 2)
		self.assertEqual(self._submit_and_net(new, summary), flt(old.net_pay, 2))

	def test_a_stock_leave_encashment_record_is_left_alone_and_the_slip_still_submits(self):
		"""Stock Frappe HR Leave Encashment writes an Additional Salary on 'Leave Encashment'. That is
		not one of our components (ours is 'Leave Credit Pay'), so it is paid as it always was."""
		stock = "Leave Encashment"
		self.assertNotIn(stock, payroll_slip.LINE_NAMES)
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		self._foreign(self.emp, stock, 700.0, ref_doctype="Leave Encashment")
		self._foreign(self.old_way, stock, 700.0, ref_doctype="Leave Encashment")
		new, old = self.both(summary)
		self.assertEqual(flt(new.net_pay, 2), flt(old.net_pay, 2))
		self.assertEqual(_amount(new, BASIC), flt(BASE, 2))
		self.assertTrue(_row(new, ABSENCE))
		self.assertEqual(_amount(new, stock), 700.0)
		self.assertEqual(self._submit_and_net(new, summary), flt(old.net_pay, 2))

	def test_a_foreign_line_is_never_cancelled_or_dropped_by_the_engine(self):
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		mine = self._foreign(self.emp, ABSENCE, 1000.0)
		slip = _slip(self.emp, summary)
		_slip_again = frappe.get_doc("Salary Slip", slip.name)
		self.assertEqual(frappe.db.get_value("Additional Salary", mine.name, "docstatus"), 1)
		self.assertIn(mine.name, [r.additional_salary for r in _slip_again.deductions])

	def test_no_message_that_reaches_the_error_log_carries_a_pay_figure(self):
		"""The three ValueErrors of _split_shortfall are logged with the slip name; a rupee figure in
		them would show pay to a role that cannot open the slip."""
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		for shortfall in (12345.67, 1033.33 + 0.5, 0.11):
			try:
				payroll_slip._split_shortfall(summary, shortfall, 0.05)
			except ValueError as e:
				self.assertFalse([ch for ch in str(e) if ch.isdigit()], str(e))
		from types import SimpleNamespace
		none = SimpleNamespace(**{f: 0 for _n, _a, f in payroll_slip.ATTENDANCE_LINES})
		tiny = SimpleNamespace(**dict(none.__dict__, absence_deduction=0.01))
		for figures, shortfall in ((none, 4321.0), (none, 0.03), (tiny, -0.03)):
			with self.assertRaises(ValueError) as ctx:
				payroll_slip._split_shortfall(figures, shortfall, 0.05)
			self.assertFalse([ch for ch in str(ctx.exception) if ch.isdigit()], str(ctx.exception))

	def test_a_component_left_out_of_the_totals_sends_the_slip_back_to_old_pricing(self):
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		for flag in ("do_not_include_in_total", "statistical_component"):
			frappe.db.set_value("Salary Component", ABSENCE, flag, 1)
			try:
				self.assertTrue([p for p in payroll_slip._line_problems(summary) if ABSENCE in p], flag)
				slip = _slip(self.emp, summary)
				self.assertEqual(_amount(slip, BASIC), flt(summary.earning_basic, 2), flag)
				self.assertFalse(_row(slip, ABSENCE), flag)
			finally:
				frappe.db.set_value("Salary Component", ABSENCE, flag, 0)
				_wipe(self.emp, self.old_way)

	def test_a_disabled_engine_record_is_not_counted_as_the_live_line(self):
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		slip = _slip(self.emp, summary)
		name = frappe.get_all("Additional Salary", filters={"employee": self.emp, "salary_component": ABSENCE,
		                                                   "docstatus": 1}, pluck="name")[0]
		frappe.db.set_value("Additional Salary", name, "disabled", 1)
		made = payroll_slip._set_additional_salary(slip, ABSENCE, 1033.33, END, frappe.get_doc(
			"Alvoraa Payroll Rule Set", base._rule_set()))
		self.assertNotEqual(made, name)

	def test_a_net_that_moved_since_the_draft_refuses_the_submit(self):
		"""A Basic-based row added to the structure after the draft was saved prices Basic whole."""
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		slip = _slip(self.emp, summary)
		real = payroll_slip._net_without_lines
		with patch.object(payroll_slip, "_net_without_lines", side_effect=lambda d: real(d) + 5):
			with self.assertRaises(frappe.ValidationError) as ctx:
				slip.reload()
				slip.flags.ignore_permissions = True
				with patch.object(payroll_slip, "month_summary", return_value=summary):
					slip.submit()
		self.assertIn("Net pay", str(ctx.exception))
		self.assertEqual(frappe.db.get_value("Salary Slip", slip.name, "docstatus"), 0)

	def test_a_failed_take_back_stops_the_save_instead_of_saving_a_refused_net(self):
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		slip = _slip(self.emp, summary)
		slip.reload()
		slip.flags.ignore_permissions = True
		rule_set = frappe.get_doc("Alvoraa Payroll Rule Set", base._rule_set())
		with patch.object(payroll_slip, "_write_lines", side_effect=RuntimeError("cancel failed")):
			with self.assertRaises(payroll_slip.LinesStuck):
				payroll_slip._keep_old_pricing(slip, rule_set, _row(slip, BASIC), "why")

	def test_a_failed_take_back_stops_a_real_save_and_undoes_its_half_writes(self):
		summary = _month(_worked(DAYS - 1) + [DayVerdict(absent=True)])
		frappe.db.set_value("Salary Component", ABSENCE, "disabled", 1)    # sends the slip to the fallback
		before = frappe.db.get_value("Employee", self.emp, "middle_name")

		def half_done(doc, lines, rule_set):
			if not lines:
				frappe.db.set_value("Employee", self.emp, "middle_name", "HALFWAY")
				raise RuntimeError("cancel failed")
			return False
		with patch.object(payroll_slip, "_write_lines", side_effect=half_done):
			with self.assertRaises(payroll_slip.LinesStuck):
				_slip(self.emp, summary)
		self.assertEqual(frappe.db.get_value("Employee", self.emp, "middle_name"), before)


def _tick(on):
	frappe.db.set_value("Alvoraa Payroll Rule Set", base._rule_set(), "show_pay_losses_as_lines", 1 if on else 0)
	frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")


def _fingerprint(doc):
	rows = lambda t: sorted((r.salary_component, flt(r.amount, 2), flt(r.default_amount, 2),
	                         r.depends_on_payment_days) for r in doc.get(t))
	return {"earnings": rows("earnings"), "deductions": rows("deductions"), "net": flt(doc.net_pay, 2),
	        "gross": flt(doc.gross_pay, 2), "payment_days": flt(doc.payment_days, 3),
	        "total_working_days": flt(doc.total_working_days, 3), "absent_days": flt(doc.absent_days, 3)}


class TestRoundThreeTick(LinesCase):
	"""ALV-752 round 3 (a): the rule set's tick. Off is how every company behaves until a human ticks it."""

	def tearDown(self):
		_tick(True)
		super().tearDown()

	def _busy_month(self):
		return _month(_worked(DAYS - 4) + [DayVerdict(absent=True), DayVerdict(slab_quarters=2),
		                                   DayVerdict(extra_quarters=1), DayVerdict(held=True)])

	def test_off_a_slip_is_priced_exactly_as_it_was_before_the_lines_existed(self):
		summary = self._busy_month()
		_tick(False)
		off = _slip(self.emp, summary)
		_tick(True)
		with patch.object(payroll_slip, "_whole_month_basic_row", return_value=None):
			before = _slip(self.old_way, summary)       # the same pricing the base commit gives
		self.assertEqual(_fingerprint(off), _fingerprint(before))
		self.assertEqual(_amount(off, BASIC), flt(summary.earning_basic, 2))
		for c in payroll_slip.LINE_NAMES:
			self.assertIsNone(_row(off, c), c)
		self.assertEqual(frappe.db.count("Additional Salary", {"employee": self.emp, "salary_component":
		                                                      ("in", payroll_slip.LINE_NAMES)}), 0)

	def test_off_there_is_no_note_about_lines_and_no_refusal_at_submit(self):
		summary = self._busy_month()
		_tick(False)
		slip = _slip(self.emp, summary)
		notes = _notes(slip)
		self.assertNotIn("Held Days (Not Paid Yet)", notes)
		self.assertNotIn("whole month", notes)
		slip.reload()
		slip.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", side_effect=AssertionError("looked at the month")):
			payroll_slip.check_attendance_lines_before_submit(slip)     # returns before it looks at the month
		self.assertEqual(_submit_net(slip, summary), _fingerprint(slip)["net"])

	def test_on_the_same_month_does_have_the_lines(self):
		summary = self._busy_month()
		slip = _slip(self.emp, summary)
		self.assertTrue(_row(slip, ABSENCE))
		self.assertIn("Held Days (Not Paid Yet)", _notes(slip))

	def test_switching_the_tick_off_takes_the_lines_back_at_the_next_save_and_nothing_else_moves(self):
		summary = self._busy_month()
		slip = _slip(self.emp, summary)
		on_net = flt(slip.net_pay, 2)
		self.assertTrue(_row(slip, ABSENCE))
		_tick(False)
		slip = base._resave(slip, summary)
		self.assertEqual(flt(slip.net_pay, 2), on_net)
		self.assertEqual(_amount(slip, BASIC), flt(summary.earning_basic, 2))
		for c in payroll_slip.LINE_NAMES:
			self.assertIsNone(_row(slip, c), c)
		self.assertEqual(frappe.db.count("Additional Salary", {"employee": self.emp, "docstatus": 1,
		                                                      "salary_component": ("in", payroll_slip.LINE_NAMES)}), 0)

	def test_switching_the_tick_off_leaves_a_submitted_slip_alone(self):
		summary = self._busy_month()
		slip = _slip(self.emp, summary)
		slip.reload()
		slip.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			slip.submit()
		before = _fingerprint(frappe.get_doc("Salary Slip", slip.name))
		_tick(False)
		after = frappe.get_doc("Salary Slip", slip.name)
		self.assertEqual(after.docstatus, 1)
		self.assertEqual(_fingerprint(after), before)

	def test_report_off_has_no_line_columns_but_keeps_the_double_deduction_ones(self):
		_work(self.emp, red_days=3, normal_days=5)
		args = {"company": base.COMPANY, "employee": self.emp, "from_date": str(START), "to_date": str(END)}

		def row():
			_c, rows, _m = report.execute(dict(args))[:3]
			return [r for r in rows if r["employee"] == self.emp][0]
		lines = ("absence_deduction", "short_hours_deduction", "held_deduction", "unpaid_leave_deduction",
		         "not_on_payroll_deduction", "leave_credit_earning", "basic_shown")
		_tick(False)
		off = row()
		_tick(True)
		on = row()
		for c in lines:
			self.assertIsNone(off[c], c)
			self.assertIsNotNone(on[c], c)
		for c in ("double_quarters", "double_deduction", "late_window_deduction", "basic", "net"):
			self.assertIsNotNone(off[c], c)
			self.assertEqual(off[c], on[c], c)


def _notes(slip):
	return " ".join(frappe.get_all("Comment", filters={"reference_doctype": "Salary Slip", "reference_name": slip.name,
	                                                 "comment_type": "Comment"}, pluck="content"))


def _submit_net(slip, summary):
	slip.reload()
	slip.flags.ignore_permissions = True
	with patch.object(payroll_slip, "month_summary", return_value=summary):
		slip.submit()
	return flt(frappe.db.get_value("Salary Slip", slip.name, "net_pay"), 2)


class TestRoundThreeLeaveCreditPay(LinesCase):
	"""(b): the leave-credit earning is its own component and never the stock Leave Encashment."""

	def _credit_summary(self):
		return _month(_worked(DAYS), earns_leave_credits=True, period_days=15, credit_per_period=3, monthly_cap=3)

	def test_the_component_is_leave_credit_pay_and_it_is_made_with_the_right_flags(self):
		self.assertEqual(CREDIT, "Leave Credit Pay")
		frappe.delete_doc("Salary Component", CREDIT, force=True, ignore_permissions=True)
		payroll_slip.make_line_components()
		c = frappe.db.get_value("Salary Component", CREDIT, ["type", "depends_on_payment_days", "disabled",
		                                                     "do_not_include_in_total", "statistical_component"],
		                        as_dict=True)
		self.assertEqual((c.type, c.depends_on_payment_days, c.disabled, c.do_not_include_in_total,
		                  c.statistical_component), ("Earning", 0, 0, 0, 0))

	def test_on_the_credit_is_written_as_leave_credit_pay_never_as_leave_encashment(self):
		slip = _slip(self.emp, self._credit_summary())
		self.assertTrue(_row(slip, "Leave Credit Pay"))
		self.assertIsNone(_row(slip, "Leave Encashment"))
		self.assertEqual(frappe.db.count("Additional Salary", {"employee": self.emp, "salary_component":
		                                                      "Leave Encashment"}), 0)
		self.assertEqual(frappe.db.count("Additional Salary", {"employee": self.emp, "docstatus": 1,
		                                                      "salary_component": "Leave Credit Pay"}), 1)

	def test_off_nothing_is_written_for_the_credit_on_either_component(self):
		_tick(False)
		try:
			slip = _slip(self.emp, self._credit_summary())
		finally:
			_tick(True)
		for c in ("Leave Credit Pay", "Leave Encashment"):
			self.assertIsNone(_row(slip, c), c)
			self.assertEqual(frappe.db.count("Additional Salary", {"employee": self.emp, "salary_component": c}), 0)

	def test_a_stock_leave_encashment_component_that_depends_on_payment_days_no_longer_matters(self):
		"""DTC's real shape: the stock component is scaled by payment days. The credit no longer uses it."""
		frappe.db.set_value("Salary Component", "Leave Encashment", "depends_on_payment_days", 1)
		try:
			slip = _slip(self.emp, self._credit_summary())
			self.assertTrue(_row(slip, "Leave Credit Pay"))
			self.assertEqual(_amount(slip, BASIC), flt(BASE, 2))
		finally:
			frappe.db.set_value("Salary Component", "Leave Encashment", "depends_on_payment_days", 0)


class TestRoundThreeRecoveryLimit(LinesCase):
	"""(c): slice 181 measures against pay earned, as before, when the slip carries lines."""

	def _with_advance(self, slip, amount):
		slip.append("deductions", {"salary_component": rl.ADVANCE_COMPONENT, "amount": amount})
		return slip

	def _found(self, slip):
		slip.set_onload("alvoraa_recovery", None)
		rl.slip_onload(slip)
		return slip.get_onload("alvoraa_recovery")

	def test_a_recovery_over_the_limit_on_old_pricing_still_shows_over_with_the_same_percentage(self):
		summary = _month(_worked(DAYS - 12) + [DayVerdict(absent=True)] * 12)   # 19 days paid
		new, old = self.both(summary)
		recovery = flt(summary.earning_basic * 0.55, 2)                            # 55% of pay earned
		self._with_advance(new, recovery)
		self._with_advance(old, recovery)
		self.assertGreater(flt(new.gross_pay), flt(old.gross_pay))               # the lines made gross larger
		found_new, found_old = self._found(new), self._found(old)
		self.assertEqual(found_old["state"], "over")
		self.assertEqual(found_new["state"], "over")
		for k in ("pct", "total", "gross", "limit"):
			self.assertEqual(found_new[k], found_old[k], k)

	def test_a_slip_with_no_lines_is_measured_on_its_own_gross(self):
		slip = _slip(self.emp, _month(_worked(DAYS)))
		self._with_advance(slip, 1000)
		self.assertEqual(self._found(slip)["gross"], flt(slip.gross_pay))

	def test_the_payroll_entry_line_agrees_with_the_slip(self):
		summary = _month(_worked(DAYS - 12) + [DayVerdict(absent=True)] * 12)
		slip = _slip(self.emp, summary)
		recovery = flt(summary.earning_basic * 0.55, 2)
		entry = "T181-ALV752-PE"
		rl_fx.add_entry(base.COMPANY, entry)
		try:
			frappe.db.set_value("Salary Slip", slip.name, "payroll_entry", entry)
			frappe.get_doc({"doctype": "Salary Detail", "name": slip.name + "-adv", "parent": slip.name,
			                "parenttype": "Salary Slip", "parentfield": "deductions", "idx": 99,
			                "salary_component": rl.ADVANCE_COMPONENT, "amount": recovery}).db_insert()
			doc = frappe.get_doc("Payroll Entry", entry)
			rl.entry_onload(doc)
			found = doc.get_onload("alvoraa_recovery_entry")
			self.assertEqual(found["over"], 1)
		finally:
			frappe.db.delete("Salary Detail", {"name": slip.name + "-adv"})
			frappe.db.delete("Payroll Entry", {"name": entry})


class TestRoundFour(LinesCase):
	"""ALV-752 round 4: the tick-off gap, a hand-typed line kept on a slip with no Basic row, and the
	report showing the slip's own figures."""

	def tearDown(self):
		_tick(True)
		super().tearDown()

	def _on_draft(self):
		summary = _month(_worked(DAYS - 3) + [DayVerdict(absent=True)] * 3)
		return _slip(self.emp, summary), summary

	def test_a_draft_that_still_carries_lines_is_refused_when_the_tick_is_off(self):
		slip, summary = self._on_draft()
		_tick(False)
		slip.reload()
		slip.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			with self.assertRaises(frappe.ValidationError) as ctx:
				slip.submit()
		self.assertIn("Save the slip again first", str(ctx.exception))
		self.assertEqual(frappe.db.get_value("Salary Slip", slip.name, "docstatus"), 0)
		# and once saved (lines taken back) it submits at the same Net
		slip = base._resave(slip, summary)
		self.assertEqual(self._net_after_submit(slip, summary), flt(slip.net_pay, 2))

	def _net_after_submit(self, slip, summary):
		slip.reload()
		slip.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			slip.submit()
		return flt(frappe.db.get_value("Salary Slip", slip.name, "net_pay"), 2)

	def test_a_tick_off_slip_with_no_lines_is_not_refused(self):
		_tick(False)
		summary = _month(_worked(DAYS - 3) + [DayVerdict(absent=True)] * 3)
		slip = _slip(self.emp, summary)
		self.assertTrue(self._net_after_submit(slip, summary))

	def test_a_failed_take_back_with_the_tick_off_stops_the_save_and_undoes_its_half_writes(self):
		slip, summary = self._on_draft()
		_tick(False)
		before = frappe.db.get_value("Employee", self.emp, "middle_name")
		real = payroll_slip._write_lines

		def half_done(doc, lines, rule_set):
			frappe.db.set_value("Employee", self.emp, "middle_name", "HALFWAY")
			raise RuntimeError("cancel failed")
		slip.reload()
		slip.flags.ignore_permissions = True
		with patch.object(payroll_slip, "_write_lines", side_effect=half_done), \
		     patch.object(payroll_slip, "month_summary", return_value=summary):
			with self.assertRaises(payroll_slip.LinesStuck):
				slip.save()
		self.assertEqual(frappe.db.get_value("Employee", self.emp, "middle_name"), before)

	def test_a_line_hr_typed_stays_on_a_slip_that_has_no_basic_row(self):
		"""A part month has no whole-month Basic, so no lines are written; a line HR typed on one of the
		line components must not be dropped from the draft."""
		emp = self.emp
		doc = frappe.get_doc({
			"doctype": "Additional Salary", "employee": emp, "company": base.COMPANY, "currency": "INR",
			"salary_component": ABSENCE, "type": "Deduction", "amount": 1000.0,
			"payroll_date": add_days(START, 10), "overwrite_salary_structure_amount": 1})
		doc.flags.ignore_permissions = True
		doc.insert()
		doc.submit()
		last = add_days(START, 14)
		summary = _month(_worked(15))
		slip = frappe.get_doc({"doctype": "Salary Slip", "employee": emp, "company": base.COMPANY,
		                       "start_date": START, "end_date": last, "posting_date": last,
		                       "payroll_frequency": "Monthly", "currency": "INR"})
		slip.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			slip.insert()
		self.assertIn(doc.name, [r.additional_salary for r in slip.deductions])
		self.assertEqual(_amount(slip, ABSENCE), 1000.0)

	def test_the_report_and_the_slip_show_the_same_figure_for_every_line(self):
		"""The slip puts the paise left over from rounding on its largest line; so does the report."""
		_work(self.emp, red_days=3, normal_days=5)
		_c, rows, _m = report.execute({"company": base.COMPANY, "employee": self.emp,
		                              "from_date": str(START), "to_date": str(END)})[:3]
		row = [r for r in rows if r["employee"] == self.emp][0]
		summary = payroll_slip.month_summary(self.emp, base.COMPANY, START, END)
		slip = _slip(self.emp, summary)
		for figure, component in (("absence_deduction", ABSENCE), ("short_hours_deduction", SHORT),
		                          ("late_window_deduction", LATE), ("double_deduction", DOUBLE),
		                          ("held_deduction", HELD), ("unpaid_leave_deduction", UNPAID),
		                          ("not_on_payroll_deduction", NOT_ON), ("leave_credit_earning", CREDIT)):
			self.assertEqual(flt(row[figure], 2), _amount(slip, component), figure)
		self.assertEqual(flt(row["basic_shown"], 2), _amount(slip, BASIC))

	def test_the_report_figures_match_the_slip_where_the_paise_land_on_the_largest_line(self):
		"""Three absent days, two held, two days of short hours at 31,000 a 30-day month: the rounded
		lines add to a paisa more than the loss, so the slip's largest line (Absence) is 3,099.99, not 3,100.00."""
		if DAYS != 30:
			self.skipTest("the paisa only falls out in a 30-day month")
		summary = _month(_worked(DAYS - 6) + [DayVerdict(absent=True)] * 3 + [DayVerdict(held=True)] * 2
		                 + [DayVerdict(slab_quarters=8)])
		slip = _slip(self.emp, summary)
		self.assertNotEqual(flt(summary.absence_deduction, 2), _amount(slip, ABSENCE))     # the raw figure is not the slip's
		row = report._row(frappe._dict(name=self.emp, employee_name="Lina", branch=None, department=None,
		                           employment_type=None, base=BASE), summary, True, DAYS)
		for figure, component in (("absence_deduction", ABSENCE), ("short_hours_deduction", SHORT),
		                          ("held_deduction", HELD)):
			self.assertEqual(flt(row[figure], 2), _amount(slip, component), figure)
		self.assertEqual(flt(row["basic_shown"], 2), _amount(slip, BASIC))
