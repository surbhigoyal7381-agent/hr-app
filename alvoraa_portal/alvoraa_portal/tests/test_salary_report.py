"""The salary components report: does it run, and does it agree with the slip?

The report itself is deliberately thin - every figure comes from
`payroll_slip.month_summary`, the same call the salary slip makes, and the
arithmetic behind that has its own 105 tests. So what is worth testing here is
the part the report owns:

  it runs at all, with the right columns;
  it says something useful on a company with no rules rather than showing an
  empty grid;
  its numbers are the slip's numbers, not a second opinion;
  and it writes nothing, because it will be run against months that are closed.
"""

import io
import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, flt, getdate, nowdate

from alvoraa_portal.tests.utils import ensure_fiscal_years, ensure_warehouse_type

from alvoraa_portal.alvoraa_portal.report.salary_components_and_workings import (
	salary_components_and_workings as report,
)

COMPANY = "Salary Report Test Co"
ABBR = "SRTC"
SHIFT = "Salary Report Test Shift"
BASE = 31000


def _gender():
	"""Whatever this site calls a gender. Hard-coding one fails on a bench
	that has never had the fixtures loaded, which is how CI builds its site."""
	existing = frappe.db.get_value("Gender", {}, "name")
	if existing:
		return existing
	return frappe.get_doc({"doctype": "Gender", "gender": "Other"}
	                      ).insert(ignore_permissions=True).name


def _early_this_year():
	"""A date inside the fiscal year, which `setUpModule` makes sure exists.

	TWO WRONG ANSWERS BEFORE THIS ONE, and the right one was already in the
	repo. A Salary Structure Assignment refuses a date outside an active
	fiscal year.

	First attempt hard-coded "2024-01-01". That passed on a bench with years
	of fiscal years and errored on every CI run.

	Second attempt read the active year instead of assuming one - and failed
	worse, 8 errors instead of 4, because it ran per test rather than once:

	    FiscalYearError: Date 2026-10-16 is not in any active Fiscal Year

	A brand-new CI site has NO fiscal year at all. Not a missing 2024 - none.
	So reading the active year cannot work either; the year has to be MADE.

	`tests/utils.ensure_fiscal_years()` has done exactly that since 24 Sep
	2026, and its docstring names this error and this cause. It was there the
	whole time.
	"""
	from erpnext.accounts.utils import get_fiscal_year

	fy = get_fiscal_year(nowdate(), as_dict=True)
	# Far enough back that the salary and the period both sit inside it, and
	# never before the year starts.
	return max(getdate(fy.year_start_date), getdate(add_days(nowdate(), -60)))


def setUpModule():
	# BEFORE ANYTHING ELSE. A brand-new CI site has no Fiscal Year at all, and
	# a Salary Structure Assignment will not save without one. Making it here
	# costs one query when it already exists, and is the difference between
	# this module running and every test in it erroring in setUp.
	ensure_fiscal_years()

	if not frappe.db.exists("Company", COMPANY):
		ensure_warehouse_type()
		frappe.get_doc({"doctype": "Company", "company_name": COMPANY,
		                "abbr": ABBR, "default_currency": "INR",
		                "country": "India"}).insert(ignore_permissions=True)
	if not frappe.db.exists("Shift Type", SHIFT):
		frappe.get_doc({"doctype": "Shift Type", "name": SHIFT,
		                "start_time": "10:00:00", "end_time": "18:00:00"}
		               ).insert(ignore_permissions=True)
	if not frappe.db.get_value("Alvoraa Payroll Rule Set", {"company": COMPANY}):
		doc = frappe.get_doc({
			"doctype": "Alvoraa Payroll Rule Set", "company": COMPANY,
			"enabled": 1, "grace_minutes": 6, "free_reds_per_month": 2,
			"special_day_multiplier": 2, "leave_threshold_days": 15,
			"accrual_month_days": 30,
			"slabs": [
				{"percent_from": 0, "percent_to": 50, "quarters_off": 2,
				 "raises_red": 1},
				{"percent_from": 50, "percent_to": 90, "quarters_off": 1,
				 "raises_red": 0},
				{"percent_from": 90, "percent_to": 100, "quarters_off": 0,
				 "raises_red": 0},
			],
			"mark_rates": [{"grade": "Junior", "amount_per_mark": 100}],
		})
		doc.flags.ignore_permissions = True
		doc.insert()
	frappe.db.commit()


class SalaryReportCase(FrappeTestCase):
	def setUp(self):
		self.start = getdate(add_days(nowdate(), -6))
		self.emp = self._employee()

	def _employee(self):
		doc = frappe.get_doc({
			"doctype": "Employee", "first_name": "Report Subject",
			"company": COMPANY, "date_of_birth": "1990-01-01",
			"date_of_joining": str(_early_this_year()), "gender": _gender(),
			"status": "Active", "default_shift": SHIFT,
		})
		doc.flags.ignore_permissions = True
		doc.insert()
		return doc.name

	def _paid(self, base=BASE):
		"""A monthly basic, which every money column hangs off."""
		ss = frappe.db.get_value("Salary Structure",
		                         {"docstatus": 1, "company": COMPANY}, "name")
		if not ss:
			comp = ABBR + " Basic"
			if not frappe.db.exists("Salary Component", comp):
				frappe.get_doc({"doctype": "Salary Component",
				                "salary_component": comp, "type": "Earning",
				                "salary_component_abbr": "SRB"}
				               ).insert(ignore_permissions=True)
			d = frappe.get_doc({
				"doctype": "Salary Structure", "name": ABBR + " Structure",
				"company": COMPANY, "payroll_frequency": "Monthly",
				"currency": "INR",
				"earnings": [{"salary_component": comp,
				              "amount_based_on_formula": 1, "formula": "base"}]})
			d.flags.ignore_permissions = True
			d.insert()
			d.submit()
			ss = d.name
		a = frappe.get_doc({"doctype": "Salary Structure Assignment",
		                    "employee": self.emp, "salary_structure": ss,
		                    "from_date": str(_early_this_year()), "base": base,
		                    "company": COMPANY})
		a.flags.ignore_permissions = True
		a.insert()
		a.submit()

	def _days(self, n=5):
		for i in range(n):
			day = add_days(self.start, i)
			att = frappe.get_doc({"doctype": "Attendance", "employee": self.emp,
			                      "company": COMPANY, "attendance_date": day,
			                      "status": "Present", "shift": SHIFT})
			att.flags.ignore_permissions = True
			att.insert()
			att.submit()
			for t in ("10:02:00", "17:45:00"):
				c = frappe.get_doc({"doctype": "Employee Checkin",
				                    "employee": self.emp,
				                    "time": "%s %s" % (day, t), "shift": SHIFT})
				c.flags.ignore_permissions = True
				c.insert()

	def run_it(self, **kw):
		args = {"company": COMPANY, "from_date": str(self.start),
		        "to_date": nowdate()}
		args.update(kw)
		out = report.execute(args)
		return out[0], out[1], out[2]


class TestFrappeCanActuallyFindIt(FrappeTestCase):
	"""THE TEST THAT WAS MISSING, and the reason the report reached production
	unusable (16 Oct 2026).

	Every other test here does `report.execute(...)` on a module imported at the
	top of the file. That proves the arithmetic and proves nothing about whether
	Frappe can FIND the report - and the folder layout and the name-to-script
	lookup were both wrong. Eight green tests, and opening the report would have
	failed on the first click.

	So this one deliberately does NOT import anything. It builds the path the
	way Frappe builds it, from the report's own json, and follows it.
	"""

	JSON = os.path.join(
		os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
		"alvoraa_portal", "report", "salary_components_and_workings",
		"salary_components_and_workings.json")

	def setUp(self):
		with io.open(self.JSON, encoding="utf-8") as fh:
			self.spec = json.load(fh)

	def test_the_json_sits_where_its_own_name_says_it_should(self):
		"""Frappe derives the folder from the report name. Disagree, and migrate
		registers nothing and reports no error."""
		name = self.spec["name"]
		folder = os.path.basename(os.path.dirname(self.JSON))
		self.assertEqual(folder, frappe.scrub(name),
		                 "the folder must be the scrubbed report name")
		self.assertEqual(os.path.basename(self.JSON),
		                 frappe.scrub(name) + ".json")

	def test_it_sits_under_its_declared_module(self):
		"""`<app>/<module>/report/...`. One level too high is where it was, and
		nothing anywhere complained."""
		module_dir = os.path.basename(
			os.path.dirname(os.path.dirname(os.path.dirname(self.JSON))))
		self.assertEqual(module_dir, frappe.scrub(self.spec["module"]))

	def test_the_dotted_path_frappe_builds_actually_resolves(self):
		"""The lookup itself. `frappe.get_attr` on the path Frappe assembles -
		which is what fails, at the moment somebody clicks the report, when any
		of the names above disagree."""
		dotted = "%s.%s.report.%s.%s.execute" % (
			"alvoraa_portal",
			frappe.scrub(self.spec["module"]),
			frappe.scrub(self.spec["name"]),
			frappe.scrub(self.spec["name"]))
		fn = frappe.get_attr(dotted)
		self.assertTrue(callable(fn), "%s is not callable" % dotted)

	def test_a_script_report_declares_the_roles_that_may_read_it(self):
		"""Payroll workings are salary data. A report with no roles is readable
		by anybody who can reach the report list."""
		self.assertEqual(self.spec.get("report_type"), "Script Report")
		roles = [r["role"] for r in self.spec.get("roles", [])]
		self.assertTrue(roles, "no roles - this is salary data")
		self.assertNotIn("All", roles)


class TestItRuns(SalaryReportCase):
	def test_it_returns_columns_and_a_row_per_person(self):
		self._paid()
		self._days()
		cols, rows, _msg = self.run_it()
		self.assertTrue(cols)
		mine = [r for r in rows if r["employee"] == self.emp]
		self.assertEqual(len(mine), 1)

	def test_every_column_has_a_fieldname_and_a_label(self):
		"""A column missing either renders as a blank header somebody then
		has to guess at."""
		cols, _rows, _msg = self.run_it()
		for c in cols:
			self.assertTrue(c.get("fieldname"), c)
			self.assertTrue(c.get("label"), c)

	def test_a_company_with_no_rules_is_told_so_in_words(self):
		"""Rather than an empty grid, which reads as "no data" when the truth
		is "this company does not use these rules"."""
		# A company with no rule set, not merely a different one - this site
		# carries several test companies and some of them have one.
		with_rules = set(frappe.get_all("Alvoraa Payroll Rule Set",
		                                pluck="company"))
		other = next((c for c in frappe.get_all("Company", pluck="name")
		              if c not in with_rules and c != COMPANY), None)
		if not other:
			self.skipTest("every company on this site has a rule set")
		_cols, rows, msg = self.run_it(company=other)
		self.assertEqual(rows, [])
		self.assertIn("no payroll rule set", msg)

	def test_it_refuses_without_a_company(self):
		with self.assertRaises(frappe.ValidationError):
			report.execute({"from_date": str(self.start), "to_date": nowdate()})


class TestTheNumbers(SalaryReportCase):
	def test_the_money_can_be_checked_by_hand(self):
		"""The whole point of this report: somebody has to be able to redo it
		on paper. Seven days in the period, so the daily rate is the monthly
		basic over seven, and five worked days are five of those."""
		self._paid(base=31000)
		self._days(5)
		_cols, rows, _msg = self.run_it()
		row = [r for r in rows if r["employee"] == self.emp][0]

		# ALV-518: each day is priced at Basic over the days in ITS OWN month, not
		# over the length of the range, so a seven-day range is not Basic / 7.
		from alvoraa_portal.payroll_month import days_in_month
		self.assertEqual(row["days_with_record"], 5)
		self.assertAlmostEqual(row["daily_rate"], 31000.0 / days_in_month(getdate(nowdate())), 1)
		self.assertAlmostEqual(
			row["basic"],
			sum(31000.0 / days_in_month(add_days(self.start, i)) for i in range(5)), 1)
		self.assertAlmostEqual(
			row["net"],
			row["gross"] - row["other_deductions"], 2)

	def test_it_agrees_with_what_the_slip_would_use(self):
		"""The one thing that must never drift. A report with its own
		arithmetic eventually disagrees with the payslip it is being checked
		against, and then nobody knows which is right."""
		from alvoraa_portal.payroll_slip import month_summary
		self._paid()
		self._days()
		_cols, rows, _msg = self.run_it()
		row = [r for r in rows if r["employee"] == self.emp][0]

		direct = month_summary(self.emp, COMPANY, str(self.start), nowdate())
		self.assertEqual(row["paid_days"], round(direct.paid_days, 2))
		self.assertEqual(row["days_worked"], direct.days_worked)
		self.assertEqual(row["reds"], direct.reds)
		self.assertEqual(row["greens"], direct.greens)

	def test_somebody_with_nothing_at_all_is_named_rather_than_shown_empty(self):
		"""An active employee with no attendance and no salary gets no row of
		noughts - a row of noughts reads like a finding."""
		_cols, rows, msg = self.run_it()
		self.assertFalse([r for r in rows if r["employee"] == self.emp])
		self.assertIn("neither an attendance record", msg)

	def test_running_it_writes_nothing(self):
		"""It will be run against months that are closed."""
		self._paid()
		self._days()
		before = frappe.db.count("Salary Slip"), frappe.db.count("Attendance")
		self.run_it()
		self.assertEqual(
			(frappe.db.count("Salary Slip"), frappe.db.count("Attendance")),
			before)


class TestAReportYouCanReadBeforeYouCommit(SalaryReportCase):
	"""Surbhi, 17 Oct 2026, on why the report could not be used for its own
	purpose: it only read a rule set with `enabled = 1`, which is the same flag
	the hooks wake up on. So the only way to CHECK the rules was to START them
	- judging attendance and changing payslips for real.

	That is backwards. The report exists so somebody can put the figures beside
	a spreadsheet before committing to them.
	"""

	def _disable(self):
		name = frappe.db.get_value("Alvoraa Payroll Rule Set", {"company": COMPANY})
		frappe.db.set_value("Alvoraa Payroll Rule Set", name, "enabled", 0)
		frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")
		return name

	def _enable(self, name):
		frappe.db.set_value("Alvoraa Payroll Rule Set", name, "enabled", 1)
		frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")

	def test_it_shows_the_figures_from_a_rule_set_that_is_switched_off(self):
		self._paid()
		self._days()
		name = self._disable()
		try:
			_cols, rows, msg = self.run_it()
			self.assertTrue([r for r in rows if r["employee"] == self.emp],
			                "a switched-off rule set must still produce figures")
			self.assertIn("not switched on", msg)
		finally:
			self._enable(name)

	def test_the_engine_stays_asleep_while_the_report_reads_it(self):
		"""THE WHOLE SAFETY OF THIS. Everything except the report still goes
		through `rule_set_for`, which finds nothing without `enabled = 1`. A
		company can be read and still have no rules applied to it."""
		from alvoraa_portal.payroll_rules_apply import rule_set_for
		from alvoraa_portal.payroll_slip import month_summary
		name = self._disable()
		try:
			self.assertIsNone(rule_set_for(COMPANY),
			                  "the engine must not see a disabled rule set")
			self.assertIsNone(
				month_summary(self.emp, COMPANY, str(self.start), nowdate()),
				"the month summary must do nothing without an enabled set")
		finally:
			self._enable(name)

	def test_a_live_rule_set_is_not_announced_as_dormant(self):
		"""The warning must not cry wolf on a company that IS running."""
		self._paid()
		self._days()
		_cols, _rows, msg = self.run_it()
		self.assertNotIn("not switched on", msg)
		self.assertNotIn("not live", msg)

	def test_no_rule_set_at_all_still_says_so_plainly(self):
		"""Reading a disabled set must not turn "this company has no rules"
		into an empty grid."""
		with_any = set(frappe.get_all("Alvoraa Payroll Rule Set", pluck="company"))
		other = next((c for c in frappe.get_all("Company", pluck="name")
		              if c not in with_any and c != COMPANY), None)
		if not other:
			self.skipTest("every company on this site has a rule set")
		_cols, rows, msg = self.run_it(company=other)
		self.assertEqual(rows, [])
		self.assertIn("no payroll rule set", msg)


class TestTheTwoDeductionColumns(SalaryReportCase):
	"""Slice 075. HR downloads this report as Excel and wants the 11 AM late
	window and the grooming reds on their own columns, with Net equal to the
	slip. The late window is already inside Quarters off (so inside Basic):
	its column splits it out and Net must not move. Grooming is its own line
	and is taken off Net."""

	FIELD = "unsubscribed"   # an ordinary Employee tick box; stands in for the DTC one

	def setUp(self):
		super().setUp()
		self.name = frappe.db.get_value("Alvoraa Payroll Rule Set", {"company": COMPANY})
		self.saved = frappe.db.get_value(
			"Alvoraa Payroll Rule Set", self.name,
			["late_window_from", "late_window_to", "late_window_extra_quarters",
			 "late_window_employee_field"], as_dict=True)

	def tearDown(self):
		frappe.db.set_value("Alvoraa Payroll Rule Set", self.name, dict(self.saved))
		frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")
		super().tearDown()

	def _window(self, field):
		frappe.db.set_value("Alvoraa Payroll Rule Set", self.name, {
			"late_window_from": "10:30:00", "late_window_to": "11:00:00",
			"late_window_extra_quarters": 1, "late_window_employee_field": field})
		frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")

	def _late_days(self, n=5):
		for i in range(n):
			day = add_days(self.start, i)
			att = frappe.get_doc({"doctype": "Attendance", "employee": self.emp,
			                      "company": COMPANY, "attendance_date": day,
			                      "status": "Present", "shift": SHIFT})
			att.flags.ignore_permissions = True
			att.insert()
			att.submit()
			for t in ("10:40:00", "18:00:00"):
				c = frappe.get_doc({"doctype": "Employee Checkin", "employee": self.emp,
				                    "time": "%s %s" % (day, t), "shift": SHIFT})
				c.flags.ignore_permissions = True
				c.insert()

	def _row(self):
		_c, rows, _m = self.run_it()
		return [r for r in rows if r["employee"] == self.emp][0]

	def test_field_named_and_unticked_means_no_11am_charge(self):
		self._paid()
		self._late_days()
		self._window(self.FIELD)
		frappe.db.set_value("Employee", self.emp, self.FIELD, 0)
		row = self._row()
		self.assertEqual(row["late_window_quarters"], 0)
		self.assertEqual(row["late_window_deduction"], 0)

	def test_field_named_and_ticked_charges_and_the_column_agrees(self):
		self._paid()
		self._late_days(5)
		self._window(self.FIELD)
		frappe.db.set_value("Employee", self.emp, self.FIELD, 0)
		unticked = self._row()
		frappe.db.set_value("Employee", self.emp, self.FIELD, 1)
		ticked = self._row()
		self.assertEqual(ticked["late_window_quarters"], 5)
		# ALV-518: one quarter a day, each day at its own month's rate (the range
		# may cross a month end, so it is not 5 x the shown rate).
		from alvoraa_portal.payroll_month import days_in_month
		self.assertAlmostEqual(
			ticked["late_window_deduction"],
			sum(BASE / days_in_month(add_days(self.start, i)) / 4 for i in range(5)), 1)
		# Already inside Basic: ticking takes exactly that much off Basic, and
		# Net moves by the same amount and no more (not subtracted twice).
		drop = unticked["basic"] - ticked["basic"]
		self.assertAlmostEqual(drop, ticked["late_window_deduction"], 1)
		self.assertAlmostEqual(unticked["net"] - ticked["net"], drop, 1)

	def test_net_is_the_slips_net_and_takes_off_grooming_once(self):
		from alvoraa_portal.payroll_slip import month_summary
		self._paid()
		self._late_days()
		self._window(self.FIELD)
		frappe.db.set_value("Employee", self.emp, self.FIELD, 1)
		row = self._row()
		direct = month_summary(self.emp, COMPANY, str(self.start), nowdate())
		self.assertEqual(row["net"], round(direct.net, 2))
		self.assertEqual(row["late_window_quarters"], direct.late_window_quarters)
		self.assertAlmostEqual(
			row["net"], row["gross"] - row["red_deduction"]
			- row["grooming_deduction"] - row["other_deductions"], 1)

	def test_grooming_is_taken_off_net_and_a_held_day_charges_no_11am(self):
		from alvoraa_portal.payroll_month import summarise_month
		from alvoraa_portal.payroll_rules import DayVerdict
		worked = DayVerdict(slab_quarters=1, extra_quarters=1)
		held = DayVerdict(held=True, extra_quarters=1)
		m = summarise_month([worked, held], basic=300000, month_days=30,
		                    mark_rate=100, grooming_days=1, earns_leave_credits=False)
		self.assertEqual(m.late_window_quarters, 1)
		self.assertAlmostEqual(m.late_window_deduction, 10000 / 4)
		self.assertEqual(m.grooming_deduction, 100)
		self.assertAlmostEqual(m.net, m.earning_basic - 100)

	def test_with_grooming_off_the_column_is_zero_and_net_is_untouched(self):
		self._paid()
		self._days()
		row = self._row()
		self.assertEqual(row["grooming_deduction"], 0)
		self.assertAlmostEqual(row["net"], row["gross"] - row["red_deduction"], 1)

	def test_the_new_columns_are_in_the_report(self):
		cols, _r, _m = self.run_it()
		labels = [c["label"] for c in cols]
		for want in ("11 AM deduction", "Grooming red deduction"):
			self.assertIn(want, labels)


class TestTheMonthlySalaryColumn(SalaryReportCase):
	"""The salary as agreed, with nothing worked out on it.

	Every other money column on this report is a result. This one is the input,
	and HR asked for it so they can see at a glance what a row started from.

	The only thing worth testing is WHERE it comes from. The report already
	loads this figure in `_employees`, for the test that skips people with
	nothing to pay - but that lookup used to keep the newest Salary Structure
	Assignment whatever its date, while the engine uses the newest one dated
	on or before the period end. Left alone, a raise dated next month would
	appear beside a Basic earned that does not include it, in the one report
	whose purpose is to be checked against the payslip. The lookup now carries
	the engine's date condition, and that is what these pin.
	"""

	def _row(self):
		_c, rows, _m = self.run_it()
		return [r for r in rows if r["employee"] == self.emp][0]

	def test_the_column_is_there_as_money(self):
		cols, _r, _m = self.run_it()
		col = next((c for c in cols if c["label"] == "Monthly salary"), None)
		self.assertIsNotNone(col, "HR asked for this column by this name")
		self.assertEqual(col["fieldtype"], "Currency")

	def test_it_is_the_agreed_salary_and_nothing_is_taken_off_it(self):
		self._paid()
		self._days()
		row = self._row()
		self.assertEqual(row["monthly_salary"], BASE)
		# The proof it is untouched: the person worked 5 days of a long period,
		# so what they EARNED is far less than what they are paid monthly.
		self.assertLess(row["basic"], row["monthly_salary"])

	def test_deductions_do_not_move_it(self):
		"""A red mark, a late day, an absence - none of them change what the
		contract says. A column that moved with them would be Basic earned
		under another name."""
		self._paid()
		self._days()
		before = self._row()["monthly_salary"]
		frappe.get_doc({"doctype": "Attendance", "employee": self.emp,
		                "company": COMPANY,
		                "attendance_date": add_days(self.start, 5),
		                "status": "Absent", "shift": SHIFT}
		               ).insert(ignore_permissions=True).submit()
		self.assertEqual(self._row()["monthly_salary"], before)

	def test_a_raise_dated_after_the_period_is_not_shown_yet(self):
		"""The engine will not pay it until it starts, so the report must not
		display it. This is the one case where the report's own lookup and the
		engine disagree, and the reason the column is taken from the engine."""
		self._paid()
		self._days()
		ss = frappe.db.get_value("Salary Structure",
		                         {"docstatus": 1, "company": COMPANY}, "name")
		a = frappe.get_doc({"doctype": "Salary Structure Assignment",
		                    "employee": self.emp, "salary_structure": ss,
		                    "from_date": add_days(nowdate(), 40),
		                    "base": BASE * 2, "company": COMPANY})
		a.flags.ignore_permissions = True
		a.insert()
		a.submit()
		row = self._row()
		self.assertEqual(row["monthly_salary"], BASE,
			"a raise that has not started must not appear next to a Basic "
			"earned that does not include it")

	def test_it_agrees_with_the_rate_the_engine_charged(self):
		"""Monthly salary over the days in the pay month IS the daily rate.
		If these two ever part company, one of them is lying."""
		self._paid()
		self._days()
		row = self._row()
		from alvoraa_portal.payroll_month import days_in_month
		days = days_in_month(getdate(nowdate()))  # ALV-518: the month, not the range
		self.assertAlmostEqual(row["daily_rate"], row["monthly_salary"] / days, 1)

	def test_it_is_the_figure_the_engine_charged_on(self):
		"""Read two different ways, it has to be the same number. The engine
		picks the assignment itself; the report picks it in `_employees`. The
		date condition is the only thing keeping them in step."""
		self._paid()
		self._days()
		engine = frappe.db.get_value(
			"Salary Structure Assignment",
			{"employee": self.emp, "docstatus": 1,
			 "from_date": ("<=", nowdate())},
			"base", order_by="from_date desc")
		self.assertEqual(self._row()["monthly_salary"], flt(engine, 2))
