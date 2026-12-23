"""ALV-752 - independent proof, round 2 (re-test after fix round 1).

One question: can ANY path let a slip be SUBMITTED with Basic shown for the whole month and a
line missing (the overpay case)? Every attempt below ends the same way: the slip is refused, or it
is submitted at exactly the old pay with Basic and its lines agreeing. Same yardstick as round 1:
what Frappe's formula pays, `Basic x payment_days / total_working_days`, worked out in the test.

Names start with QA752. Synthetic data only.
"""

from datetime import date
from unittest.mock import patch

import frappe
from frappe.utils import flt

from alvoraa_portal import payroll_slip
from alvoraa_portal.payroll_rules import DayVerdict
from alvoraa_portal.tests import test_pay_slip_marks_067 as base
from alvoraa_portal.tests.test_pay_slip_marks_067 import BASIC, COMPANY, _insert
from alvoraa_portal.tests.test_slip_attendance_lines_alv752 import ABSENCE, CREDIT, _amount, _row
from alvoraa_portal.tests import test_slip_attendance_lines_alv752_qa as qa
from alvoraa_portal.tests.test_slip_attendance_lines_alv752_qa import (
	APR, QACase, _emp, _month, _old_basic, _slip, _wipe, _worked,
)

BONUS, GPDED = "QA752 Bonus", "QA752 Gross Share"
STRUCT_EARNF, STRUCT_GROSS = "QA752 Structure Bonus On Basic", "QA752 Structure Gross Share"
THREE_ABSENT = lambda: _worked(27) + [DayVerdict(absent=True)] * 3  # noqa: E731


def setUpModule():
	qa.setUpModule()
	base._component(BONUS, "QABN", "Earning", by_payment_days=0)
	base._component(GPDED, "QAGS", "Deduction", by_payment_days=0)
	zero = [{"salary_component": payroll_slip.RED_COMPONENT, "amount": 0},
	        {"salary_component": payroll_slip.GROOMING_COMPONENT, "amount": 0}]
	green = [{"salary_component": payroll_slip.GREEN_COMPONENT, "amount": 0}]
	basic = {"salary_component": BASIC, "amount_based_on_formula": 1, "formula": "base", "depends_on_payment_days": 1}
	if not frappe.db.exists("Salary Structure", STRUCT_EARNF):
		_insert({"doctype": "Salary Structure", "name": STRUCT_EARNF, "company": COMPANY, "payroll_frequency": "Monthly",
		         "currency": "INR", "is_active": "Yes",
		         "earnings": [basic, {"salary_component": BONUS, "amount_based_on_formula": 1,
		                              "formula": "L067B * 0.1"}] + green, "deductions": zero}, submit=True)
	if not frappe.db.exists("Salary Structure", STRUCT_GROSS):
		_insert({"doctype": "Salary Structure", "name": STRUCT_GROSS, "company": COMPANY, "payroll_frequency": "Monthly",
		         "currency": "INR", "is_active": "Yes", "earnings": [basic] + green,
		         "deductions": [{"salary_component": GPDED, "amount_based_on_formula": 1,
		                         "formula": "gross_pay * 0.05"}] + zero}, submit=True)
	frappe.db.commit()


def _lines_live(emp):
	return frappe.get_all("Additional Salary", filters={
		"employee": emp, "salary_component": ("in", payroll_slip.LINE_NAMES), "docstatus": 1,
		"ref_doctype": payroll_slip.ENGINE_REF}, pluck="name")


class TestNoPathSubmitsWholeBasicWithAMissingLine(QACase):
	def _old_net(self, structure, doc, pay=base.BASE):
		ob = _old_basic(doc, pay)
		return {qa.base.STRUCTURE: ob,
		        qa.STRUCT_PF: flt(ob + flt(pay * 0.4 * doc.payment_days / doc.total_working_days, 2) - ob * 0.12, 2),
		        STRUCT_EARNF: flt(ob + ob * 0.1, 2),
		        STRUCT_GROSS: flt(ob - ob * 0.05, 2)}[structure]

	def _try_submit(self, doc, summary):
		doc.reload()
		doc.flags.ignore_permissions = True
		frappe.db.savepoint("qa_submit")
		try:
			with patch.object(payroll_slip, "month_summary", return_value=summary):
				doc.submit()
			return True
		except frappe.ValidationError:
			frappe.db.rollback(save_point="qa_submit")
			return False

	def _never_overpaid(self, doc, ob, old_net, label):
		"""If it was submitted: Net is the old Net, and Basic shown less the lines is exactly Basic earned,
		every line backed by a live record. (Refused is also a safe end.)"""
		st = frappe.db.get_value("Salary Slip", doc.name, ["docstatus", "net_pay"], as_dict=True)
		if st.docstatus != 1:
			return
		slip = frappe.get_doc("Salary Slip", doc.name)
		self.assertEqual(flt(st.net_pay, 2), old_net, "%s: submitted at Net %s, old Net is %s" % (label, st.net_pay, old_net))
		lines = [r for r in list(slip.earnings) + list(slip.deductions)
		         if r.salary_component in payroll_slip.LINE_NAMES and r.additional_salary]
		signed = sum((-1 if r.salary_component == CREDIT else 1) * flt(r.amount, 2) for r in lines)
		self.assertAlmostEqual(flt(_amount(slip, BASIC)) - signed, ob, delta=0.06,
		                       msg="%s: Basic shown less lines is not Basic earned" % label)
		self.assertEqual({r.additional_salary for r in lines}, set(_lines_live(slip.employee)),
		                 "%s: lines on the slip are not the live records" % label)

	def test_every_breaker_ends_refused_or_at_the_old_pay_with_lines_that_agree(self):
		breakers = ["none", "component disabled", "component depends on payment days", "component wrong type",
		            "line write fails", "Basic row put back to prorated", "Basic raised by hand",
		            "slip line row deleted", "slip line amount lowered", "Additional Salary cancelled after save",
		            "Additional Salary and slip row both removed", "line component disabled after save"]
		for label in breakers:
			emp = self.person("Brk")
			summary = _month(APR, THREE_ABSENT())
			original = frappe.db.get_value("Salary Component", ABSENCE, ["disabled", "depends_on_payment_days", "type"],
			                               as_dict=True)
			try:
				if label == "component disabled":
					frappe.db.set_value("Salary Component", ABSENCE, "disabled", 1)
				elif label == "component depends on payment days":
					frappe.db.set_value("Salary Component", ABSENCE, "depends_on_payment_days", 1)
				elif label == "component wrong type":
					frappe.db.set_value("Salary Component", ABSENCE, "type", "Earning")
				if label == "line write fails":
					with patch.object(payroll_slip, "_set_additional_salary", side_effect=RuntimeError("boom")):
						doc = _slip(emp, APR, summary)
				else:
					doc = _slip(emp, APR, summary)
				ob = _old_basic(doc, base.BASE)
				self.assertEqual(flt(doc.net_pay, 2), ob, label + ": draft Net")
				if label == "Basic row put back to prorated":
					frappe.db.set_value("Salary Detail", _row(doc, BASIC).name, "depends_on_payment_days", 1)
				elif label == "Basic raised by hand":
					frappe.db.set_value("Salary Detail", _row(doc, BASIC).name, "amount", flt(base.BASE) + 500)
				elif label == "slip line row deleted":
					frappe.db.delete("Salary Detail", {"name": _row(doc, ABSENCE).name})
				elif label == "slip line amount lowered":
					frappe.db.set_value("Salary Detail", _row(doc, ABSENCE).name, "amount", 10)
				elif label in ("Additional Salary cancelled after save", "Additional Salary and slip row both removed"):
					for name in _lines_live(emp):
						frappe.db.set_value("Additional Salary", name, "docstatus", 2)
					if label.endswith("removed"):
						frappe.db.delete("Salary Detail", {"name": _row(doc, ABSENCE).name})
				elif label == "line component disabled after save":
					frappe.db.set_value("Salary Component", ABSENCE, "disabled", 1)
				self._try_submit(doc, summary)
				self._never_overpaid(doc, ob, ob, label)
			finally:
				frappe.db.set_value("Salary Component", ABSENCE, dict(original))
			_wipe(emp)

	def _fallback_case(self, structure, first_name):
		emp = self.person(first_name, structure=structure)
		summary = _month(APR, THREE_ABSENT())
		doc = _slip(emp, APR, summary)
		return emp, summary, doc

	def test_a_formula_on_basic_or_gross_keeps_the_old_pricing_the_old_net_and_submits(self):
		for structure in (qa.STRUCT_PF, STRUCT_EARNF, STRUCT_GROSS):
			with self.subTest(structure=structure):
				emp, summary, doc = self._fallback_case(structure, "Fb" + structure[-4:].strip())
				old = self._old_net(structure, doc)
				self.assertEqual(flt(doc.net_pay, 2), old, "Net moved")
				self.assertEqual(flt(_amount(doc, BASIC), 2), _old_basic(doc, base.BASE), "Basic is not the old Basic")
				for c in payroll_slip.LINE_NAMES:
					self.assertIsNone(_row(doc, c), c + " row on a slip kept on old pricing")
				self.assertEqual(_lines_live(emp), [], "an Additional Salary line is live on a fallback slip")
				doc.reload()
				notes = [c.content for c in frappe.get_all("Comment", filters={"reference_doctype": "Salary Slip",
				         "reference_name": doc.name, "comment_type": "Comment"}, fields=["content"])]
				self.assertTrue(any("worked out from Basic" in (n or "") for n in notes), "no plain note: %s" % notes)
				self.assertTrue(self._try_submit(doc, summary), "the old pricing, with the old Net, must submit")
				self._never_overpaid(doc, flt(_amount(doc, BASIC), 2), old, structure)
				self.assertEqual(frappe.db.get_value("Salary Slip", doc.name, "docstatus"), 1)
				_wipe(emp)

	def test_three_saves_of_a_fallback_slip_change_nothing(self):
		emp, summary, doc = self._fallback_case(qa.STRUCT_PF, "Fbsave")
		old = self._old_net(qa.STRUCT_PF, doc)
		for _i in range(3):
			doc.reload()
			doc.flags.ignore_permissions = True
			with patch.object(payroll_slip, "month_summary", return_value=summary):
				doc.save()
			self.assertEqual(flt(doc.net_pay, 2), old)
			self.assertEqual(_lines_live(emp), [])
			self.assertEqual(len([r for r in doc.earnings if r.salary_component == BASIC]), 1)

	def test_a_slip_that_carried_lines_loses_them_when_a_formula_on_basic_arrives_and_gets_them_back_when_it_goes(self):
		emp = self.person("Flip")
		summary = _month(APR, THREE_ABSENT())
		doc = _slip(emp, APR, summary)
		self.assertTrue(_lines_live(emp), "the plain structure should carry lines")
		self.assertEqual(flt(doc.net_pay, 2), _old_basic(doc, base.BASE))

		def resave(structure):
			_emp("Flip", structure=structure)             # the new Salary Structure Assignment
			slip = frappe.get_doc("Salary Slip", doc.name)
			slip.salary_structure = structure
			if structure == base.STRUCTURE:     # Frappe keeps old rows when the structure changes: take the PF/HRA rows off
				slip.set("earnings", [r for r in slip.earnings if r.salary_component != qa.HRA])
				slip.set("deductions", [r for r in slip.deductions if r.salary_component != qa.PF])
			slip.flags.ignore_permissions = True
			with patch.object(payroll_slip, "month_summary", return_value=summary):
				slip.save()
			return slip

		slip = resave(qa.STRUCT_PF)
		self.assertEqual(flt(slip.net_pay, 2), self._old_net(qa.STRUCT_PF, slip), "Net after the formula arrived")
		self.assertEqual(_lines_live(emp), [], "old Additional Salary lines still live after the fallback")
		for c in payroll_slip.LINE_NAMES:
			self.assertIsNone(_row(slip, c), c + " row left on the fallback slip")
		frappe.db.savepoint("qa_flip")
		self.assertTrue(self._try_submit(slip, summary))
		frappe.db.rollback(save_point="qa_flip")            # put the submit back: the draft is needed again
		slip = frappe.get_doc("Salary Slip", doc.name)
		self.assertEqual(slip.docstatus, 0)
		slip = resave(base.STRUCTURE)                       # the formula goes
		self.assertEqual(flt(slip.net_pay, 2), _old_basic(slip, base.BASE), "Net after the formula went")
		self.assertTrue(_lines_live(emp), "the lines did not come back")
		self.assertEqual(flt(_amount(slip, BASIC), 2), flt(base.BASE, 2), "Basic is not shown whole again")

	def test_no_attendance_all_month_is_net_zero_and_submits_with_dtc_flags(self):
		"""D3. DTC's real flags, read on production: Basic remove_if_zero_valued=1 and depends_on_payment_days=1;
		Leave Encashment depends_on_payment_days=1 and remove_if_zero_valued=1."""
		frappe.db.set_value("Salary Component", BASIC, {"remove_if_zero_valued": 1, "depends_on_payment_days": 1})
		frappe.db.set_value("Salary Component", CREDIT, {"depends_on_payment_days": 1, "remove_if_zero_valued": 1})
		try:
			emp = self.person("Nobody")
			summary = _month(APR, [])
			doc = _slip(emp, APR, summary)
			self.assertEqual(flt(doc.net_pay, 2), 0.0)
			self.assertTrue(self._try_submit(doc, summary))
			self.assertEqual(frappe.db.get_value("Salary Slip", doc.name, "docstatus"), 1)
			self.assertEqual(flt(frappe.db.get_value("Salary Slip", doc.name, "net_pay"), 2), 0.0)
		finally:
			frappe.db.set_value("Salary Component", CREDIT, {"depends_on_payment_days": 0, "remove_if_zero_valued": 0})


from alvoraa_portal.alvoraa_portal.report.salary_components_and_workings import (  # noqa: E402
	salary_components_and_workings as report,
)

LINE_COLUMNS = ("absence_deduction", "short_hours_deduction", "held_deduction", "unpaid_leave_deduction",
                "not_on_payroll_deduction", "leave_credit_earning", "basic_shown")


class TestReportAndSlipAgreeOnTheElevenAmColumn(QACase):
	def _report_row(self, emp, summary, start, end):
		with patch.object(report, "month_summary", return_value=summary):
			_c, rows, _m = report.execute({"company": COMPANY, "from_date": str(start), "to_date": str(end),
			                                "employee": emp})[:3]
		return [r for r in rows if r["employee"] == emp][0]

	def test_the_report_eleven_am_column_is_the_slip_late_window_line_and_nothing_is_negative(self):
		for label, verdicts in (
				("worked day with the 11 AM quarter", [DayVerdict(extra_quarters=1)] + _worked(29)),
				("absent day with the 11 AM quarter", [DayVerdict(absent=True, extra_quarters=1)] + _worked(29)),
				("both, and a doubled absence", [DayVerdict(extra_quarters=1), DayVerdict(absent=True, extra_quarters=2),
				                                 DayVerdict(absent=True, slab_quarters=8, doubled=True, doubled_quarters=4)]
				 + _worked(27))):
			emp = self.person("Eleven")
			summary = _month(APR, verdicts)
			doc = _slip(emp, APR, summary)
			row = self._report_row(emp, summary, APR, qa.get_last_day(APR))
			self.assertAlmostEqual(row["late_window_deduction"], _amount(doc, qa.LATE), delta=0.01, msg=label)
			for key in ("late_window_deduction",) + LINE_COLUMNS:
				self.assertGreaterEqual(row[key], 0, "%s: %s is negative" % (label, key))
			for r in list(doc.earnings) + list(doc.deductions):
				self.assertGreaterEqual(flt(r.amount), 0, "%s: slip row %s is negative" % (label, r.salary_component))
			self.assertEqual(flt(doc.net_pay, 2), _old_basic(doc, base.BASE), label)
			self.assertTrue(self._submit(doc, summary), label)
			_wipe(emp)

	def _submit(self, doc, summary):
		doc.reload()
		doc.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			doc.submit()
		return frappe.db.get_value("Salary Slip", doc.name, "docstatus") == 1

	def test_the_line_columns_are_blank_unless_the_range_is_exactly_one_calendar_month(self):
		emp = self.person("Range")
		summary = _month(APR, THREE_ABSENT())
		cases = [("whole April", date(2026, 4, 1), date(2026, 4, 30), True),
		         ("first half", date(2026, 4, 1), date(2026, 4, 15), False),
		         ("second half", date(2026, 4, 16), date(2026, 4, 30), False),
		         ("two months", date(2026, 3, 16), date(2026, 4, 15), False),
		         ("two whole months", date(2026, 3, 1), date(2026, 4, 30), False),
		         ("one day", date(2026, 4, 1), date(2026, 4, 1), False),
		         ("whole February", date(2026, 2, 1), date(2026, 2, 28), True)]
		for label, start, end, whole in cases:
			row = self._report_row(emp, summary, start, end)
			for key in LINE_COLUMNS:
				if whole:
					self.assertIsNotNone(row[key], "%s: %s is blank on a whole month" % (label, key))
				else:
					self.assertIsNone(row[key], "%s: %s shows %s but no slip carries it" % (label, key, row[key]))
		_wipe(emp)
