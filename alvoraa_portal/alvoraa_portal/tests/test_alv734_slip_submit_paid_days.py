"""ALV-734: a Salary Slip keeps the rules engine's paid days when it is SUBMITTED.

Frappe validates a slip again after it sets docstatus to 1, and our validate hook prices
drafts only, so the engine's figure used to be lost at submit and the person overpaid.
`payroll_slip.restore_draft_pay_before_submit` puts the saved draft's figures back.
Built on the fixtures of test_pay_slip_marks_067 (made-up people, real attendance and
punches, real slips through the ORM). The fixtures build their own company and rule set,
so this runs on an empty site.
"""
from unittest.mock import MagicMock, patch

from alvoraa_portal import payroll_slip
from hrms.payroll.doctype.payroll_entry.payroll_entry import submit_salary_slips_for_employees
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, flt

from alvoraa_portal.tests import test_pay_slip_marks_067 as base
from alvoraa_portal.tests.test_pay_slip_marks_067 import (
	_slip, _switch, _wipe, _work, _employee, JUNIOR,
)

FIELDS = ("payment_days", "total_working_days", "absent_days", "gross_pay", "net_pay")


def setUpModule():
	base.setUpModule()


def _read(name):
	d = frappe.db.get_value("Salary Slip", name, list(FIELDS) + ["docstatus"], as_dict=True)
	return {k: flt(v, 3) for k, v in d.items()}


class TestSubmitKeepsPaidDays(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.emp = _employee("Rina188", grade=JUNIOR)
		_wipe(self.emp)

	def tearDown(self):
		frappe.set_user("Administrator")
		_wipe(self.emp)
		_switch(True)
		frappe.db.commit()

	def _draft_then_submit(self):
		# 5 days at 3 of 8 hours (37.5%): slab 0-50 takes 2 quarters off each day.
		_work(self.emp, red_days=5)
		slip = _slip(self.emp)
		before = _read(slip.name)
		slip.reload()
		slip.flags.ignore_permissions = True
		slip.submit()
		after = _read(slip.name)
		print("\nR1 numbers draft  :", before)
		print("R1 numbers submit :", after)
		return before, after

	def test_with_a_rule_set_paid_days_survive_submit(self):
		_switch(True)
		before, after = self._draft_then_submit()
		self.assertEqual(after["docstatus"], 1)
		# the engine's figure must differ from the plain count, or the test proves nothing
		self.assertLess(before["payment_days"], base.DAYS, "fixture does not make the engine differ")
		self.assertEqual(before["payment_days"], after["payment_days"])
		self.assertEqual(before["net_pay"], after["net_pay"])

	def test_control_no_rule_set_nothing_changes_at_submit(self):
		_switch(False)
		before, after = self._draft_then_submit()
		self.assertEqual(after["docstatus"], 1)
		self.assertEqual(before["payment_days"], after["payment_days"])
		self.assertEqual(before["net_pay"], after["net_pay"])


HOOK = "alvoraa_portal.payroll_slip.restore_draft_pay_before_submit"


def _fail_on_second_net_pay(bad):
	"""Make calculate_net_pay fail the SECOND time it runs on slip `bad`: Frappe's own
	validate at submit is the first call, ours is the second."""
	from hrms.payroll.doctype.salary_slip.salary_slip import SalarySlip
	real = SalarySlip.calculate_net_pay
	calls = {}

	def wrapper(self, *a, **k):
		calls[self.name] = calls.get(self.name, 0) + 1
		if self.name == bad and calls[self.name] == 2:
			raise RuntimeError("boom")
		return real(self, *a, **k)
	return patch.object(SalarySlip, "calculate_net_pay", wrapper)


class TestAlv734(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.emps = [_employee(n, grade=JUNIOR) for n in ("Rina734", "Sita734", "Tara734")]
		_wipe(*self.emps)

	def tearDown(self):
		frappe.set_user("Administrator")
		_wipe(*self.emps)
		_switch(True)
		frappe.db.commit()

	def _draft(self, emp, red_days=5):
		_work(emp, red_days=red_days)
		slip = _slip(emp)
		return slip.name, _read(slip.name)

	def _submit(self, name):
		slip = frappe.get_doc("Salary Slip", name)
		slip.flags.ignore_permissions = True
		slip.submit()
		return _read(name)

	def test_no_rule_set_company_is_untouched_and_the_new_function_exits_first(self):
		_switch(False)
		name, before = self._draft(self.emps[0])
		self.assertEqual(self._submit(name)["net_pay"], before["net_pay"])
		after = _read(name)
		for f in FIELDS:
			self.assertEqual(before[f], after[f], f)
		slip = frappe.get_doc("Salary Slip", name)
		with patch.object(slip, "get_doc_before_save") as read_draft, \
				patch.object(slip, "calculate_net_pay") as recalc:
			payroll_slip.restore_draft_pay_before_submit(slip)
		read_draft.assert_not_called()
		recalc.assert_not_called()

	def test_when_engine_and_standard_figures_agree_nothing_is_recalculated(self):
		_switch(True)
		name, before = self._draft(self.emps[0], red_days=0)
		self.assertEqual(before["payment_days"], base.DAYS, "fixture should make both agree")
		slip = frappe.get_doc("Salary Slip", name)
		slip._doc_before_save = frappe.get_doc("Salary Slip", name)
		with patch.object(slip, "calculate_net_pay") as recalc:
			payroll_slip.restore_draft_pay_before_submit(slip)
		recalc.assert_not_called()
		after = self._submit(name)
		for f in FIELDS:
			self.assertEqual(before[f], after[f], f)

	def test_payroll_entry_submit_keeps_each_draft_and_one_bad_slip_does_not_stop_the_rest(self):
		_switch(True)
		names = [self._draft(e)[0] for e in self.emps]
		drafts = {n: _read(n) for n in names}
		bad = names[1]
		with _fail_on_second_net_pay(bad):
			submit_salary_slips_for_employees(MagicMock(), [[n] for n in names], publish_progress=False)
		for n in (names[0], names[2]):
			after = _read(n)
			self.assertEqual(after["docstatus"], 1, n)
			self.assertEqual(drafts[n]["payment_days"], after["payment_days"], n)
			self.assertEqual(drafts[n]["net_pay"], after["net_pay"], n)
		self.assertEqual(_read(bad)["docstatus"], 0, "the bad slip stays a draft")

	def test_an_unexpected_error_refuses_the_slip_with_a_clear_message(self):
		_switch(True)
		name, _ = self._draft(self.emps[0])
		slip = frappe.get_doc("Salary Slip", name)
		slip.flags.ignore_permissions = True
		with _fail_on_second_net_pay(name):
			with self.assertRaises(frappe.ValidationError) as ctx:
				slip.submit()
		self.assertEqual(
			str(ctx.exception),
			"Salary Slip {0} for {1} ({2}) was not submitted: its saved pay could not be checked. "
			"Nothing was changed. Try again; if it repeats, ask your administrator to read the "
			"Error Log entry 'Pay could not be restored on {0}'.".format(
				name, slip.employee_name, slip.employee))
		self.assertEqual(_read(name)["docstatus"], 0)

	def test_an_amended_slip_keeps_its_own_draft_figure(self):
		_switch(True)
		name, first = self._draft(self.emps[0])
		self._submit(name)
		old = frappe.get_doc("Salary Slip", name)
		old.flags.ignore_permissions = True
		old.cancel()
		new = frappe.copy_doc(old)
		new.docstatus = 0
		new.amended_from = old.name
		new.flags.ignore_permissions = True
		new.insert()
		draft = _read(new.name)
		self.assertLess(draft["payment_days"], base.DAYS)
		after = self._submit(new.name)
		self.assertEqual(after["docstatus"], 1)
		self.assertEqual(draft["payment_days"], after["payment_days"])
		self.assertEqual(draft["net_pay"], after["net_pay"])

	def test_refused_when_never_saved_as_a_draft(self):
		_switch(True)
		slip = frappe.get_doc({"doctype": "Salary Slip", "employee": self.emps[0], "company": base.COMPANY,
		                       "start_date": base.START, "end_date": base.END})
		slip.employee_name = "Rina734 L067"
		with self.assertRaises(frappe.ValidationError) as ctx:
			payroll_slip.restore_draft_pay_before_submit(slip)
		self.assertEqual(
			str(ctx.exception),
			"Salary Slip (new) for Rina734 L067 ({0}), {1} to {2}, was not saved as a draft, so the "
			"pay rules have not priced it. Save it as a draft, check the figures, then submit.".format(
				self.emps[0], base.START, base.END))

	def test_refused_when_the_dates_changed_since_the_draft(self):
		_switch(True)
		name, _ = self._draft(self.emps[0])
		slip = frappe.get_doc("Salary Slip", name)
		slip._doc_before_save = frappe.get_doc("Salary Slip", name)
		slip.start_date = add_days(base.START, 1)
		with self.assertRaises(frappe.ValidationError) as ctx:
			payroll_slip.restore_draft_pay_before_submit(slip)
		self.assertEqual(
			str(ctx.exception),
			"Salary Slip {0} for {1} ({2}): the dates are now {3} to {4} but the saved draft was priced "
			"for {5} to {4}, so the pay rules have not priced these dates. Save the slip, check the "
			"figures, then submit.".format(name, slip.employee_name, slip.employee,
			                                add_days(base.START, 1), base.END, base.START))

	def test_the_function_is_first_in_the_before_submit_list(self):
		hooks = frappe.get_hooks("doc_events")["Salary Slip"]["before_submit"]
		self.assertEqual(hooks[0], HOOK)
