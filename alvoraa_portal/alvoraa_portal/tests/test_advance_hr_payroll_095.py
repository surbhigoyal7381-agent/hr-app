"""Slice 095, pieces 4 and 5: HR's two steps (documents, Create deduction) and the slip and
report reading the same deduction rows (R-SYNC)."""

from unittest.mock import patch

import frappe
from frappe.utils import add_months, flt, get_first_day, get_last_day, getdate, nowdate

from alvoraa_portal import advance_loans as al
from alvoraa_portal.payroll_month import MonthSummary
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests.test_advance_rules_095 import RuleCase


class HrCase(RuleCase):
	def setUp(self):
		super().setUp()
		fx.clear_advances(self.w.hr)
		self.addCleanup(fx.clear_advances, self.w.hr)
		self.month = str(get_first_day(nowdate()))[:7]
		self.start, self.end = get_first_day(nowdate()), get_last_day(nowdate())

	def loan(self, **kw):
		name = self.send(self.w.e1_user, "Loan", amount=30000, months=6)["name"]
		self.approve(name)
		return name

	def as_hr(self):
		frappe.set_user(self.w.hr_user)


class TestDocuments(HrCase):
	def test_documents_then_returned_order_and_rules(self):
		name = self.loan()
		self.as_hr()
		self.refused(lambda: al.set_documents(name, returned=1), "Tick Documents received first")
		out = al.set_documents(name, received=1)
		self.assertEqual((out["received"], out["returned"]), (1, 0))
		self.refused(lambda: al.set_documents(name, received=1), "already marked as received")
		self.refused(lambda: al.set_documents(name, returned=1), "after the last EMI month is over")

	def test_no_documents_asked_for_means_refused(self):
		fx.dtc_policy(**{al.P_DOCS: ""})
		name = self.loan()
		self.as_hr()
		self.refused(lambda: al.set_documents(name, received=1), "does not ask for documents")

	def test_who_may_do_it(self):
		name = self.loan()
		for user in (self.w.hu_user, self.w.la_user, self.w.e2_user, self.w.e1_user):
			frappe.set_user(user)
			self.refused(lambda: al.set_documents(name, received=1), exc=frappe.PermissionError)
		self.assertEqual(self.stored(name, al.DOCS), 0)

	def test_hr_own_request_is_not_theirs_to_act_on(self):
		frappe.set_user(self.w.hr_user)
		name = al.send_request("Loan", "Medical", 30000, 6)["name"]
		self.approve(name)
		self.as_hr()
		self.refused(lambda: al.set_documents(name, received=1), "own request", frappe.PermissionError)


class TestCreateDeduction(HrCase):
	def rows(self, name):
		return frappe.get_all("Additional Salary", filters={"employee": self.w.e1, "docstatus": 1},
		                      fields=["name", "amount", "is_recurring", "from_date", "to_date", "salary_component",
		                              "overwrite_salary_structure_amount", "ref_docname"])

	def test_loan_makes_one_recurring_row_ending_on_the_last_day_of_the_last_month(self):
		name = self.loan()
		self.as_hr()
		self.refused(lambda: al.create_deduction(name, self.month), "Tick the")
		al.set_documents(name, received=1)
		out = al.create_deduction(name, self.month)
		(row,) = self.rows(name)
		self.assertEqual(out["deduction"], row.name)
		self.assertEqual((row.salary_component, row.amount, row.is_recurring, row.overwrite_salary_structure_amount),
		                 ("Loan EMI", 5300, 1, 0))
		self.assertEqual(getdate(row.from_date), self.start)
		self.assertEqual(getdate(row.to_date), get_last_day(add_months(self.start, 5)))
		self.assertEqual(self.stored(name, al.DEDUCTION), row.name)
		self.refused(lambda: al.create_deduction(name, self.month), "already exists")
		self.assertEqual(len(self.rows(name)), 1)

	def test_advance_makes_one_off_row_with_no_payment_needed(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(name)
		self.as_hr()
		al.create_deduction(name, self.month)
		(row,) = self.rows(name)
		self.assertEqual((row.salary_component, row.amount, row.is_recurring, row.ref_docname),
		                 ("Advance Recovery", 5000, 0, name))

	def test_refusals(self):
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.as_hr()
		self.refused(lambda: al.create_deduction(name, self.month), "declined")        # not yet approved
		self.approve(name)
		for user in (self.w.hu_user, self.w.la_user, self.w.e1_user):
			frappe.set_user(user)
			self.refused(lambda: al.create_deduction(name, self.month), exc=frappe.PermissionError)
		self.as_hr()
		self.refused(lambda: al.create_deduction(name, "not-a-month"), "Choose the salary month")
		self.assertEqual(self.rows(name), [])

	def test_a_month_that_is_over_is_refused(self):
		"""Round 3 (P3): a slip already paid for a past month never carries the row."""
		name = self.send(self.w.e1_user, amount=5000)["name"]
		self.approve(name)
		self.as_hr()
		past = str(add_months(self.start, -1))[:7]
		self.refused(lambda: al.create_deduction(name, past), "this month or a later one")
		self.assertEqual(self.rows(name), [])
		self.assertFalse(self.stored(name, al.DEDUCTION))

	def test_a_joiner_mid_month_starts_on_the_joining_day_and_the_last_month_does_not_move(self):
		"""Round 3 (P3): hrms refuses a From date before the joining date, so the joining month's
		deduction starts on the joining day. The To date is still the last day of the last EMI month."""
		joined = frappe.db.get_value("Employee", self.w.e1, "date_of_joining")
		self.addCleanup(lambda: (frappe.db.set_value("Employee", self.w.e1, "date_of_joining", joined), frappe.db.commit()))
		day = add_months(self.start, 0).replace(day=4)
		frappe.db.set_value("Employee", self.w.e1, "date_of_joining", day)
		name = self.loan()
		self.as_hr()
		al.set_documents(name, received=1)
		al.create_deduction(name, self.month)
		(row,) = self.rows(name)
		self.assertEqual(getdate(row.from_date), day)
		self.assertEqual(getdate(row.to_date), get_last_day(add_months(self.start, 5)))

	def test_a_cancelled_deduction_lets_go_of_the_request_and_hr_can_make_it_again(self):
		"""Round 3 (architect M2): HR cancels the Additional Salary (wrong first month). The request must not
		stay linked to the dead row, or Create deduction is refused for ever."""
		name = self.loan()
		self.as_hr()
		al.set_documents(name, received=1)
		first = al.create_deduction(name, self.month)["deduction"]
		self.assertEqual(self.stored(name, al.DEDUCTION), first, "control: it is linked")
		frappe.set_user("Administrator")
		frappe.get_doc("Additional Salary", first).cancel()
		self.assertFalse(self.stored(name, al.DEDUCTION), "the request still points at the cancelled row")
		self.as_hr()
		again = al.create_deduction(name, self.month)["deduction"]
		self.assertNotEqual(again, first)
		self.assertEqual(self.stored(name, al.DEDUCTION), again)

	def test_cancelling_a_deduction_that_belongs_to_no_request_changes_nothing(self):
		"""The hook runs for every Additional Salary in the company. A plain one must pass through."""
		frappe.set_user("Administrator")
		row = frappe.get_doc({"doctype": "Additional Salary", "employee": self.w.e1, "company": fx.COMPANY_A,
		                      "salary_component": fx.EARNING, "amount": 10, "payroll_date": self.start,
		                      "overwrite_salary_structure_amount": 0})
		row.insert()
		row.submit()
		row.cancel()
		self.assertEqual(frappe.db.get_value("Additional Salary", row.name, "docstatus"), 2)

	def test_ac90_two_advances_in_one_month_sum_on_the_slip_side(self):
		fx.dtc_policy(**{al.P_PER_MONTH: 0})
		a = self.send(self.w.e1_user, amount=2000)["name"]
		self.approve(a)
		b = self.send(self.w.e1_user, amount=1500)["name"]
		self.approve(b)
		self.as_hr()
		al.create_deduction(a, self.month)
		al.create_deduction(b, self.month)
		self.assertEqual(al.loan_amount(self.w.e1, self.start, self.end), 3500)


class TestSlipAndReport(HrCase):
	def slip(self, amount, employee=None):
		rows = [frappe._dict(salary_component="Loan EMI", amount=amount)] if amount is not None else []
		return frappe._dict(employee=employee or self.w.e1, employee_name="Ramesh Kumar", company=fx.COMPANY_A,
		                    start_date=self.start, end_date=self.end, name="SLIP-T095", deductions=rows)

	def made_row(self):
		name = self.loan()
		self.as_hr()
		al.set_documents(name, received=1)
		al.create_deduction(name, self.month)
		frappe.set_user("Administrator")

	def check(self, slip):
		with patch("alvoraa_portal.payroll_rules_apply.rule_set_for", return_value=object()):
			return al.check_slip_matches_report(slip)

	def test_report_feed_lowers_net_and_fills_other_deductions(self):
		self.made_row()
		s = MonthSummary(gross=20000.0, net=20000.0)
		from alvoraa_portal.alvoraa_portal.report.salary_components_and_workings import salary_components_and_workings as rep
		rep._feed_loans(self.w.e1, s, self.start, self.end)
		self.assertEqual((s.other_deductions, s.net), (5300, 14700))

	def test_report_feed_flags_one_person_when_the_read_fails(self):
		s = MonthSummary(gross=20000.0, net=20000.0)
		from alvoraa_portal.alvoraa_portal.report.salary_components_and_workings import salary_components_and_workings as rep
		with patch.object(al, "loan_amount", side_effect=RuntimeError("boom")):
			rep._feed_loans(self.w.e1, s, self.start, self.end)
		self.assertEqual((s.other_deductions, s.net), (0, 20000))
		self.assertTrue(s.notes)
		self.assertNotIn("boom", " ".join(s.notes))

	def test_matching_slip_goes_through_and_both_mismatches_refuse(self):
		self.made_row()
		self.assertIsNone(self.check(self.slip(5300)))
		for wrong in (None, 0, 100):
			with self.assertRaises(frappe.ValidationError) as cm:
				self.check(self.slip(wrong))
			self.assertIn("SLIP-REPORT-MISMATCH", str(cm.exception))
		self.assertIn("saved before the deduction", self.msg(self.slip(None)))
		self.assertIn("changed or stopped", self.msg(self.slip(9999)))

	def msg(self, slip):
		with self.assertRaises(frappe.ValidationError) as cm:
			self.check(slip)
		return str(cm.exception)

	def test_nothing_involved_returns_at_once_and_a_non_dtc_company_is_skipped(self):
		with patch.object(al, "loan_amount", return_value=0) as la:
			self.check(self.slip(None))
		self.assertTrue(la.called)                                  # looked once
		self.assertIsNone(self.check(self.slip(None)))              # live 0, slip 0: through
		with patch("alvoraa_portal.payroll_rules_apply.rule_set_for", return_value=None), \
		     patch.object(al, "loan_amount") as la:
			al.check_slip_matches_report(self.slip(5300))
		self.assertFalse(la.called)                                 # no rule set: nothing read

	def test_an_unexpected_error_lets_the_submit_through_and_logs_only_the_slip_name(self):
		with patch.object(al, "loan_amount", side_effect=RuntimeError("Ramesh 5300")), \
		     patch.object(frappe, "log_error") as log:
			self.assertIsNone(self.check(self.slip(5300)))
		(call,) = log.call_args_list
		self.assertEqual(call.kwargs["message"], "SLIP-T095")
		self.assertNotIn("Ramesh", str(call))


class TestLeaverAndBatch(HrCase):
	"""Fix round 1: D3 (HR's steps on a leaver's request) and D6 (one read for everybody)."""

	def test_a_leaver_gets_no_documents_received_and_no_new_deduction(self):
		name = self.loan()
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.w.e1, {"status": "Left", "relieving_date": nowdate()})
		self.addCleanup(frappe.db.set_value, "Employee", self.w.e1, {"status": "Active", "relieving_date": None})
		self.as_hr()
		# N2: each refusal names its own step and says where an amount owed goes
		self.refused(lambda: al.set_documents(name, received=1), "Documents cannot be marked as received because the employee is no longer active")
		self.refused(lambda: al.create_deduction(name, self.month), "A deduction cannot be created because the employee is no longer active")
		for step in ("documents", "deduction"):
			with self.assertRaises(frappe.ValidationError) as cm:
				al.check_borrower_active(self.w.e1, step)
			self.assertIn("goes in their Full and Final settlement", str(cm.exception))
			self.assertNotIn("decline", str(cm.exception))
		with self.assertRaises(frappe.ValidationError) as cm:
			al.check_borrower_active(self.w.e1)
		self.assertIn("cannot be approved", str(cm.exception))
		self.assertIn("You can still decline it", str(cm.exception))
		self.assertEqual(frappe.db.get_value("Employee Advance", name, al.DEDUCTION), None)

	def test_the_batch_read_gives_what_hrms_gives_a_person_at_a_time(self):
		name = self.loan()
		self.as_hr()
		al.set_documents(name, received=1)
		al.create_deduction(name, self.month)
		frappe.set_user("Administrator")
		from hrms.payroll.doctype.additional_salary.additional_salary import get_additional_salaries

		batch = al.loan_amounts([self.w.e1, self.w.e2, self.w.e1], self.start, self.end)
		for emp in (self.w.e1, self.w.e2):
			stock = sum(flt(r.amount) for r in get_additional_salaries(emp, self.start, self.end, "deductions")
			            if r.component in al.COMPONENTS)
			self.assertEqual(batch[emp], stock, emp)
		self.assertEqual((batch[self.w.e1], batch[self.w.e2], len(batch)), (5300, 0, 2))

	def test_the_report_reads_the_loans_once_for_everybody_not_once_a_person(self):
		from alvoraa_portal.alvoraa_portal.report.salary_components_and_workings import salary_components_and_workings as rep

		s = MonthSummary(gross=20000.0, net=20000.0)
		with patch.object(al, "loan_amount", side_effect=AssertionError("one read a person")):
			rep._feed_loans(self.w.e1, s, self.start, self.end, {self.w.e1: 5300})
		self.assertEqual((s.other_deductions, s.net), (5300, 14700))
		with patch.object(al, "loan_amounts", return_value={"X": 1}) as many:
			self.assertEqual(rep._loans_for(["X"], self.start, self.end), {"X": 1})
		self.assertEqual(many.call_count, 1)
