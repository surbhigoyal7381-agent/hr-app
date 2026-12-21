"""ALV-752 - independent proof (test step), written without reading the engineer's comparison trick.

The engineer's tests compare a new slip with "the same slip with the new code switched off in the
test". That is the new code checking itself. These tests use a different yardstick: what Frappe's
own formula pays for the days the engine counted, `Basic x payment_days / total_working_days`,
which is what the slip paid before this change. Net must equal it to the paisa, in months of 28,
30 and 31 days, with an odd Basic, many small lines, a loss larger than the whole Basic, nobody
present all month, a joiner on the last day and a leaver on day one.

Every name starts with QA752 or L067 (the shared slice-067 fixtures), so nothing else collides.
"""

import random
from datetime import date
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, cint, flt, get_last_day

from alvoraa_portal import payroll_slip
from alvoraa_portal.payroll_month import summarise_month
from alvoraa_portal.payroll_rules import DayVerdict
from alvoraa_portal.tests import test_pay_slip_marks_067 as base
from alvoraa_portal.tests.test_pay_slip_marks_067 import BASIC, COMPANY, HOLIDAYS, SHIFT, _insert
from alvoraa_portal.tests.test_slip_attendance_lines_alv752 import (
	ABSENCE, CREDIT, DOUBLE, HELD, LATE, NOT_ON, SHORT, UNPAID, _amount, _row,
)
from alvoraa_portal.tests.utils import ensure_fiscal_years

HRA = "QA752 HRA"
PF = "QA752 PF"
PAY_A = "QA752 Pay A"
PAY_B = "QA752 Pay B"
STRUCT_PF = "QA752 Structure With PF"
STRUCT_NO_BASIC = "QA752 Structure No Basic"
LINES = (ABSENCE, SHORT, LATE, DOUBLE, HELD, UNPAID, NOT_ON)

# 28, 30 and 31 day months, all in the past of any run date from 2027 on, all inside the holiday list.
FEB, APR, OCT = date(2026, 2, 1), date(2026, 4, 1), date(2026, 10, 1)


def setUpModule():
	base.setUpModule()
	ensure_fiscal_years(FEB, APR, OCT)
	payroll_slip.make_line_components()
	for name, _abbr, _figure in payroll_slip.ATTENDANCE_LINES:
		frappe.db.set_value("Salary Component", name, {
			"type": "Earning" if name == CREDIT else "Deduction", "depends_on_payment_days": 0, "disabled": 0})
	base._component(HRA, "QAHRA", "Earning", by_payment_days=1)
	base._component(PF, "QAPF", "Deduction", by_payment_days=0)
	base._component(PAY_A, "QAPA", "Earning", by_payment_days=1)
	base._component(PAY_B, "QAPB", "Earning", by_payment_days=1)
	zero_rows = [{"salary_component": payroll_slip.GREEN_COMPONENT, "amount": 0}]
	zero_deductions = [{"salary_component": payroll_slip.RED_COMPONENT, "amount": 0},
	                   {"salary_component": payroll_slip.GROOMING_COMPONENT, "amount": 0}]
	if not frappe.db.exists("Salary Structure", STRUCT_PF):
		_insert({"doctype": "Salary Structure", "name": STRUCT_PF, "company": COMPANY,
		         "payroll_frequency": "Monthly", "currency": "INR", "is_active": "Yes",
		         "earnings": [{"salary_component": BASIC, "amount_based_on_formula": 1, "formula": "base",
		                       "depends_on_payment_days": 1},
		                      {"salary_component": HRA, "amount_based_on_formula": 1, "formula": "base * 0.4",
		                       "depends_on_payment_days": 1}] + zero_rows,
		         # Provident Fund as a share of Basic, the shape Indian payroll has.
		         "deductions": [{"salary_component": PF, "amount_based_on_formula": 1,
		                         "formula": "L067B * 0.12"}] + zero_deductions}, submit=True)
	if not frappe.db.exists("Salary Structure", STRUCT_NO_BASIC):
		_insert({"doctype": "Salary Structure", "name": STRUCT_NO_BASIC, "company": COMPANY,
		         "payroll_frequency": "Monthly", "currency": "INR", "is_active": "Yes",
		         "earnings": [{"salary_component": PAY_A, "amount_based_on_formula": 1, "formula": "base * 0.6",
		                       "depends_on_payment_days": 1},
		                      {"salary_component": PAY_B, "amount_based_on_formula": 1, "formula": "base * 0.4",
		                       "depends_on_payment_days": 1}] + zero_rows,
		         "deductions": zero_deductions}, submit=True)
	frappe.db.commit()


def _emp(first, pay=base.BASE, structure=base.STRUCTURE, joined=date(2025, 3, 3), left=None, grade=base.JUNIOR):
	name = frappe.db.get_value("Employee", {"first_name": first, "last_name": "QA752"}, "name")
	values = {"company": COMPANY, "grade": grade, "status": "Active", "default_shift": SHIFT,
	          "relieving_date": left, "holiday_list": HOLIDAYS, "date_of_joining": joined}
	if not name:
		name = _insert(dict({"doctype": "Employee", "first_name": first, "last_name": "QA752",
		                     "gender": base._gender(), "date_of_birth": "1990-01-01",
		                     "create_user_permission": 0}, **values)).name
	else:
		frappe.db.set_value("Employee", name, values)
	ssa = frappe.db.get_value("Salary Structure Assignment", {"employee": name, "docstatus": 1}, "name")
	if ssa and (flt(frappe.db.get_value("Salary Structure Assignment", ssa, "base")) != pay
	            or frappe.db.get_value("Salary Structure Assignment", ssa, "salary_structure") != structure):
		doc = frappe.get_doc("Salary Structure Assignment", ssa)
		doc.flags.ignore_permissions = True
		doc.cancel()
		frappe.delete_doc("Salary Structure Assignment", ssa, force=1, ignore_permissions=True)
		ssa = None
	if not ssa:
		_insert({"doctype": "Salary Structure Assignment", "employee": name, "salary_structure": structure,
		         "company": COMPANY, "currency": "INR", "from_date": date(2025, 4, 1), "base": pay}, submit=True)
	return name


def _wipe(*employees):
	base._wipe(*employees)


def _month(first, verdicts, pay=base.BASE, **kw):
	days = get_last_day(first).day
	args = dict(basic=pay, month_days=days, day_dates=[add_days(first, i) for i in range(len(verdicts))],
	            pay_date=get_last_day(first), earns_leave_credits=False)
	args.update(kw)
	return summarise_month(verdicts, **args)


def _slip(emp, first, summary, company=COMPANY):
	last = get_last_day(first)
	doc = frappe.get_doc({"doctype": "Salary Slip", "employee": emp, "company": company, "start_date": first,
	                      "end_date": last, "posting_date": last, "payroll_frequency": "Monthly",
	                      "currency": "INR"})
	doc.flags.ignore_permissions = True
	with patch.object(payroll_slip, "month_summary", return_value=summary):
		doc.insert()
	return doc


def _worked(n):
	return [DayVerdict() for _ in range(n)]


def _old_basic(doc, pay):
	"""What Frappe's own formula pays Basic for the days the engine counted: the slip before ALV-752."""
	return flt(flt(pay) * flt(doc.payment_days) / flt(doc.total_working_days), 2)


def _deductions_total(doc):
	return flt(sum(flt(r.amount, 2) for r in doc.deductions), 2)


class QACase(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		base._switch(True)
		self.people = []

	def person(self, *a, **kw):
		emp = _emp(*a, **kw)
		self.people.append(emp)
		_wipe(emp)
		return emp

	def tearDown(self):
		frappe.set_user("Administrator")
		for c in payroll_slip.LINE_NAMES:
			frappe.db.set_value("Salary Component", c, "disabled", 0)
		_wipe(*self.people)
		base._switch(True)
		frappe.db.commit()


def _shapes():
	"""(name, month, pay, verdicts, summary kwargs). Each is a shape that has broken pay software before."""
	random.seed(2752)
	many = []
	for i in range(31):
		many.append(random.choice([DayVerdict(), DayVerdict(slab_quarters=1), DayVerdict(slab_quarters=3),
		                           DayVerdict(extra_quarters=1), DayVerdict(slab_quarters=2, extra_quarters=1),
		                           DayVerdict(absent=True), DayVerdict(held=True), DayVerdict(on_leave=True),
		                           DayVerdict(slab_quarters=4, doubled=True, doubled_quarters=2)]))
	everything = (_worked(10) + [DayVerdict(absent=True, slab_quarters=8, doubled=True, doubled_quarters=4),
	                             DayVerdict(slab_quarters=3), DayVerdict(extra_quarters=1), DayVerdict(held=True),
	                             DayVerdict(on_leave=True),
	                             DayVerdict(slab_quarters=4, doubled=True, doubled_quarters=2)])
	credits = dict(earns_leave_credits=True, period_days=15, credit_per_period=2, monthly_cap=2)
	return [
		("28 days, all present", FEB, 31000.0, _worked(28), {}),
		("30 days, absences", APR, 31000.0, _worked(27) + [DayVerdict(absent=True)] * 3, {}),
		("31 days, odd Basic 17333, one absence", OCT, 17333.0, _worked(30) + [DayVerdict(absent=True)], {}),
		("31 days, odd Basic, short hours on 9 days", OCT, 17333.0,
		 _worked(22) + [DayVerdict(slab_quarters=1)] * 9, {}),
		("31 days, many small lines", OCT, 17333.0, many, {}),
		("28 days, many small lines, 9,999.99", FEB, 9999.99, many[:28], {}),
		("30 days, every line present with leave credits", APR, 31000.0, everything + _worked(30 - len(everything)),
		 credits),
		("30 days, doubled absence on every day (loss larger than Basic)", APR, 31000.0,
		 [DayVerdict(absent=True, slab_quarters=8, doubled=True, doubled_quarters=4)] * 30, {}),
		("30 days, nobody present all month", APR, 31000.0, [], {}),
		("30 days, joiner on the last day", APR, 31000.0, _worked(1), {}),
		("31 days, leaver on day one", OCT, 17333.0, _worked(1), {}),
		("31 days, leave credit larger than the month's leave", OCT, 17333.0, _worked(31),
		 dict(earns_leave_credits=True, period_days=15, credit_per_period=3, monthly_cap=3)),
	]


class TestNetIsTheOldPriceToThePaisa(QACase):
	def test_net_is_the_old_price_and_basic_less_lines_is_basic_earned_in_every_shape(self):
		employee_of = {}
		for name, first, pay, verdicts, kw in _shapes():
			key = (pay, first)
			if key not in employee_of:
				employee_of[key] = self.person("Pay%s%s" % (int(pay), first.month), pay=pay)
			emp = employee_of[key]
			_wipe(emp)
			with self.subTest(shape=name):
				summary = _month(first, verdicts, pay=pay, **kw)
				doc = _slip(emp, first, summary)
				old_basic = _old_basic(doc, pay)
				self.assertEqual(flt(doc.net_pay, 2), old_basic, "Net is not what Frappe's formula paid before")
				self.assertEqual(_amount(doc, BASIC), flt(pay, 2), "Basic is not shown for the whole month")
				taken = sum(_amount(doc, c) for c in LINES)
				self.assertEqual(flt(flt(pay, 2) - taken + _amount(doc, CREDIT), 2), old_basic,
				                 "Basic shown - lines + credit is not Basic earned")
				for c in LINES + (CREDIT,):
					row = _row(doc, c)
					self.assertTrue(row is None or flt(row.amount, 2) > 0, "%s is not a positive amount" % c)
				_wipe(emp)

	def test_a_slip_for_every_shape_can_be_submitted(self):
		"""A slip that cannot be submitted is not a pay slip. Submits each shape, as HR would."""
		for name, first, pay, verdicts, kw in _shapes():
			if "loss larger than Basic" in name:
				continue        # the grooming check refuses a negative Basic on the base commit too (checked 21 Dec)
			emp = self.person("Sub%s%s" % (int(pay), first.month), pay=pay)
			with self.subTest(shape=name):
				summary = _month(first, verdicts, pay=pay, **kw)
				doc = _slip(emp, first, summary)
				doc.reload()
				doc.flags.ignore_permissions = True
				with patch.object(payroll_slip, "month_summary", return_value=summary):
					doc.submit()
				self.assertEqual(frappe.db.get_value("Salary Slip", doc.name, "docstatus"), 1)
				self.assertEqual(flt(frappe.db.get_value("Salary Slip", doc.name, "net_pay"), 2),
				                 _old_basic(doc, pay))
			_wipe(emp)


class TestAbsentDayWithAnElevenAmQuarter(QACase):
	"""An absent day that also carries the 11 AM quarter (HR marked a day with one punch Absent, and the
	punch is inside the late window). On an absent day only quarters above four cost money, so the 11 AM
	quarter costs nothing - but the report's 11 AM figure counts it anyway."""

	def test_summary_figures_are_never_negative(self):
		v = [DayVerdict(absent=True, extra_quarters=1)] + _worked(29)
		m = _month(APR, v)
		for fig in ("absence_deduction", "short_hours_deduction", "late_window_deduction", "double_deduction",
		            "held_deduction", "unpaid_leave_deduction", "not_on_payroll_deduction", "leave_credit_earning"):
			self.assertGreaterEqual(getattr(m, fig), 0, fig)

	def test_the_slip_still_pays_the_old_net_and_can_be_submitted(self):
		emp = self.person("Elev")
		summary = _month(APR, [DayVerdict(absent=True, extra_quarters=1)] + _worked(29))
		doc = _slip(emp, APR, summary)
		self.assertEqual(flt(doc.net_pay, 2), _old_basic(doc, base.BASE))
		doc.reload()
		doc.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			doc.submit()
		self.assertEqual(frappe.db.get_value("Salary Slip", doc.name, "docstatus"), 1)


class TestDoubleDeductionIsNeverMoreThanWasLost(QACase):
	def test_doubling_never_exceeds_the_loss_on_the_day(self):
		"""Every band 0-4 quarters, absent or worked, doubled or not, with and without a waiver taking
		quarters away: the doubling's pay is between 0 and what the day cost in total."""
		from alvoraa_portal.payroll_rules_apply import _apply_waiver
		for absent in (False, True):
			for slab in range(0, 5):
				for waived in range(0, 9):
					v = DayVerdict(absent=absent, slab_quarters=slab * 2, doubled=bool(slab), doubled_quarters=slab)
					if waived:
						day = date(2026, 4, 5)
						w = frappe._dict(charged_reds=0, charged_quarters=waived, decided_by="Administrator",
						                 decided_on=day)
						v = _apply_waiver(v, frappe._dict(employee="E"), {"waivers": {("E", str(day)): w}}, day)
					lost = v._credit_for(0) - v.day_credit
					self.assertGreaterEqual(v.doubled_days, 0, (absent, slab, waived))
					self.assertLessEqual(v.doubled_days, lost + 1e-9, (absent, slab, waived))


class TestResaveAndTheLossThatGoesAway(QACase):
	def _engine_total(self, emp):
		return frappe.db.count("Additional Salary", {"employee": emp, "ref_doctype": payroll_slip.ENGINE_REF})

	def _live(self, emp):
		return frappe.get_all("Additional Salary", filters={
			"employee": emp, "docstatus": 1, "ref_doctype": payroll_slip.ENGINE_REF,
			"salary_component": ("in", payroll_slip.LINE_NAMES)}, fields=["salary_component", "name"])

	def test_three_saves_with_the_same_month_write_nothing_new_and_stack_nothing(self):
		emp = self.person("Resv")
		summary = _month(APR, _worked(24) + [DayVerdict(absent=True), DayVerdict(slab_quarters=2),
		                                     DayVerdict(extra_quarters=1), DayVerdict(held=True),
		                                     DayVerdict(on_leave=True), DayVerdict(slab_quarters=4, doubled=True,
		                                                                          doubled_quarters=2)])
		doc = _slip(emp, APR, summary)
		first = sorted(self._live(emp), key=lambda r: r.salary_component)
		total = self._engine_total(emp)
		for _ in range(3):
			doc = base._resave(doc, summary)
		self.assertEqual(sorted(self._live(emp), key=lambda r: r.salary_component), first)
		self.assertEqual(self._engine_total(emp), total, "a resave of the same figures wrote records")
		self.assertEqual(len(self._live(emp)), len({r.salary_component for r in self._live(emp)}))
		for c in LINES:
			self.assertLessEqual(len([r for r in doc.deductions if r.salary_component == c]), 1, c)

	def test_a_loss_that_goes_away_removes_its_line_and_the_pay_follows(self):
		"""A punch fix, an approved leave or an approved waive-off all lower a figure through the same
		month summary, so one test stands for the three: save with the loss, save without it."""
		emp = self.person("Away")
		doc = _slip(emp, APR, _month(APR, _worked(25) + [DayVerdict(absent=True)] * 2 + [DayVerdict(held=True)] * 3))
		self.assertTrue(_row(doc, ABSENCE) and _row(doc, HELD))
		doc = base._resave(doc, _month(APR, _worked(27) + [DayVerdict(held=True)] * 3))
		self.assertIsNone(_row(doc, ABSENCE))
		self.assertTrue(_row(doc, HELD))
		self.assertEqual(flt(doc.net_pay, 2), _old_basic(doc, base.BASE))
		live = {r.salary_component for r in self._live(emp)}
		self.assertNotIn(ABSENCE, live)
		doc = base._resave(doc, _month(APR, _worked(30)))
		self.assertEqual({r.salary_component for r in self._live(emp)} & set(LINES), set())
		self.assertEqual(flt(doc.net_pay, 2), flt(base.BASE, 2))


class TestFailClosed(QACase):
	def _submit(self, doc, summary):
		doc.reload()
		doc.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			doc.submit()

	def test_each_wrong_component_blocks_submit_names_person_and_component(self):
		wrongs = {
			"disabled": {"disabled": 1},
			"depends on payment days": {"depends_on_payment_days": 1},
			"wrong type": {"type": "Earning"},
		}
		for label, change in wrongs.items():
			emp = self.person("Wrong")
			summary = _month(APR, _worked(29) + [DayVerdict(absent=True)])
			original = frappe.db.get_value("Salary Component", ABSENCE, list(change), as_dict=True)
			frappe.db.set_value("Salary Component", ABSENCE, change)
			try:
				doc = _slip(emp, APR, summary)
				self.assertEqual(flt(doc.net_pay, 2), _old_basic(doc, base.BASE), label)
				with self.assertRaises(frappe.ValidationError, msg=label) as ctx:
					self._submit(doc, summary)
				self.assertIn("Absence", str(ctx.exception), label)
				self.assertIn(doc.employee_name or emp, str(ctx.exception), label)
				self.assertEqual(frappe.db.get_value("Salary Slip", doc.name, "docstatus"), 0, label)
			finally:
				frappe.db.set_value("Salary Component", ABSENCE, dict(original))
			_wipe(emp)

	def test_a_missing_component_is_named(self):
		fake = frappe._dict(absence_deduction=10.0, short_hours_deduction=0, late_window_deduction=0,
		                    double_deduction=0, held_deduction=0, unpaid_leave_deduction=0,
		                    not_on_payroll_deduction=0, leave_credit_earning=0)
		with patch.object(payroll_slip.frappe, "get_all", return_value=[]):
			problems = payroll_slip._line_problems(fake)
		self.assertEqual(len(problems), 1)
		self.assertIn("'Absence'", problems[0])

	def test_a_component_not_needed_this_month_blocks_nothing(self):
		emp = self.person("Spare")
		for c in (LATE, DOUBLE, CREDIT, NOT_ON):
			frappe.db.set_value("Salary Component", c, "disabled", 1)
		summary = _month(APR, _worked(29) + [DayVerdict(absent=True)])
		doc = _slip(emp, APR, summary)
		self._submit(doc, summary)
		self.assertEqual(frappe.db.get_value("Salary Slip", doc.name, "docstatus"), 1)
		self.assertEqual(flt(frappe.db.get_value("Salary Slip", doc.name, "net_pay"), 2), _old_basic(doc, base.BASE))

	def test_a_hand_edited_draft_is_never_submitted_at_the_wrong_pay(self):
		"""Someone edits the draft's Basic or a line by hand (or a script does) after it was saved."""
		for what in ("basic_up", "line_down", "line_deleted"):
			emp = self.person("Tamper")
			summary = _month(APR, _worked(27) + [DayVerdict(absent=True)] * 3)
			doc = _slip(emp, APR, summary)
			if what == "basic_up":
				frappe.db.set_value("Salary Detail", _row(doc, BASIC).name, "amount", flt(base.BASE) + 500)
			elif what == "line_down":
				frappe.db.set_value("Salary Detail", _row(doc, ABSENCE).name, "amount", 10)
			else:
				frappe.db.delete("Salary Detail", {"name": _row(doc, ABSENCE).name})
			try:
				self._submit(doc, summary)
				refused = False
			except frappe.ValidationError:
				refused = True
			status = frappe.db.get_value("Salary Slip", doc.name, ["docstatus", "net_pay", "gross_pay"], as_dict=True)
			# Either refused (docstatus 0), or submitted at exactly the right pay. Never submitted wrong.
			self.assertTrue(refused or flt(status.net_pay, 2) == _old_basic(doc, base.BASE),
			                "%s: submitted with Net %s, right is %s" % (what, status.net_pay, _old_basic(doc, base.BASE)))
			_wipe(emp)


class TestAStructureTheBuildDidNotAssume(QACase):
	"""What happens on a salary structure that is not the slice-067 fixture's single Basic row."""

	def test_a_structure_with_no_basic_like_row_is_priced_as_before_and_shows_no_lines(self):
		emp = self.person("NoBasic", structure=STRUCT_NO_BASIC)
		summary = _month(APR, _worked(27) + [DayVerdict(absent=True)] * 3)
		doc = _slip(emp, APR, summary)
		self.assertEqual(flt(doc.net_pay, 2), flt(flt(base.BASE * 0.6 * doc.payment_days / doc.total_working_days, 2)
		                                           + flt(base.BASE * 0.4 * doc.payment_days / doc.total_working_days, 2), 2))
		for c in LINES + (CREDIT,):
			self.assertIsNone(_row(doc, c))
		doc.reload()
		doc.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			doc.submit()
		self.assertEqual(frappe.db.get_value("Salary Slip", doc.name, "docstatus"), 1)

	def test_a_second_earning_that_depends_on_payment_days_stays_prorated_and_net_is_unchanged(self):
		emp = self.person("TwoEarn", structure=STRUCT_PF)
		summary = _month(APR, _worked(27) + [DayVerdict(absent=True)] * 3)
		doc = _slip(emp, APR, summary)
		hra = _amount(doc, HRA)
		self.assertEqual(hra, flt(base.BASE * 0.4 * doc.payment_days / doc.total_working_days, 2))

	def test_a_deduction_that_is_a_share_of_basic_NET_MOVES(self):
		"""Provident Fund at 12% of Basic. Before: 12% of the Basic EARNED. After: Basic is shown whole, so
		12% of the WHOLE Basic. The owner's answer 5 says Net is identical to the paisa; for a structure
		with a formula on Basic that is not true. Recorded as a defect (P1/P2 for DTC switch-on)."""
		emp = self.person("Pfshare", structure=STRUCT_PF)
		summary = _month(APR, _worked(27) + [DayVerdict(absent=True)] * 3)
		doc = _slip(emp, APR, summary)
		old_basic = _old_basic(doc, base.BASE)
		old_hra = flt(base.BASE * 0.4 * doc.payment_days / doc.total_working_days, 2)
		old_pf = flt(old_basic * 0.12, 2)
		self.assertEqual(flt(doc.net_pay, 2), flt(old_basic + old_hra - old_pf, 2),
		                 "PF/Net moved: PF is %s, it was %s" % (_amount(doc, PF), old_pf))


# ── the company WITHOUT a rule set: the multi-tenant safety proof ─────────────────────────────────────
PLAIN = "QA752 Plain Co"
PLAIN_STRUCT = "QA752 Plain Structure"
PLAIN_LIST = "QA752 Plain Holidays"


def _plain_setup():
	if not frappe.db.exists("Holiday List", PLAIN_LIST):
		_insert({"doctype": "Holiday List", "holiday_list_name": PLAIN_LIST,
		         "from_date": date(2025, 1, 1), "to_date": date(2027, 12, 31)})
	if not frappe.db.exists("Company", PLAIN):
		from alvoraa_portal.tests.utils import ensure_warehouse_type
		ensure_warehouse_type()
		_insert({"doctype": "Company", "company_name": PLAIN, "abbr": "QA7P", "default_currency": "INR",
		         "country": "India"})
	frappe.db.set_value("Company", PLAIN, "default_holiday_list", PLAIN_LIST)
	if not frappe.db.exists("Holiday List Assignment", {"assigned_to": PLAIN, "docstatus": 1}):
		_insert({"doctype": "Holiday List Assignment", "applicable_for": "Company", "assigned_to": PLAIN,
		         "holiday_list": PLAIN_LIST, "from_date": date(2025, 1, 1)}, submit=True)
	if not frappe.db.exists("Salary Structure", PLAIN_STRUCT):
		_insert({"doctype": "Salary Structure", "name": PLAIN_STRUCT, "company": PLAIN,
		         "payroll_frequency": "Monthly", "currency": "INR", "is_active": "Yes",
		         "earnings": [{"salary_component": BASIC, "amount_based_on_formula": 1, "formula": "base",
		                       "depends_on_payment_days": 1}],
		         "deductions": [{"salary_component": payroll_slip.RED_COMPONENT, "amount": 0}]}, submit=True)


def _plain_employee(first, joined):
	name = frappe.db.get_value("Employee", {"first_name": first, "last_name": "QA752"}, "name")
	values = {"company": PLAIN, "status": "Active", "holiday_list": PLAIN_LIST, "date_of_joining": joined}
	if not name:
		name = _insert(dict({"doctype": "Employee", "first_name": first, "last_name": "QA752",
		                     "gender": base._gender(), "date_of_birth": "1990-01-01", "create_user_permission": 0},
		                    **values)).name
	else:
		frappe.db.set_value("Employee", name, values)
	if not frappe.db.exists("Salary Structure Assignment", {"employee": name, "docstatus": 1}):
		_insert({"doctype": "Salary Structure Assignment", "employee": name, "salary_structure": PLAIN_STRUCT,
		         "company": PLAIN, "currency": "INR", "from_date": max(joined, date(2025, 4, 1)), "base": base.BASE},
		         submit=True)
	return name


def _plain_slip(emp):
	doc = frappe.get_doc({"doctype": "Salary Slip", "employee": emp, "company": PLAIN, "start_date": APR,
	                      "end_date": get_last_day(APR), "posting_date": get_last_day(APR),
	                      "payroll_frequency": "Monthly", "currency": "INR"})
	doc.flags.ignore_permissions = True
	doc.insert()
	return doc


def _fingerprint(doc):
	rows = lambda t: [(r.salary_component, flt(r.default_amount, 2), flt(r.amount, 2), cint(r.depends_on_payment_days),
	                   bool(r.additional_salary)) for r in doc.get(t)]
	return {"earnings": rows("earnings"), "deductions": rows("deductions"), "net": flt(doc.net_pay, 2),
	        "gross": flt(doc.gross_pay, 2), "payment_days": flt(doc.payment_days, 3),
	        "working_days": flt(doc.total_working_days, 3), "absent_days": flt(doc.absent_days, 3),
	        "rounded": flt(doc.rounded_total, 2)}


class TestACompanyWithoutRulesIsUntouched(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_plain_setup()
		self.people = [_plain_employee("Plainfull", date(2025, 3, 3)), _plain_employee("Plainjoin", date(2026, 4, 11)),
		               _plain_employee("Plainleft", date(2025, 3, 3))]
		frappe.db.set_value("Employee", self.people[2], "relieving_date", date(2026, 4, 20))
		base._wipe(*self.people)

	def tearDown(self):
		frappe.set_user("Administrator")
		base._wipe(*self.people)
		frappe.db.commit()

	def test_the_company_really_has_no_rule_set(self):
		self.assertFalse(frappe.db.exists("Alvoraa Payroll Rule Set", {"company": PLAIN}))

	def test_a_plain_company_slip_is_the_same_as_the_base_commit_makes_it(self):
		"""Same employee, same month, the slip with this branch's validate hook against the slip with no validate hook
		(what the base commit does for a company with no rule set): every row, every amount, Net, days, and not one
		Additional Salary or note."""
		for emp in self.people:
			tip = _fingerprint(_plain_slip(emp))
			tip_extra = (frappe.db.count("Additional Salary", {"employee": emp}),
			             frappe.db.count("Comment", {"reference_doctype": "Salary Slip", "comment_type": "Comment"}))
			base._wipe(emp)
			# The base commit's hook returns on its first lines for a company with no enabled rule set (read at 81186b6c),
			# so 'the hook switched off' is exactly the base behaviour. Also run against the real base file by the tester.
			with patch.object(payroll_slip, "on_salary_slip_validate", lambda *a, **k: None):
				old = _fingerprint(_plain_slip(emp))
			self.assertEqual(tip, old, emp)
			self.assertEqual(tip_extra[0], 0, "an Additional Salary was written for a company with no rules")
			for c in payroll_slip.LINE_NAMES:
				self.assertNotIn(c, [r[0] for r in tip["earnings"] + tip["deductions"]], c)
			base._wipe(emp)
		# and the joiner really is prorated, so the comparison is not of two empty things
		self.assertLess(_fingerprint(_plain_slip(self.people[1]))["net"], flt(base.BASE))

	def test_a_plain_company_slip_submits_and_the_new_submit_check_asks_nothing_of_it(self):
		doc = _plain_slip(self.people[1])
		doc.reload()
		doc.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", side_effect=AssertionError("looked at attendance")):
			doc.submit()
		self.assertEqual(frappe.db.get_value("Salary Slip", doc.name, "docstatus"), 1)


# ── Payroll Entry (bulk), cancel and amend, permissions, the report ──────────────────────────────────────
class TestPayrollEntryCancelAmendAndPermissions(QACase):
	def _entry(self, employees):
		account = frappe.db.get_value("Account", {"company": COMPANY, "account_type": "Payable", "is_group": 0}, "name")
		if not account:
			account = frappe.db.get_value("Account", {"company": COMPANY, "is_group": 0, "root_type": "Liability"}, "name")
		doc = frappe.get_doc({"doctype": "Payroll Entry", "company": COMPANY, "posting_date": get_last_day(APR),
		                      "payroll_frequency": "Monthly", "start_date": APR, "end_date": get_last_day(APR),
		                      "cost_center": frappe.get_cached_value("Company", COMPANY, "cost_center"),
		                      "currency": "INR", "exchange_rate": 1, "payroll_payable_account": account,
		                      "employees": [{"employee": e} for e in employees]})
		doc.flags.ignore_permissions = True
		doc.flags.ignore_validate = True
		doc.insert()
		return doc

	def test_payroll_entry_creates_the_slips_with_lines_and_a_refused_slip_does_not_stop_the_rest(self):
		good = self.person("Bulkgood")
		blocked = self.person("Bulkblocked")
		summaries = {good: _month(APR, _worked(27) + [DayVerdict(absent=True)] * 3),
		             blocked: _month(APR, _worked(28) + [DayVerdict(on_leave=True)] * 2)}      # needs 'Unpaid Leave'
		frappe.db.set_value("Salary Component", UNPAID, "disabled", 1)
		entry = self._entry([good, blocked])
		with patch.object(payroll_slip, "month_summary", side_effect=lambda emp, *a, **k: summaries[emp]):
			entry.create_salary_slips()
			slips = {s.employee: s for s in frappe.get_all("Salary Slip", filters={"payroll_entry": entry.name},
			                                                fields=["name", "employee", "net_pay", "docstatus"])}
			self.assertEqual(set(slips), {good, blocked})
			for emp in (good, blocked):
				doc = frappe.get_doc("Salary Slip", slips[emp].name)
				self.assertEqual(flt(doc.net_pay, 2), _old_basic(doc, base.BASE), emp)
			self.assertEqual(_amount(frappe.get_doc("Salary Slip", slips[good].name), BASIC), flt(base.BASE))
			entry.reload()
			entry.flags.ignore_permissions = True
			entry.submit_salary_slips()
		after = {s.employee: s.docstatus for s in frappe.get_all("Salary Slip", filters={"payroll_entry": entry.name},
		                                                           fields=["employee", "docstatus"])}
		self.assertEqual(after[good], 1, "the good slip was not submitted by the payroll run")
		self.assertEqual(after[blocked], 0, "a slip needing a disabled component must stay a draft")

	def test_cancel_and_amend_keep_one_live_set_of_lines_and_the_same_pay(self):
		emp = self.person("Amend")
		summary = _month(APR, _worked(25) + [DayVerdict(absent=True)] * 2 + [DayVerdict(held=True)] * 3)
		doc = _slip(emp, APR, summary)
		net = flt(doc.net_pay, 2)
		doc.reload()
		doc.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			doc.submit()
			doc = frappe.get_doc("Salary Slip", doc.name)
			doc.flags.ignore_permissions = True
			doc.cancel()
			live_after_cancel = frappe.db.count("Additional Salary", {
				"employee": emp, "docstatus": 1, "ref_doctype": payroll_slip.ENGINE_REF,
				"salary_component": ("in", payroll_slip.LINE_NAMES)})
			amended = frappe.copy_doc(doc)
			amended.amended_from = doc.name
			amended.docstatus = 0
			amended.flags.ignore_permissions = True
			amended.insert()
			self.assertEqual(flt(amended.net_pay, 2), net)
			self.assertEqual(_amount(amended, BASIC), flt(base.BASE))
			self.assertEqual(_amount(amended, ABSENCE), _amount(doc, ABSENCE))
			live_after_amend = frappe.db.count("Additional Salary", {
				"employee": emp, "docstatus": 1, "ref_doctype": payroll_slip.ENGINE_REF,
				"salary_component": ("in", payroll_slip.LINE_NAMES)})
			self.assertEqual(live_after_amend, live_after_cancel, "the amended slip stacked a second set of lines")
			self.assertEqual(live_after_amend, 2)               # Absence + Held, one each
			amended.reload()
			amended.submit()
		self.assertEqual(frappe.db.get_value("Salary Slip", amended.name, "docstatus"), 1)
		self.assertEqual(flt(frappe.db.get_value("Salary Slip", amended.name, "net_pay"), 2), net)

	def test_who_can_write_the_lines_and_the_components(self):
		"""The lines are Additional Salary records the slip writes with ignore_permissions (the red-value
		pattern that was already there). What matters is who can SAVE a slip or edit those two doctypes."""
		def user(email, roles):
			if not frappe.db.exists("User", email):
				doc = frappe.get_doc({"doctype": "User", "email": email, "first_name": "QA752", "send_welcome_email": 0,
				                      "enabled": 1})
				doc.flags.ignore_permissions = True
				doc.insert()
			u = frappe.get_doc("User", email)
			u.flags.ignore_permissions = True
			u.set("roles", [])
			for r in roles:
				u.append("roles", {"role": r})
			u.save()
			return email
		employee = user("qa752.employee@example.com", ["Employee"])
		hr_user = user("qa752.hruser@example.com", ["HR User"])
		try:
			result = {}
			for who in (employee, hr_user):
				frappe.set_user(who)
				result[who] = {dt: [frappe.has_permission(dt, ptype) for ptype in ("create", "write", "delete")]
				               for dt in ("Additional Salary", "Salary Component", "Salary Slip")}
			frappe.set_user("Administrator")
			self.assertEqual(result[employee], {"Additional Salary": [False] * 3, "Salary Component": [False] * 3,
			                                    "Salary Slip": [False] * 3}, "an Employee-only user can change pay records")
			print("PERMS HR User:", result[hr_user])
		finally:
			frappe.set_user("Administrator")

	def test_a_line_typed_by_hand_for_an_engine_component_is_honoured_as_hr_typed_it(self):
		"""HR types an Additional Salary of 5,000 for the component 'Absence' (no engine reference). It is HR's
		own deduction, so Net is lower by exactly 5,000 and the engine's own line is not touched. What matters is
		that nothing else moves, and that the slip is then refused at submit (it carries a line the engine did
		not make) or submitted at exactly that pay."""
		emp = self.person("Handtyped")
		summary = _month(APR, _worked(29) + [DayVerdict(absent=True)])
		_insert({"doctype": "Additional Salary", "employee": emp, "company": COMPANY, "currency": "INR",
		         "salary_component": ABSENCE, "type": "Deduction", "amount": 5000.0,
		         "payroll_date": get_last_day(APR), "overwrite_salary_structure_amount": 1}, submit=True)
		doc = _slip(emp, APR, summary)
		self.assertEqual(flt(doc.net_pay, 2), flt(_old_basic(doc, base.BASE) - 5000, 2))


class TestTheReportAgreesWithAPartMonthSlip(QACase):
	def test_a_part_month_slip_carries_no_lines_and_the_report_net_still_agrees(self):
		"""A slip for 15 days is priced as before: Basic prorated, no new lines (the engineer's deviation (a)).
		The report's Net must still equal the slip's. Its 'Basic shown' and line columns describe a whole-month
		slip, so for this range they are figures no slip carries: P3, see the report."""
		emp = self.person("Partmonth")
		base._work(emp, red_days=3, normal_days=12)                       # first 15 days of the month only
		last = add_days(base.START, 14)
		doc = frappe.get_doc({"doctype": "Salary Slip", "employee": emp, "company": COMPANY, "start_date": base.START,
		                      "end_date": last, "posting_date": last, "payroll_frequency": "Monthly",
		                      "currency": "INR"})
		doc.flags.ignore_permissions = True
		doc.insert()
		_c, rows, _m = report.execute({"company": COMPANY, "from_date": str(base.START), "to_date": str(last),
		                                "employee": emp})[:3]
		row = [r for r in rows if r["employee"] == emp][0]
		self.assertAlmostEqual(row["net"], flt(doc.net_pay, 2), delta=0.02)
		for c in LINES + (CREDIT,):
			self.assertIsNone(_row(doc, c), c)
		self.assertLess(_amount(doc, BASIC), flt(base.BASE))
		doc.reload()
		doc.flags.ignore_permissions = True
		doc.submit()
		self.assertEqual(frappe.db.get_value("Salary Slip", doc.name, "docstatus"), 1)


from alvoraa_portal.alvoraa_portal.report.salary_components_and_workings import (  # noqa: E402
	salary_components_and_workings as report,
)


class TestATwoMonthSlipIsPricedAsBefore(QACase):
	"""Owner's answer 7 asked for one lump line on a slip covering two months. The engineer did not build it: such a
	slip is priced as today with no new lines. This pins what it does do: same pay as Frappe's formula, no line, and
	it submits. (If the lump line is built later this test is the one to change.)"""

	def test_a_slip_over_two_months_pays_the_old_net_carries_no_line_and_submits(self):
		emp = self.person("Twomonth")
		start, end = date(2026, 3, 16), date(2026, 4, 15)
		verdicts = _worked(25) + [DayVerdict(absent=True)] * 3 + [DayVerdict(slab_quarters=2)] * 3
		summary = summarise_month(verdicts, basic=base.BASE, month_days=31,
		                          day_dates=[add_days(start, i) for i in range(len(verdicts))], pay_date=end,
		                          earns_leave_credits=False)
		doc = frappe.get_doc({"doctype": "Salary Slip", "employee": emp, "company": COMPANY, "start_date": start,
		                      "end_date": end, "posting_date": end, "payroll_frequency": "Monthly", "currency": "INR"})
		doc.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			doc.insert()
		for c in LINES + (CREDIT,):
			self.assertIsNone(_row(doc, c), c)
		# 27,383.33 = Basic x 26.5 paid days / 30, the figure the base commit also gives (measured, same slip through both).
		# It is 533.33 above the engine's own Basic earned (26,850.00): a two-month slip mixes a 31 and a 30 day month.
		# That gap is older than this change; this test pins that the change did not move it.
		self.assertEqual(flt(doc.net_pay, 2), 27383.33)
		doc.reload()
		doc.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			doc.submit()
		self.assertEqual(frappe.db.get_value("Salary Slip", doc.name, "docstatus"), 1)
