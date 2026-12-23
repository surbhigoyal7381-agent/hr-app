"""ALV-768, independent QA round, money side: a month holding the false-break day, through the real
Salary Slip (the slip's own month_summary), the Salary Components and Workings report, and the ALV-752
lines tick both on and off. Built on slice 067's fixtures (company, structure, rule set). MADE-UP people.

The control is a second person with a clean 10:00-18:00 day on the same date: the false-break person
must cost exactly the same, on the slip and in the report, with the tick on and with it off. Each
test also proves it can reach the bug: with the limit set to 0 (the old behaviour) the false-break
person DOES lose pay.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, flt

from alvoraa_portal import payroll_slip
from alvoraa_portal.alvoraa_portal.report.salary_components_and_workings import (
	salary_components_and_workings as report,
)
from alvoraa_portal.tests import test_pay_slip_marks_067 as base
from alvoraa_portal.tests.test_pay_slip_marks_067 import COMPANY, END, JUNIOR, START, _employee, _insert, _slip, _wipe

FALSE_BREAK = ("09:48:31", "09:51:12", "18:05:00", "18:10:00")  # shift 10:00-18:00 in the 067 fixture
CLEAN = ("10:00:00", "18:00:00")


def setUpModule():
	base.setUpModule()
	payroll_slip.make_line_components()
	frappe.db.commit()


class TestAMonthWithTheFalseBreakDay(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.rs = base._rule_set()
		self.saved = frappe.db.get_value("Alvoraa Payroll Rule Set", self.rs, [
			"enabled", "show_pay_losses_as_lines", "break_allowance_minutes", "count_shift_hours_only",
			"longest_break_minutes"], as_dict=True)
		self.rules(enabled=1, show_pay_losses_as_lines=1, break_allowance_minutes=40,
		           count_shift_hours_only=1, longest_break_minutes=180)
		self.liar = _employee("Qaliar", grade=JUNIOR)
		self.control = _employee("Qacontrol", grade=JUNIOR)
		_wipe(self.liar, self.control)
		self.day(self.liar, FALSE_BREAK)
		self.day(self.control, CLEAN)

	def tearDown(self):
		frappe.set_user("Administrator")
		_wipe(self.liar, self.control)
		self.rules(**self.saved)
		frappe.db.commit()

	def rules(self, **values):
		frappe.db.set_value("Alvoraa Payroll Rule Set", self.rs, values)
		frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")

	def day(self, emp, times):
		_insert({"doctype": "Attendance", "employee": emp, "company": COMPANY, "attendance_date": START,
		         "status": "Present", "shift": base.SHIFT}, submit=True)
		for t in times:
			_insert({"doctype": "Employee Checkin", "employee": emp, "time": "%s %s" % (START, t),
			         "shift": base.SHIFT})

	def slip_lines(self, emp):
		doc = _slip(emp)
		rows = {r.salary_component: flt(r.amount, 2) for r in doc.earnings + doc.deductions}
		return flt(doc.net_pay, 2), {c: a for c, a in rows.items() if c in payroll_slip.LINE_NAMES and a}

	def report_row(self, emp):
		out = report.execute({"company": COMPANY, "from_date": str(START), "to_date": str(END)})
		rows = out[1]
		mine = [r for r in rows if emp in (r.get("employee"), r.get("employee_name"), r.get("name")) or
		        any(emp == v for v in r.values())]
		self.assertEqual(len(mine), 1, [list(r.items())[:4] for r in rows][:3])
		self.assertTrue(any(isinstance(v, (int, float)) and v for v in mine[0].values()), mine[0])
		return mine[0]

	def test_the_slip_with_the_lines_tick_on_costs_the_same_as_the_clean_day_and_has_no_loss_line(self):
		net_liar, lines_liar = self.slip_lines(self.liar)
		net_ctl, lines_ctl = self.slip_lines(self.control)
		self.assertEqual(lines_liar.get(payroll_slip.SHORT_HOURS_COMPONENT), lines_ctl.get(payroll_slip.SHORT_HOURS_COMPONENT))
		self.assertEqual(lines_liar, lines_ctl)
		self.assertEqual(net_liar, net_ctl)

	def test_the_slip_with_the_lines_tick_off_costs_the_same_too(self):
		self.rules(show_pay_losses_as_lines=0)
		net_liar, lines_liar = self.slip_lines(self.liar)
		net_ctl, lines_ctl = self.slip_lines(self.control)
		self.assertEqual((net_liar, lines_liar), (net_ctl, lines_ctl))
		self.assertEqual(lines_liar, {})

	def test_the_salary_working_report_shows_no_loss_for_the_day_tick_on_and_off(self):
		for tick in (1, 0):
			self.rules(show_pay_losses_as_lines=tick)
			liar, ctl = self.report_row(self.liar), self.report_row(self.control)
			same = {k: v for k, v in liar.items() if k in ctl and k not in ("employee", "employee_name", "name")}
			self.assertEqual(same, {k: ctl[k] for k in same}, "tick=%s" % tick)
			self.assertGreater(len(same), 10)

	def test_the_tests_above_can_reach_the_bug_with_no_limit_the_false_break_person_loses_pay(self):
		self.rules(longest_break_minutes=0)
		net_liar, lines_liar = self.slip_lines(self.liar)
		net_ctl, _ = self.slip_lines(self.control)
		self.assertLess(net_liar, net_ctl)
		self.assertTrue(lines_liar, "with the old behaviour a loss line should appear")
